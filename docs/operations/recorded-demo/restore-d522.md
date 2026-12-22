# 在獨立目錄復原 D522 預錄展示

開發主線與 8785 的核准版本可以分開。從含有[通用啟動器](../../../launchers/start_pinned_demo.command)的專案根目錄操作。啟動器讀取主目錄的 `local/demo-pin.json`，以獨立工作目錄的 Git 提交執行展示。

## 已經有展示環境

先跑離線檢查。若只有一個 `local/runtime/<名稱>/checkout`，可以省略 `--runtime`。有多個環境時，用目錄名稱選擇，不能傳入任意路徑。

```bash
./launchers/start_pinned_demo.command --runtime s8785-db0 --check
```

D522 預期輸出 `status` 為 `PASS`、`eightcam.status` 為 `READY`。`sources` 應有 6 組錄影、20 張首幀，包含 A4-1 與 B4-1 各 8 台相機。`--check` 只執行該版的依賴與影像檢查，暫存狀態在獨立目錄內，結束時清除。不綁定 8785，也不驗證網頁。

需要展示時，先確認 8785 沒有其他服務監聽。保留前景終端機，另開瀏覽器進入[工作台](http://127.0.0.1:8785/workbench-v2/)。

```bash
./launchers/start_pinned_demo.command --runtime s8785-db0
```

啟動器把固定埠與八鏡頭來源交給所選版本的 `launchers/start_445_demo.command`。核對工作台與 `/api/q_bootstrap` 均回傳 HTTP 200，預設 `RULE_ONLY`，再做[紅衣查找與換鏡驗收](README.md#紅衣展示與驗收)。關閉服務時在原終端機按 Ctrl+C。

## 需要從備份重建時

以下步驟只適用於 [D522 核准組合](../../engineering/data/demo_composition.json)。使用 macOS arm64、Git、Python 3、uv、Node.js 26.0.0，展示套件所在磁碟須保留至少 8 GiB。先確認[核准紀錄](../DEMO_8785_PIN.md)和本機 pin。若已換版，停止本流程。缺少 pin 時須找回原核准紀錄，切勿從目前的 HEAD 推定核准版本。

### 準備本機來源

所有資料都留在 LOCAL。Git 快照只含追蹤檔案。移機時另帶展示資料包、八鏡頭安全資料、前端依賴及原始 pin。下表的大小以 bytes 計，目錄列出檢查所用清單的 SHA-256。

| 來源 | 檔案或項目數與大小 | SHA-256 與復原方式 |
| --- | --- | --- |
| `local/archive/2026-12-12/保存驗證/SHA256SUMS` | 1 檔，2,074 | `417f9274ac8e415be7102cc834c1c0a8a34b63df4d751007b955732c9333191d`。保留完整備份及還原工具，以下兩份 bundle 取自同一目錄。 |
| `Amidst-2b9c9413.bundle` | 1 檔，213,846,617 | `0066e29cd3ce73aa1b23e137eefb1e9ca6a1254dc5fdd02a053b2745d8f29ce8`。需保留原快照。 |
| `Amidst-D522-db0daddc.bundle` | 1 檔，7,291 | `915acf84de2e6cfa77c463e6c4c87db4aec20b62a1b2893dc1b689761c5dd5fd`。增量需搭配原快照。 |
| `local/data/demo-owned-v1` | 4,782 項，1,397,319,821 | `ddc833d701274595dd6d3102219a0d5a50b2731dda702119d36a5e2496441c50`。依 D522 的 `configs/demo_dependencies_manifest_v1.json` 逐項驗證。保留套件內的連結及可寫的 `state` 目錄。未安裝的 6 項 Ollama 權重不參與預錄展示。 |
| `local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe` | 3,701 檔，1,945,734,640 | `SAFE_MANIFEST.json` 的雜湊為 `0900d151e4e3360741f51d47f3d1a532db31e69818d1c8b1a325495a48bd413d`。沿用既有安全資料包。 |
| `local/data/live-assets-20261115` | 展示需 2 檔，33,955,257 | `MANIFEST.json` 的雜湊為 `d92aa7453f13903252b306b42249239168561766677a5180a85afcc4dbff7b29`。只取下方兩個顯示檔。 |
| `local/demo-pin.json` | 1 檔，182 | D522 原始紀錄為 `498fe530ed475725051382a3e71a289232c52d413837adf255fdd52dbc86e3da`。此紀錄由原核准流程產生。 |

### 還原程式

以下各段在同一個新的 Bash 工作階段依序執行。任一步失敗就停止。使用全新環境名稱，保留既有工作目錄和備份。還原工具會檢查 Git 物件、父提交、目錄樹及 6 個變更路徑。裸庫預設的 HEAD 指向歷史主線，展示版在 `local-only/D522`。

```bash
set -eu
umask 077
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE AMIDST_ROOT AMIDST_DEMO_ALLOW_UNPINNED
ROOT="$(pwd -P)"
BASE="$ROOT/local"
BACKUP="$BASE/archive/2026-12-12/保存驗證"
NAME=s8785-db0
R="$BASE/runtime/$NAME"
D="$R/checkout"
OWNED="$BASE/data/demo-owned-v1"
PIN="$(python3 -I -B -c 'import json; print(json.load(open("local/demo-pin.json"))["commit"])')"
test "$PIN" = db0daddc0e99482c8d85e30554bc7a1e74ad02df
(
  cd "$BACKUP"
  echo '417f9274ac8e415be7102cc834c1c0a8a34b63df4d751007b955732c9333191d  SHA256SUMS' | shasum -a 256 -c -
  shasum -a 256 -c SHA256SUMS
)

mkdir -p "$BASE/runtime"
mkdir "$R"
python3 -I -B - "$BACKUP" "$R/D522.git" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from restore_pin import restore_pin
restore_pin(Path(sys.argv[2]))
PY
git clone --no-checkout --no-hardlinks --single-branch --no-tags \
  --branch local-only/D522 "$R/D522.git" "$D"
git -C "$D" switch --detach "$PIN"
test "$(git -C "$D" rev-parse HEAD)" = "$PIN"
test "$(git -C "$D" rev-parse 'HEAD^{tree}')" = 8d4cc0150415fbb7f61446f9d15c1aaad129b84b
mkdir -p "$D/local"
ln -s ../../../../demo-pin.json "$D/local/demo-pin.json"
```

最後一步只在新工作目錄建立連結。啟動器要求它指向外層同一份 pin，避免兩份核准紀錄日後分歧。

### 準備相依套件

用展示包內的 Python 3.12.12 建立環境。以下使用已備妥的 uv 快取、展示包的 Playwright 1.56.0 及 LIVE 安裝中的 Three.js 0.186.1。保留開發依賴，離線檢查會驗證 pytest。

- 若缺少 Python 快取，可在能連網的環境移除 `uv sync` 的 `--offline`，保留 `--frozen`。
- 若沒有現成的 LIVE 安裝，在新的展示工作目錄以 `npm ci --prefix frontend/live-mode --ignore-scripts --no-audit --no-fund` 安裝鎖定版本，略過下方 LIVE 的比對與複製。

```bash
(
  cd "$D"
  unset VIRTUAL_ENV UV_PROJECT_ENVIRONMENT UV_CACHE_DIR PYTHONPATH PYTHONHOME
  uv venv --offline --no-project --no-python-downloads \
    --python "$OWNED/runtime/python/bin/python3.12" .venv
  uv sync --offline --frozen --no-install-project --link-mode copy \
    --no-python-downloads --python "$D/.venv/bin/python"

  PW=tests/browser/core-preview/node_modules
  mkdir -p "$PW/.bin"
  cp -cR "$OWNED/tooling/playwright-core" "$PW/playwright-core"
  ln -s ../playwright-core/cli.js "$PW/.bin/playwright-core"

  LIVE="$BASE/runtime/live-main/frontend/live-mode"
  cmp frontend/live-mode/package-lock.json "$LIVE/package-lock.json"
  mkdir -p frontend/live-mode/node_modules
  cp -cR "$LIVE/node_modules/three" frontend/live-mode/node_modules/three
  test "$(node -p "require('./frontend/live-mode/node_modules/three/package.json').version")" = 0.186.1

  ASSETS=local/data/live-assets-20261115
  mkdir -p "$ASSETS"
  cp -c "$BASE/data/live-assets-20261115/"{scene.glb,cameras.three.json} "$ASSETS/"
  cd "$ASSETS"
  echo 'cf9ef5135774fd215090b8448c8757bcf241d29e9bfdf44fabde728a3be7d4f3  scene.glb' | shasum -a 256 -c -
  echo '6deb31b032f4a7ce2e1734db07b666d118e1b0de17e8e37be7008814ba0f4f41  cameras.three.json' | shasum -a 256 -c -
)
./launchers/start_pinned_demo.command --runtime "$NAME" --check
```

若 `cp -c` 所在磁碟不支援寫入時複製，改用一般複製並保留 `-R` 目錄選項。3D 檔案及前端套件須位於展示工作目錄內，指到外部目錄的連結會被讀取限制擋下。

## 檢查失敗時

- `DEMO_PIN_MISMATCH` 或 `DEMO_PIN_DIRTY_TREE` 出現在獨立環境時，用 `git -C "$D" status --short --branch` 和 `git -C "$D" rev-parse HEAD` 核對所選目錄。保留變動，勿切換主線或跳過檢查。
- `OWNED_PYTHON_BASE_REQUIRED` 表示虛擬環境的 Python 來源不符。另建新的展示環境，避免沿用開發用的 `.venv`。
- 缺少原始 pin、備份或授權資料時，先找回相符的來源。若要改用另一個提交，依[換版流程](../DEMO_8785_PIN.md#2-換-pin-流程)重新驗收並取得核准。
