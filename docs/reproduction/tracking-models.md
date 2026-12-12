# 重建影像配對與追蹤比較

比較分三個階段。先產生不含標註的模型回答，再以相同的追蹤器產生顯示紀錄。最後才開啟評分標註。實驗使用既有的 28 段合成影片、固定偵測框、OSNet-AIN 分數與鏡頭圖。公開程式不含影片、模型權重、原始回答與逐格標註。

## 執行環境與測試順序

使用 Colab 時依 **A100 → L4 → T4** 依序申請。先以 `colab sessions` 檢查現有工作，再以 `colab start --gpu A100 -s "$S"` 建立本輪專用工作階段。若服務回覆無容量，先確認沒有建立實例，再依序更換為 L4、T4。用 `colab status -s "$S"` 與執行環境的 `nvidia-smi` 核對。模型載入、資料指紋或程式出錯時，保留該次紀錄並排除原因。

同一比較組固定實際裝置、軟體、精度、批次和暖機程序。中途換卡時在新卡重跑同組全部條件。使用臨時執行環境，只傳入合成影像、相對幾何及推論所需素材，評分與標註留在本機。核對輸出筆數與雜湊後，以 `colab stop -s "$S"` 結束本次工作。初始模型橫向比較使用 T4，後續同機對照使用 L4。

## 1　輸入與推論

在專案根目錄以 Python 3.12 和 Pillow 從本機配對集產生數字檔名的 JPEG 壓縮檔。輸出目錄需為新的私有目錄。以下以 POSIX shell 表示。

```sh
export PYTHONPATH=.:src
B=local/evidence/model-comparison
mkdir -p "$B"
python scripts/evaluation/tracker_pair_inputs.py local/evidence/tracker-open-vlm-full-20261205 "$B/pairs.zip"
python scripts/evaluation/tracker_pair_geometry.py "$B/geometry.json"
```

影像封包固定 1,792 對。每張圖左右各 160 × 320，中間 20 像素留白。另產生等長的相對時空資訊，只含經過秒數、以公尺計算的平面投影距離與最短有向鏡頭跳數。缺少路徑時以未知值表示。相機圖只列七台，同一鏡頭的跳數固定為零。所有標註與配對的原始識別碼留在本機。

原測量環境為 Tesla T4、PyTorch 2.14.1+cu130、Transformers 5.24.1，FP16、單對輸入，五次暖機。模型採官方權重及 Transformers 內建模型類別，依下列版本預先取得權重與處理器。每個程序單獨使用 GPU。指令中的目錄含推論程式、影像封包及相對幾何資料。

```sh
python tracker_pair_gpu.py siglip2 75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2 pairs.zip siglip2.jsonl
python tracker_pair_gpu.py embed 9f2f7e710d6d81056aa5c0a4f04764fec6bb7bda pairs.zip embed.jsonl
python tracker_pair_gpu.py rank 4bd860ac4f15ad1897a214615cccc700f8f71818 pairs.zip rank.jsonl
python tracker_pair_gpu.py vl35 15852e8c16360a2fea060d615a32b45270f8a8fc pairs.zip vl35.jsonl
python tracker_pair_gpu.py space 15852e8c16360a2fea060d615a32b45270f8a8fc pairs.zip space.jsonl
```

每次產生同名 JSONL 和 JSON，分別保存逐對分數與執行環境、程式及輸出指紋。將這十個輸出存入本機的 `$B`。舊款 Qwen2.5-VL 7B 讀取原有的固定回答及其計時，供追蹤比較。重新測量產生的時間會隨硬體負載變動，跨過 200 毫秒的倍數會影響採納格。

## 2　產生並封存顯示路徑

