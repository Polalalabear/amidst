# 協調者交接 2026-11-30b（第二次）

> 寫入者：Claude Sonnet 5.5 / low（協調者派出的子 session），依協調對話 2026-11-30 第二次交接（前任 context 78%，D420）。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D458**。決策記在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言，更新紀錄追加到 #674。
> 快照時點：2026-11-30 約 13:00（+0800）。`main` @ `12dac8fa`（#855）；8785 pin `f382d9ba`（D454）。**不要動 8785、`~/amidst` 與 `local/demo-pin.json`。**
> 上一份：[`COORDINATOR_HANDOFF_20261130.md`](COORDINATOR_HANDOFF_20261130.md)（#839，快照 `c0377ace`）。PR／SHA／issue 狀態以寫入時 `gh` 查到的為準；和派工內容不同的地方列在 §5。

## 0. 先讀
1. 本文件。
2. #93 本文與留言 D446–D457。
3. `docs/specs/TRACKING_ARCHITECTURE.md`（追蹤架構核心文件，含 §11 的 D456 決定與 §12 第 0 階段對照）。
4. CLAUDE.md「Codex through the codex CLI」（D446）。D450 起，使用者說 Neon 能用之前，**審查與輔助一律用 Codex CLI**。

## 1. 本輪已完成（已在 main）

| 合併 | merge SHA | 內容 | 決策 |
|---|---|---|---|
| #839 | `55c8b825` | 上一份交接文件 | — |
| #841 | `e2a69d98` | Claude 直接調用 Codex CLI 的規則 | D446 |
| #842 | `9d9e49dd` | 圖 12、海報、簡報、論文改述：本機看圖模型每秒選框不如規則（Vega 跟對率 20.0%、Qwen2.5-VL 7B 38.3%（1 Hz 離線評分、假設答案即時送達）、規則 65.8%）；OpenAI 單次選人 102/119，能否勝過規則未驗證 | D448 |
| #844 | `508507f8` | `local/` 永久刪除約 5.0 GiB，紀錄 `docs/index/LOCAL_DELETION_RECORD_20261130.md` | D448 |
| #848 | `a077ba72` | `report/` 說明檔與資料表同步 E8b | D452 |
| #850 | `f382d9ba` | `scripts/demo_gate.py`＋`configs/demo_gate_v1.json`、單一 pin 文件 `docs/operations/DEMO_8785_PIN.md`；非阻擋後續列在 PR 描述 | D453 |
| #851 | `02433ea1` | `docs/specs/TRACKING_ARCHITECTURE.md`＋`docs/evaluation/TRACKING_ARCHITECTURE_REUSE_MAP_20261130.md` | — |
| #846 | `b98434e6` | 第 0 階段（協調者 Opus 裁定 APPROVE） | D451 |
| #852 | `09a66ae2` | pin 紀錄、舊換 pin 操作文件封存 | D453、D454 |
| #853 | `4e8be7fe` | report/ E8b 補進資料表、4 處準確性更正（結論與數字不變，海報未改）、刪除紀錄更正、PROGRESS 補列 | D455 |
| #855 | `12dac8fa` | 當日合併後文件內容同步、D456 寫入追蹤架構、`LOCAL_DELETION_RECORD` §3.5 更正二、三筆權威收據 | D457 |

- **第 0 階段結果**（探索性，28 段）：完美 oracle 讓錯人秒降 70.7%（130.2→38.2 s）；錯鏡 84.4 s 中「不可達＋速度不可能」2.6%（S1 敏感度 50.0%，與主判定相反，已如實寫出）；同鏡頭錯人秒中同色混淆 97.8%；盲區誤鎖秒 92.3% 鎖在 A／B。E3 GT 用重建檔 `local/evidence/e3-gt-rebuilt-20261130/`（`MANIFEST.json` SHA-256 `95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e`，原檔在 D448 刪除，結果標 `gt_pinned_to_e8_r1: false`）。
- **決策摘要**：D446 Codex CLI；D449 允許停 8785 換 pin；D450 關閉 #727、#732、#765、#780；D451 第 0 階段；D452 report 同步 E8b；D453 保留 pin、清舊文件；D454 換 pin；D455 報告更正；D456 錄製 demo 可用事後最佳（UI 並列當下所知，即時模式只用濾波）、靜態幾何當軟先驗（實體可通行仍 UNKNOWN）、下一步 N6＋N5、re-ID 只作評估組；D457 文件同步。D448 在 #93 有兩則（圖表改述、本機刪除）。
- **關閉的 issue**：#734、#727、#732、#765、#780、#847、#849、#854（#803 更早關閉）。
- **已刪分支**（`git ls-remote` 查無）：`claude/feat-report-sync`、`claude/feat-demo-pin-tidy`、`claude/feat-tracker-first-design`、`claude/feat-tracker-first-principles`、`claude/docs-handoff-20261130`。上一份交接列的 39 個已合併分支也已不在遠端清單。
- **保留分支**：`claude/feat-e4`、`claude/feat-e8`、`claude/docs-handoff-20261124`、`claude/docs-handoff-20261128b`、`mainline/q1q5`、五個 `archive/*`。
- **資料包**：最新 `~/Downloads/amidst/amidst_資料包_20261130d/`＋zip（SHA-256 `4a5978a0ed3dc20d9f00ef3dd1f7564f22ce861d72c67329ae5bdcbf096503c3`，記於 D455）；`…20261130`、`…b`、`…c` 舊版保留。

