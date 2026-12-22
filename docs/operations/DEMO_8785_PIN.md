# 8785 demo pin（唯一持續更新的紀錄）

> 現行文件（[#849](https://github.com/Polalalabear/amidst/issues/849)）。每次換 pin 只改本檔的 §1 和 §4，**不再新增逐次收據文件**；其他文件要提到「目前 pin」時連到這裡，不寫 SHA。機器上的實際值以 `local/demo-pin.json`（git 不追蹤）為準；它和本檔不一致時，以該檔為準並修本檔。啟動入口與資料來源見[程式碼與文件索引](../index/README.md)及[預錄展示](recorded-demo/README.md)。2026-11-30 以前的逐次收據依[整理總帳](../index/CLEANUP_LEDGER.md) §8 的舊路徑查回。

## 1. 目前 pin

| 項目 | 值 |
| --- | --- |
| commit | `db0daddc0e99482c8d85e30554bc7a1e74ad02df` |
| 核准 | Polalalabear，2026-12-06，[D522](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7452835233)。正式啟用與冒煙見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399) |
| 組合來源 | #963 `fa1ba71b` 與 #919 `9fe92c8d` 的固定組合。請在正式 checkout 之外備有兩份 PR 及共同基準的完整歷史和物件，按[固定 JSON](https://github.com/Polalalabear/amidst/blob/0510e13109e27b3accdb4e9f7cd0391a28e5a0b7/docs/engineering/data/demo_composition.json)及[原冊流程](https://github.com/Polalalabear/amidst/blob/0510e13109e27b3accdb4e9f7cd0391a28e5a0b7/docs/engineering/REPOSITORY_AUDIT_20261205.md#工具列與時間軸組合驗收)核對 tree、重建精確組合，再將該 commit 交正式快轉。 |
| 正式啟動 | 從主目錄執行 [`launchers/start_pinned_demo.command`](recorded-demo/restore-d522.md#已經有展示環境)，預設 Baseline（`RULE_ONLY`）。主目錄的 `main` 與 pin 不同，直接執行 `launchers/start_445_demo.command` 會回報 `DEMO_PIN_MISMATCH` |
| gate（LOCAL） | `local/evidence/gate-963-db0daddc-20261206/RESULT.txt`，1 檔／2,811 bytes，SHA-256 `f2594bccdd43b4a3815cbc24bf16dc6d95134f130635bb14002f6faa3516f33b`。同版標準驗收 24/24、附加 18/18，見[隔離驗收](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396)。 |
| gate 資料夾 | 374 檔／122,927,075 bytes，`SHA256SUMS` SHA-256 `3404b33fecd92f27bad4361d274ace344cb76486659c2ef31390009cf238559f`，封存校驗 373/373。 |
| 正式啟動與 G1（LOCAL） | pin check 通過。工作台與 bootstrap 各 HTTP 200，六個 run、8CAM `READY`，預設 `RULE_ONLY`。 `local/evidence/deploy-db0daddc-20261206/smoke/smoke-summary.json`，1 檔／10,261 bytes，SHA-256 `34de982397156b835816f8eef4405ffaf75789d9d9156c3d36f08d5b58ab85ab`。G1 的 B4-1-8CAM 紅衣查詢在來源 0–10 秒命中 3 筆，2.4 秒在同一來源時鐘由 `CAM_W2` 切到 `CAM_W1`。 |
| 正式 Red Baseline（LOCAL） | `local/evidence/deploy-db0daddc-20261206/smoke/red-b1-production/receipt.json`，1 檔／8,658 bytes，SHA-256 `ce63f1de1c88a19611221b439900b9ca7545fb653f6fd9cfa6ab26f67d2f520d`。21/21 通過，8 次規則請求均為 HTTP 200，瀏覽器錯誤 0，見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)。 |
| 正式冒煙資料夾 | `local/evidence/deploy-db0daddc-20261206/smoke/`，34 檔／6,585,001 bytes，`SHA256SUMS` SHA-256 `208d2e8aeddf1084a49b0d515940bf94d3bb669604729fc65522dc79383ef013`。正式 A4／B4 的樣點、來源與時鐘在彙總收據。 |

在 `~/amidst` 唯讀核對本機實際值：

