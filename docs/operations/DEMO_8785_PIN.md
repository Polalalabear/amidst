# 8785 demo pin（唯一持續更新的紀錄）

> 現行文件（[#849](https://github.com/Polalalabear/amidst/issues/849)）。每次換 pin 只改本檔的 §1 和 §4，**不再新增逐次收據文件**；其他文件要提到「目前 pin」時連到這裡，不寫 SHA。機器上的實際值以 `local/demo-pin.json`（git 不追蹤）為準；它和本檔不一致時，以該檔為準並修本檔。啟動入口與資料來源見 [DEMO_INDEX.md](../index/DEMO_INDEX.md)。2026-11-30 以前的逐次收據在 [`docs/archive/operations/`](../archive/ARCHIVE_20261027.md#9-2026-11-30-搬移8785-pin-收據849)。

## 1. 目前 pin

| 項目 | 值 |
| --- | --- |
| commit | `85bdf6ce58884352b7981b7b62750a11a74caeff` |
| 核准 | Polalalabear，2026-11-29，D438 |
| gate（LOCAL） | `local/evidence/gate-pin-20261129-85bdf6ce/RESULT.txt`，SHA-256 `fd839f3ff30e3c676b92095661f97a1a77ed427788ba73b43e505edbf7730f20` |

在 `~/amidst` 唯讀核對本機實際值：

```bash
cat ~/amidst/local/demo-pin.json
```

## 2. 換 pin 流程

換 pin 要使用者核准。程序是：**跑 gate → 核准 → 更新 `~/amidst` → 重啟 8785 → 記錄**。任一步 FAIL 就停下回報，不換 pin。除了第 2.3、2.4 節列出的步驟，不要在 `~/amidst` 改檔、切分支、commit、`reset` 或 `clean`。

### 2.1 準備候選 checkout

寫明目標 commit（完整 SHA）與目前 pin（§1）。磁碟可用空間要在 8 GiB 以上（8785 伺服器、B-05 播放器和依賴檢查都有這個保護值）。在 scratchpad 建精簡 clone，`SCRATCH` 換成自己的 scratchpad 目錄：

```bash
git clone --shared --no-checkout ~/amidst "$SCRATCH/gate"
```

```bash
git -C "$SCRATCH/gate" remote set-url origin https://github.com/Polalalabear/amidst.git
```

```bash
git -C "$SCRATCH/gate" fetch origin main
```

```bash
git -C "$SCRATCH/gate" checkout --detach "$TARGET_SHA"
```

### 2.2 跑 gate

[`scripts/demo_gate.py`](../../scripts/demo_gate.py) 執行 [`configs/demo_gate_v1.json`](../../configs/demo_gate_v1.json) 列出的檢查。用**候選 checkout 裡的**腳本；`--link-deps` 把 `.venv`、兩組 `node_modules` 和 3D 資產從 `~/amidst` 硬連結到候選（來源路徑見設定檔 `dependency_links`）。`AMIDST_DEMO_HOME` 和 `AMIDST_ROOT_8CAM` 是必需的，缺少就 FAIL。

```bash
AMIDST_DEMO_HOME="$HOME/amidst/local/data/demo-owned-v1" AMIDST_ROOT_8CAM="$HOME/amidst/local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe" python3 -B "$SCRATCH/gate/scripts/demo_gate.py" run --candidate "$SCRATCH/gate" --base "$PIN_SHA" --demo-checkout "$HOME/amidst" --link-deps --out "$HOME/amidst/local/evidence/gate-pin-$(date +%Y%m%d)-${TARGET_SHA:0:8}"
```

| 檢查（`RESULT.txt` 一行一項） | 內容 |
| --- | --- |
| `target`、`preflight` | 候選 checkout 乾淨且不是 demo 資料夾；必需環境變數、依賴、Chrome、node 版本（`.node-version`）、共用帳本、磁碟 |
| `changes-since-base`、`git-diff-check` | 目前 pin 到候選的 commit／檔案清單；`git diff --check` |
| `unit-node-workbench-v2`、`unit-node-live` | node 測試；超過設定的略過數就 FAIL（live 允許 2 個瀏覽器案例） |
| `unit-pytest` | 設定檔的清單，加上基準之後新增或修改的 `tests/q1q5/test_*.py`；不允許略過 |
| `dependency-smoke` | `check_demo_dependencies.py --smoke`（經 `qa_demo_update.py`，owned 套件唯讀） |
| `candidate-server`、`b05-replay-server` | 候選工作台（6 個 run、8CAM `READY`）與 B-05 唯讀播放器（模型呼叫 0），各用隨機 loopback 埠 |
| `rule-real-e2e-900`／`-1300`、`recorded-full-flow`、`red-b1-demo`、`recorded-query-followups` | 無頭瀏覽器檢查（`tests/browser/ui-redesign/`） |
| `candidate-server-log` | 伺服器 traceback 只允許瀏覽器關頁造成的連線中斷 |
| `paid-calls`、`source-unchanged`、`demo-checkout-unchanged`、`ports-unchanged` | 帳本不變且候選沒有帳本列；候選與 demo checkout、pin 檔前後相同；8785／8791 的監聽 PID 前後相同 |
| `disk`、`cleanup` | 執行中最低可用空間 ≥ 5 GiB；自己的伺服器已停、執行狀態已刪 |
| `gate-overall` | 以上全部 PASS 才是 PASS |

腳本的限制與注意事項：

- 輸出資料夾必須是新的或空的。重跑用另一個資料夾名稱。
- 腳本不寫 pin、不連 8785／8791、不付費；`red-b1-demo` 的 G1（會打運行中的 8785）不跑。
- 本次改動專屬的檢查（例如某個修正的逐筆比對）另外做，寫在 `NOTES.md` 的「執行者補充」，不手改 `RESULT.txt`。改完 `NOTES.md` 後重新封存：

```bash
python3 -B "$SCRATCH/gate/scripts/demo_gate.py" seal --out "$GATE_DIR"
```

### 2.3 核准並更新 `~/amidst`

前提：`RESULT.txt` 全部以 PASS 結尾、修改時間在 24 小時內、使用者已核准。`demo_pin.py approve` 記錄的是 `~/amidst` 當下的 HEAD，**不會比對 gate 的 `target`**，所以更新後要先核對兩者相同。

1. 8785 若在執行，先在它的終端機分頁按 Ctrl-C 停掉（8785 直接從這個工作樹送前端檔案）。
2. 備份舊 pin（`OLD` 是舊 pin 的短 SHA）：

```bash
cp ~/amidst/local/demo-pin.json ~/amidst/local/demo-pin.$OLD.bak.json
```

3. 只快轉到 gate 測過的那個 commit（不要 `pull` 到更新的 main）：

```bash
git -C ~/amidst fetch origin main
```

```bash
git -C ~/amidst merge --ff-only "$TARGET_SHA"
```

4. 核對 HEAD 與 gate 的 `target` 行相同、工作樹乾淨：

```bash
git -C ~/amidst rev-parse HEAD && head -1 "$GATE_DIR/RESULT.txt" && git -C ~/amidst status --short
```

5. 核准（`--gate` 用相對於 `~/amidst` 的路徑，在 `~/amidst` 裡執行）：

```bash
cd ~/amidst && python3 scripts/demo_pin.py approve --approved-by Polalalabear --gate "local/evidence/$(basename "$GATE_DIR")/RESULT.txt" && python3 scripts/demo_pin.py check
```

回退到舊版需要移動 `~/amidst` 的 HEAD，屬於上面禁止的動作，要使用者決定後才做。

### 2.4 重啟與驗證

在一個終端機分頁**前景**執行（背景啟動曾收到結束訊號停止；關掉分頁 8785 就停）：

```bash
cd ~/amidst && env -u AMIDST_RECORDED_AGENT -u AMIDST_DEMO_ALLOW_UNPINNED ./start_445_demo.command --port 8785
```

啟動約需一到數分鐘。另一個分頁確認兩者都回 200（本機 shell 有代理，要加 `--noproxy '*'`）：

```bash
curl --noproxy '*' -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8785/workbench-v2/
```

```bash
curl --noproxy '*' -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8785/api/q_bootstrap
```

啟動輸出要列出 6 個 run、8CAM `READY`。若報 `DISK_BELOW_8_GIB`，先回報磁碟狀況；刪除任何東西都要使用者授權。

### 2.5 記錄

1. 更新本檔 §1 與 §4（一列），走 PR 審查與合併。
2. 換 pin 的 issue 貼「實際產出」；[#93](https://github.com/Polalalabear/amidst/issues/93) 記決策號；[#674](https://github.com/Polalalabear/amidst/issues/674) 追加一則。
3. 刪掉自己的 scratch clone。gate 資料夾留在 `local/evidence/`。

## 3. gate 之外沒有涵蓋的事

gate 通過不代表驗收通過。腳本不驗：以目標 commit 從 `~/amidst` 實際啟動 8785（見 §2.4）、Agent 付費路徑、身分（維持 `UNCONFIRMED`）、3D 畫面像素正確性、AC1–AC8 的人工走查。

## 4. 歷史

新的在上。gate 路徑相對於 repo 根目錄，屬 LOCAL，不入庫；可用同一個 commit 與資料重跑，但截圖與計時不保證逐位元相同。標「本機已不存在」的資料夾無法再核對 SHA。

| 日期 | pin commit | 決策 | 核准 | gate 資料夾（`local/evidence/`） | `RESULT.txt` SHA-256 | 備註 |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-11-29 | `85bdf6ce58884352b7981b7b62750a11a74caeff` | D438 | Polalalabear | `gate-pin-20261129-85bdf6ce` | `fd839f3ff30e3c676b92095661f97a1a77ed427788ba73b43e505edbf7730f20` | 目前 pin |
| 2026-11-29 | `0c4906d4b5c0fff07380239441f51a7a180058ad` | D427 | Polalalabear | `gate-pin-20261129-0c4906d4` | `fd03b8c5…c3c4`（紀錄只保留前後段） | 本機已不存在（D448） |
| 2026-11-27 | `5727fc9ab6a5e16d5ad6897a0a9e450da81fa7b1` | D393（定目標） | 使用者 | `gate-pin-20261127-r5` | `53e5a7be…a04c6`（紀錄只保留前後段） | 本機已不存在（D448） |
| 2026-11-23 | `c988ed607cb2941bde2b84688f9675213efd2a98` | NONE（#674） | 使用者 | `gate-pin-20261123` | `1f13c82beb36704e7ca653dd0b7041887ce290b2a17f93134654dea9496b92d2` | 本機已不存在（D448） |
| 2026-11-18 | `b98fac2afe547d3d14b793f276378e6356109e95` | D324 | 使用者 | `gate-576-20261118` | `60201b729e7c50eccfec1709e52803038a2425adf6c7f0fe14df15c165b8f927` | 本機已不存在（刪除紀錄 UNKNOWN） |
| 2026-11-17 | `e9db4fdf866620f34557650f4f4c8458767d1b97` | D270 | 使用者 | `demo-update-prep-20261117/gate-20261117` | `4d9d6930febf123daa9c19b8205ad0a311c4be08ae64b2ed87e3f85afa267887` | 本機已不存在（D448） |
| 2026-11-15 | `b24d6a26dc3f556f34270055cab45f5c5dd6382b` | D235 | 使用者 | `demo-update-prep-20261115/gate-20261115-1829` | `3e76a13dbfbaf35a5fdae8370da60dd61f2a3d9b784db3e8a63ac512f892d76f` | 本機已不存在（刪除紀錄 UNKNOWN） |
| 2026-11-10 | `74b84463cc4f911f363c6358e2f9ada3748fc7bd` | D197 | Polalalabear（經協調者） | `migration-d195/gate-afterC-20261110`（`RESULT-final.txt`） | UNKNOWN | 第一個 pin；本機已不存在（刪除紀錄 UNKNOWN） |
