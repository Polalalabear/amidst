# Amidst｜多鏡頭人物追蹤與跨鏡交接

Amidst 是一套用合成影像研究多鏡頭追蹤的系統。使用者可以用時間、地點和衣著查找畫面，從候選人物開始追蹤，再沿時間軸回看系統何時切換鏡頭、何時失去目標。

[安裝與復現](docs/REPRODUCING.md) · [系統規格](docs/specs/Q1Q5_PRODUCT_SPEC.md) · [數位孿生與實地部署](docs/deployment/README.md) · [研究結果與資料](report/README.md) · [參與開發](CONTRIBUTING.md)

## 從一句查詢到跨鏡追蹤

在預錄的八鏡頭場景中輸入「找紅衣的人 14:10:00 到 14:10:10」。確認條件後，選取結果中的人物框。工作台會顯示來源影像、時間和後續鏡頭，讓使用者從每一步的紀錄回到原畫面核對。

| 問題 | 系統如何回答 |
| --- | --- |
| Q1 哪些鏡頭符合條件？ | 依時間、區域和人物特徵篩選鏡頭與片段。 |
| Q2 畫面中的人在哪裡出現？ | 顯示候選人物框及相應的來源時間。 |
| Q3 如何理解查詢？ | 將文字轉成可確認的條件，並把時鐘時間換算成影片時間。 |
| Q4 目前畫面中有目標嗎？ | 根據觀測判斷是否顯示人物框，證據不足時保留未知狀態。 |
| Q5 何時該切換到哪台鏡頭？ | 以位置和鏡頭關係判斷接續畫面，記錄切換與追蹤中斷。 |

查詢區域限制起始鏡頭，後續可跨區換鏡。人物關聯維持「身分未確認」。目標離開所有鏡頭後，俯視圖上的推測路線會與已觀測的位置分開標示。

## 系統架構

1. **建立索引。** RT-DETR 提供人物框，系統擷取上半身衣服顏色，並用攝影機校正資料將位置投影到共同的地面座標。[偵測索引](src/amidst/q1q5/detection_index.py) · [鏡頭圖](configs/q1q5/graphs/r004/)
2. **搜尋與追蹤。** [查詢解析](src/amidst/q1q5/nl_query_parse.py)與[候選檢索](src/amidst/q1q5/core_query.py)找出起點。[追蹤服務](src/amidst/q1q5/service_core_track.py)與[換鏡控制器](src/amidst/q1q5/q5_controller.py)接續判斷。預錄展示預設使用規則基準 B1。啟用模型輔助後，遇到逾時或無效回答會沿用規則結果。
3. **回查證據。** [HTTP 介面](src/amidst/q1q5/api.py)把鏡頭、人物框與來源時鐘交給[工作台](frontend/workbench-v2/)。標準答案只用於獨立評分。

## 快速開始

使用 Git、GitHub CLI、uv、Python 3.12 和 Node.js 26.0.0。下列步驟適用於 macOS 和 Linux 的新目錄，可先檢查程式環境與實驗數據資料包。

```bash
gh repo clone Polalalabear/amidst amidst-core -- --branch main
cd amidst-core
uv sync --frozen --all-groups --python 3.12
.venv/bin/python scripts/ensure_env.py --profile core --json
.venv/bin/python report/data/build_data.py --check
.venv/bin/python report/data/build_cross_model.py --check
```

要核對比較表、重建追蹤結果，或操作預錄展示，請按手上的資料選擇[復現流程](docs/REPRODUCING.md)。預錄展示另用獨立目錄與 macOS arm64 專用執行環境。原始影片、模型權重及評分標註由資料保管人分開管理。缺少這些資料時，仍可依[資料表核對步驟](docs/REPRODUCING.md#研究數字)查證研究結果。

## 研究發現

在 [16 段困難情境](report/data/group_results.csv)中，讓模型直接選人並立即採用回答，目標可見時的失聯時間從 85.0 秒降至 32.8 秒，選錯人或鏡頭的時間則從 114.0 秒增至 243.8 秒。

另一項研究讓模型比較兩張人物影像，再由追蹤器結合校準後的比對結果和數位孿生空間資訊決定是否顯示目標。下表取自 [28 段離線回放](report/data/cross_model_tracking.csv)，模型組使用實測回答延遲，探索性顯示門檻為 0.2。

| 追蹤方法 | 召回率 | 鎖定錯誤率 | 誤報率 |
| --- | ---: | ---: | ---: |
| 規則基準 B1 | 75.34% | 17.53% | 36.44% |
| Qwen2.5-VL 7B 校準後結合空間資訊 | 78.50% | 9.51% | 16.48% |

模型組的誤報率低了 19.96 個百分點。以 16 個情境家族配對估計，差值的 [95% 信賴區間](report/data/cross_model_evidence.json)為 −25.29 至 −3.77 個百分點。召回率與鎖定錯誤率的差值區間均涵蓋零。三項指標分別以可評分影格中目標可見的格數、全部可評分格數及可評分影格中目標不可見的格數為分母。

研究報告與附件請見 [Amidst v1.0](https://github.com/Polalalabear/amidst/releases/tag/v1.0)。如需查閱舊文件引用的版本，請使用[歷史網址對照表](docs/index/HISTORICAL_LINKS.md)。