```bash
cat ~/amidst/local/demo-pin.json
```

## 2. 換 pin 流程

換 pin 要使用者核准。程序是：**跑 gate → 核准 → 更新 `~/amidst` → 重啟 8785 → 記錄**。任一步 FAIL 就停下回報，不換 pin。除了第 2.3、2.4 節列出的步驟，不要在 `~/amidst` 改檔、切分支、commit、`reset` 或 `clean`。

### 2.1 準備候選 checkout

若正式 HEAD 與遠端 main 分歧，先在隔離副本驗候選的樹與祖先關係。[D522 整合預演](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/operations/D522_INTEGRATION_PREVIEW_20261206.md)記錄 #963／#919 的兩種順序、候選如何承接正式歷史，以及何時能照本節快轉。

磁碟可用空間要在 8 GiB 以上（8785 伺服器、B-05 播放器和依賴檢查都有這個保護值）。先設定後面各步沿用的變數：`SCRATCH` 是自己的 scratchpad 目錄，`TARGET_SHA` 是目標 commit 的完整 SHA，`DEMO_HOME` 是 8785 使用的 owned 套件（gate、停機前預檢和啟動**三處要用同一個值**），目前 pin 從本機 pin 檔讀。本流程需要已有 pin；第一次建立 pin 不在範圍內。

```bash
SCRATCH=/path/to/scratchpad; TARGET_SHA=0000000000000000000000000000000000000000; DEMO_HOME="$HOME/amidst/local/data/demo-owned-v1"
```

```bash
PIN_SHA=$(python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/amidst/local/demo-pin.json")))["commit"])'); OLD=${PIN_SHA:0:8}; echo "$PIN_SHA"
```

在 scratchpad 建精簡 clone：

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

[`scripts/demo_gate.py`](../../scripts/demo_gate.py) 執行 [`configs/demo_gate_v1.json`](../../configs/demo_gate_v1.json) 列出的檢查（沒有選項可以換掉清單，改清單要走 PR）。用**候選 checkout 裡的**腳本；`--clone-deps` 把 `.venv`、兩組 `node_modules` 和 3D 資產從 `~/amidst` 以寫入時複製（`cp -c`）複製到候選（來源路徑見設定檔 `dependency_clones`；不用硬連結，候選改檔不會影響來源）。`AMIDST_DEMO_HOME` 和 `AMIDST_ROOT_8CAM` 是必需的，缺少就 FAIL。`--base` 要等於 `~/amidst/local/demo-pin.json` 的 commit，pin 檔缺失也 FAIL。`--out` 若在 `~/amidst` 裡，只能是 `local/evidence/gate-*`。先把輸出資料夾存進 `GATE_DIR`，後面各步沿用：

```bash
GATE_DIR="$HOME/amidst/local/evidence/gate-pin-$(date +%Y%m%d)-${TARGET_SHA:0:8}"
```

```bash
AMIDST_DEMO_HOME="$DEMO_HOME" AMIDST_ROOT_8CAM="$HOME/amidst/local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe" python3 -B "$SCRATCH/gate/scripts/demo_gate.py" run --candidate "$SCRATCH/gate" --base "$PIN_SHA" --demo-checkout "$HOME/amidst" --clone-deps --out "$GATE_DIR"
```

