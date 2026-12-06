# Amidst 12 分鐘口試逐頁修訂稿

供 [#907](https://github.com/Polalalabear/amidst/issues/907) 簡報維護者套用。頁碼依 [#918 的 23 頁正篇及 10 頁附錄原始 JSON](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/slides/slides/amidst-oral/content.json) 與 [#935 的 17 頁規格](https://github.com/Polalalabear/amidst/blob/eb6f2821117e800881f60c29bc58d346d0ad1282/docs/agents/ORAL_SLIDES_12MIN_BLUEPRINT_20261205.md)。以下給可上版的頁標、圖、台詞及口試答覆。 [工作項目 #964](https://github.com/Polalalabear/amidst/issues/964)

維持四次轉場。主講 520 秒、影片 90 秒，正篇共 **10:10**。加設備與轉場緩衝 90 秒，預定 **11:40** 收尾，另有 20 秒餘裕。問答獨立 8:00。下列累計時間從 P1 起算，設備緩衝另計。 [配速規格](https://github.com/Polalalabear/amidst/pull/935)

## 本日優先上版頁

- **P03、P15／A4、A8、A10。** 模型結果、時序、分母及成本同列容易混讀。P03 圖帶標可見 5,450、盲區 1,608、全片 7,058。P15 只放同 28 段的 B1→OpenAI 兩項指標和 E 集延遲。Vega、Qwen、歷史縮放與各自證據留附錄，A4 成本列三個口徑。
- **P06／A1、A12。** 候選影片量、實際節時與正式 gate 各有證據。核對影片字幕的候選 SHA，A1 圖例寫「候選鏡頭秒」，真人數字留待計時及盲標。A12 分列 D518 正式啟用後的冒煙、#990 隔離驗收及 #955 固定計時。
- **P08／A2、A10。** 早期 E8 的 Qwen 與當日 T4 實答容易混用。P08 圖腳明列歷史 E8 r1，A10 分列 L4 160 對及 T4 1,792 對。
- **P12–P13、P17。** 整片錯鎖改善會遮住換鏡退步，或讓失聯全被歸到偵測。P12 並排 24/53→32/53 和 11/32→8/32，P13 三段標 246、114、917 共 1,277 格，P17 逐一回答 P02 的查找、抗錯與時序。

當日其他交付與尚未驗證的範圍查[全日小結](Q1Q5_RESEARCH_ACCEPTANCE_20261205.md#12-月-5-日全日小結)。

## 正篇，每頁可直接採用

### P01 · 15 秒 · 00:15｜Agent AI 驅動之智慧監控數位孿生系統

- 舊 P1。沿用專題全名與封面欄位。副標用「合成場域的可追溯多鏡頭追蹤與換鏡」，改「12 分鐘口頭報告」。
- 台詞「各位教授好。我們做了一套能回查原始影格的多鏡頭工作台，也用合成場景測試，視覺模型應該參與哪一段追蹤決策。」

### P02 · 35 秒 · 00:50｜從找得到、跟得住，到證據何時可用

- 舊 P2、P4 合併成三格「查找與回查」「多鏡抗錯」「邊雲時序」。舊 P3 相關研究移 A11，口頭用一句帶過各技術分工。
- 台詞「第一，我們讓人從一句話找到鏡頭、選擇目標，並把決策連回來源。第二，我們在同色交錯和盲區測試追蹤，把跟對和誤鎖分開算。第三，我們記錄模型答案何時到達，再比較當下判斷和延後回查能使用的證據。」 [產品規格](../specs/Q1Q5_PRODUCT_SPEC.md) · [研究與部署範圍](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md)

### P03 · 35 秒 · 01:25｜追蹤評分分開計可見時段與盲區

- 舊 P6。用八鏡牆 `shot_eight_cameras.jpg` 和一條等比例時間帶「可見 5,450 格」「盲區 1,608 格」，共 7,058 格，每格 0.2 秒，28 段、16 家族。可見帶標跟對／錯人（含錯鏡）／失聯，盲區標誤鎖。圖例註跟對率以可見格、盲區誤鎖率以盲區格、全片錯鎖率以全片格為分母。片角 `UNCONFIRMED`。
- 圖旁加一句「劇本指定目標 T → 模擬記錄逐格可見鏡頭與身體框 → 先凍結追蹤輸出，再由獨立評分器對答案」。GT 只連向評分器。
- 台詞「劇本先指定要追誰。模擬器記下那個人每一刻在哪裡、哪些鏡頭看得到；追蹤器看不到這份答案。我們先固定追蹤輸出，再每 0.2 秒對一次鏡頭和框。跟對率只除以目標可見的格數；全片錯鎖率把可見時跟錯和盲區誤鎖加起來，除以全部格數。」 [固定評分分母](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/docs/engineering/OPENAI_FULL_950.md) · [可見性與評分專用資料](../evaluation/E3_PREREGISTRATION_20261122.md#52-只能用於評分推論端不得讀取或-import)

### P04 · 10 秒 · 01:35｜價值一｜從一句話查詢到原始影格

- 新轉場。取舊 P7 動線，中央只留頁標。台詞「先看工作台怎麼讀入問題，讓人選框、跟看，再回到決策當時的影像。」

### P05 · 40 秒 · 02:15｜數位孿生提供標定，工作台保留決策來源

- 舊 P5，舊 P8 完整比較移 A12。以 `fig_dt_architecture_v2.svg` 重排為「8785 預錄 B1」和「世界座標離線研究」兩軌。相機標定、合成影像、凍結偵測在上。畫出 GT 只進獨立評分，避免箭頭接回推論。8791 獨立 LIVE 模擬及其部分驗收標 A12。
- 台詞「錄影工作台先把問題解析為條件，回傳來源鏡頭和時間。操作者選一個框後，規則接續關聯和切鏡，畫面帶著時鐘與來源。研究版另外把偵測投影到共同地面，讓本機與雲端提供外觀證據。合成真值會等輸出完成，才由獨立評分端讀取。」 [架構與路徑](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md) · [舊架構圖](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/figures/fig_dt_architecture_v2.svg)

### P06 · 90 秒 · 03:45｜預錄操作｜查詢、選框、換鏡、回查證據

- 舊 P7。合成 B4-1-8CAM／B1。片內 0:00–0:20 輸入及確認條件，0:20–0:40 選框定位，0:40–1:05 顯示所選素材的換鏡，1:05–1:30 點事件回來源影格，片中有 GAP 就一併標出。若取 [#919 獨立組合](https://github.com/Polalalabear/amidst/blob/c9516b217f3bf5b69c91f9de2653434d69117b72/docs/operations/RECORDED_DEMO_UPGRADE_20261205.md#時間軸修正的獨立組合)的 28.8 秒 `CAM_W1` → `CAM_R101_IN` 素材，按該組合的收據標示。若用 D518 新錄，先核對當次 B4-1-8CAM 的事件和影格。片內秒數是剪輯位置，來源時間以工作台時鐘為準。首秒字幕「請看查詢條件、換鏡事件和證據回查」。準備 #918 的三張操作圖備用。
- 台詞或字幕「先確認查詢條件，在候選畫面選框啟動追蹤。換鏡後點事件，就能回到來源影格。」既有示範交付為 3 分鐘，90 秒輸出仍待簡報端剪輯與試播。採 #963 的 `f8381a10` 固定素材時，字幕標「預錄 B1 候選 f8381a10」。採 D518 新錄時，字幕填當次錄製的實際 SHA。正式 8785 已通過 G1 與工作台冒煙，影片本身仍須試播核對。候選減量與真人節時放 A1，E6-S03 研究重播放 A12。 [既有 3 分鐘示範 #838](https://github.com/Polalalabear/amidst/pull/838) · [B4 換鏡 #826](https://github.com/Polalalabear/amidst/pull/826) · [候選 #963](https://github.com/Polalalabear/amidst/pull/963) · [D518 正式冒煙 #991](https://github.com/Polalalabear/amidst/issues/991)

### P07 · 10 秒 · 03:55｜價值二（上）｜單格看得準，連續追蹤會怎樣？

- 舊 P9、P11 合成轉場。台詞「接下來把單格判斷和連續追蹤各做一次測試。整段會累積選錯和晚到的後果。」

### P08 · 45 秒 · 04:40｜看圖可補單格漏框，直接採納仍可能追錯

- 舊 P10、P12。拆成兩小圖。左為 W1 F1，規則 0.523、看圖可自畫框 0.957、看圖只選框 0.770、無圖 0.272。標「A4-1/B4-1，422 格分層，terra K＝3 多數決」。右為 E8 r1 探索性直接採納，B1 75.34%、Laya typed L2 53.89%、歷史 Qwen 3B L2 56.17%、7B L3 59.80%。標「歷史 E8 r1，28 段整段跟對率，該組 Qwen 未完成實測時延閉迴路」。原 `fig12_hard_case_summary_wide.svg` 移 A2，當日 Qwen T4 全量另見 A10。
- 台詞「在兩段預錄、422 個分層影格裡，看圖而且能自己畫框的模型，把單格 F1 從 0.523 提高到 0.957。但 E8 把特定模型回覆直接交給原追蹤器時，這幾組整段回放都低於 B1。兩邊有各自的任務與分母，接著看早期整段表現下降的原因。」 [W1](../evaluation/W1_FRAME_EVAL_20261120.md#3b-多數決版本主結果預先登記的做法) · [E8 r1](../operations/E8_COLAB_R1_ANALYSIS_20261128.md) · [D424 複核](../operations/E8_R1_INDEPENDENT_20261129.md)

### P09 · 40 秒 · 05:20｜早期直接覆寫會丟掉晚答，也會延續錯答

- 舊 P13。沿用 `fig_delay_propagation.svg` 的時間軸「發問 → 到達 → 套用」。左標 E5 歷史模擬即時 98／186（52.7%）過期，右呈現一筆錯誤選擇被跨幀延續。刪並列的「4.8–8.1 秒」。逐格歸因與 E3 478／1,423 放 A2。
- 台詞「早期系統要把發問時的框一路連到答案生效時。E5 用量到的時序模擬即時，186 次呼叫有 98 次因連結中斷過期。若答錯且採用了，原追蹤器會跟著錯框走，直到再更新。這兩種情形都指向同一個設計改變：讓追蹤器維護狀態，模型提供證據。」 [E5 模擬即時與採納機制](../evaluation/E7_LAYA_ANALYSIS_20261128.md) · [歷史機制圖](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/figures/fig_delay_propagation.svg)

### P10 · 10 秒 · 05:30｜價值二（下）｜追蹤器維護狀態，模型提供證據

- 舊 P14。台詞「改版用世界座標維護目標位置，並把本機、雲端的回答轉成可追溯的觀測權重。」

### P11 · 45 秒 · 06:15｜本機先支撐跟對，加入雲端可少錯鎖

- 舊 P15、P17。左用 `fig_world_tracker_mech.svg` 的「投影／互斥選擇／可不顯示」。右取 `fig_ablation_ae.svg` 主列。標「#917，τ＝0.5，28 段」：本機組對骨架，跟對 42.20→66.28%；雲端＋本機對本機，全片錯鎖 11.02→7.00%（155.6→98.8 秒）。公式、反向覆寫與區間移 A3/A4。
- 台詞「追蹤器把多鏡頭觀測放進同一個地面座標，讓候選位置互斥，也保留看不到的狀態。本機外觀先提供暫時證據，雲端回答到達後再更新同一份觀測。這次消融裡，本機把跟對由 42.2% 拉到 66.3%，在本機之上加雲端，全片錯鎖由約 11% 降到 7%。」 [消融原表](https://github.com/Polalalabear/amidst/blob/03c360aee2e1c2e05ce8ae795157786c6bca03aa/docs/evaluation/TRACKER_ABLATION_AE_20261205.md) · [圖 #920](https://github.com/Polalalabear/amidst/blob/4c0dd29bc5c496423caea64113b6d1719e3b01b0/report/figures/fig_ablation_ae.svg)

### P12 · 45 秒 · 07:00｜重取得增加，相符換鏡反而減少

- 舊 P18 的同覆蓋率圖移 A3，正篇換成兩個並排的事件計數。固定 #951 OpenAI 校準＋DT，τ＝0.2，B1→OpenAI：三秒內重取得 **24/53→32/53**；符合來源與目的的換鏡 **11/32→8/32**。圖旁小字「到正確鏡頭 21/32→26/32；換鏡窗內多切 6→25 次」。頁腳「合成 E3/E6，3 秒觀察窗，兩個事件分母部分重疊」。圖下放一條 #968 備註「九個確認變體均未過五項事前判準」。
- 台詞「OpenAI 這一組更常在三秒內找回目標。但相符換鏡要求上一台顯示鏡頭也在事件的來源集合，這項由 11 件降到 8 件。後來試過短暫確認，最接近的做法把多切從 25 次減到 19 次、保住 32 次重取得，但全段跟對降 2.66 個百分點，超過事先容許的 2 點。」這是同批事件描述，r004 正式 D79 在 A12。 [#966 同事件實答](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md) · [#968 九種確認組](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md)

### P13 · 45 秒 · 07:45｜未跟對的格數，多數已有正確觀測

- 舊 P19 改成 #965 的三段堆疊帶。P12 同一 OpenAI 組，τ＝0.2，5,450 個可見格中跟對 4,173 格（76.57%）。以其餘 **1,277 個未跟對格** 為堆疊分母。標「未起追 246」「起追後缺正確框或觀測 114」「起追後已有正確觀測 917（71.81%）」。展開最後一段為失聯 480、錯鏡 308、錯人 129。用 `fig_tracker_coverage_ceiling.svg` 各組剖面改成單組放大，硬上限與理想工作點放 A6。舊 P16 S3 移 A5。
- 台詞「同一組的 1,277 個未跟對格裡，246 格還沒起追，114 格在起追後缺正確觀測。剩下 917 格已有正確候選，其中最大類是沒顯示，佔 480 格。這讓我們把後續測試聚焦在候選怎麼取捨。即使逐格看到有正確候選，也還要驗證實際能找回多少，以及會增加多少誤鎖。」 [#965 逐格分解](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) · [上游圖](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/report/figures/fig_tracker_coverage_ceiling.svg)
- **12 月 6 日補充。** 圖上維持 1,277 格三段分母。若 A6 或講者備註要展開 917 格，按第一個可驗的決策差異標 480 格最高分未達顯示門檻、375 格正確觀測排輸、62 格勝出觀測內選錯成員（57 錯鏡、5 錯人）。這是同批凍結回放的定位。新政策的淨效益及模型、投影或 DT 的獨立成因仍待對照。 [#989 固定診斷](https://github.com/Polalalabear/amidst/blob/dda3c8f328514338691aa59dd971dc8f92695975/docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md)

### P14 · 10 秒 · 07:55｜價值三｜證據到得多快，系統能等多久？

- 維持 #935 純轉場。台詞「最後看兩個工程數字：模型回答要等多久，以及回查允許多等幾秒時，會得到什麼。」

### P15 · 45 秒 · 08:40｜同批回放中，OpenAI 組全片錯鎖由 17.53% 降至 11.28%

- 正篇只畫 B1 → #951 OpenAI（校準＋DT）兩項同批比較。以雙列大字標「跟對 75.34% → 76.57%」「全片錯鎖 17.53% → 11.28%」。圖腳「28 段、τ＝0.2，模型到達採實測 API 回覆的離線回放；跟對／全片錯鎖分母 5,450／7,058 格，盲區 1,608 格」。側標「1,792 對有效實答，E 集 API p50 2.10 秒、p95 3.23 秒」。空間先驗消融、Vega 與 Qwen 比較放 A8／A10。
- 台詞「同一批 28 段，以量到的 OpenAI 回覆時間做離線回放。跟對從 75.34% 到 76.57%，全片錯鎖從 17.53% 到 11.28%。追蹤用 E 集的 API 中位數約 2.1 秒。空間先驗用鏡頭連通和位移調權重，效果隨回答來源及排程變化，附錄有各組對照。」 [全量實答 #951](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/docs/engineering/OPENAI_FULL_950.md)

### P16 · 45 秒 · 09:25｜回查可等待未來畫面，固定延遲提高跟對

- 新圖，繪 #930 同 τ＝0.2、全 28 段兩張小折線。延遲 0／2／5／10 秒，跟對 76.86／79.03／80.06／80.42%，全片錯鎖 11.24／10.03／8.80／8.35%。圖腳「固定輸出延遲的離線重播」。τ＝0.5 兩秒通過研究 C1–C5 及 26 段取得後 84.22% 移 A3。P13 的種子拆分及 Oracle 詳表見 A6/A11。
- 台詞「即時追蹤在畫面時間到達時就要輸出，回查則可以等後來的畫面。離線原型延後十秒輸出，用近未來的證據回頭修正對該時刻的估計。跟對由 76.86% 到 80.42%，全片錯鎖由 11.24% 到 8.35%。實際即時部署仍需查端到端時序。」 [固定延遲平滑 #930](https://github.com/Polalalabear/amidst/blob/5cc324fa1e239f7329b4beff54e07ff0a352987d/docs/evaluation/TRACKER_OFFLINE_SMOOTHING_20261205.md)

### P17 · 45 秒 · 10:10｜可回查的工作台、經比較的追蹤、分開驗證的時序

- 舊 P20 轉場刪除，P21、P22、P23 合成。「預錄工作台能回查來源」「研究追蹤可減少部分錯鎖」「當下與回查分別驗證」。限制一行「合成場景探索性評估／真人節時待量測／身分未確認」。
- 台詞「第一，預錄工作台能從查詢回到來源，候選看片量已量到，真人節時另用計時與盲標。第二，部分研究設定減少錯鎖，重取得與換鏡仍各有代價。第三，API 到達時間和延後回查的效益各有收據。下一步用未參與調整的合成場景固定條件再驗。謝謝各位教授，歡迎提問。」 [研究入口](Q1Q5_RESEARCH_ACCEPTANCE_20261205.md) · [查找效率 #961](https://github.com/Polalalabear/amidst/pull/961)

## 附錄與 8 分鐘問答

| 頁 | 來源頁與處置 | 放上版的證據與翻頁問題 |
| --- | --- | --- |
| A1 | 舊 A1，重寫 Q1–Q3 驗收與搜尋效益 | 三步畫面「辨識條件→確認→檢索回查」。歷史 Q1 4/4 檢索題對凍結索引，Q2 3/3 種子集合，Q3 14/20 符合原預期狀態。新版 #961 的語句與結構式條件 8/9 同送出。圖列「5 組 Q1：候選 200.8／視窗總量 648.0 鏡頭秒（縮減 69.01%）」「3 組 Q2：候選 99.8／視窗總量 320.0 鏡頭秒（縮減 68.81%）」，8 組均 `PARTIAL`。教授問「省多少人力？」答「目前量到候選看片量。真人節時、首正順位及漏查待四份真人計時與兩份獨立盲標。」 [功能驗收 #720](../evaluation/Q1Q3_FUNCTIONAL_20_20261124.md) · [效率 #961](https://github.com/Polalalabear/amidst/blob/f0fd567e63fbc49b729c339e6e6affd1d0a6e340/docs/evaluation/Q1Q3_SEARCH_EFFICIENCY_20261205.md) |
| A2 | 舊 A2–A4、P12、P13，合併但各用分面 | 旁列 W1 422 影格、E3/E5 16 段、E6 新 12 段、E7 16 段、E8 r1 單點 116 和整段 7,058 格、E8b 3 段和 119 個 ≥2 候選巡檢輪。舊 Qwen 分母與限制見下。 [逐題證據](../evaluation/Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md) |
| A3 | 舊 A5、A7、P18，加 #920、#930、#958 | 先畫 28 段全段和 26 段起追後雙面板，切換時顯示分母 5,450→5,204 可見格。τ＝0.5 的 N3-L 68.11→71.33%，B1 75.34→78.90%。獨立放 #930 τ＝0.2 的 80.42→84.22%。事件小表（B1→N3-L τ＝0.5）列正確鏡頭 21/32→25/32、相符切鏡 11/32→12/32、重取得 24/53→30/53，多切 6→9 次；這些是 E3/E6 的 3 秒觀察窗。並列 #966 的實答六臂與 #968 的九組確認；#968 最接近的一組保留 32/53、相符換鏡 8→9/32、錯鎖 11.28→10.60%，跟對 76.57→73.91% 仍超容忍幅。原同覆蓋率圖保留 B1/N3-L 87.30%，以所有顯示格（含盲區顯示）為分母的正確率 76.83%／82.22%，盲區誤鎖 36.44%／25.43%；N3-L 比較點為插值。 [#966](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md) · [#968](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md) · [同覆蓋率 #916](https://github.com/Polalalabear/amidst/blob/06a2aaf02ba803b24bc1fb5ad91025d12442b44c/docs/evaluation/TRACKER_PARETO_REID_LAT_20261205.md) · [起追後 #920](https://github.com/Polalalabear/amidst/blob/4c0dd29bc5c496423caea64113b6d1719e3b01b0/docs/evaluation/TRACKER_POST_ACQ_SLICE_20261205.md) · [平滑 #930](https://github.com/Polalalabear/amidst/pull/930) · [事件 #958](https://github.com/Polalalabear/amidst/blob/f0d7de17ab424e50ec4bdc1c27dc477b3c6f8d55/docs/operations/TRACKER_Q5_EVENT_AUDIT_20261205.md) |
| A4 | 舊 A6，加配對統計及成本 | #917 雲端加在本機上的兩類錯鎖和差 −56.8 秒，95% CI [−131.2, −0.2]；跟對差 +1.83 pp 的 CI 含零。#957 τ＝0.2 跟對交互作用 +1.56 pp [−3.39, +7.81]、全片錯鎖 −0.09 pp [−4.67, +3.71]。以劇本家族配對重抽，結果限於既有合成場景；E6 的預先檢定與顯著性另列。#951 新收 1,632 對有效回答 USD 0.934484，含沿用的全量有效回答 USD 1.025589。新增 ApiGuard 帳本 USD 0.939650，含三筆未送出的保守占額。 [消融](https://github.com/Polalalabear/amidst/pull/917) · [固定排程](https://github.com/Polalalabear/amidst/pull/957) · [全量帳本](https://github.com/Polalalabear/amidst/pull/951) |
| A5 | 舊 P16 | N6 S3 的 2×4 矩陣保留，同時附改善集中於 3–4／16 家族，零樣本 OSNet AUC 0.625（T/A）、0.743（T/B）。用同一圖回答「為什麼避免所有候選都介入？」 [#914](https://github.com/Polalalabear/amidst/pull/914) · [#920 圖](https://github.com/Polalalabear/amidst/blob/4c0dd29bc5c496423caea64113b6d1719e3b01b0/report/figures/fig_n6s3_and_reid_lat.svg) |
| A6 | 舊 P19、舊 A9 各一部 | 「固定 N3 理想回答」與「凍結框可達上界」兩張卡。加下節種子、取得前及問間失聯，數值各標分母。用 #965 圖展示全部條件界與各臂類別，包括 P13 的 480 個失聯中有 478 格在固定原上一鏡時仍有正確選項。#906 的網格是模擬通道掃描。巢狀框去重的負面結果留備查。 [#906](https://github.com/Polalalabear/amidst/pull/906) · [失聯分解](../evaluation/TRACKER_LOST_DECOMP_MULTICAM_20261201.md) · [固定框診斷 #965](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) · [#903](https://github.com/Polalalabear/amidst/pull/903) |
| A7 | #935 新頁，補 Tracklet 兩臂 | τ＝0.5 去重臂發問 1,375→508（−63.05%）、失聯少 28.0 秒、合計錯鎖 98.8→130.0 秒（全片錯鎖 7.00→9.21%）。證據延續未啟用去重臂的發問是 1,296、失聯 289.4→207.8 秒、跟對 68.11→74.39%、合計錯鎖到 130.4 秒。兩個錯鎖差區間均含零。附 ByteTrack 兩階段比較與低分框定義。 [Tracklet #932](https://github.com/Polalalabear/amidst/pull/932) |
| A8 | #935 新頁，補 DT 機制 | 一張有向圖與速度權重，最低 0.05。#929 重選發問組的 79.69%／8.46% 是點估計，開 DT 跟對差 +2.83 pp 的區間含零。同 28 段、τ＝0.2，#957 固定 N5 詢問的跟對率為 76.86%→76.44%。#956 的 Vega-U 校準開 DT，跟對／全片錯鎖由 78.97%／12.64% 變成 74.24%／11.75%。各組以原回答與時序作圖。 [#929](https://github.com/Polalalabear/amidst/pull/929) · [#956](https://github.com/Polalalabear/amidst/pull/956) · [#957](https://github.com/Polalalabear/amidst/pull/957) |
| A9 | #935 新頁，用 #945 第一張圖 | `fig_robustness_lofo_compact.svg`。指定 20% 擾動掉框下，B1 59.87%，N3-L τ＝0.2 為 68.50%。同資料庫 16 折每次留一家族選門檻後為 77.80% 跟對／12.57% 全片錯鎖。圖說改「同庫留家族驗門檻」，可直接回答外推限制。 [擾動 #936](https://github.com/Polalalabear/amidst/pull/936) · [圖 #945](https://github.com/Polalalabear/amidst/blob/23b823f219c20607d4cfa682b069f451d3f77872/report/figures/fig_robustness_lofo_compact.svg) |
| A10 | #935 新頁，用 #945 第二張圖 | `fig_vlm_4way_calibration.svg`，標歷史 160 同題、Colab L4。OpenAI 的 0.0% 是高信心非目標誤判，舊 Qwen 47.5%／Vega 100% 是原始類別。兩者用不同標示，避免共用一個誤判率圖例。全量 #951 與 #946 另分面。Qwen T4 1,792 對的校準＋DT 回放為跟對 78.50%、全片錯鎖 9.51%。與 B1 的差值區間均含零，盲區誤鎖差 −19.96 pp（95% CI [−25.29, −3.77]）。另標 #940 歷史延遲縮放的 B1 75.34%／17.53% → 79.03%／9.63%。固定證據見 [#946 Qwen 全量 JSON](https://github.com/Polalalabear/amidst/blob/142d060479552c60c29b5e8a0e2dc187a031b46a/report/tracker/data/calibrated-open-vlm-qwen25vl/summary.json)。實測 OSNet 為 Mac M3 CPU p50 90.9／238.8 ms（單／三候選），Vega 全量為 Tesla T4。 [#940 延遲縮放](https://github.com/Polalalabear/amidst/pull/940) · [原圖](https://github.com/Polalalabear/amidst/blob/23b823f219c20607d4cfa682b069f451d3f77872/report/figures/fig_vlm_4way_calibration.svg) · [同題 160 對](https://github.com/Polalalabear/amidst/blob/3b7359095175902b8d43007ef0404dd0abb443f8/docs/evaluation/PROPB_COLAB_160_HEAD_TO_HEAD_20261205.md) · [#951](https://github.com/Polalalabear/amidst/pull/951) |
| A11 | 舊 A8、A9、P3 | 技術角色、種子、Oracle、硬上限的問答。現成方法一行列偵測 RT-DETR、外觀 OSNet、追蹤資料關聯與近未來平滑。成熟 MTMC 系統仍待同題端到端對照。 [原問答 #915](https://github.com/Polalalabear/amidst/blob/24af58181ba08b25c177e97999228298b1c08231/docs/agents/ORAL_DEFENSE_QA_20261205.md) · [本稿起追校正](#種子失聯與上界可直接朗讀) |
| A12 | 舊 A10、P8 | #963 候選 B4 跟看與 E6-S03 同一來源三種重播入口分列。研究片 150 個 0.2 秒格，共用 1,200 影格索引。分列 D518 的正式 8785／B1 `RULE_ONLY` 與無頭瀏覽器套件 21/21（含 G1）、#990 `9031c2cc` 隔離 gate 24/24 加附加檢查 14/14、#955 `f8381a10` 固定計時及 LIVE A/B `PARTIAL`。#955 真人用時、首正順位和漏查仍待量測。再放 D79 正式窗、真值隔離、來源時間與 API 牆鐘。 [#963](https://github.com/Polalalabear/amidst/pull/963) · [D79](../evaluation/Q5_DECISION_WINDOW_D79.md) · [D518 正式冒煙 #991](https://github.com/Polalalabear/amidst/issues/991) · [隔離驗收 #990](https://github.com/Polalalabear/amidst/issues/990) · [D518 權威 pin](https://github.com/Polalalabear/amidst/blob/c9516b217f3bf5b69c91f9de2653434d69117b72/docs/operations/DEMO_8785_PIN.md#1-目前-pin) · [LIVE A/B #809](https://github.com/Polalalabear/amidst/pull/809) |

### 正確答案從哪裡來？（P03／A2，可直接朗讀）

**28 段研究主表。** 劇本指定目標演員和干擾者。模擬器另外記錄每一格的演員位置、可見鏡頭與目標身體框，保留在評分端。先固定系統顯示的鏡頭和框，再逐格比對。有顯示框時，鏡頭必須看得到 T，且框中心落入 T 的身體框，或兩框交集面積除以聯集面積（IoU）至少 0.3，才判跟對。可見時選錯鏡頭、同鏡框錯人，以及目標不可見時仍框人，都要區分。每格 0.2 秒；跟對率除以可見格，盲區誤鎖率除以盲區格，全片錯鎖率除以全片格。研究評分器另有無框、只有位置和缺 GT 框的規則。 [逐格評分程式](https://github.com/Polalalabear/amidst/blob/9031c2ccc07c2b60bdf65eb290f8996fa146b074/src/amidst/evaluation/e3_scoring.py#L101-L132)

**B4-1 八鏡頭 Demo 個案。** 這段沒有同版本的人工逐格真值。劇本告訴我們 T 是誰，不能單憑預定時間宣稱某鏡頭拍到 T。#993 對照 1,680 張固定 RGB，以目標投影身體至少一半在畫面內、軀幹有至少 15 個專屬紅色像素作為可見代理，再由代理逐框核對身分。這不是獨立真人盲標。42 秒共 210 格，其中 197 格達可見門檻。修前／後跟對 **61／62 格**，均除以 197；錯鎖 **76／41 格**，乘 0.2 秒得 **15.2／8.2 秒**，除以 210 得 **36.19%／19.52%**。只有 B4 這個案例使用這組分母。產品冒煙 21/21 只代表操作流程通過，沒有逐格身分成績。[B4 評分摘要與來源](https://github.com/Polalalabear/amidst/blob/70cc9174532a1be9f61fdf48fda5aed33bda8f2a/report/data/recorded-b4-993/summary.json)

### 種子、失聯與上界，可直接朗讀

- **種子指什麼，為何有兩個百分比？**「種子是某一格的初始目標框。這批研究沿用 B1 自動起追。28 段共 5,450 個可見格，首次選到種子前或全段無種子的有 246 格、49.2 秒，所以佔可見時段 4.51%。同一筆時間放到 N3 理想回答組的 243.2 秒可見失聯裡，佔 20.2%。這兩句的分母不同。」無 seed 的 E6-S04 有 128 格／25.6 秒，E6-S07 有 115 格／23.0 秒，合計 243 格（4.46 pp）。E6-S10 起追前另外 3 格／0.6 秒（0.06 pp），百分點各自取兩位小數。 [首次起追後切片 #920](https://github.com/Polalalabear/amidst/blob/4c0dd29bc5c496423caea64113b6d1719e3b01b0/docs/evaluation/TRACKER_POST_ACQ_SLICE_20261205.md) · [失聯分解](../evaluation/TRACKER_LOST_DECOMP_MULTICAM_20261201.md)
- **兩段為何無種子？起追後會翻盤嗎？**「B1 遇到多個同色候選會等人選。這兩段一直沒有完成選擇。固定凍結框診斷指出，有 239 個取得前格已存在可評正確的框或觀測成員，代表可以另驗初始選擇策略。沿用既有種子切 26 段後，B1 是 78.90%，N3-L 是 71.33%，仍是同一順位。」全段 B1 對 N3-L 差 7.23 pp，起追後差 7.57 pp（τ＝0.5）。 [#920](https://github.com/Polalalabear/amidst/pull/920) · [固定框診斷 #965](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md)
- **保守重試能補回多少？**「給等待選擇的狀態一個固定重試機會，以現在和過去共三格只出現同一個相容候選群為啟動條件。#966 在這批 28 段的既有凍結觀測中，只改到兩個全段無種子的案例，兩個起點在獨立評分下均正確。接給 N1、τ＝0.5 後，兩段合計多跟對 12.0 秒、少失聯 12.4 秒，也多錯鏡 0.4 秒；仍有 36.2 秒可見失聯。」兩段起點為 E6-S04 1.4 秒、E6-S07 10.2 秒。τ＝0.2 下多跟對 19.0 秒、盲區誤鎖多 2.2 秒、錯鏡多 9.8 秒。全段 N1 τ＝0.5 為 43.30%。固定原種子組及上述重試組各有比較，這是同批合成推論原型。 [重試實驗 #966](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md)
- **工作台能往前往後自動追嗎？**「人可以在來源影格選框，關聯器從該格往後續推。先前影像可以回放至來源時鐘。研究平滑另允許在選定種子之後，利用有限未來證據回頭估計。」以 `observation_id` 選框會觸發 `start_with_manual`，關聯器按時間跳過種子前的格。既有 #915 的「往前＋往後雙向追蹤」移除，A3 的取得後裁分也只改評分範圍。 [核定版點框接線](https://github.com/Polalalabear/amidst/blob/a488875436bfa1aeee38148e8ae778710c74aee6/src/amidst/q1q5/service_core_track.py#L100-L127) · [核定版關聯迴圈](https://github.com/Polalalabear/amidst/blob/a488875436bfa1aeee38148e8ae778710c74aee6/src/amidst/q1q5/cross_camera_demo.py#L155-L173) · [#930](https://github.com/Polalalabear/amidst/pull/930)
- **75.72% 是最高分嗎？多問能全補回嗎？**「75.72% 是固定 N3 發問與顯示規則、完美且零延遲回答的模擬工作點。它有 243.2 秒可見失聯，其中 153.2 秒落在兩次發問之間。已試過把答案延續到後續畫面，該桶降到 125.0 秒，但全局淨跟對只增加 15.6 秒，區間含零，錯人加盲區誤鎖還增加 11.0 秒的點估計。」153.2 秒分桶佔 63.0% 的 Oracle 可見失聯，亦相當於全體可見時間約 14.1 pp。#906 的完美組合計錯鎖 38.6 秒，原有 1 Hz 時序仍在。 [#906 掃描](https://github.com/Polalalabear/amidst/blob/439317a594163256a018f2b77a874be6132cb02a/docs/evaluation/TRACKER_EVIDENCE_CHANNEL_SWEEP_20261202.md) · [原始分桶](../evaluation/TRACKER_LOST_DECOMP_MULTICAM_20261201.md) · [P2 延續試驗](../evaluation/TRACKER_P2_CONTINUATION_20261201.md)
- **能不能給一個真正的硬上限？**「如果限定每格只能從這批凍結偵測框選一個，並給它逐格真值挑框，5,450 個可見格最多有 5,332 格可判對，也就是 97.83%。若再保留 N3 原有種子與觀測，只有 5,090 格、93.39%，守原選種及黏鏡顯示規則則為 5,089 格、93.38%。這些是各組輸出條件下的界。規則 B1 的分數也包含無框位置估計，需用自己的評分路徑解讀。」建議三條等尺度條形，標 97.83%「任選凍結框」、93.39%「固定種子和觀測」、93.38%「再套顯示序列」。使用 GT 的逐格選擇只用於這個離線診斷；改善偵測、輸出形式、種子策略或外推到新場地需各自驗。 [固定框診斷 #965](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) · [#957](https://github.com/Polalalabear/amidst/pull/957)

- **這 480 個失聯可以補顯多少？**「#969 固定原追蹤器與答案，只在三格有連續觀測、原本會棄答的低信心候選嘗試補顯。固定門檻把 480 個候選支持失聯中的 11 格變成跟對，整段淨增 0.20 pp，低於事前 0.50 pp。另多 3 格錯鏡和 8 格盲區誤鎖。留一家族外各折只有 17–24 格符合訓練條件，低於門檻 50 格，全部採預設退路，沒有補顯。」這是同批實答和來源觀測的離線補顯試驗。 [#969 固定結果](https://github.com/Polalalabear/amidst/blob/eeee812e3374c5ea0b03d46ad09e950a06d7fb5f/docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_RESULTS.md)

### 四個數據口徑追問

1. **「為何 E7、E8 的 Laya 結果不同？」** E7 是無圖、無目標條件及前一狀態的純文字探針，16 段跟對 49.3%／54.1%，B1 75.9%。E8 對輸入層與選項順序做配對。依 D424，116 個單點把 8 個 `NO_SEED` 都算錯，預登主組 Laya typed L1 與最近紅色對照皆 55/116；未取得主組 L1 閉迴路，所以 H2 未檢定。57/116 是舊存檔 L2，53.89% 是 L2 探索性整段。E8b 則是 3 段的多候選看圖巡檢（129 輪，其中 119 輪至少兩候選），OpenAI／舊 Qwen 的可用答案為 102/119、46/119。 [E7](../evaluation/E7_LAYA_ANALYSIS_20261128.md) · [E8 核對](../operations/E8_R1_INDEPENDENT_20261129.md) · [E8b](https://github.com/Polalalabear/amidst/blob/df526abc53ac8e31802c910f0136837515de2262/docs/operations/E8B_VISPATROL_REPRO_20261129.md)
2. **「低延遲 OpenAI 或開源哪個值得用？」** 同 1,792 對 E/K，#951 τ＝0.2 的 OpenAI 裸接／校準／校準＋DT 為跟對 73.58／76.06／76.57%，全片錯鎖 13.32／12.72／11.28%。Vega 同批校準／加 DT 為 78.97／74.24%，全片錯鎖 12.64／11.75%。#951 的 +DT OpenAI／Vega 跟對差及全片錯鎖差，家族配對區間均含零。有效回答含棄答（OpenAI E 集 649/1,403），API 時間與本地 GPU 時間需各列。#940 的 79.03%／9.63% 使用歷史答案及 0.2645× 延遲縮放；P16 的 2 秒 79.03% 恰好同數，但出自另一次固定輸出延遲平滑。 [實答 #951](https://github.com/Polalalabear/amidst/pull/951) · [Vega #946](https://github.com/Polalalabear/amidst/pull/946) · [歷史延遲縮放 #940](https://github.com/Polalalabear/amidst/pull/940) · [平滑 #930](https://github.com/Polalalabear/amidst/pull/930)
3. **「切對更多次，等於正式換鏡通過嗎？」** E3/E6 的觀察窗結果是對現有輸出的事件描述；正式 r004 A4-1、B4-1 各按原 D79 逐事件窗。正式 `SWITCH` 要窗內恰一合規已執行切鏡，`RETURN_TO_ORIGIN` 要恰一合規 RETURN，這兩個劇本沒有 RETURN 事件。#968 的後處理只改凍結輸出的顯示順序，所有九組都未同時通過五項事前判準。`NO_SWITCH` 需完整回應、來源覆蓋窗尾且窗內零 SWITCH；覆蓋缺失另記。來源時間換鏡／重取得的延遲與 API 牆鐘是分開的量。 [事件 #966](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md) · [確認 #968](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md) · [D79](../evaluation/Q5_DECISION_WINDOW_D79.md)
4. **「現在可以部署在哪？」** D518 已在正式 8785 啟用具來源綁定的合成預錄，B1 規則為預設，啟動後 G1 已驗。隔離候選的 B4 正式 gate 和 E6-S03 研究重播有各自收據。真人效率、未見場地及正式 LIVE 實機另驗。`UNCONFIRMED` 代表人物身分未確認，實體通行維持 `UNKNOWN`。 [候選 #963](https://github.com/Polalalabear/amidst/pull/963) · [D518 正式冒煙 #991](https://github.com/Polalalabear/amidst/issues/991) · [架構覆蓋](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md)

## 上版核對

1. 正篇頁尾 01–17，附錄 A1–A12。各圖可獨立從頁腳看出分母、版本及設定。用 #945 兩圖時保留本稿的新頁次，因 PR 討論使用的 P12／P14 與 #935 的內容安排不同。
2. 12 分鐘走一遍。檢查 P6 的 90 秒影音與離線備援、P12 的兩個事件分母和 #968 比較基準、P13 的 1,277 格分解、P15 的兩套時序、P16 的 10 秒輸出延遲。
3. 新版 PDF、PPTX 及現場投影由簡報維護者按原 #918 版本流程核驗。17 頁正文包含 90 秒段落與四次轉場，附錄按問題跳頁。
