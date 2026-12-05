# LIVE 8791 `target_color` 安全解耦設計與切換指南（Issue #927）

- **日期**：2026-12-05
- **關聯**：Issue #927（Refs #676, #672），0 USD，不改動任何既有 SHA-locked 檔案或 8785 demo pin
- **新增檔案**：
  - `src/amidst/live_mode/target_spec.py`
  - `tests/live_mode/test_target_spec.py`
  - `docs/engineering/LIVE_TARGET_COLOR_DECOUPLING_20261205.md`

---

## 1. 背景與既有耦合點

在現行凍結的 LIVE B1（8791）實作中，目標顏色過濾與核心追蹤流程在以下四處緊耦合（本 PR **均未修改**）：

1. **`src/amidst/live_mode/candidates.py`**：`COLORS = ("red", "blue")`；`group_candidates()` 僅納入 `color in COLORS` 的偵測。
2. **`src/amidst/live_mode/tracker.py`**：
   - `Tracker.__init__` 強制驗證 `target_color in COLORS`（預設 `"red"`）。
   - `Tracker.project_detections()` 跳過 `d.get("color") not in COLORS` 的偵測（導致 `"none"`、其他顏色或無色標籤永遠不會投影 `est_xy`），且就地寫入 `d["est_xy"]`。
   - `Tracker.update()` 硬性篩選 `det.get("color") == self.target_color and det.get("est_xy") is not None`。
3. **`src/amidst/live_mode/color.py`**：`judge()` 輸出 `{"color": "red" | "blue" | "none", "red_ratio": float, "blue_ratio": float}`。
4. **`src/amidst/live_mode/server.py`**：`_clear_target()` 預設將 `self.selection.color or "red"` 傳給 `scheduler` 與 `Tracker`；`_infer_tracking()` 第 309 行與 `_diagnose_detections()` 第 342 行另做顏色判斷。

直接改動上述檔案會破壞 LIVE B1 / 8791 基準線與防禦前檔案鎖定；因此本次以獨立模組 + 非侵入式轉接器先行建立解耦邊界。

---

## 2. 解耦邊界設計（`src/amidst/live_mode/target_spec.py`）

### 2.1 `TargetColorSpec` 與 `parse_target_color_spec`

- **不可變資料類別 `TargetColorSpec`**：
  - `colors: frozenset[str]`（正規化小寫顏色集合）
  - `any_color: bool = False`（為 `True` 時停用顏色標籤過濾，適用無色或 Re-ID 優先追蹤）
  - `min_color_ratio: float | None = None`（選用 `[0.0, 1.0]` 顏色比例下限，支援 `<color>_ratio` 與通用 `color_ratio`）
- **預設相容**：`TargetColorSpec.default_red()` 與 `parse_target_color_spec(None)` 均回傳單色 `"red"` 且無比例門檻，與凍結版 `Tracker(target_color="red")` 完全等價。
- **多模式支援**：
  - 單色：`"red"`、`"blue"`、`"green"` 等
  - 多色白名單：`{"red", "blue"}`、`"red, blue"`
  - 不限顏色：`TargetColorSpec.any()`、`"any"`、`*`、`"all"`、`{"any_color": True}`
  - 選用顏色比例門檻：`min_color_ratio=0.25`
  - 選用嚴格白名單校驗：`allowed_colors=COLORS`（需與 B1 行為一致時開啟）
- **安全失敗**：空字串、空集合、混合 `"any"` 與特定色、非法型別、非有限或越界 `min_color_ratio` 一律拋出 `ValueError`。

### 2.2 `filter_detections_by_spec` 與 `ColorDecoupledTrackerAdapter`

- **`filter_detections_by_spec(dets_by_cam, spec)`**：
  - 保留所有攝影機鍵值，僅輸出符合 `spec.matches(det)` 的偵測。
  - 複製偵測字典與 `bbox` / `est_xy` 清單，**絕不突變（mutate）呼叫端輸入**。
- **`ColorDecoupledTrackerAdapter(tracker, spec)`**：
  - 包裝凍結的 `live_mode.tracker.Tracker`（或具 `.update()` / `.step()` 介面的相容追蹤器）。
  - 步驟：
    1. 以 `filter_detections_by_spec` 過濾並複製偵測（零突變）。
    2. 若 `projected=False` 且內部追蹤器具有 `.proj`，以與 `Tracker.project_detections` 完全相同的公式（`x0 / 2 + x1 / 2, y1`）對**所有通過 `spec` 的偵測**進行地面投影（包含 `"none"` 或非 `COLORS` 顏色）。
    3. 僅在內部複本上將 `color` 橋接為 `tracker.target_color`（原色保留於 `source_color`），再以 `projected=True` 呼叫 `tracker.update()`。
  - **Bit-exact 等價保證**：當使用 `TargetColorSpec.default_red()` 包裝 `Tracker(..., target_color="red")` 時，在多 tick 狀態機（`ACQUIRE` / `TRACKING` / `TARGET_OUT_OF_VIEW` / `SWITCH` / `LOST` / `REACQUIRE` 與 `RelockConfig` `NEEDS_CONFIRM` / `confirm()`）輸出與直接呼叫凍結 `Tracker` **100% 位元一致**。

---

## 3. 口試／防禦後安全切換路徑（Opt-in Cutover）

本模組可於防禦結束、解除 LIVE 檔案鎖定後分階段接入，不影響 8785 展示 pin（`docs/operations/DEMO_8785_PIN.md`）：

1. **階段 1（`server.py` Opt-in，預設維持 `"red"`）**：
   - 在 `State._new_tracker` 改以 `ColorDecoupledTrackerAdapter(Tracker(...), spec=parse_target_color_spec(color_spec))` 包裝。
   - 新增可選 CLI / 請求參數（例如 `--target-color-spec`，預設 `None` → `TargetColorSpec.default_red()`），未傳入時行為與現行 8791 完全一致。
2. **階段 2（候選與診斷解耦）**：
   - `candidates.group_candidates` 與 `server._diagnose_detections` 改呼叫 `spec.matches(det)`，取代硬編碼 `color in ("red", "blue")` 與 `det.get("color") != color`。
   - `server._infer_tracking` 第 309 行改依 `spec` 與 `decider` 能力決定，不再硬寫 `self.selection.color == "red"`。
3. **階段 3（`tracker.py` 原生接入，選用）**：
   - 待 Re-ID 或多色線穩定後，可讓 `Tracker` 直接接受 `TargetColorSpec` 並移除顏色橋接步驟；既有單元測試仍可直接驗證等價性。
4. **回退方式**：
   - 只要保持 `spec=TargetColorSpec.default_red()` 或移除 adapter 包裝，即可即時回到既有 LIVE B1 行為，無需資料遷移。

---

## 4. 驗證紀錄

執行指令（於 scratchpad clone 內，使用專案 `.venv`，不改動既有檔案）：

```bash
PYTHONPATH=src /Users/polalabear/amidst/.venv/bin/python -m pytest tests/live_mode/test_target_spec.py -q
git diff --check
```

驗證涵蓋：
- 預設 `"red"` 與凍結 `Tracker(target_color="red")` 多 tick 狀態機及 `RelockConfig` 100% 位元一致。
- 非紅單色（`"blue"`、`"green"`）、多色白名單（`{"red", "blue"}`）、無色／不限色（`any_color=True`）與 `min_color_ratio` 門檻。
- 無效／空／歧義規格安全拋錯與正規化。
- 輸入 `dets_by_cam` 與 `candidate` 字典零突變。
- 凍結檔案（`tracker.py`、`color.py`、`server.py` 等）零修改。
