# 營運與本機資料

## D171 本機配置
原檔：docs/operations/LOCAL_LAYOUT_D171.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 使用者的持續展示入口位於共同的 `amidst` 目錄。
2. `local/data` 放資料及模型，`local/evidence` 放證據，`local/archive` 放封存。讀取從 `AMIDST_ROOT`（未設定時從程式所在 checkout）開始。使用 `git clone --shared` 時，指定的相對輸入若缺於該 checkout，可從 clone 來源讀取。
3. 使用 `artifacts_output_root()` 的工具預設將新產物寫入程式所在 checkout 的 `local/evidence`。需要有意寫入共用的證據目錄時，由操作者明設 `AMIDST_ARTIFACTS`。指定輸出路徑的指令仍應將路徑放在核准的輸出根內。
4. W1、Vision Agent 與 W2 的付費入口在隔離 checkout 使用已核准的共用 `AMIDST_API_USAGE_DIR`，用同一份 ApiGuard 帳冊累計花費。
5. pin 展示或驗證工作 checkout 各有入口，正式流程查 [8785 展示 pin](DEMO_8785_PIN.md)。

本機同步腳本 `scripts/local/sync_main.sh` 由 launchd 啟動時，會使用 Git 回報的絕對路徑判斷 merge 或 rebase 是否進行中，包含兩種 rebase 目錄。髒工作樹、pin 及 fast-forward 條件仍由同一腳本檢查。
