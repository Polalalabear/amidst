# E8 Vega 視覺輪巡：執行與重現（#811，2026-11-29）

定案文件：[E8_VEGA_VISUAL_PATROL_DECISION_20261129.md](E8_VEGA_VISUAL_PATROL_DECISION_20261129.md)（含「實作補充」）。身分一律 `UNCONFIRMED`。模型在 Colab 地端執行，不呼叫付費 API，USD 0；權重下載已同意（D384）。Mac 上不跑真推論，也不渲染。

## 1. 使用者：在 Colab 跑 r2（L4，約 20–40 分鐘）

r2 是目前要跑的版本：只改題目文字的長度與結構，其他和 r1 相同（定案文件「偏離紀錄」）。r1 的結果與效度見 §7。

1. 確認 Google Drive 的 `MyDrive/amidst/` 有下面兩個檔。r2 沿用 r1 的同一個包，r1 已上傳的就不用重傳：
   - `local/evidence/e8-vega-pack-20261129/e8-vega-pack.zip`（218,104,376 bytes，SHA-256 `845ab62fa2bb905eab7f417521178d711679a08fc91272a8cbfd840229f7375a`）
   - `local/evidence/e8-vega-pack-20261129/e8-vega-pack.zip.sha256`（上一個 zip 的 SHA 附檔，內容即上列 SHA-256 `845ab62fa2bb905eab7f417521178d711679a08fc91272a8cbfd840229f7375a`）
2. 在 Colab 開啟 `notebooks/e8_vega_patrol.ipynb`。可以從 GitHub 分支 `codex/feat-e8-vision-patrol` 開，或上傳 repo 裡的這個檔。版本是 `2026-11-29-vega-r2`，寫在第 1 格的 `NOTEBOOK_VERSION_DATE`。
3. `執行階段 → 變更執行階段類型`，選 **L4 GPU**（建議）。Vega 0.8B 約需 2–4 GB，RT-DETR R18 不到 1 GB，L4 的 22 GB 夠用。也可以用 A100：GPU 型號會寫進 `RUN_NOTES.json`，非 L4 時記為偏離，延遲數字以實際 GPU 為準。
4. **參數不用改**，第 1 格的預設值就是首批設定：
   - `SMOKE_MODE = False`
   - `RUN_LABEL = "r2"`（輸出放在 `MyDrive/amidst/e8-vega-outputs/r2/`，不會讀回或混入 r1 的結果）
   - `PINNED_DEPS = ["vegaml[vision]==0.20.1"]`
   - `VEGA_READER = None`（官方預設 0.8B reader）
   - `PERIOD_OVERRIDE_S = None`

   只有重跑時才改 `RUN_LABEL`（例如 `"r2b"`）。每個標籤有自己的輸出資料夾，不會續用別的標籤的結果。
5. `執行階段 → 全部執行`（Run All）。
   - notebook 會 clone repo，並 checkout 釘選的 commit `7ffa2c2b89277afde17937468d9f0c5cd2f81aa9`，對不上就停。
   - 中途斷線就重開，再 Run All：做完的段會從 `MyDrive/amidst/e8-vega-outputs/r2/` 續跑。
   - **第 6 格做前 10 次檢查**：選項是否等於當輪候選 ID 加 `NOT_VISIBLE`、ID 是否對到正確的鏡頭和框，以及 reader 自己的 tokenizer 算出的題目長度（超過 256 token 或任一選項超過 32 token 就停）。前 10 次全部錯誤或無效 ID 時也會停下。停下時那 10 筆紀錄會先存到 `quality/<段>.FIRST_CHECK_FAILED.json`，這時把輸出回報給協調者，不要自己改設定。第 5 格的 `decide_image` 簽章沒有影像參數時也會停下。
6. 跑完把 `MyDrive/amidst/e8-vega-outputs/r2/e8-vega-run-<日期>-r2.zip` 下載到 Mac 的 `~/amidst/local/evidence/e8-vega-<日期>/`。第 6 格最後會印出 `ORDER PROBE`（倒序探針）的計數，回報時一起貼上。

