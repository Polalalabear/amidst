# 營運與本機資料

**口試簡報 v19** · [使用與手動修改手冊](../../report/slides/ORAL_PRESENTATION.md) · [下載播放包](../../report/slides/Amidst-oral-v19.zip) · [閱讀 PDF](../../report/slides/amidst_oral_slides.pdf) · [簡報檔案目錄](../../report/slides/README.md)

完整解壓後，用 Chrome 開 `index.html` 播放、按 Shift+P 開講者窗，或開 `editor.html` 修改。私人講稿只留本機。

## D171 本機配置
原檔：docs/operations/LOCAL_LAYOUT_D171.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 使用者的持續展示入口位於共同的 `amidst` 目錄。
2. `local/data` 放資料及模型，`local/evidence` 放證據，`local/archive` 放封存。讀取從 `AMIDST_ROOT`（未設定時從程式所在 checkout）開始。使用 `git clone --shared` 時，指定的相對輸入若缺於該 checkout，可從 clone 來源讀取。
3. 使用 `artifacts_output_root()` 的工具預設將新產物寫入程式所在 checkout 的 `local/evidence`。需要有意寫入共用的證據目錄時，由操作者明設 `AMIDST_ARTIFACTS`。指定輸出路徑的指令仍應將路徑放在核准的輸出根內。
4. W1、Vision Agent 與 W2 的帳冊設定允許隔離 checkout 使用同一個 `AMIDST_API_USAGE_DIR`。這三個付費入口依 [D520 暫行停用](PAID_API_G7_20261120.md#暫行停用付費入口976d520)。
5. pin 展示或驗證工作 checkout 各有入口，正式流程查 [8785 展示 pin](DEMO_8785_PIN.md)。
6. R004 評分以具名 run 查找相機清單及評分側軌跡，以具名索引各自查找偵測資料。隔離 checkout 只有空的 `local/data` 時，仍能從 shared clone 的來源讀取所缺的具名輸入。

本機同步腳本 `scripts/local/sync_main.sh` 由 launchd 啟動時，會使用 Git 回報的絕對路徑判斷 merge 或 rebase 是否進行中，包含兩種 rebase 目錄。髒工作樹、pin 及 fast-forward 條件仍由同一腳本檢查。
