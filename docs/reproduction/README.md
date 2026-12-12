# 在 Linux 或 Windows 離線重建實驗比較圖

使用原生 Python 3.12 和標準函式庫即可核對報告與重建比較圖。工具不下載檔案、不執行資料包內的程式、不送出模型請求。模型、權重、影像、原始回答和私人資料包均由持有人另行保管。以下指令從專案根目錄執行。

[重建多模型影像配對、校準與完整追蹤比較](tracking-models.md)另需私有實驗素材。

## Linux

```sh
sh scripts/reproduce/run.sh
sh scripts/reproduce/run.sh --bundle "$HOME/private/探索實驗與比較資料.zip" --output "$HOME/private/rebuilt"
python3.12 -I -B -X utf8 tests/reproduce/test_reproduce.py
```

## Windows PowerShell

```powershell
powershell -NoProfile -File .\scripts\reproduce\run.ps1
powershell -NoProfile -File .\scripts\reproduce\run.ps1 --bundle "D:\private\探索實驗與比較資料.zip" --output "D:\private\rebuilt"
py -3.12 -I -B -X utf8 .\tests\reproduce\test_reproduce.py
```

也可直接執行 `python -I -B -X utf8 scripts/reproduce/reproduce.py`，參數相同。若電腦有多個版本，可將 `AMIDST_PYTHON` 設為 Python 3.12 執行檔的完整路徑。路徑含空格或中文時請保留引號。測試只使用合成案例，不需要私人資料。

## 核對與輸出

- 無參數時，檢查專案 `report/data` 的跨模型來源索引 SHA-256、證據格式與 41 列 CSV／JSON 對應，重新計算召回率、鎖定錯誤率和誤報率。獨立工具可用 `--project` 指向持有該目錄的專案根目錄。
- `--bundle` 接受私人 ZIP 或直接含 `SHA256SUMS` 的解壓目錄，可放在任意本機路徑。若只有資料包，另加 `--charts-only` 即可略過專案資料檢查。工具先核對v1.0 或 v1.1 清單的固定雜湊和清單中 30 份檔案的原始位元組，再讀取表格。請保留原始檔名、編碼和換行。雜湊不符時請核對資料包版本。
- 省略 `--output` 時，只在記憶體重建並核對。指定輸出時，請選擇專案、工具和輸入目錄外尚未存在的新目錄。三份輸出為 `追蹤比較圖.html`、`製作圖表/data.json`、`製作圖表/同時限配對.csv`。重建內容須與包內原檔逐位元相同。失敗回傳非零狀態碼。離線開啟 HTML 可檢視圖表，PDF 版面及列印不在此項比對範圍。
- 五段 49 組與 28 段 33 組各自核對分母、查詢流向、換鏡事件及等待成本。兩種時鐘共同的七個時限為 0.2、1、2、3、5、10、30 秒。三個模型及兩種策略各七對，共 35 對。配對延遲只計兩組皆正確換鏡的同一事件。p50 取中位數，p95 取排序後第 ⌈0.95 × 樣本數⌉ 筆。來源時差由錨點至相符切換，含停等時差還計入起訖影格的等待。工具依既有逐事件時差重算統計。服務量測和版面文字沿用此版模板。

## 需要逐格重播時

重建圖表所需的彙整與事件資料，無法還原模型輸入或完整回答。要重新產生追蹤軌跡，持有人另需對應版本的 Amidst 原始碼、設定、依賴和私有 `local/evidence`。請在隔離的私人副本使用經核對的回放程式，保留原始資料包不變。

1. 五段組使用包內「時限比較」的回放說明與凍結成對回答。28 段組依「分流時限」說明備妥偵測、參考框、外觀分數、回答與校準權重。另備評分標註，僅在追蹤輸出固定後載入。
2. 在私人專案根目錄用該環境的 Python 依序執行 `python -B -X utf8 路徑/replay.py --private 私人工作目錄` 和 `python -B -X utf8 路徑/score.py --private 私人工作目錄`，此參數適用於 28 段組。評分會寫入腳本所在目錄，務必使用副本。該版舊回放工具有 LF 位元組雜湊要求，原生 Windows 若轉換換行導致雜湊不同，請在保留 LF 的 Linux 環境重播。這項額外逐格流程與跨平台圖表核對分開驗證。
3. 比對重播的彙整表、逐事件表及回答涵蓋率。重播使用過去記錄的服務耗時。重新執行模型需要另備模型或服務，回覆、耗時與費用均可能改變，這個工具不進行該步驟。