**預估時間**（還沒在 GPU 上實測）：安裝 vegaml 和下載 reader 約 5 分鐘，上傳及解壓 218 MB 的包約 2 分鐘。Vega 呼叫數依實測週期而定：品質重播 129＋倒序探針約 119＋診斷 1，延遲量測 129，週期重播約 650÷（週期／0.2 s）次（例如週期 0.6 s 約 217 次）。每次 0.3–1 s 時，約 5–15 分鐘。另外約 1,000 張拼圖 JPEG 會寫到 Drive。

### 1.1 notebook 各格做什麼

| 格 | 內容 |
| --- | --- |
| 1、1B、2 | 設定；clone 並釘選 commit；`pip install vegaml[vision]==0.20.1` |
| 3 | 硬體來源（GPU、CUDA、git commit）；沒有 GPU 就停 |
| 4 | 解壓並驗 `MANIFEST.sha256`；`e8_vega.load_pack` 重新掃描每個 JSON（不含 GT、HSV、規則、B1 鍵），確認 129 輪 |
| 5 | 同一張 GPU 上載入 RT-DETR R18（包內權重，`resize_mode="stretch"`，和凍結索引相同）和 `vegaml.load()`；記錄載入時間、顯存、Vega 版本與 reader snapshot |
| 6 | 1 Hz 品質重播 129 次（凍結偵測），E3-C2 第 78 tick 診斷 1 次（沿用第 75 tick 之後的歷史，不寫回）；前 10 次檢查（含 reader token 數）；2 個以上候選的輪另做倒序探針（不套用、不計時） |
| 7 | 管線延遲：同樣 129 個 8 鏡批次跑真 RT-DETR＋Vega，用單調時鐘量 10 段；暖機 p50／p95、冷啟動、1 Hz 逾期率、候選週期、跳輪與答案年齡 |
| 8 | 實測週期重播：週期＝暖機端到端 p95，以 0.2 s 格點向上取整；最多一個在途請求；5 Hz 逐 tick 輸出 |
| 9 | 打包 `quality/`、`period/`、`latency/`、`mosaics/` 和 `RUN_NOTES.json`，加上 `MANIFEST.sha256` → zip 與 `.zip.sha256` |

## 2. Mac：評分（一條指令）

```bash
python scripts/evaluation/e8_vega_score_run.py --run local/evidence/e8-vega-<日期>/e8-vega-run-<日期>-r2.zip --pack local/evidence/e8-vega-pack-20261129/pack --e8-pack local/evidence/e8-pack-20261128/pack --mac-index local/evidence/e8-pack-20261128/mac_index.json --out local/evidence/e8-vega-<日期>/score
```

- **輸出**（`--out`）：
  - `E8_VEGA_RESULTS.json`、`.md`：逐案分數、三段合計、逐點分類、E3-C2 第 78 tick 診斷、延遲分解、是否擴跑。
  - `e3c2_timeline_1hz.csv`、`e3c2_timeline_period.csv`：E3-C2 時間線。
  - `latency_breakdown.csv`、`points.csv`。
- **組名**：
  - `VEGA_1HZ`：Vega 1 Hz 品質重播。
  - `B1_1HZ`：同時點的凍結 B1，擴跑門檻的對照。
  - `VEGA_PERIOD`：實測週期、維持顯示，5 Hz。
  - `B1_5HZ`：原 5 Hz B1，Demo 參照。

  1 Hz 組每個樣本代表 1 s。
- **只在 Mac 讀 GT**：GT a-log 從 `mac_index.json` 的 `gt_roots` 讀，評分器是釘選的 `e3_scoring`（SHA `acacce39…`），讀檔前會先檢查 SHA。
- **結束狀態**：0＝已評分；2＝run 缺段（md 頂端列出缺什麼）。
- **擴跑門檻**（定案文件「實作補充」第 8 點）：三段合計的 `VEGA_1HZ` 對 `B1_1HZ`，四項都要成立：錯鏡秒數較少、跟對率不降、失聯秒數不增、端到端暖機 p95 ≤ 1 s。逐案分數另外列出。
- **棄答的開環診斷**：Vega `abstain` 時不套用。評分另列「被棄答的那個選項是否命中」，只作診斷，不改閉迴路結果。
- **位置檢查**：`E8_VEGA_RESULTS.md` 的「位置檢查」表列出 2 個以上候選的輪中選第一個選項的次數，以及倒序探針的結果。「停止規則」表列出三項比例、門檻和是否觸發，最後一行是 `STOP_RULE：STOP／CONTINUE／NOT_DETERMINED`。這個判定只在 Mac 評分端做，notebook 不判定，照常跑完。
- **報告圖**：`python scripts/evaluation/e8_vega_figures.py --score <評分輸出資料夾> --out report/figures/e8_vega_<標籤> --label <標籤> --validity <效度>`，產生逐案、E3-C2 時間線、延遲分解三張圖（SVG＋PNG）。