| 檢查（`RESULT.txt` 一行一項） | 內容 |
| --- | --- |
| `target`、`preflight` | 候選 checkout 乾淨、不是 demo 資料夾、寫入用資料夾不是 symlink、依賴沒有和來源共用檔案；系統暫存資料夾不在受保護資料夾內；`--base` 等於目前 pin；必需環境變數、依賴、Chrome、node 版本（`.node-version`）、共用帳本、磁碟 ≥ 8 GiB |
| `changes-since-base`、`git-diff-check` | 目前 pin 到候選的 commit／檔案清單；`git diff --check` |
| `unit-node-workbench-v2`、`unit-node-live` | node 測試；只允許設定檔點名的略過案例（live 的 2 個瀏覽器案例）；todo 也算失敗 |
| `unit-pytest` | 設定檔的清單，加上基準之後新增或修改的 `tests/q1q5/test_*.py`；略過、deselected、xfail 都算沒跑，不允許 |
| `dependency-smoke` | `check_demo_dependencies.py --smoke`（經 `qa_demo_update.py`，owned 套件唯讀） |
| `candidate-server`、`b05-replay-server` | 候選工作台（6 個 run、8CAM `READY`）與 B-05 唯讀播放器（模型呼叫 0），各用隨機 loopback 埠 |
| `rule-real-e2e-900`／`-1300`、`recorded-full-flow`、`red-b1-demo`、`recorded-query-followups` | 無頭瀏覽器檢查（`tests/browser/ui-redesign/`）；檢查數不得少於設定檔的下限；`red-b1-demo` 的查詢解析要全部是 `RULES` 且 200。瀏覽器只能連本次的兩個服務（[`demo_gate_playwright.mjs`](../../scripts/demo_gate_playwright.mjs)）：後台頁對 8791 的 LIVE 狀態探測會被擋下並記在 `browser-network.log`，有被擋下的寫入請求就 FAIL；Chrome 另外無法解析 8785／8791／8795／8796（擋轉址與 WebSocket），`page.request` 不跟轉址；瀏覽器程序要全部結束 |
| `candidate-server-log`、`b05-replay-log` | 伺服器停止後判定。請求錯誤由 [`demo_gate_serve.py`](../../scripts/demo_gate_serve.py) 逐筆寫一行；只允許整條例外鏈都是瀏覽器關頁造成的連線中斷，其他任何輸出都 FAIL |
| `paid-calls`、`cleanup`、`source-unchanged`、`demo-checkout-unchanged`、`ports-unchanged` | 帳本不變且候選沒有帳本列；自己的伺服器、埠、瀏覽器、暫存狀態都清掉；候選與 demo checkout、pin 檔前後相同；8785／8791 的監聽 PID 前後相同 |
| `disk` | 執行中最低可用空間 ≥ 5 GiB；低於時後續檢查不再啟動 |
| `gate-overall` | 以上全部 PASS 才是 PASS |

腳本的限制與注意事項：

- 輸出資料夾必須是新的或空的。重跑用另一個資料夾名稱。
- `RESULT.txt` 在 `NOTES.md` 和 `SHA256SUMS` 寫成功後才出現。
- 腳本不寫 pin、不對 8785／8791 發請求、不付費；`red-b1-demo` 的 G1（會打運行中的 8785）不跑。8795／8796 的監聽 PID 只記錄、不判定。
- 本次改動專屬的檢查（例如某個修正的逐筆比對）腳本不代為判定；另外做，寫在 `NOTES.md` 的「執行者補充」，不手改 `RESULT.txt`。改完 `NOTES.md`（或在資料夾裡新增檔案）後重新封存；其他已封存的檔案（含 `RESULT.txt`）被改過或不見會拒絕：

```bash
python3 -B "$SCRATCH/gate/scripts/demo_gate.py" seal --out "$GATE_DIR"
```

### 2.3 核准並更新 `~/amidst`

前提：使用者已核准，gate 的 `RESULT.txt` 在 24 小時內。**停 8785 之前先做完三項唯讀檢查**，任一失敗就停下回報：

```bash
git -C ~/amidst fetch origin main
```

```bash
env -u AMIDST_ROOT python3 -B "$SCRATCH/gate/scripts/demo_pin.py" verify --gate "$GATE_DIR/RESULT.txt" --head "$TARGET_SHA" --demo-home "$DEMO_HOME"
```

```bash
git -C ~/amidst merge-base --is-ancestor HEAD "$TARGET_SHA" && git -C ~/amidst status --short && echo FAST_FORWARD_OK
```

第二項用候選 checkout 的腳本驗「`approve` 會不會接受這份收據」：設定檔每一項全 PASS、`target` 等於 `TARGET_SHA`、必要收據齊全且雜湊相符；同時要求：收據至少還有 1 小時才滿 24 小時；`DEMO_HOME` 是不含 symlink 的絕對路徑、它的 `state` 目錄可寫、所在磁碟（8785 啟動時檢查的那顆）可用空間 ≥ 8 GiB；目前的 shell 找得到 `uv`（用之後要啟動 8785 的同一種終端機跑）。**低於 8 GiB 就保留現行服務**：gate 的停工線是 5 GiB，可能 PASS 但停掉後的 8785 啟動不了（`DISK_BELOW_8_GIB`）。第三項要印出 `FAST_FORWARD_OK` 且之前沒有任何狀態行。

