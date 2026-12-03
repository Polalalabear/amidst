# Q1–Q5 整合來源

## 歷史 baseline 組合
原檔：configs/q1q5/baseline_integration_sources.json（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 整合 base 為 `7b05211dfdf93b85aa14bc34d2cc85d5f8819f3e`。
2. #193 baseline spec head `7d9cbd3f8d1c2c31cd84c0aefa6a1dba2c9a4ad9`；#195 runner head `d0ad8585208e3da41820a7eabaf01bfaacece9e2`。
3. #227 鏡頭圖 v3 head `2fb4232af33d567e78f014d92c29df764c08b314`；#235 圖修正 head `f1a0910cb7ecbdff28f8411d834d3d9d95d7b925`。
4. #127 鎖定 `994d34c8340855dbf0e28d0273851049df5e6c7d` 為重現使用的歷史未改 checker 與 schemas。選擇日期 2026-10-25，依整合 merge `3df98d921504ec5b381be4270c06c1faf523ae07` 的 committer date。新版需重新對齊。
5. 其他 PR 的完整 heads、merge SHA、來源歷史和 follow-up 見 [整合快照](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/configs/q1q5/baseline_integration_sources.json)（檔案 SHA-256 `fd1fa9dcdc7463ab2e9f8dca8e12d1d642ceb4f86b3ea4dd737b144f8400cdc5`）。該組合是工程歷史記錄，`formal_eligible=false`、`G4_approved=false`。
