# LIVE 8791 `target_color` 安全解耦設計與切換指南（Issue #927）

- **日期**：2026-12-05
- **關聯**：Issue #927（Refs #676, #672），0 USD，不改動任何既有 SHA-locked 檔案或 8785 demo pin
- **新增檔案**：
  - `src/amidst/live_mode/target_spec.py`
  - `tests/live_mode/test_target_spec.py`
  - `docs/engineering/LIVE_TARGET_COLOR_DECOUPLING_20261205.md`

---

## 1. 背景與既有耦合點

在現行凍結的 LIVE Baseline（8791）實作中，目標顏色過濾與核心追蹤流程在以下四處緊耦合（本 PR **均未修改**）：

1. **`src/amidst/live_mode/candidates.py`**：`COLORS = ("red", "blue")`；`group_candidates()` 僅納入 `color in COLORS` 的偵測。
2. **`src/amidst/live_mode/tracker.py`**：
   - `Tracker.__init__` 強制驗證 `target_color in COLORS`（預設 `"red"`）。
   - `Tracker.project_detections()` 跳過 `d.get("color") not in COLORS` 的偵測（導致 `"none"`、其他顏色或無色標籤永遠不會投影 `est_xy`），且就地寫入 `d["est_xy"]`。
   - `Tracker.update()` 硬性篩選 `det.get("color") == self.target_color and det.get("est_xy") is not None`。
3. **`src/amidst/live_mode/color.py`**：`judge()` 輸出 `{"color": "red" | "blue" | "none", "red_ratio": float, "blue_ratio": float}`。
4. **`src/amidst/live_mode/server.py`**：`_clear_target()` 預設將 `self.selection.color or "red"` 傳給 `scheduler` 與 `Tracker`；`_infer_tracking()` 第 309 行與 `_diagnose_detections()` 第 342 行另做顏色判斷。

直接改動上述檔案會破壞 LIVE Baseline / 8791 基準線與防禦前檔案鎖定；因此本次以獨立模組 + 非侵入式轉接器先行建立解耦邊界。

---

## 2. 解耦邊界設計（`src/amidst/live_mode/target_spec.py`）

### 2.1 `TargetColorSpec` 與 `parse_target_color_spec`

- **不可變資料類別 `TargetColorSpec`**：
  - `colors: frozenset[str]`（正規化小寫顏色集合）
  - `any_color: bool = False`（為 `True` 時停用顏色標籤過濾，適用無色或 Re-ID 優先追蹤）
  - `min_color_ratio: float | None = None`（選用 `[0.0, 1.0]` 顏色比例下限，支援 `<color>_ratio` 與通用 `color_ratio`）
- **預設相容**：`TargetColorSpec.default_red()` 與 `parse_target_color_spec(None)` 均回傳單色 `"red"` 且無比例門檻，對應凍結版 `Tracker(target_color="red")` 的預設單色篩選條件（`ColorDecoupledTrackerAdapter` 省略 `spec` 時則改依 `tracker.target_color` 推導，見 2.2 節）。
- **多模式支援**：
  - 單色：`"red"`、`"blue"`、`"green"` 等
  - 多色白名單：`{"red", "blue"}`、`"red, blue"`
  - 不限顏色：`TargetColorSpec.any()`、`"any"`、`*`、`"all"`、`{"any_color": True}`
  - 選用顏色比例門檻：`min_color_ratio=0.25`
  - 選用嚴格白名單校驗：`allowed_colors=COLORS`（需與 Baseline 行為一致時開啟）
- **安全失敗**：空字串、空集合、混合 `"any"` 與特定色、非法型別、非有限或越界 `min_color_ratio` 一律拋出 `ValueError`。

### 2.2 `filter_detections_by_spec` 與 `ColorDecoupledTrackerAdapter`

- **`filter_detections_by_spec(dets_by_cam, spec)`**：
  - 保留所有攝影機鍵值，僅輸出符合 `spec.matches(det)` 的偵測。
  - 複製偵測字典與 `bbox` / `est_xy` 清單，**絕不突變（mutate）呼叫端輸入**。