1. 8785 若在執行，在它的終端機分頁按 Ctrl-C 停掉（8785 直接從這個工作樹送前端檔案）。
2. 備份舊 pin：

```bash
cp ~/amidst/local/demo-pin.json ~/amidst/local/demo-pin.$OLD.bak.json
```

3. 只快轉到 gate 測過的那個 commit（不要 `pull` 到更新的 main）：

```bash
git -C ~/amidst merge --ff-only "$TARGET_SHA"
```

4. 核對 HEAD 等於 `TARGET_SHA`、工作樹乾淨：

```bash
git -C ~/amidst rev-parse HEAD && git -C ~/amidst status --short
```

5. 核准並檢查。`approve` 重驗收據本身（24 小時內、清單完整且全 PASS、必要收據與雜湊）並要求 `target` 等於 HEAD、工作樹乾淨；`uv`、`state` 權限與重啟所需磁碟空間只由上面第二項的 `verify` 在停機前檢查。`env -u AMIDST_ROOT` 避免 pin 檔被寫到別處：

```bash
cd ~/amidst && env -u AMIDST_ROOT python3 scripts/demo_pin.py approve --approved-by Polalalabear --gate "local/evidence/$(basename "$GATE_DIR")/RESULT.txt" && env -u AMIDST_ROOT -u AMIDST_DEMO_ALLOW_UNPINNED python3 scripts/demo_pin.py check
```

**快轉之後 `approve` 才失敗**（例如收據過期或內容有誤）：8785 此時無法用舊 pin 啟動（HEAD 不等於 pin）。不要移動 HEAD；在 §2.1 的候選 checkout 用同一個 `TARGET_SHA`、`--base` 仍是舊 pin、新的 `GATE_DIR` 重跑 gate（約 6 分鐘），PASS 後從第 5 步繼續。仍不通過就回報使用者決定；不要自行用 `AMIDST_DEMO_ALLOW_UNPINNED=1` 起 8785（只供 QA 埠）。

回退到舊版需要移動 `~/amidst` 的 HEAD，屬於上面禁止的動作，要使用者決定後才做。

### 2.4 重啟與驗證