## 3. 重建 Colab 包（Mac）

在 repo 根目錄、commit `002e6208` 上執行，`E=local/evidence`：

```bash
python scripts/evaluation/build_e8_vega_pack.py --e3 $E/e3-652-20261122/CORPUS.json $E/f4-658-20261122/runs-final-9 --e6 configs/evaluation/e6_scenarios_frozen_v1.json $E/e6-formal-det-20261127 $E/e6-formal-run-20261127/b1 --cameras local/data/live-assets-20261115/cameras.catalog.json --rtdetr local/data/demo-owned-v1/models/rtdetr --out $E/e8-vega-pack-20261129/pack --zip $E/e8-vega-pack-20261129/e8-vega-pack.zip --source-commit 002e62080cc697b8a94df80c1f83dc8d812f6e55
```

- **耗時**：約 11 s（CPU）。
- **輸出**：
  - `MANIFEST.sha256` 的 SHA-256 是 `fa87372c…6503f`。
  - 閘門 `OK`。
  - 5,297 個檔（不含 MANIFEST）：3 段、5,216 張來源畫面、129 個 1 Hz 判斷點，以及 RT-DETR 原始碼與權重。
- **內容一致性**：`PACK_INFO.json` 含建立時間，所以重建後它和 zip 的 SHA 會變；內容一致性以 MANIFEST 中其他檔的 SHA 比對。
- **不放進包的東西**：GT、HSV 顏色與資格欄位、規則排序、跨鏡合併，以及 B1 的其他輸出。B1 只取 tick 0 起始框。

## 4. LOCAL 產物（相對 `local/evidence/`）

| 路徑 | 大小／檔數 | SHA-256 | 可否重建 |
| --- | --- | --- | --- |
| `e8-vega-pack-20261129/e8-vega-pack.zip` | 218,104,376 bytes | `845ab62fa2bb905eab7f417521178d711679a08fc91272a8cbfd840229f7375a` | 用 §3 重建（zip SHA 會變） |
| `e8-vega-pack-20261129/pack/MANIFEST.sha256` | 5,297 個檔 | `fa87372c950d1cb9a45b49abea15bf4a98dbd4f4df7a376ac5cd49bf3df6503f` | §3 |
| `e8-vega-pack-20261129/pack/PACK_INFO.json` | — | `83ada722a75d3f239bad31988dd523a921793b40ab50e7789da28bf5eb750632` | §3（內含建立時間） |
| `e8-vega-pack-20261129/build.json`（打包器輸出） | — | `52e902cd3387f8d77c7e8f38df375c03f735e529e1b365437f205db7c91a20a9` | §3 |
| `e8-vega-smoke-20261129/score/`（SMOKE 評分輸出，6 個檔，mock Vega，數字沒有意義） | 184 KB | `E8_VEGA_RESULTS.json` `b24d1d976923088c2a6e0e763ad397f0e47b159d7de40cb2b281ee0e307438ae` | §5 的 SMOKE；run zip（`3d2b88ed…`，61 MB）未保留，可重建 |

