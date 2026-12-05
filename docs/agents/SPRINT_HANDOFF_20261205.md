# 兩天口試衝刺交接與暫緩項目清單（2026-12-05，供 Claude 審查）

- 對應 Issue：[#913](https://github.com/Polalalabear/amidst/issues/913)、[#93](https://github.com/Polalalabear/amidst/issues/93)（D517）
- 撰寫者：Antigravity（搭配 Codex CLI `gpt-6.2-sol` 平行實作，Claude 暫不可用期間代為推進，**所有交付均以 PR 提交至 `main`，未自行合併，供 Claude 明日審查與使用者決定**）
- 基準快照：`main` @ `ecf6caf1`（`#908` 合併後）；8785 Demo pin 維持 `a4888754`（`~/amidst` 未動）。
- 付費帳本：`local/evidence/api-usage/usage.jsonl`（目前累計約 USD 53.43，上限 90 USD；本衝刺核心實驗皆為 **0 USD**）。

---

## 1. 本輪兩天衝刺執行項目與對應 Issue／PR

| 項目 | Issue | PR / 分支 | 狀態 | 備註 |
|---|---|---|---|---|
| **#884 證據通道掃描 D515 收尾** | `#884` | PR `#906` (`439317a5`) | **CI 6/6 全綠，待審查合併** | 救回本機 clone `2f6b8fa4` 未提交的 D515 修正與 `cells_tau0.2.json`（45 格 K 集：7 格過 B1 判準、6 格安全可行，S 組 69.59% → 79.58%），35 項測試全過 |
| **實驗 D：N6 S3 歧義介入 2×4 矩陣** | `#912` | PR `#914` (`fd42ff6b`) | **已開 PR，待 CI 與審查** | 0 USD、8 項測試全過、決定性通過；證實 S3 壓低盲區誤鎖但改善集中於 3–4/16 家族 |
| **實驗 A＋E：Agent × Re-ID 消融與分解** | `#910` | `codex/feat-tracker-ablation-ae` | 執行重播中（即將開 PR） | 補齊 A1（N1+Re-ID 無雲端）與 867 次雲端覆寫分解（0 USD） |
| **實驗 B＋C：N3-L 帕累托與 Re-ID 延遲** | `#911` | `codex/feat-tracker-pareto-reid-lat` | 執行重播中（即將開 PR） | 掃描 N3-L `τ` 帕累托曲線＋Mac 本機 OSNet-AIN 實測延遲重播（0 USD） |
| **口試 Q&A 與衝刺交接文件** | `#913` | 本 PR (`docs/sprint-handoff-qa-20261205`) | **已開 PR，待審查** | 含 `ORAL_DEFENSE_QA_20261205.md`（教授高頻 Q&A 標準答覆）與本交接檔 |
| **N 系列報告 v1.1 與索引同步** | `#888` | 待上述實驗 PR 完成後開立 | 排程中 | 同步 `#903`、`#906`、`#910`、`#911`、`#912` 並更正 `overview.tex` 瓶頸措辭 |
| **新版口試簡報（22–23 頁＋A1–A10 附錄）** | `#907` | 待上述數據定稿後開 PR | 排程中 | 從最新 `origin/main` 移植 `claude/feat-slides-v2`（`b7d2655a`）精簡改版並修正頁碼 |

---

## 2. 明確移出兩天衝刺的項目（供 Claude 審查並判斷後續排程）

以下原屬 Claude 或專案待辦的工作，因與「兩天內完成 15 分鐘口試簡報＋關鍵診斷證據」無直接依賴，**本輪明確移出衝刺範圍，保留原狀態與素材不刪除**，請 Claude 明日審查確認後續處理方式：

1. **`#897` 提案 A（預取與價值導向發問，預登已凍結 `c5b6b0bc…`）**：
   - 原因：屬追蹤架構／發問排程實作，工作量較大；口試簡報先以「針對 63% 發問間隙失聯的已預登下一步」呈現，口試後再實作。
2. **D515 補記之「追蹤架構調整提案」**（盲區多假設＋鄰接／步行時間軟先驗、鏡頭連通預測、偵測漏框維持）：
   - 原因：需完整設計與新預登；口試簡報已納入 Related Work 與未來工作路線圖（含 ByteTrack／BoT-SORT、Tracklet Min-Cost Flow、固定延遲平滑、合成微調 Re-ID）。
3. **LIVE 8791 支線**（`#589`、`#676`、`#675`、`#566`、`#672`、`#795`）：
   - 原因：依 D423／D431 早已延後，本輪維持不動。
4. **E8 GPT Part 1 正式付費實跑（`#781`）與 8CAM B-05／r005（`#762`）**：
   - 原因：依 D411／D423 延後，本輪不動。
5. **`#909` 工作台時間軸盲區顯示 Bug** 與 **`#870`／PR `#871` 海報標籤**：
   - 原因：簡報已改用情境一致截圖；`#909` 視兩天內剩餘時間或口試後修復；`#871` 維持由使用者決定合併。
6. **Phase 1 舊資料（`data/` 195 檔）與文件目錄二次結構整理**：
   - 觀察：`#908` 已刪 524 檔，但目前仍有三處結構分散（`docs/evaluation/TRACKER_*.md` 與 `report/tracker/data/` 跨樹分離、`docs/operations/recorded-demo/` 與 `docs/engineering/recorded-demo/` 重複目錄、`report/` 下數據微重複）。建議**口試後**再決定是否做小幅解耦收斂，兩天衝刺期間不搬動受 SHA 鎖定之檔案。

---

## 3. Claude 本機殘留 clone 備忘

- `claude/feat-slides-v2`（`/private/tmp/claude-501/-Users-polalabear-amidst/9f65b2c2-.../scratchpad/clone`）：有 9 個未 push commit（`b7d2655a`），因分岔於 `#908` 之前，請勿直接推送該舊分支；本輪 `#907` 新 PR 會從最新 `origin/main` 重建分支並只帶入 `report/slides/`。
- `claude/feat-tracker-evidence-sweep`（`2f6b8fa4-...`）：未提交的 D515 修正與 `cells_tau0.2.json` 已全數救回並推送至 PR `#906`（`439317a5`，CI 全綠），合併後該 clone 可安全刪除。