**啟動腳本位置（D506）：** 依 `~/amidst` 核定 checkout 內的路徑選指令，現行 pin 的入口見 [§1](#1-目前-pin)。

在一個終端機分頁**前景**執行（背景啟動曾收到結束訊號停止；關掉分頁 8785 就停）。先在該分頁設定 §2.1 使用的同一個 `DEMO_HOME`。

腳本在根目錄：

```bash
cd ~/amidst && env -u AMIDST_ROOT -u AMIDST_RECORDED_AGENT -u AMIDST_DEMO_ALLOW_UNPINNED AMIDST_DEMO_HOME="${DEMO_HOME:?請先設定 §2.1 的 DEMO_HOME}" ./start_445_demo.command --port 8785
```

腳本在 `launchers/`：

```bash
cd ~/amidst && env -u AMIDST_ROOT -u AMIDST_RECORDED_AGENT -u AMIDST_DEMO_ALLOW_UNPINNED AMIDST_DEMO_HOME="${DEMO_HOME:?請先設定 §2.1 的 DEMO_HOME}" ./launchers/start_445_demo.command --port 8785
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
| 2026-12-06 | `db0daddc0e99482c8d85e30554bc7a1e74ad02df` | [D522](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7452835233) | Polalalabear | `gate-963-db0daddc-20261206` | `f2594bccdd43b4a3815cbc24bf16dc6d95134f130635bb14002f6faa3516f33b` | 由 `9031c2cc` 快轉到固定組合。[#998](https://github.com/Polalalabear/amidst/issues/998) 正式啟用、G1 通過及 Red Baseline 21/21，預設 Baseline。 |
| 2026-12-06 | `9031c2ccc07c2b60bdf65eb290f8996fa146b074` | [D518](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7442143473) | Polalalabear | `gate-963-9031c2cc-20261206` | `0e20b8fa1e3a5dc65d286cbc2b94d11936155bb1ecb82fa58c0b00ceb29913d6` | 由 `a4888754` 換到。[#990](https://github.com/Polalalabear/amidst/issues/990#issuecomment-7441971393) 同版隔離驗收通過，[#991 G1 紀錄](https://github.com/Polalalabear/amidst/issues/991#issuecomment-7442244794) 正式啟動與 G1 通過，預設 Baseline |
| 2026-11-30 | `a488875436bfa1aeee38148e8ae778710c74aee6` | D464 | Polalalabear | `gate-pin-20261130-a4888754` | `a467eb94b0139ac7e0fd5480900de1d912138a8ee96aa9df84f22f68746d8d41` | 由 `f382d9ba` 換到，內容為 #864（首頁 WebGL shader、按鈕放大、搜尋框移除解析方式）；gate 全 PASS；無頭驗證 `data-shader=on`、無解析方式下拉、console 無錯誤 |
| 2026-11-30 | `f382d9ba2778c136af5966605609b352ee44c939` | D454（授權 D449） | Polalalabear | `gate-pin-20261130-f382d9ba` | `77c91874c30f34fae2e46e7affbdfb3ed50e7b6efe62a2b7771608897258ab52` | 前一個 pin。第一次用 `demo_gate.py` 產生的 gate（#849、#847） |
| 2026-11-29 | `85bdf6ce58884352b7981b7b62750a11a74caeff` | D438 | Polalalabear | `gate-pin-20261129-85bdf6ce` | `fd839f3ff30e3c676b92095661f97a1a77ed427788ba73b43e505edbf7730f20` | 封存的 D438 收據（已刪除，見 `docs/index/CLEANUP_LEDGER.md` §6）寫「由 `5727fc9a` 換到」，與下一列 D427 及該次 gate `NOTES.md`（當時 HEAD `0c4906d4`）不一致，以後兩者為準 |
| 2026-11-29 | `0c4906d4b5c0fff07380239441f51a7a180058ad` | D427 | Polalalabear | `gate-pin-20261129-0c4906d4` | `fd03b8c5…c3c4`（紀錄只保留前後段） | 本機已不存在（D448） |
| 2026-11-27 | `5727fc9ab6a5e16d5ad6897a0a9e450da81fa7b1` | D393（定目標） | 使用者 | `gate-pin-20261127-r5` | `53e5a7be…a04c6`（紀錄只保留前後段） | 本機已不存在（D448） |
| 2026-11-23 | `c988ed607cb2941bde2b84688f9675213efd2a98` | NONE（#674） | 使用者 | `gate-pin-20261123` | `1f13c82beb36704e7ca653dd0b7041887ce290b2a17f93134654dea9496b92d2` | 本機已不存在（D448） |
| 2026-11-18 | `b98fac2afe547d3d14b793f276378e6356109e95` | D324 | 使用者 | `gate-576-20261118` | `60201b729e7c50eccfec1709e52803038a2425adf6c7f0fe14df15c165b8f927` | 本機已不存在（刪除紀錄 UNKNOWN） |
| 2026-11-17 | `e9db4fdf866620f34557650f4f4c8458767d1b97` | D270 | 使用者 | `demo-update-prep-20261117/gate-20261117` | `4d9d6930febf123daa9c19b8205ad0a311c4be08ae64b2ed87e3f85afa267887` | 本機已不存在（D448） |
| 2026-11-15 | `b24d6a26dc3f556f34270055cab45f5c5dd6382b` | D235 | 使用者 | `demo-update-prep-20261115/gate-20261115-1829` | `3e76a13dbfbaf35a5fdae8370da60dd61f2a3d9b784db3e8a63ac512f892d76f` | 本機已不存在（刪除紀錄 UNKNOWN） |
| 2026-11-10 | `74b84463cc4f911f363c6358e2f9ada3748fc7bd` | D197 | Polalalabear（經協調者） | `migration-d195/gate-afterC-20261110`（`RESULT-final.txt`） | UNKNOWN | 第一個 pin；本機已不存在（刪除紀錄 UNKNOWN） |