```sh
for model in historic siglip2 embed rank vl35 space
do
  for arm in direct fusion pool full balanced
  do
    python scripts/evaluation/tracker_pair_replay.py "$B" "$model" "$arm"
  done
  python scripts/evaluation/tracker_pair_replay.py "$B" "$model" balanced --purged
  python scripts/evaluation/tracker_pair_replay.py "$B" "$model" balanced --one-tick
done
for control in local local-full direct0 fusion0 top2
do
  python scripts/evaluation/tracker_pair_replay.py "$B" historic "$control"
done
```

| 參數 | 配置 |
| --- | --- |
| `local`、`local-full` | 關閉複判。前者用原顯示策略，後者啟用動態門檻、競爭路徑、失聯重取與人物鏡頭聯選 |
| `direct` | 關閉暫時性 ReID 證據，等待期間只用追蹤與時空關聯 |
| `fusion` | 回答前使用 ReID，回答抵達後由校準複判取代 |
| `pool` | 回答到達後融合 ReID 和複判，對數似然比權重分別為 0.25 與 0.75 |
| `full` | 分數融合加四項顯示策略，顯示聯合評分最高的視角 |
| `balanced` | 在聯選人物後，若現用鏡頭仍見同一人，優先沿用它 |
| `--one-tick` | 保持回答分數，將所有服務時間統一設為 0.2 秒，檢查排除速度差後的變化 |
| `--purged` | 留出情境家族時，額外移除訓練資料中與受評家族追蹤題完全相同的 JPEG |
| `direct0`、`fusion0` | 把同一題庫的回答延遲設為零。這兩組的服務時間是模擬值 |
| `top2` | 原顯示策略，改為按 ReID 保留前兩名 |

## 3　獨立評分

```sh
python scripts/evaluation/tracker_pair_score.py "$B" "$B/summary.json"
```

評分器重驗模型、回答與顯示路徑的雜湊，檢查所有新模型使用同一 GPU 型號與軟體版本，再計算排序與追蹤結果。輸出含各段正確及錯鎖格數、IoU 三門檻、服務時間、採納時間、換鏡與重取。共同換鏡只保留各配置都切對鏡頭且人物正確的事件。`common_switch` 比較所有輸入組，`matched_model_switch` 單獨比較實測耗時、門檻 0.20、現用鏡頭優先的模型組。七個指定時限的比較另見[回溯與停等](../research/tracking/policy-deadlines.md)。

[研究問題與結果](../research/tracking/evidence-role.md) · [其他顯示策略](../research/tracking/tracker-policy.md) · [文字查找](../research/tracking/text-retrieval.md) · [人物偵測](../research/tracking/detectors.md)

## 4　同一模型的服務速度控制

固定既有 Qwen2.5-VL 7B 回答。兩種策略各重播八次，把逐題耗時除以指定倍率。1 倍組的逐格輸出須與第 2 節的同名組一致。分開存放新舊實驗，保留兩個策略共同換鏡的交集。

```sh
mkdir -p "$B/speed"
for arm in fusion balanced
do
  for factor in 1 1.25 1.5 2 3 4 8 16
  do
    python scripts/evaluation/tracker_pair_replay.py "$B/speed" historic "$arm" --speedup "$factor"
  done
done
python scripts/evaluation/tracker_pair_score.py "$B/speed" "$B/speed-summary.json"
```

## 5　CUDA 和畫質對照

以[偵測器實驗](../research/tracking/detectors.md)的前處理程式建立相同的兩個影格封包，私有對照表留在本機。執行端工作目錄只需兩個封包、校驗過的 YOLO26s 權重、`detector_runner.py` 和 `detector_cuda.py`。環境為 NVIDIA L4、PyTorch 2.14.1+cu130、Ultralytics 8.4.0、Pillow 13.0.0。從該目錄執行 `python detector_cuda.py`，保留終端列出的 SHA-256，取回 `cuda.jsonl`。以下指令在本機執行，`VIEWS` 為原本保管對照表和兩個封包的目錄。

```sh
python scripts/evaluation/detector_cuda_score.py "$VIEWS" "$B/cuda.jsonl" "$DIGEST" "$B/cuda-summary.json"
```

