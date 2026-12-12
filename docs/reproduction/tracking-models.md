# 重建影像配對與追蹤比較

比較分三個階段。先產生不含標註的模型回答，再以相同的追蹤器產生顯示紀錄。最後才開啟評分標註。實驗使用既有的 28 段合成影片、固定偵測框、OSNet-AIN 分數與鏡頭圖。公開程式不含影片、模型權重、原始回答與逐格標註。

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
