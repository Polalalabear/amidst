# r004 預錄工程收據

## D124 重渲染
原檔：docs/engineering/R004_D124_RERENDER_RECEIPT.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. A4-1 4×250 格、50 s；B4-1 5×210 格、42 s，均為 5 fps。
2. D124 的來源 ID 如下。8CAM 是後來的獨立發行。 [8CAM 來源綁定](../../operations/WORKBENCH_8CAM_D302_20261118.md)

   | 來源 | run ID | clock ID |
   | --- | --- | --- |
   | A4-1 | `ctrl-lcorr-s1-a4-5fps-v1-r004-d124-v1` | `clock:r004:a4:declared-demo:v1:d124-v1` |
   | B4-1 | `ctrl-lcorr-s1-b4-5fps-v1-r004-d124-v1` | `clock:r004:b4:declared-demo:v1:d124-v1` |

3. 恢復時使用鎖定的 `scripts/render_r004_d124.py`、`scripts/package_r004_d124.py` 與 `scripts/check_event_run_bundle.py --profile r004-a4b4-d124`。 [來源／校正／checker pins](../R004_D124_RERENDER_RECEIPT.json)
4. 原機械驗證為 2 runs／2,050 frames／2,055 manifest entries。
5. safe bundle 只許 manifest、run／clock 宣告、catalog 和 RGB，GT、visibility、depth 與軌跡留在隔離區。
