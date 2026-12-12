# 追蹤架構調整提案（可預登設計草案）與 LIVE 8791 支線解耦盤點（2026-12-05）

- 對應決策與議題：D515 補記、[#845](https://github.com/Polalalabear/amidst/issues/845)、[#897](https://github.com/Polalalabear/amidst/issues/897)、[#589](https://github.com/Polalalabear/amidst/issues/589)、[#676](https://github.com/Polalalabear/amidst/issues/676)、[#675](https://github.com/Polalalabear/amidst/issues/675)、[#566](https://github.com/Polalalabear/amidst/issues/566)、[#672](https://github.com/Polalalabear/amidst/issues/672)
- 範圍：純設計與唯讀盤點，記錄 12 月 5 日的草案。12 月 6 日只勘誤研究來源及展示入口，新增付費 0 USD。

---

## 一、追蹤架構調整提案（對應 D515 補記，可直接拆立預登）

以下草案以 `#906`（證據通道掃描＋`τ=0.2` K 集）、`#910`（Agent × Re-ID 消融）、`#911`（帕累托前緣＋Mac M3 延遲實測）、`#912`（N6 S3 介入時機）與 `#885`（失聯分解）作為設計依據，對應 [TRACKING_ARCHITECTURE.md](../specs/TRACKING_ARCHITECTURE.md) 的四個候選迭代。

| 迭代 | 針對之實測瓶頸 | 具體工程設計 | 預估成本與風險 | 驗收門檻（草案） |
|---|---|---|---|---|
| **M1：發問排程升級（`#897` 提案 A）** | 63.0% 失聯（153.2 s）在 1 Hz 發問間隙；排隊時 `N3-queue` 為 44.62% | 同色接近時預取、依能否改變顯示排序排程、積壓超過 10 秒暫不送。Tracklet 單次詢問已有獨立實驗。 [#932](https://github.com/Polalalabear/amidst/pull/932) | $0（離線重播） | 以 #897 D493 凍結預登為準。E6 要分別比較 `N3-S` 與 `N3-thin-S` 五種子的平均。 |
| **M2：3D 數位孿生軟先驗接入 N1** | Stage 0 顯示 Baseline 跨 ≥2 跳錯鏡 29.4 s、S1 逐步超速 50.0%；數位孿生幾何尚未進入推論 | 依 D456`(b1)` 授權：將鏡頭連通圖＋最大步行速度（2.5 m/s）軟權重（保留小機率退路，不硬排除）接入 N1 轉移模型；補入靜態可視區 $V_c(x)$ 校準負證據 | $0（離線重播）；不動 8785 | 錯鏡秒與盲區誤鎖下降、無因先驗誤殺真實目標（負對數似然不惡化） |
| **M3：單鏡低分保留（ByteTrack）＋ 本機 Re-ID 微調** | 偵測漏框佔失聯 8.8%（21.4 s）；零樣本 OSNet 單點 AUC 僅 0.625；N6a 胸章受灰褲干擾 | ① 單鏡內改接 ByteTrack 保留低分框（0.1–0.3）延續 tracklet；② 修正 N6a 胸章 ROI 僅看上半身胸口；③ 用非評估劇本的合成多視角資料微調輕量 Re-ID（OSNet／CLIP-ReID） | $0（Colab GPU／本機 CPU）；嚴格隔離評估外觀與劇本 | 單點 AUC(T vs A/B) ≥ 0.80；Mac 端到端延遲維持 < 250 ms/3 候選 |
| **M4：獨立未見過測試集 ＋ 雙管線整合** | 同批 28 段反覆使用（過擬合風險）；N3-L `τ=0.2` 需跨場景驗證 | ① 凍結 8–12 段全新未見過劇本＋可控擾動（10% 漏檢、±0.5 m 投影雜訊）；② 8785 錄影回查介面依 D456 並列「當下所知（濾波）」與「事後最佳（固定延遲平滑）」 | $0（規則／本機 Re-ID）或極低付費（提案 B 較快 VLM，先 dry-run 經 ApiGuard） | 獨立新場景下 N3-L (`τ=0.2–0.3`) 通過 C1–C5 且錯人＋盲區誤鎖顯著低於 Baseline |

**M1 凍結來源。** D493 記錄定稿 SHA-256 `c5b6b0bcb937cb78c5de1efec622bb518897792d6403d55f700c5b28938ef9ea`。本輪僅核到凍結收據，原檔仍待原負責人提供。實作前依 D493 驗證原檔與 §10 雜湊。 [D493 凍結收據](https://github.com/Polalalabear/amidst/issues/897#issuecomment-7314551887)

**後續證據。** E8b 的 Qwen 46/119 與 Vega 119/119 棄答屬當時的單點選人任務。#906 的低 AUC 觀察來自指定的模擬格點，主組與 `τ=0.2` 補充掃描各有自己的條件。#946 隨後完成兩個開源模型各 1,792 對有效回答（E 1,403／K 389）與同批 28 段的離線重播。#929 已做胸章 ROI 與 DT 軟先驗消融，#932 已做單鏡 Tracklet 去重及低分框盤點，對應 M2、M3 的實驗部分。M4 的新場景、雙管線與原雲端回覆延遲目標（p50 由 8.1 秒降至低於 2 秒）仍屬草案。 [#906](https://github.com/Polalalabear/amidst/pull/906) · [#946](https://github.com/Polalalabear/amidst/pull/946) · [#929](https://github.com/Polalalabear/amidst/pull/929) · [#932](https://github.com/Polalalabear/amidst/pull/932)

---

## 二、LIVE 8791 支線解耦盤點（不動 Phase 1，零影響 8785 Demo）

### 1. 現況與與 8785 Demo 的邊界檢查
- **8785 展示工作台**（`scripts/serve_demo_integration.py` ＋ `frontend/workbench-v2/`）與 **8791 即時引擎**（`src/amidst/live_mode/` ＋ `frontend/live-mode/`）使用各自的行程、埠號與前端入口。舊 N 系列評估另綁定 `src/amidst/live_mode/tracker.py` 與 `server.py` 的 SHA，依 D514 保留原重現雜湊。
- **Phase 1 模組與 `data/` 195 檔**：依使用者指示本階段完全不動。

### 2. LIVE 8791 擱置議題（`#589`、`#676`、`#675`、`#566`、`#672`、`#795`）處置與安全解耦方案

| Issue | 現況與卡點 | 建議解耦與收尾方式（保證不影響 8785 與既有 SHA 鎖） |
|---|---|---|
| `#589`（R2 接線＋ENTRY 驗收） | `#808` 已合併，但 R-4／R-5 未過（D423／D431 延後） | 若未來重啟：新建 `src/amidst/live_mode/tracker_v2.py` 承接 N1/N3-L 濾波器，**不修改被 SHA 鎖定的 `tracker.py`**；口試前維持 `deferred` |
| `#676`（藍衣 23.5 s 失聯）與 `#672`（追其他目標） | 等 `#589`；現行程式有固定紅衣條件 | #931 已交獨立 `TargetColorSpec` 模組及單元測試。8791 接線、非紅衣實機和原失聯事件驗收仍待原門禁。 [#931](https://github.com/Polalalabear/amidst/pull/931) |
| `#675`（LIVE 預設啟動 Agent） | `#703` 已合併，依 D414／D423 預設關閉 | **維持預設關閉（符合 D340 與研究二結論）**，建議口試後直接轉為「以設定檔 opt-in，不預設開啟」並結案 |
| `#566`（LIVE A/B 雙畫面） | `#809` 已合併，實機 PARTIAL（MISPICK） | 保留為研究原型展示；不影響 8785 錄製展示 |
| `#795`（`Projector.ground` 跨平台浮點） | 設計 `#796` 已合併，實作延後（D422） | 僅跨 Linux/Windows 浮點對齊需求，macOS 展示不受影響，口試後實作 |

### 3. 8785 Demo 更新入口

開發使用獨立 scratchpad clone。換版以候選提交的 gate 清單、使用者核准和權威 pin 文件為準。D518 的切換前隔離 gate 為 24/24，正式啟用後無頭瀏覽器冒煙為 21/21；各收據可查受測版本。 [權威 pin 與流程](https://github.com/Polalalabear/amidst/blob/main/docs/operations/DEMO_8785_PIN.md) · [D518 權威記錄](https://github.com/Polalalabear/amidst/blob/c9516b217f3bf5b69c91f9de2653434d69117b72/docs/operations/DEMO_8785_PIN.md) · [隔離驗收 #990](https://github.com/Polalalabear/amidst/issues/990) · [正式收據 #991](https://github.com/Polalalabear/amidst/issues/991)
