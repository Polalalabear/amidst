# 參與 Amidst 開發

先讀[系統規格](docs/specs/Q1Q5_PRODUCT_SPEC.md)與[開發規則](docs/specs/DEVELOPMENT_RULES.md)，依[復現手冊](docs/reproduction/full-guide.md)建立獨立環境。每次修改聚焦一個問題，先追查輸入、決策條件與受影響的輸出。

撰寫文件或審稿時，依[研究與技術文件寫作規範](docs/specs/WRITING_GUIDE.md)核對術語、分母與計時範圍，並完成[交稿檢查](docs/specs/WRITING_GUIDE.md#八交稿檢查)。

## 資料與評分

- **隔離標準答案。** Ground Truth、渲染軌跡、可見性與深度圖限評分端使用。推論、候選排序、重建和模型請求都要排除這些欄位。新增資料入口時，加入拒收評分欄位的測試。
- **保留證據。** 每項輸出都保留來源、執行識別碼、時鐘與雜湊。觀測、投影、推測、缺件及未知分開記錄。身分維持 `UNCONFIRMED`，實體可通行性與碰撞風險維持 `UNKNOWN`。
- **保護原始資產。** 原始場景、影片、資料集、校正檔與標註維持原狀。未經授權不得複製、重繪、覆寫或刪除。來源影像、完整錄影、權重、資料庫、人工回件及金鑰留在私人環境。提交前逐檔查看差異與附件。
- **記錄復現條件。** 本機資料以 `local/data/`、`local/evidence/` 或 `local/archive/` 下的相對路徑引用，同列記檔數、大小、SHA-256 和重建方法。若無法重建，寫明原因。新輸出使用獨立目錄，保留既有結果。
- **控管付費呼叫。** 預設使用規則。付費工作先估算用量，取得用途和額度授權後才經 [ApiGuard](src/amidst/q1q5/api_budget.py) 執行並記帳。同一時間只啟動一個付費批次。

## 聚焦測試

從專案根目錄執行。下例適用於換鏡與工作台查找流程，其他改動請選對應測試。將 `BASE` 設為此次變更所對應的主線提交，並確定本機保有該段歷史。

```bash
BASE=$(git rev-parse origin/main)
.venv/bin/python -m pytest -q tests/q1q5/test_q5_controller.py
AMIDST_REQUIRE_IMPL=1 node --test frontend/workbench-v2/core-search-track.test.mjs
.venv/bin/python scripts/check_architecture_guard.py --repo . --base "$BASE"
.venv/bin/python scripts/check_local_artifact_refs.py --repo . --base "$BASE"
git diff --check
git diff --check "$BASE"...HEAD
```

未指定比較版本時，架構檢查與乾淨環境驗證都使用主線中保留的固定基準。推送前的版本若不存在或不在新版本的祖先中，CI 會同時執行工作台與時間軸兩組選測。

瀏覽器自動化預設採無頭模式。測試紀錄分列通過、失敗和略過項目，另註作業系統、測試版本與缺少的本機輸入。修改研究指標時，同步核對公式、分母、欄位、取位與圖表。研究重跑、付費收集和人工評測各自列出執行條件及授權。

### 調整檔案位置

移動或封存檔案前，查核程式匯入、測試資料、[架構登錄表](configs/architecture/schema_registry_v1.json)、數據重建程式與文件連結。保留能還原原始路徑與雜湊的清單。共用圖表與數據測試留在主線，展示素材專用測試隨相同版本的素材保存。分開記錄兩組測試的實際執行結果。

新文件依主題放在現有目錄，檔名寫明用途。目錄說明列出資料位置、版本與復現方式。搬移文件時，同步更新相對連結及數字來源表。釘選特定提交的歷史引用保留原路徑，並核對原始檔案的 SHA-256。

## 提交與審查

1. 確認對應的工作項目與範圍，每條分支同時只由一人寫入。只提交相關檔案，程式變動同步更新規格與復現說明。
2. 取得發布授權後，以 `main` 為目標建立草稿 PR，依[範本](.github/pull_request_template.md)連結工作項目，填入版本、實際指令、結果、證據及待驗範圍。
3. 審查以相同提交和 [CI](.github/workflows/ci.yml) 結果為準。修訂後重新核對提交與檢查狀態。`checks` 通過、審查完成且獲明確核准後，由專案負責人使用合併提交（merge commit）整合。保留引用的提交歷史，避免壓縮提交、重訂基底或強制推送。