## 2. 所有工作（依類型）

### 2.1 即時模式（LIVE 8791）
本輪**無變化**，全部延後（D423）。寫入時 8791 有一個 11-23 起的伺服器在監聽（工作目錄 `local/runtime/live-main`），本輪沒有動它。

| 項目 | 預計產出 | 進度 | 卡點（卡誰、等什麼） |
|---|---|---|---|
| #589 R2 重新取得（Codex） | R-4／R-5 驗收通過 | #808 `3b863421` 已合併 | R-4／R-5 未過；延後 |
| #676 藍衣目標失聯（Codex） | 原事件歸因 | #690、#703、#790 已合併 | 23.5 s 事件 UNKNOWN，等 #589 |
| #675 開放 Agent 決策（Codex） | 8791 advisor＋ApiGuard 預設啟動 | #703 已合併 | 依 D414／D423 延後 |
| #566 A/B 雙畫面（Codex） | 實機一局通過 | #809 `59078c79` 已合併 | R-4 未過，實機 PARTIAL（MISPICK） |
| #672 追其他目標（Neon，探索性） | 可行性評估 | 未開始 | 等 #676 |
| #795 `Projector.ground` 跨平台浮點（Codex） | 實作 | 設計 #796 `5e4c7a10` 已合併 | deferred（D422） |

### 2.2 WP5 與 Agent 決策（含追蹤架構）
| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| #845 N6 外觀＋N5 兩兩比較（D456 先做）；子 session `n6-n5-appearance` | N6 屬性與預訓練 OSNet-AIN re-ID 評估組（不進 demo）、N5 信心校準與閉迴路判準 | 分支 `claude/feat-tracker-n6-n5` @ `8a87b8fc`（尚無 PR）；預登 `c0209e39`（早於任何分數）。14 段 E3 影格已用凍結 `record.mjs` 無頭重產，**28／28 段通過、0 段排除**（重產 14 段與 E6 12 段 `ACCEPT_EXACT`，E3-C1／C2 `ACCEPT_HSV`）；LOCAL `local/evidence/e3-frames-rebuilt-20261130/`（37,894 檔、195,689,556 B，`MANIFEST.json` SHA-256 `906a0ed1bba30dc2623dbf38169dbf3acba76effaeb4e9b0c73bf55ae5db2938`）。該 session 回報分數計算在背景執行，之後做評估、決定性比對、結果節、Draft PR、Codex 審查 | 等它跑完回報。涉及 GT 與推論輸入：Codex APPROVE 後**由協調者以 Opus 裁定**才合併 |
| N1（骨架）／N3、平滑與軟先驗、孿生 v0 | 追蹤架構後續步驟 | 仍是提案 | 排在 N6＋N5 之後；驗證場景等 N1 有結果再渲染（D451）；硬性幾何排除沒有授權（D456） |
| E8 GPT 正式實跑 #781（Codex） | L0–L4 GPT 組 | 實作 #788 `578b3f8e` 已合併 | 延後（D423） |
| 看圖選人接回追蹤 | 新實驗設計（若要做） | 未開始 | E8b 只證明單點選人可行（OpenAI 102/119，p95 約 5 s 級）；要做須先開 issue、預先登記並決定「何時採用」 |
| 文字 laya B／C | laya B／C 組結果 | 實作保留在 `claude/feat-e8`；#780 已關閉（D450） | 延後（D423），等使用者重啟；重啟條件見 #780 關閉留言 |
| 116 點 A/B | 116 個決策點的 A/B 結果 | 未完成；#780 已關閉（D450） | 同上 |
| Qwen 重跑 | Qwen 組重跑結果 | 未完成；#780 已關閉（D450） | 同上 |

### 2.3 研究紀錄與報告
| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| FEAT-REPORT #734 | 海報、簡報、論文、資料包 | **已關閉（完成）**，最後合併 #853 | 論文封面與誌謝自填欄位由使用者填 |
| 報告待處理（D455、D457 記錄） | 視使用者決定 | 論文 docx／LaTeX／PDF 附錄的 LOCAL 證據表仍是 D448 前文字；海報一句 E5「過期」措辭未改；E8b 原始輸出與評分檔本機已刪（剩雜湊與帳本封存副本） | 主交付物，下次重產時同步 |
| #855 沒改的不一致 | — | 結果與分析文件裡的 LOCAL 路徑與「可重建」字樣未逐份附註；`AGENTS.md` 仍寫合併要對話同意（D305 已改） | 未派工；清單在 PR #855 描述 |
| #479 報告素材（常駐，claude／neon） | 持續追加報告素材 | 開啟中 | 論文附錄 LOCAL 證據表等下次重產時同步 |
| #674 更新紀錄（常駐） | 每項更新追加一則 | 持續追加 | 無 |