輸入來源：
- E3：`e3-652-20261122/CORPUS.json`，B1 為 `f4-658-20261122/runs-final-9`。
- E6：`e6-formal-det-20261127`，B1 為 `e6-formal-run-20261127/b1`。
- 鏡頭目錄：`local/data/live-assets-20261115/cameras.catalog.json`（`3eba8572e5a3992b5786cb56ded79a47f00bfc2b6d0ae74878e8f4176b4b899f`）。
- 鏡頭圖：`configs/q1q5/graphs/r004/camera_graph_v3.json`。
- RT-DETR：`local/data/demo-owned-v1/models/rtdetr`（權重 `3ba8b5c909c9a1c4f21e96d0a7251ab1a485093955ca327d0061fef8d33c66f0`，由 `OfficialRTDetrR18` 檢查）。
- Mac 評分另用 `e8-pack-20261128/pack/part2/b1_frozen/` 和 `e8-pack-20261128/mac_index.json`（見 [E8_REPRO_20261128.md](E8_REPRO_20261128.md) §4）。

## 5. 驗證（Mac，2026-11-29）

| 項目 | 結果 |
| --- | --- |
| focused 測試 | `test_e8_vega.py`、`test_build_e8_vega_pack.py`、`test_e8_vega_score.py` 共 32 項通過；既有 `test_e8_colab_run.py`、`test_e8_score.py`、`test_build_e8_colab_pack.py` 16 項通過 |
| 輸入不含 HSV／規則 | 候選只有 `id, camera_id, box, score, ground_xy`；`assert_clean_input` 擋 GT 鍵（`arms.reject_forbidden`、D385 清單）和顏色、規則、合併、B1 鍵；打包後整包重掃 |
| GT 隔離 | 測試檢查 `e8_vega.py` 和 notebook 的程式碼，不准出現 GT 路徑或欄位、`mac_index`、`b1_frozen`、評分模組；GT 只由 `e8_vega_score_run.py` 讀 |
| notebook SMOKE | 本機 CPU、mock Vega、凍結框當偵測器，10 個程式格全部跑完：前 10 次檢查通過，品質 129＋診斷 1，延遲 129，週期重播 649，打包 run zip `3d2b88ed…` |
| Mac 評分 SMOKE | 一條指令跑完，結束碼 0，輸出 6 個檔；E3-C2 時間線 40 列（1 Hz）、200 列（週期） |
| 真 Vega、真 RT-DETR | r1 已在 Colab L4 跑完（§7）；r2 待使用者跑 |
| r2 focused 測試（2026-11-29） | 三個測試檔共 40 項通過（新增：題目在前且在 token 上限內、超長拒送、倒序探針不套用、雜湊與存檔不計時、整份回覆保存、reader token 數超限即停、忙碌時保留最新影格） |
| r2 notebook SMOKE | 釘選 `7ffa2c2b`，用 r1 同一個包，mock Vega：10 個程式格跑完；129 輪真實候選的題目估計 127–167 token（上限 200／256），選項最多 21 token；倒序探針 119 次；run zip `c8c3a28a…`（未保留，可重建） |
| r2 Mac 評分 SMOKE | 結束碼 0；「位置檢查」表有輸出。用同一個評分器重算 r1，三段合計與逐點分類和第一次評分完全相同 |

## 6. 已知限制

- Vega 的影像路徑會用圖片取代 state 文字（vegaml 文件「Images」），所以候選資料和歷史放在題目的 `instructions` 與 `criteria`。官方說明影像路徑可用，但沒有基準數字。
- vegaml 讀取器沒有文件化的 revision 參數，因此只記錄 HF 快取的 snapshot commit，查不到時記 `UNKNOWN`。套件版本固定為 `vegaml[vision]==0.20.1`。
- `abstain` 是引擎自己校準的棄答。在我們的場景可能常出現；首批照定案不套用，另列開環診斷。
- 來源畫面是 320×180，遠處人物只有約 9×22 px，裁圖放大後仍然模糊。
- 延遲在 Colab 是同程序依序呼叫。Demo 機的攝影機、服務傳送與顯示路徑沒有量，要在 Demo 機另外量。
- notebook 釘在 `7ffa2c2b`（r2）；r1 釘在 `002e6208`。改了推論端程式就要重新產生 notebook（`PINNED_GIT_COMMIT`），並更新本文件。
- vegaml 0.20.1 會把 `instructions` 截在前 256 個 reader token、每個選項截在 32 個 token，而且不會警告。r2 先用保守估計擋在 200 token 以內，再在 Colab 用 reader 的 tokenizer 核對；Mac 上沒有這個 tokenizer。

