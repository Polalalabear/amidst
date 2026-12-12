# Workbench v2 查找、追蹤與證據檢視

1. 封面進入 case1 查找、case2 追蹤、case3 查看；後台另有概況、設定、鏡頭播放與紀錄。
2. Spotlight 送明示的查詢條件，從結果卡的來源時間起播；可選該影格的人框起追。
3. 展示提供來源連結；審核以追蹤回應中的 `decision_source`、理由、候選和觀測回看指定來源影格。
4. `MISSING` 為來源缺項，`UNKNOWN` 為未判定，`UNCONFIRMED` 為身分證據邊界。觀測與估計各自標示。
5. 2D 預設，3D 需核准素材、來源綁定及可用校正。 [呈現收據](../operations/recorded-demo/tracking-evidence.md#預錄-2d-與-3d-估計)

## 前台版面與驗收
原檔：docs/specs/UI_REDESIGN_V1.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 原 §12 確認封面、三個前台入口、後台側欄、鏡頭時間軸和追蹤紀錄的位置。
2. 目前前台查詢使用 Spotlight，從按鈕或 ⌘K 開啟。
3. 單／多畫面對應來源播放頭。目標框限該時刻的來源偵測；審核列可跳回來源影格，後台設定依實作管理。
4. 已走查的畫面、管線和候選版本見 [紅衣 Gate](../operations/recorded-demo/README.md#紅衣展示與驗收)；正式支援依 [展示 pin](../operations/DEMO_8785_PIN.md)。

## 追蹤中斷與位置未知

追蹤回應標為 `GAP` 時，工作台顯示「追蹤中斷」。此時沒有選中的單畫面追蹤觀測，仍可依來源時鐘播放上一個鏡頭。畫面裡可能有人，候選也可能已偵測但尚未關聯。主標只列目標與「追蹤中斷」。單畫面取得來源影格後，畫面內標示持續播放的鏡頭。來源未取得時，隱藏暫存影格與播放提示，顯示「來源畫面未取得」。後台的未鎖定占比使用非 `ON_CAMERA` 區段時長除以回傳區段總時長。

追蹤回應另附的 `display_estimate` 是 `as_of_us` 的定位快照。2D／3D 只在目前錄影的場景、run、索引與時鐘符合來源綁定，且游標到達快照時點時顯示這份估計或對應原因，另標快照的來源秒數。提前播放或倒回時顯示位置 `UNKNOWN`。逐格回放的最後一格可以早於查詢區間的排他終點，到達終點可查看末端快照。用於估計的最新已選觀測框貼近畫面底邊時，位置同樣為 `UNKNOWN`，理由只屬該快照。 [追蹤回應契約](../contracts/Q_CORE_SEARCH_TRACK_V1.md) · [#1010](https://github.com/Polalalabear/amidst/issues/1010)

## 回看證據

右欄的折疊摘要以來源時間、白話決策及來源／候選鏡頭呈現。候選關聯不明、未採用與已採用的事件使用各自的文字。展開可查看原始鏡頭代碼、原因碼、觀測憑證與來源時間。其餘原因保留在展開的原始紀錄。

## 追蹤時間軸

鏡頭區段、播放紅線和滑鼠都以同一列的寬度對應查詢起訖時間。點擊或拖曳會暫停播放，放開前即使游標離開時間軸，仍可移到範圍端點。短段裝飾限制在自身盒內，區段按 `[起點, 終點)` 顯示。鍵盤可用 Tab 聚焦時間軸，以方向鍵依來源畫格間隔移動，Home／End 跳到查詢起訖。

在獨立 loopback 候選啟用既有 [Playwright 網路隔離](../../scripts/demo_gate_playwright.mjs)，用下列命令測 B4-1-8CAM 與兩種視窗寬度。`FRONTEND_OVERLAY` 可省略，或傳入待組合版本 `frontend/workbench-v2/` 的三份固定資源 `ui-model.mjs`、`ui-shell.mjs`、`ui.css`。收據記所用資源、追蹤摘要、指標時間與來源影格。

```sh
node tests/browser/ui-redesign/camera-timeline-input.mjs "$BASE_URL" "$QA/timeline" [FRONTEND_OVERLAY]
```