### 2.4 8785 demo
| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| pin 整理與換 pin（#849、#847） | gate 腳本化、單一文件、pin 到新 main | **完成**：pin `f382d9ba`（授權 D449，D454），gate `local/evidence/gate-pin-20261130-f382d9ba/RESULT.txt`（SHA-256 `77c91874c30f34fae2e46e7affbdfb3ed50e7b6efe62a2b7771608897258ab52`，全 PASS，付費 0） | 換 pin 後 AC1–AC8 人工走查未做 |
| #735 FEAT-LIVE-FINISH（Codex） | 紅衣 B1 完整操作流程 | #826、#828 已合併且在 pin 內 | 藍衣（#676／#589）、Agent 預設啟動（#675）延後 |
| #762 B-05／r005 8CAM（Codex） | 8CAM run 兩個＋核准來源 | 未開始 | deferred（D411）；新素材與換 pin 要使用者核准 |

- 8785 目前在 `pin-tidy-847` session 的終端機分頁前景執行（D454）。**不要封存或刪除該 session**，直到 8785 改由別處啟動。
- 8795／8796 寫入時沒有行程在監聽。

### 2.5 流程與整理
| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| #854 當日合併後文件同步 | 文件內文與程式、結果一致 | **完成**：#855 已合併 `12dac8fa`，#854 於 2026-11-30T04:56:07Z 關閉，#93 本文已列在「最近結束」 | 無 |
| #856 本交接文件 | 本文件＋AGENTS.md／CLAUDE.md 指向（第二階段，含權威收據） | 進行中：兩處指向與收據在 PR #857 | 等 Codex 複審、CI 與協調者合併 |
| #93 本文 | 工作清單 | #845 列仍寫「14 段影格重產與驗收中」，實際已通過（見 §2.2） | 下次更新時改 |
| 重現包 #733／#728／#740 | Linux／macOS clone＋雲端下載可重現、`local/` 盤點 | #738 `a90a7884` 已合併 | deferred（D407／D423）；#93 寫 #728 定稿等 #732，但 #732 已關閉（D450），新的依賴待確認 |
| 更新測試文件 | 更新後的測試文件（範圍 UNKNOWN） | waiting | 使用者確認整體無誤後的第一件事 |
| 磁碟 | ≥ 9 GiB | 寫入時可用約 11 GiB | 無 |

### 2.6 Codex 與 Neon 的任務
| 代理 | 任務 | 狀態／卡點 |
|---|---|---|
| Codex（使用者轉貼） | #735、#762、#781、#589、#676、#675、#566、#795 | 見 §2.1、§2.2、§2.4；寫入時沒有開啟中的 Codex PR |
| Codex CLI（D446、D450） | 審查與輔助 | 目前的審查者；唯讀審查可在 `~/amidst` 跑，寫檔只在 scratchpad clone；沒有網路，結果由 Claude 貼 GitHub（署名「Codex／CLI」） |
| Neon（agy） | #672、#733 | D450 起暫不派審查與輔助，直到使用者說能用 |

## 3. 子 session
| name | 狀態（寫入時） | 處置 |
|---|---|---|
| `n6-n5-appearance` | 閒置，分數計算在背景 | 等回報；Opus 裁定後合併 |
| `docs-sync-1130` | 工作完成（#855 合併、#854 關閉） | 可封存，封存前問使用者 |
| `pin-tidy-847` | 完成（#850、#852） | **不可封存或刪除**（持有 8785） |
| `report-sync-d448`、`tracker-stage0`、`first-principles-design` | 完成 | 可封存，封存前問使用者 |

## 4. 待使用者（不阻擋）與協調規則
- E3 原始 GT 與 14 段影格有沒有備份（例如 Windows 機）？目前用重建版。
- 換 pin 後的 AC1–AC8 人工走查要不要做。
- E8 r1 原匯出（`$AMIDST_ARTIFACTS/e8-run-20261128-r1/`）與 `local/evidence/cx-e6-717-20261124/` 本機找不到（SHA-256 不適用），也不在 D448 刪除清單；雲端副本 UNKNOWN。
- 規則提醒：子 session 不自行輪詢 CI；協調者收到回報時查一次 `gh pr checks` 再通知合併。`AGENTS.md`、`CLAUDE.md`、`Q1Q5_PROGRESS.md` 等受保護檔改動要在 `configs/architecture/authority_pins_v1.json` 追加收據（照 #839／#853／#855）。

## 5. 與派工內容不同之處（照實際狀態寫）
- #855：派工寫 Codex APPROVE head `18d25213`、等收據推上後合併；實際收據已在 `0d3e0d0e` 推上、CI 6/6 通過，並已於 2026-11-30T04:55:41Z 合併為 `12dac8fa`。
- N6／N5：派工寫第二批影格進行中、剩不到 24 段就停；實際 14 段已全部重產並通過（見 §2.2）。
- 派工的決策清單未列 D446、D449、D452，已依 #93 留言補上。
