# 營運與本機資料

**口試簡報 v18.1** · [使用與手動修改手冊](ORAL_PRESENTATION.md) · [下載播放包](../../report/slides/Amidst-oral-v18.1.zip) · [閱讀 PDF](../../report/slides/amidst_oral_slides.pdf) · [簡報檔案目錄](../../report/slides/README.md)

完整解壓後，用 Chrome 開 `index.html` 播放、按 Shift+P 開講者窗，或開 `editor.html` 修改。私人講稿只留本機。

## D171 本機配置
原檔：docs/operations/LOCAL_LAYOUT_D171.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 使用者的持續展示入口位於共同的 `amidst` 目錄。
2. `local/data` 放資料及模型，`local/evidence` 放當前證據，`local/archive` 放封存。本機 evidence 可用 `AMIDST_ARTIFACTS` 覆寫。
3. pin 展示或驗證工作 checkout 各有入口，正式流程查 [8785 展示 pin](DEMO_8785_PIN.md)。