## 7. r1 結果、效度與歸因（2026-11-29，Claude）

**來源。**
- r1 run：LOCAL `e8-vega-20261129/e8-vega-outputs/e8-vega-run-20261129-r1.zip`，23,932,558 bytes，SHA-256 `dced07013c4697e44b6e28edec1c618ee8ee4753330dcac0631cadee04959725`。
- 外層附件：`e8-vega-20261129/e8-vega-outputs-20261129T031515Z-1-001.zip`，SHA-256 `f9a35d4ec753cc0073ee2fbc20313625a7b5d38cf0c9620972dd91b0a79813bc`。
- 執行環境：Colab NVIDIA L4，notebook `2026-11-29-vega-r1`，commit `002e6208`。
- 評分輸出：LOCAL `e8-vega-20261129/score-r1-recheck/`，6 個檔，`E8_VEGA_RESULTS.json` SHA-256 `f155feae71449613376c082e1048d8e682082f8803f1ad933c5b88bf40735a37`（含產生時間，重建後 SHA 會變，數字不變）。可以用 §2 的指令重建。
- 報告資料：`report/data/e8_vega_results.json` 的 `r1` 鍵。頂層維持 `PENDING`，報告與海報照舊顯示待填。
- 圖：`report/figures/e8_vega_r1/`。

**數字（三段合計，1 Hz）。**
- Vega 跟對 24/120（0.200），B1 79/120（0.658）。
- 錯鏡 84 對 27 s，同鏡錯人 12 對 3 s，失聯 0 對 11 s，盲區誤鎖 5 對 1 s。
- 0.8 s 週期組 132/603 對 B1 5 Hz 400/603。
- 暖機端到端 p50 0.618 s、p95 0.656 s，Vega 呼叫 p95 0.396 s。
- 擴跑門檻：延遲和失聯通過，跟對率和錯鏡未通過，不擴跑。

**效度：部分有效。**
- 延遲與週期**有效**。
- 流程與資料**有效**：129 輪、GT 隔離、狀態計數、評分。
- 品質數字**只代表 r1 當時的輸入設定**，不能拿來說明 Vega 的看圖能力。

#812 審查標出的 4 項逐一查證結果：

| 項目 | 是否發生 | 影響 |
| --- | --- | --- |
| 1 題目被 256 token 截掉 | 發生，129/129 | 題目起點在第 896–1,979 字元，保守估計 token 位置最少 369；題目和歷史全部被截掉。估計平均只看到 56% 的候選資料行。選項 ID 另外送，每項 ≤ 23 token（估計），沒有被截，所以 Vega 看得到全部候選 ID，但看不到問題。 |
| 2 週期延遲含寫 Drive | 發生，影響小 | `build_s` 最多 0.025 s；159 筆週期紀錄有 19 筆晚 1 格（0.2 s）套用，週期仍是 0.8 s。 |
| 3 忙碌時送出舊影格 | 未觸發 | 0 次跳輪，每次送出的影格都等於送出的 tick。 |
| 4 機率欄位名稱不符 | 發生 | 只保存了 abstain、choice、energy、prediction_set、readout、settle_steps、unbound；`probs`、`confidence`、`n_tokens` 遺失。不影響決策，只少了診斷資訊。 |

**輸出退化。**
- 2 個以上候選的 119 輪：Vega 全部選第一個選項 `P01`，而且全部棄答。
- 單候選的 6 輪回 `OK`，零候選的 4 輪回 `NOT_VISIBLE`。這兩種情況都只有一個可選的答案。
- unbound（離分布）126/129，`settle_steps` 一律是 12。
- 「棄答輪 choice 命中 58/119」等於永遠選 P01 的位置基線。P01 是固定鏡頭順序裡排第一的框，所以這個數字不是模型的判斷。
- Vega 的 24 次跟對全部來自棄答後沿用起始框。逐點分類「選對」是 0。

**歸因（逐點分類，1 Hz 129 點）。**

