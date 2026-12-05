# 追蹤架構調整提案（可預登設計草案）與 LIVE 8791 支線解耦盤點（2026-12-05）

- 對應決策與議題：D515 補記、[#845](https://github.com/Polalalabear/amidst/issues/845)、[#897](https://github.com/Polalalabear/amidst/issues/897)、[#589](https://github.com/Polalalabear/amidst/issues/589)、[#676](https://github.com/Polalalabear/amidst/issues/676)、[#675](https://github.com/Polalalabear/amidst/issues/675)、[#566](https://github.com/Polalalabear/amidst/issues/566)、[#672](https://github.com/Polalalabear/amidst/issues/672)
- 範圍與安全保證：**純設計與唯讀盤點文件**；不動 `~/amidst`（8785 Demo pin `a4888754` 零影響）、**不動 Phase 1 舊資料與模組**、新增付費 **0 USD**。

---

## 一、追蹤架構調整提案（對應 D515 補記，可直接拆立預登）

整合 `#906`（證據通道掃描＋`τ=0.2` K 集）、`#910`（Agent × Re-ID 消融）、`#911`（帕累托前緣＋Mac M3 延遲實測）、`#912`（N6 S3 介入時機）與 `#885`（失聯分解）的最新實證，將 [TRACKING_ARCHITECTURE.md](../specs/TRACKING_ARCHITECTURE.md) 拆成四個**可獨立消融、低風險、與 8785 展示完全解耦**的工程迭代：

| 迭代 | 針對之實測瓶頸 | 具體工程設計 | 預估成本與風險 | 驗收門檻（草案） |
|---|---|---|---|---|
| **M1：發問排程升級（`#897` 提案 A）** | 63.0% 失聯（153.2 s）在 1 Hz 發問間隙；排隊時 `N3-queue` 跌至 44.62% | 依已凍結預登（SHA `c5b6b0bc…`，須確認原檔或由 Claude 重凍）：同色接近時預取＋依「能否改變顯示排序（VoI）」排程＋積壓 >10 s 不送；改採 **Tracklet 層級單次詢問** 取代每秒重複問 | $0（離線重播）；不動 8785 | 在相同或更少呼叫數下，`N3-queue` 跟對率提升 ≥ +1.0 pp 且不增錯人＋盲區誤鎖 |
| **M2：3D 數位孿生軟先驗接入 N1** | Stage 0 顯示 B1 跨 ≥2 跳錯鏡 29.4 s、S1 逐步超速 50.0%；數位孿生幾何尚未進入推論 | 依 D456`(b1)` 授權：將鏡頭連通圖＋最大步行速度（2.5 m/s）軟權重（保留小機率退路，不硬排除）接入 N1 轉移模型；補入靜態可視區 $V_c(x)$ 校準負證據 | $0（離線重播）；不動 8785 | 錯鏡秒與盲區誤鎖下降、無因先驗誤殺真實目標（負對數似然不惡化） |
| **M3：單鏡低分保留（ByteTrack）＋ 本機 Re-ID 微調** | 偵測漏框佔失聯 8.8%（21.4 s）；零樣本 OSNet 單點 AUC 僅 0.625；N6a 胸章受灰褲干擾 | ① 單鏡內改接 ByteTrack 保留低分框（0.1–0.3）延續 tracklet；② 修正 N6a 胸章 ROI 僅看上半身胸口；③ 用非評估劇本的合成多視角資料微調輕量 Re-ID（OSNet／CLIP-ReID） | $0（Colab GPU／本機 CPU）；嚴格隔離評估外觀與劇本 | 單點 AUC(T vs A/B) ≥ 0.80；Mac 端到端延遲維持 < 250 ms/3 候選 |
| **M4：獨立未見過測試集 ＋ 雙管線整合** | 同批 28 段反覆使用（過擬合風險）；N3-L `τ=0.2` 需跨場景驗證 | ① 凍結 8–12 段全新未見過劇本＋可控擾動（10% 漏檢、±0.5 m 投影雜訊）；② 8785 錄影回查介面依 D456 並列「當下所知（濾波）」與「事後最佳（固定延遲平滑）」 | $0（規則／本機 Re-ID）或極低付費（提案 B 較快 VLM，先 dry-run 經 ApiGuard） | 獨立新場景下 N3-L (`τ=0.2–0.3`) 通過 C1–C5 且錯人＋盲區誤鎖顯著低於 B1 |

> **備註（為何不重跑 Qwen2.5-VL-7B／Laya Vega 0.8B 進 N3）**：E8b 已證實兩者單點選人分別為 46/119（`p=0.298`）與 119/119 全棄答，且 `#906` 掃描證明 AUC ≤ 0.7 在 N3 必然失敗；付費額度應留給 **M4 的提案 B（較快新一代雲端 VLM，目標將 p50 由 8.1 s 壓至 < 2 s）**。

---

## 二、LIVE 8791 支線解耦盤點（不動 Phase 1，零影響 8785 Demo）

### 1. 現況與與 8785 Demo 的邊界檢查
- **8785 展示工作台**（`scripts/serve_demo_integration.py` ＋ `frontend/workbench-v2/`）與 **8791 即時引擎**（`src/amidst/live_mode/` ＋ `frontend/live-mode/`）**在行程、埠號與前端資產上已完全分離**；唯一共用處為 `src/amidst/live_mode/tracker.py` 與 `server.py` 的 SHA 被舊 N 系列評估結果鎖定（D514 註明不可直接改動舊檔案以破壞既有重現雜湊）。
- **Phase 1 模組與 `data/` 195 檔**：依使用者指示本階段完全不動。

### 2. LIVE 8791 擱置議題（`#589`、`#676`、`#675`、`#566`、`#672`、`#795`）處置與安全解耦方案

| Issue | 現況與卡點 | 建議解耦與收尾方式（保證不影響 8785 與既有 SHA 鎖） |
|---|---|---|
| `#589`（R2 接線＋ENTRY 驗收） | `#808` 已合併，但 R-4／R-5 未過（D423／D431 延後） | 若未來重啟：新建 `src/amidst/live_mode/tracker_v2.py` 承接 N1/N3-L 濾波器，**不修改被 SHA 鎖定的 `tracker.py`**；口試前維持 `deferred` |
| `#676`（藍衣 23.5 s 失聯）與 `#672`（追其他目標） | 等 `#589`；`advisor.py:229`／`scheduler.py:94` 仍寫死 `color == "red"` | 屬單一常數解耦（改讀 session `target_color`），可在獨立新 PR 修改 `advisor_v2` 或於口試後解鎖 `#589` 時一併處理 |
| `#675`（LIVE 預設啟動 Agent） | `#703` 已合併，依 D414／D423 預設關閉 | **維持預設關閉（符合 D340 與研究二結論）**，建議口試後直接轉為「以設定檔 opt-in，不預設開啟」並結案 |
| `#566`（LIVE A/B 雙畫面） | `#809` 已合併，實機 PARTIAL（MISPICK） | 保留為研究原型展示；不影響 8785 錄製展示 |
| `#795`（`Projector.ground` 跨平台浮點） | 設計 `#796` 已合併，實作延後（D422） | 僅跨 Linux/Windows 浮點對齊需求，macOS 展示不受影響，口試後實作 |

### 3. 保證 8785 Demo 正常運作的停工／更新 SOP
1. **開發期間**：一切修改在獨立 scratchpad clone（`origin/main`）進行，絕不碰 `~/amidst` 與 `local/demo-pin.json`（pin `a4888754`）。
2. **合併後換 pin 前（例如要啟用 `#909` PR `#919` 時間軸修復）**：必先經使用者明確同意，在獨立工作目錄跑過 `scripts/demo_gate.py` 25 項全 PASS，再依 `docs/operations/DEMO_8785_PIN.md` 單一步驟切換 pin（保留舊 pin 備份可秒回滾）。
