# E3 困難劇本、重現點與圖材

## 原始九段語料
原檔：docs/operations/E3_CASES_20261122.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 首批 9 段，加 7 段後合計 16 段／68 主決策點。首批時長原文為 `Total: 419.6 s`。
2. A/B 共用凍結像素與偵測索引，GT 僅供評分。來源格式 `320x180 RGB, 5 Hz`；驗證項目包含 `complete eight-camera grids`。原批 LOCAL `local/evidence/e3-652-20261122/MANIFEST.json` SHA-256 `853390e3dbecc8209c16c47d6e6a6cd5fc73d57bef2d1c4e11c757f8fa8b812e`。

## 七段重現擴充
原檔：docs/operations/E3_REAPPEARANCES_20261122.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

3. 補錄 7 段有 25,000 索引影格；發布 50,176 檔／874,503,221 bytes。LOCAL `local/evidence/e3-reappearances-20261122/MANIFEST.json` SHA-256 `5eac93379533485e754f29ebf54f409e7992bd551db822ab6aeea2022aa78517`。
4. 語料宣告的 H4 返回點為 33；[F4 正式計分](../../operations/F4_E3_REPORT_658.md) 為 37，各自使用原來源定義。

## 代表性決策點圖材
原檔：docs/operations/E3_FIGURES_20261123.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

5. 用主決策點的代表案例呈現遮擋和切換前後；修訂 3 為 26 PNG＋3 資料檔（8,244,300 bytes）。LOCAL `local/evidence/e3-figures-20261123/MANIFEST.json` SHA-256 `01996c508746cd3f334688edfd600116d8f5656bed963193987e602655532bc4`。
6. D448 刪除 E3 LOCAL 原語料與 GT，圖材及評分目前無法按原指令重跑。重建 GT 的來源差別見 [D448 總帳](../../index/CLEANUP_LEDGER.md#d448-local-刪除收據)。