| 分類 | 次數 |
| --- | --- |
| 有框選錯 | 0 |
| 可見但漏框 | 0 |
| 可見無合格框（選了框） | 2 |
| 正確無目標 | 4 |
| 盲區誤鎖 | 4 |
| 模型失敗（棄答） | 119 |

主因是輸入介面設計與實作，延遲不是原因：
- 題目超過 vegaml 的上限，被靜默截掉。
- 只靠畫面上的 ID 標籤對應候選。

模型能力在 r1 沒有被公平量到。

**下一步。** 有必要做 r2：成本低（Colab L4 約 30 分鐘，USD 0），而且 r1 沒有量到模型真正收到問題時的表現。r2 只改題目長度與結構，並加上預先宣告的倒序探針和停止規則（定案文件偏離紀錄）。若 r2 仍然綁位置或全部棄答，就停止這條線。

## 8. r2 結果（2026-11-29，Claude）

結論、停止規則、和 r1 的對照都寫在定案文件的「結果紀錄」，這裡只列重現資訊。

- r2 run：LOCAL `e8-vega-20261129/e8-vega-outputs/e8-vega-run-20261129-r2.zip`，28,318,379 bytes，356 個檔，SHA-256 `d953b5d2e43649165051157a705a56dfa708f7a3c13aa27b087aca95f75eca43`。內附的 MANIFEST 逐檔核對全部相符。解壓位置：LOCAL `e8-vega-20261129/run-r2/`。
- 評分指令：§2 的指令，`--run` 換成上面這個 zip，`--out` 指到 LOCAL `e8-vega-20261129/score-r2/`；結束碼 0。
- 評分輸出：6 個檔，`E8_VEGA_RESULTS.json` SHA-256 `524f7f42092cefc73091924f26948ade0058e83385e09dcb4c679a36f154405f`（含產生時間，重建後 SHA 會變，數字不變）。
- 圖：`python scripts/evaluation/e8_vega_figures.py --score <評分輸出資料夾> --out report/figures/e8_vega_r2 --label r2 --validity 有效（STOP）`，評分輸出資料夾就是上面那個。
- 偏離（`RUN_NOTES.json`）：reader 的 tokenizer 在 Colab 沒載入成功（`reader_token_counter: false`），首 10 次檢查的 reader token 數是 `UNKNOWN`。題目長度只靠保守估計把關，估計 157–159 token。回覆裡的 `n_tokens` 是 1,000–1,304，這個數字含影像 token，不是題目長度。
- 開環命中的基準：用 `points.csv` 的合格框重算，三段合計 2 個以上候選的 119 輪。Vega 的選擇命中 50 次；均勻隨機的期望值是每輪「合格框數 ÷ 候選數」加總，等於 43.1；永遠選第一個框命中 58 次。

## 附：2026-11-30 本機狀態（D448 清理後，#854 補註）

上文是 2026-11-29 的重現紀錄，指令與雜湊不改；以下是本機現況（[刪除紀錄](../index/LOCAL_DELETION_RECORD_20261130.md) §3.5）。

- §3 重建指令要讀的 `e3-652-20261122/`、`e6-formal-det-20261127/`（案例、偵測與影格）已刪除，目前無法照原指令從來源重建 Colab 包。把仍在的 `pack/` 重新封成 zip 是另一件事（本次沒有執行）。
- §4：`e8-vega-pack-20261129/pack/` 仍在；本機沒有 `e8-vega-pack.zip`（只剩 `.sha256`；本機紀錄 `local/evidence/DRIVE_UPLOAD_20261129.txt`（SHA-256 `7aae7f235bf052a72f56609c28defeeca6cc4c4d4dee8dc42dc65686e6eafae4`）寫兩個 zip 已在 2026-11-29 上傳到使用者的 Google Drive 後刪除本機副本，本次沒有核對雲端）；`e8-vega-smoke-20261129/` 已刪除。r1、r2 的 run zip 與評分輸出仍在。
- §2 的重新評分要讀 `mac_index.json` 的 `gt_roots`：E3-C1、E3-C2 指向的原 GT 已刪除，目前無法照原指令重評。改用重建檔 `local/evidence/e3-gt-rebuilt-20261130/`（`MANIFEST.json` SHA-256 `95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e`）（不是原檔）沒有驗證。
