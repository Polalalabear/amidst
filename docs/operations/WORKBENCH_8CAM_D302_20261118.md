# Workbench 的 r004 8CAM 交付（D302）

## 來源綁定與支援範圍
原檔：docs/operations/R004_EIGHT_CAMERA_DELIVERY_20261114.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. A4-1-8CAM 50 s、B4-1-8CAM 42 s，5 Hz，各有八台鏡頭。
2. #529 安全展示包 3,701 檔／1,945,734,640 bytes，manifest SHA-256 `33e1b3f457381cd620e94d4beac6a2d9fba2f9203babab84b14d5ba111cbe311`。完整觀看／固定 payload 源包 7,587 檔／3,907,800,917 bytes，manifest SHA-256 `55aec3d9dfd443a1575692652a0646fce970ab4d203ce21b97e7fbf441e43864`。D302 裝載的原 `bundle/safe/SAFE_MANIFEST.json` 另為 `0900d151e4e3360741f51d47f3d1a532db31e69818d1c8b1a325495a48bd413d`；正式啟動按 [現行 pin](DEMO_8785_PIN.md)。
3. 校正／來源綁定校驗失敗時，受影響 run 降為 `UNKNOWN`，其他 run 可照常讀取。
4. CAM_ENTRY 有影像、校正和索引，轉移權威以核定的圖邊為準。
5. B-05／r005 尚無核准 8CAM 來源。