評分器在讀取人物標註前核對來源碼、權重、封包、批序和每段耗時。296 批各跑三條路徑，再對六個擾動各跑 296 批，共 21,312 張次，暖機另計。報表列出各路徑延遲、吞吐、偵測召回率、精確率、相異影像結果與跨視角目標覆蓋。

## 6　同一張 L4 比較 2B 和 4B

建立獨立的結果目錄，取用第 1 節同一組影像與相對幾何。以 FP16、單對輸入及五次暖機依序執行兩組。兩組都採相同的肯定與否定詞元分數差。以下兩行在執行端使用同一工作目錄。

```sh
python tracker_pair_gpu.py space 15852e8c16360a2fea060d615a32b45270f8a8fc pairs.zip space.jsonl
python tracker_pair_gpu.py space4 851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a pairs.zip space4.jsonl
```

把兩組 JSON 和 JSONL 放入本機的 `$B/size`，獨立於 T4 的結果。按以下順序產生六組顯示，再開啟評分。

```sh
for key in space space4
do
  python scripts/evaluation/tracker_pair_replay.py "$B/size" "$key" balanced
  python scripts/evaluation/tracker_pair_replay.py "$B/size" "$key" balanced --one-tick
  python scripts/evaluation/tracker_pair_replay.py "$B/size" "$key" balanced --purged
done
python scripts/evaluation/tracker_pair_score.py "$B/size" "$B/size-summary.json"
```

按情境家族配對重抽時，先依家族名稱排序，將 28 段各組的正確格、錯鎖格、可見格與總格數加總至 16 個家族。以 Python `random.Random(1213)` 的 `choices` 每輪等機率有放回抽取 16 個家族，兩款模型共用抽樣結果。每輪計算合併分母後的 4B 與 2B 比率差。將 10,000 個差值排序後，取第 250 和第 9,750 個值。

## 7　外觀與動向確認

使用相同的固定觀測包、首框、每格 OSNet-AIN 原始餘弦相似度及 320×180 RGB 影格。推論只提取當格特徵。重現需要本機保存的影像和輸入資料，公開程式提供[判斷規則](../../scripts/evaluation/tracker_motion.py)與獨立評分。以專案根目錄為工作目錄，使用兩個尚未存在的輸出目錄。Linux 和 macOS 可用下列命令。

```sh
export PYTHONPATH=.:src
uv run python scripts/evaluation/tracker_motion_replay.py local/evidence/motion-replay
uv run python scripts/evaluation/tracker_motion_score.py local/evidence/motion-replay local/evidence/motion-score
```

Windows PowerShell 先設 `$env:PYTHONPATH = ".;src"`，再執行同兩行 `uv run`。測試資料可用 `uv run pytest -q tests/evaluation/test_tracker_motion.py` 檢查確認計時、輸出完整性及分母。跨系統一致性仍待實機核對。

先產生八組顯示序列，記錄輸入、影格、程式與各組顯示的 SHA-256。評分端先核對來源與記錄，再開啟標註，輸出彙總、逐段、事件與成對延遲。每輪使用新的目錄。比較兩輪時排除實際經過時間，逐一比對八個顯示摘要與四份評分結果。

| 組別 | 改變的條件 |
| --- | --- |
| `immediate`、`cap1`、`cap2`、`cap3` | 需要確認時額外等待上限為 0、1、2、3 格 |
| `no_direction`、`no_history` | 在兩格組分別取消中斷後的方向懲罰或同鏡歷史要求 |
| `no_colour`、`no_reid` | 在兩格組分別移除下半身色彩比較或原始外觀相似度，保留首框衣色篩選 |

兩格組解壓後顯示紀錄的 SHA-256 為 `f47390013b2ee2b3d77c0746d22d5c4a13fecb287aa8e344807712272f0fb163`。對照[實驗結果與分組差異](../research/tracking/motion.md)，應有 4,818 個正確格、63 格錯鎖、579 格失聯和 28 次正確換鏡。