- **`ColorDecoupledTrackerAdapter(tracker, spec=None)`**：
  - 包裝凍結的 `live_mode.tracker.Tracker`（或具 `.update()` / `.step()` 介面的相容追蹤器）。
  - **預設規格推導（`spec=None`）**：
    - 建構時或呼叫 `set_spec(None)` 省略 `spec` 時，轉接器會從 `tracker.target_color` 推導對應的單色 `TargetColorSpec`（例如包裝 `Tracker(target_color="blue")` 時自動推導為單色 `"blue"`，包裝 `Tracker(target_color="red")` 時推導為單色 `"red"`）。
    - 若 `tracker` 缺少 `target_color`，或其值不是合法的單一字面顏色（例如非字串、空字串、含空白或逗號，或為 `"any"` / `"*"` / `"all"` 萬用字元），則安全回退至 `TargetColorSpec.default_red()`。
    - 若呼叫端顯式傳入與 `tracker.target_color` 不同的 `spec`（例如對 `Tracker(target_color="blue")` 顯式傳入 `TargetColorSpec.default_red()`），仍會依顯式規格進行篩選並橋接。
  - **步驟**：
    1. 以 `filter_detections_by_spec` 過濾並複製偵測（零突變）。
    2. 若 `projected=False` 且內部追蹤器具有 `.proj`，以與 `Tracker.project_detections` 相同的公式（`x0 / 2 + x1 / 2, y1`）對**所有通過 `spec` 的偵測**進行地面投影（包含 `"none"` 或非 `COLORS` 顏色）。
    3. 若篩選後偵測的 `color` 與 `tracker.target_color` 不同，僅在內部複本上以 `setdefault` 保留原值於 `source_color`，再將 `color` 橋接改寫為 `tracker.target_color`（若原 `color` 已等於 `tracker.target_color` 則不改寫、亦不寫入 `source_color`），最後於原本已投影或內部追蹤器具 `.proj` 時以 `projected=True` 呼叫 `tracker.update()`（或 `.step()`）。
  - **橋接行為限制（多色／不限色／跨色模式）**：
    - 在多色白名單、`any_color=True` 或與 `tracker.target_color` 不同的單色規格下，所有通過篩選的偵測在送入內部追蹤器前，其內部複本的 `"color"` 皆會被改寫為 `tracker.target_color`。
    - 由於凍結版 `Tracker` 與 `RelockPolicy` 僅讀取 `"color"` 而忽略 `"source_color"`，此類模式下內部狀態與 relock 候選（`confirm_candidates` / `confirm_options`）皆會將被橋接的偵測統一呈現為 `tracker.target_color`；原始顏色僅保留於內部複本（如 `candidate.members` 的偵測字典）的 `source_color` 欄位，需待後續原生接入或下游讀取 `source_color` 方能區分。
  - **等價性與驗證邊界**：
    - 當使用與 `tracker.target_color` 相符的單色規格時（例如省略 `spec` 包裝 `Tracker(..., target_color="red")` 或 `Tracker(..., target_color="blue")`，或對紅目標顯式傳入 `TargetColorSpec.default_red()`），不會觸發顏色改寫；在已測試的多 tick 狀態機序列（`ACQUIRE` / `TRACKING` / `TARGET_OUT_OF_VIEW` / `SWITCH` / `LOST` / `REACQUIRE`，涵蓋紅、藍目標與干擾偵測）以及含 `"blue"`／`"none"` 干擾偵測的 `RelockConfig` 序列（`NEEDS_CONFIRM` / `confirm()`）中，`update()` / `confirm()` 輸出與追蹤器狀態均與直接呼叫凍結 `Tracker` 一致，同時刻意不突變呼叫端的 `dets_by_cam` 輸入。
    - 此前置過濾建立在凍結版 `Tracker.update()` 於 `cands` 路徑僅取用 `det.get("color") == self.target_color` 偵測的前提下；上述一致結論僅針對已測試序列與該路徑驗證，不代表對任意未測試路徑或未來改動後讀取非目標色偵測的無條件證明。

---

## 3. 口試／防禦後安全切換路徑（Opt-in Cutover）

本模組可於防禦結束、解除 LIVE 檔案鎖定後分階段接入，不影響 8785 展示 pin（`docs/operations/DEMO_8785_PIN.md`）：

