# 復現 Amidst 的研究結果

先依資料條件選擇流程。指令從專案根目錄執行，預錄展示另用一份全新的工作目錄。每次記下 `git rev-parse HEAD`、作業系統、處理器、Python 與 Node.js 版本，並保存檢查輸出。

| 目的 | 需要的輸入 | 可核對的結果 |
| --- | --- | --- |
| [檢查環境](#環境) | Git 專案與套件鎖定檔 | 依賴、符號連結、架構檢查及聚焦測試 |
| [核對研究數字](#研究數字) | 目前版本的來源文件與隨附輸入 | E 系列資料包與跨模型比較表 |
| [核對私有資料](#私有資料) | 經授權取得的資料及其清單 | 指定檔案與清單的 SHA-256 |
| [重建追蹤結果](#追蹤回放) | 凍結偵測、題庫、模型回答、外觀分數及評分資料 | 每段回放、指標與配對差值 |
| [操作預錄展示](#預錄展示) | macOS arm64、展示專用環境與錄製資料包 | 查找、追蹤、換鏡及來源畫面 |

## 環境

macOS 和 Linux 共用下列核心設定。安裝 Git、已登入的 GitHub CLI、uv，以及與 [.node-version](../../.node-version) 一致的 Node.js 26.0.0。Python 版號依 [.python-version](../../.python-version) 採 3.12，依賴版本由 [uv.lock](../../uv.lock) 鎖定。一般檢查預留至少 8 GiB，資料包與輸出另計。

從新目錄開始。若已完成安裝，從 `git rev-parse HEAD` 接續即可。

```bash
gh repo clone Polalalabear/amidst amidst-core -- --branch main
cd amidst-core
uv sync --frozen --all-groups --python 3.12
git rev-parse HEAD
.venv/bin/python --version
node --version
.venv/bin/python scripts/ensure_env.py --profile core --json
.venv/bin/python scripts/reproduce/check_symlinks.py --repo . --json
.venv/bin/python scripts/verify_clean_clone.py --repo . --base origin/main --json
```

在兩個作業系統分別保存檢查結果，記錄缺少的輸入與略過項目。三個檢查都應回傳 `PASS`。最後一步要求工作目錄乾淨，會執行架構檢查及指定的 Python、Node.js 測試。比較不同提交時，將 `origin/main` 換成保留在本機的基準提交。保留完整 Git 歷史、[檔案換行規則](../../.gitattributes)及符號連結。錯誤時先查看 JSON 中的 `checks`。

- **macOS** 可用核心環境核對研究數字。預錄展示需另建專用環境，詳見下方。
- **Linux** 使用本機平台的 Python。核心檢查與資料表核對可依同一套指令進行。預錄展示還需要 Linux 相容的專用執行環境和該平台的展示驗證。

## 研究數字

### E 系列資料包

```bash
.venv/bin/python report/data/build_data.py --check
```

程式讀取同版的實驗紀錄、設定及評分定義，在記憶體中重建資料，逐檔比對。此版預期核對 13 個輸出和 695 筆來源引用。若出現 `STALE`，按[數字來源表](../../report/data/number_sources.csv)檢查文件版本、引用文字與行號。研究數字可從[分組表](../../report/data/group_results.csv)的 `experiment=E3`、`group=Baseline` 與 `group=A2` 查回。各組樣本段數、重複次數與時間單位分開記錄。

### 跨模型比較

[來源索引](../../report/data/cross_model_sources.json)逐項指定提交、路徑、檔名、大小與 SHA-256。選一種取用方式，保留 `--check` 以比較現有輸出。

```bash
# 直接核對專案內隨附的 20 份輸入，無須連線
.venv/bin/python report/data/build_cross_model.py --check
```

```bash
# 透過 gh api 讀取收齊 20 份輸入的固定版本
.venv/bin/python report/data/build_cross_model.py --fetch --check
```

```bash
# 離線資料夾需有 20 份輸入，檔名取自各筆索引的 file 欄
.venv/bin/python report/data/build_cross_model.py --inputs "${SOURCE_DIR:?請先設定離線來源目錄}" --check
```

預期核對 20 份輸入及 2 個輸出。索引保留各組原始出處。舊網址與整理後的提交可能不同，查閱方式見[歷史網址對照表](../index/HISTORICAL_LINKS.md)。線上核對使用建表程式的 `FETCH_REVISION`，逐件核對原始長度與 SHA-256。預設按索引的 path 欄在專案內取檔，包含早期版本的四份輸入。使用外部離線包時，按 file 欄命名。各來源都須通過大小與 SHA-256 核對。

在[比較表](../../report/data/cross_model_tracking.csv)找 `frozen_reference` 的 Baseline 列及 `full_ek_measured` 的 `calibrated-dt`、`tau=0.2` 列。28 段影片分屬 16 個情境家族，每格 0.2 秒。先加總各段計數，再除以各自分母。下表以 Baseline 為例。

| 指標與 CSV 欄位 | 計算方式 | Baseline |
| --- | --- | ---: |
| 召回率 `follow_pct` | 正確追蹤格數 ÷ 目標可見格數 | 4,106 ÷ 5,450 = 75.34% |
| 鎖定錯誤率 `all_wrong_lock_pct` | （目標可見時選錯人或鏡頭的格數 ＋ 目標不可見時仍鎖定的格數）÷ 全部可評分格數 | (651 + 586) ÷ 7,058 = 17.53% |
| 誤報率 `blind_false_lock_pct` | 目標不可見時仍鎖定的格數 ÷ 目標不可見格數 | 586 ÷ 1,608 = 36.44% |

Baseline 的 `visible_other_ticks` 有 1 格，保留在可見分母中。各模型使用自有的實測回答延遲。配對區間見[彙總資料](../../report/data/cross_model_evidence.json)中的 `paired_95pct_ci_pp_tau_0_2`，單位為百分點。上述核對使用既有結果，全程無須呼叫模型。

## 私有資料

原始影像、完整錄影、權重、標準答案和人工評測回件由資料保管人管理。先取得授權與對應版本的私人資料清單，再按相對路徑核對。[現有清單](../../configs/reproduce/artifact_manifest_v1.json)仍是草案，雲端位置留白，部分歷史輸入已缺。核對工具從本機目錄取得來源，以下範例只讀取檔案。請先確認所選項目的 `status` 和 `id`。

以 E5 的 AO-L 回答為例。若有下載目錄，將 `PRIVATE_DIR` 設成包含 `evidence/` 或 `local/evidence/` 的根目錄，執行以下唯讀檢查。

```bash
.venv/bin/python scripts/reproduce/fetch_and_verify.py \
  --source-dir "${PRIVATE_DIR:?請先設定私人資料根目錄}" \
  --id e5-aol-20261124 --dry-run --deep --json
```

若資料已在專案的 `local/` 下，使用下列方式。

```bash
.venv/bin/python scripts/reproduce/fetch_and_verify.py \
  --id e5-aol-20261124 --verify-only --deep --json
```

檢查結果應為 `PASS` 且 `checked_count=1`。AO-L 的 `results[0].deep_files_checked` 預期為 21。`--deep` 逐檔核對 `MANIFEST.sha256` 所列內容。遇到缺件或雜湊不符，記錄項目、版本與差異，暫停依賴該輸入的步驟。

**AO 的清單另有路徑差異。** 上面的本機檢查改用 `--id e5-ao-20261123 --verify-only --json`，先核對清單本身。原清單的 48 筆正式回答只列出案例與檔名，例如 `./E3-A1/AO.k1.json`，實際檔案分別存放在 `runs-9/` 和 `runs-665/` 下。現行工具的 `--deep` 會從根目錄尋找這 48 筆。請把每筆相對路徑接在這兩個子目錄後方，確認只有一處符合，再比對 SHA-256。清單其餘 5 筆按原路徑核對。`trial/` 內的試跑與正式回答分開。兩份清單都未涵蓋最終報表。

[原評分程式](../../scripts/evaluation/e5_score.py)另需兩批 E3 原始案例、目錄索引、偵測紀錄、相符的標準答案與固定評分器。原始 E3 案例已缺，現有重建標註供下列 N 系列使用。E5 原始評分需先找回與案例索引雜湊相符的檔案。[證據索引](../../report/data/evidence_index.csv)列出各項狀態。

## 追蹤回放

以下以 N 系列使用 Qwen2.5-VL 7B 的離線回放為例。它讀取 1,792 對既有回答，其中 389 對用於校準、1,403 對用於追蹤。模型回答採集時的[硬體紀錄](../../report/tracker/data/calibrated-open-vlm-qwen25vl/hardware.json)為 Linux、Tesla T4、Python 3.13.16。回放端使用前述 Python 3.12 環境。

先核對[固定輸入與雜湊](../../report/tracker/data/openai-full-950/MANIFEST.md)中下列共同項目，以及 [Qwen 摘要](../../report/tracker/data/calibrated-open-vlm-qwen25vl/summary.json)的 `inputs`。路徑從專案的 `local/evidence/` 起算，回放程式會直接在此目錄讀取。

| 階段 | 所需相對路徑 | 核對方式 |
| --- | --- | --- |
| 推論 | `e8-pack-20261128/pack/`、`tracker-n5-cloud-20261201/r1/pairs.json`、`tracker-n6-20261130/scores.json` | E8 檔案清單、N5 題庫及 N6 外觀分數的 SHA-256 |
| 對照 | `tracker-n3-reid-20261201/arms/N3-L/` | 逐段對照 [N3-L 的 28 段摘要](../../report/tracker/data/n3-l/arms_report.json) |
| 評分 | `e8-pack-20261128/mac_index.json`、`e3-gt-rebuilt-20261130/gt-boxes/`、`e3-gt-rebuilt-20261130/SHA256SUMS`、`e6-formal-20261127/gt-boxes/`、`f4-658-20261122/report.json` | 16 段 E3 重建標註、12 段 E6 原始標註及 F4 基準的固定雜湊 |

評分時需同時保有 E3 重建標註目錄的校驗清單及 E6 同版原始標註。資料齊備且決定重跑時，使用新的輸出目錄。先完成六組追蹤推論，再讀標註評分。原始回答、延遲與評分檔都留在原處。

```bash
OUT=$(mktemp -d "$PWD/local/evidence/replay-qwen.XXXXXX") &&
PYTHONPATH=src .venv/bin/python -B scripts/evaluation/tracker_calibrated_open_vlm.py \
  --answers report/tracker/data/calibrated-open-vlm-qwen25vl/qwen25vl_full_answers.jsonl \
  --model-name qwen25vl --latency-mode measured \
  --out-dir "$OUT" --doc "$OUT/report.md"
```

預期輸出為 `summary.json`、`MANIFEST.md` 與 `report.md`。核對 28 段、7,058 格、`replay_gt_read=false` 及逐段追蹤結果雜湊。從 `scoring` 的 `arms` 選取 `calibrated-dt-tau0.2`，在 `ticks` 中對照 4,278 格正確追蹤、406 格可見時選錯人或鏡頭、265 格不可見時仍鎖定。程式版本改變時，另列 `code_sha256` 的差異。

## 預錄展示

若要從既有備份還原 D522，或從開發主線使用另一個已核准的工作目錄，請走[獨立展示環境復原流程](../operations/recorded-demo/restore-d522.md)。以下步驟適用於在選定版本內直接建立展示環境。

**macOS arm64 專用。** 在沒有既存 `.venv` 的獨立目錄操作，一般開發使用獨立 Python 環境，無須啟動展示服務。依[展示版本紀錄](../operations/DEMO_8785_PIN.md)選定程式與資料組合。預錄展示使用當次核定的程式與資料版本。另需 uv、可執行的 `python3`、Node.js 26.0.0 及 npm。原環境使用 npm 11.12.1。

依[展示設定](../../configs/demo_integration_local.json)取得專用資料包，根目錄須使用實際路徑並保留包內符號連結，預設位於 `local/data/demo-owned-v1`。安裝內容依機器而異，整個目錄的單一雜湊不適用。請按[依賴清單](../../configs/demo_dependencies_manifest_v1.json)核對每個項目。資料包包含 Python 3.12.12、預錄資料、索引與相關工具。八鏡頭範例另需已授權的 `bundle/safe` 目錄。

```bash
export AMIDST_DEMO_HOME="${AMIDST_DEMO_HOME:-$PWD/local/data/demo-owned-v1}"
EIGHTCAM="$PWD/local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe"
PYTHONPATH=src uv run --offline --no-project \
  --python "$AMIDST_DEMO_HOME/runtime/python/bin/python3.12" \
  python -B scripts/setup_owned_demo.py
```

[安裝程式](../../scripts/setup_owned_demo.py)以資料包內的 Python 建立專用環境，安裝鎖定套件並檢查預錄來源。首次安裝可能需要網路取得套件。檢查通過後，在同一個終端機確認八鏡頭目錄可用、8785 埠空閒，再啟動服務。

```bash
.venv/bin/python scripts/demo_pin.py check &&
./launchers/start_445_demo.command --port 8785 --root-8cam "${EIGHTCAM:?請先設定八鏡頭目錄}"
```

若有 `local/demo-pin.json`，提交須與固定版本一致且工作目錄乾淨。缺少固定版本檔時，檢查只提示尚未設定。開啟 `http://localhost:8785/workbench-v2/`，選擇 B4-1-8CAM 與規則模式。依[紅衣範例](../operations/recorded-demo/README.md)查找來源第 0 至 10 秒，核對鏡頭、人物框與來源時間。正式展示紀錄中，第一張結果卡從 CAM_W2 的 0.4 秒開始，於 2.4 秒切至 CAM_W1。其他版本需分開記錄觀測結果。

若要使用 Linux 或 Windows 原生啟動器，請從[離線實驗核對與圖表重建](README.md)開始。Python 3.12 的標準函式庫即可執行。