1. **階段 1（`server.py` Opt-in，預設沿用 `tracker.target_color`）**：
   - 在 `State._new_tracker` 改以 `ColorDecoupledTrackerAdapter(Tracker(...), spec=color_spec)`（或 `spec=None if color_spec is None else parse_target_color_spec(color_spec)`）包裝。
   - 新增可選 CLI / 請求參數（例如 `--target-color-spec`，預設 `None`）。當未傳入（`spec=None`）時，轉接器會由內部 `Tracker.target_color`（即 `server.py` 依 `selection.color or "red"` 建立的 `"red"` 或 `"blue"`）自動推導單色規格，避免將 `"blue"` 目標誤濾成 `"red"`，以維持現行 8791 紅／藍選擇行為（請勿在未指定時誤傳 `parse_target_color_spec(None)` 或 `TargetColorSpec.default_red()`）。
2. **階段 2（候選與診斷解耦）**：
   - `candidates.group_candidates` 與 `server._diagnose_detections` 改呼叫 `spec.matches(det)`，取代硬編碼 `color in ("red", "blue")` 與 `det.get("color") != color`。
   - `server._infer_tracking` 第 309 行改依 `spec` 與 `decider` 能力決定，不再硬寫 `self.selection.color == "red"`。
3. **階段 3（`tracker.py` 原生接入，選用）**：
   - 待 Re-ID 或多色線穩定後，可讓 `Tracker` 與 `RelockPolicy` 直接接受 `TargetColorSpec`（或於下游讀取 `source_color`）並移除顏色橋接步驟，解除多色／不限色模式下 relock 候選顏色一律呈現為 `tracker.target_color` 的限制；既有單元測試仍可直接驗證等價性。
4. **回退方式**：
   - 只要保持 `spec=None`（由 `tracker.target_color` 推導單色規格，對應既有紅／藍選擇）或移除 adapter 包裝，即可即時回到既有 LIVE Baseline 行為，無需資料遷移（註：顯式設定 `spec=TargetColorSpec.default_red()` 僅對應 `target_color="red"`，不適用於 `target_color="blue"`）。

---

## 4. 驗證紀錄

執行指令（離線單元測試，未改動既有凍結檔案，未執行部署或 LIVE 實機／線上驗證）：

```bash
PYTHONPATH=.:src:scripts python -m pytest -o addopts="" -q tests/live_mode/test_target_spec.py
git diff --check
```

驗證結果：
- `pytest`：`44 passed`（僅為離線單元測試）。
- `git diff --check`：通過（無空白或格式問題）。
- **驗證邊界**：未執行部署或 LIVE 實機／線上驗證；凍結檔案（`tracker.py`、`color.py`、`server.py` 等）維持零修改。

驗證涵蓋：
- 單色預設對照（已測試序列）：`TargetColorSpec.default_red()` 包裝 `Tracker(target_color="red")` 在多 tick 狀態機序列及含 `"blue"`／`"none"` 干擾偵測的 `RelockConfig`（`NEEDS_CONFIRM` / `confirm()`）序列中，與凍結 `Tracker` 輸出及狀態一致。
- 藍目標省略規格對照與推導安全：省略 `spec`（`spec=None`）包裝 `Tracker(target_color="blue")` 自動推導單色 `"blue"`，在含 `"red"`／`"none"` 干擾偵測的多 tick 序列中與凍結 `Tracker(target_color="blue")` 一致；`set_spec(None)` 亦還原推導色；無效／萬用字元／缺失 `target_color` 安全回退至 `default_red()`，顯式 `spec=TargetColorSpec.default_red()` 則保留顯式覆寫語意。
- 橋接改寫與 `source_color`：`prepare_detections()` 僅在偵測顏色異於 `tracker.target_color` 時改寫 `color` 並記錄 `source_color`；在 `any_color` + `RelockConfig` 下驗證 relock 候選於凍結 `Tracker` / `confirm_options` 呈現為 `tracker.target_color`，且內部複本保留 `source_color`。
- 非紅單色（`"blue"`、`"green"`）、多色白名單（`{"red", "blue"}`）、無色／不限色（`any_color=True`，含 `"none"` 與缺漏 `color` 鍵）與 `min_color_ratio` 門檻。
- 無效／空／歧義規格與越界比例安全拋錯、大小寫正規化與 `allowed_colors` 限制。
- `filter_detections_by_spec`、`project_detections`、`prepare_detections`、`update` / `step`、`seed` 對輸入 `dets_by_cam` 與 `candidate` 字典零突變，以及相容 `.step()` 介面與 `projected=True` 路徑。
