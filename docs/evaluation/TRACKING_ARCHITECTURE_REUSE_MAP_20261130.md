# 追蹤架構：專案可沿用對照與最小可行路徑（2026-11-30）

- 對照對象：[TRACKING_ARCHITECTURE.md](../specs/TRACKING_ARCHITECTURE.md)（核心設計文件）。下面的「§」未特別註明時指核心文件的章節。
- Issue [#845](https://github.com/Polalalabear/amidst/issues/845)。**這是 2026-11-30 的時點對照**，以 `origin/main` `a077ba72` 的程式碼為準，行號以該版本為準；之後程式改了不回頭維護本文。
- 2026-11-30 同日併入第 0 階段結果（[#846](https://github.com/Polalalabear/amidst/pull/846)，已合併 `b98434e6`；[#854](https://github.com/Polalalabear/amidst/issues/854)）：更新第 23 列、§3 相關各列與 [§5](#5-最小可行路徑)；並反映使用者同日的決定（[D456](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7264968306)）。`a077ba72` 到該合併之間 `src/`、`frontend/` 沒有變動，其他列的行號沿用。
- 本文自己沒有新推論、沒有付費、沒有渲染、沒有跑追蹤或評分；自己唯一的計算是 [§4](#4-靜態幾何可行性檢查) 的靜態幾何檢查。§5 的第 0 階段數字是另一份工作的結果。
- 身分一律 `UNCONFIRMED`；實體可通行 `UNKNOWN`。不改變已交付的 demo、報告與 Demo 以 B1 為預設的決定。

## 1. 方法與判定標準

靜態閱讀程式碼與已提交設定；沒有執行追蹤、推論或評分。判定：

- **可直接用**：現有介面可以當這個元件（或「限制」欄寫明的範圍）使用，最多改設定。
- **需修改**：有相近實作或資料，但要改程式、補資料或取得授權。
- **沒有**：找不到實作這項能力的東西（列出最接近者）。

畫面來源要分清楚：E3／E6／E8 的畫面是瀏覽器 three.js 模擬器用匯出的 Blender 資產渲染的（`scripts/evaluation/e3_cases/record.mjs:1`、`frontend/live-mode/src/world.mjs:12-52`），A4-1／B4-1 基準才是 Blender 渲染。

## 2. 對照表

| # | 元件（核心文件節） | 專案現有（路徑＋`file:line`） | 判定 | 限制或與專案規則的衝突 |
| --- | --- | --- | --- | --- |
| 1 | §0 Q4／Q5 由世界信念讀出 | B1 的狀態是「作用中鏡頭＋單一估計點」`src/amidst/live_mode/tracker.py:76-81`；Q4 候選證據 `src/amidst/q1q5/q4_evidence.py:57`；離線 Q5 `src/amidst/q1q5/q5_controller.py:105` | 沒有 | 沒有任何模組輸出各鏡頭的機率質量。B1 的點位更新只看「紅色偵測的投影點距上一估計在閘門內」`tracker.py:149-161`，換鏡看框高 `tracker.py:171-177`，兩者都不讀圖；E3 的 B1 重播另用圖產生鏡頭排名（`scripts/evaluation/e3_f4_run.py:88`、`:297-302`）。 |
| 2 | §1 可行走地面 navmesh | 靜態幾何 `docs/evaluation/R004_SCENE_GEOMETRY_2D_V1.json:1`（`floors`、`clearance_segments`）；模擬器碰撞 `frontend/live-mode/src/sim.mjs:11-14`；多邊形地圖建構 `src/amidst/blind_hypothesis/floor_map.py:206` | 需修改 | 沒有現成 navmesh 產物；線段緩衝後的分量可算（[§4](#4-靜態幾何可行性檢查)），但不等於可行走面。**`floors`、`clearance_segments` 目前明文不得進入推論**（[§3](#3-和專案規則的衝突)）；檔案狀態 `DESIGN_FEASIBILITY_ONLY_NOT_RUNTIME_AUTHORITY`。`floor_map_from_scene_geometry`（`floor_map.py:145`）吃的是另一種 schema。 |
| 3 | §1 鏡頭地面可視區（扣牆與遮擋） | 牆面裁切多邊形 `src/amidst/q1q5/camera_projection.py:96-115`（牆來源 `:57-59`）；未裁切覆蓋採樣 `src/amidst/q1q5/scene_context.py:85-94`；組裝 `:97-119`；驗證閘門 `:125-145`。可借用：Office 靜態網格射線（腳／腰／頭分層）`scripts/export_floor_visibility.py:171-200`、索引 `src/amidst/geometry/floor_visibility_index.py:83-90` | 需修改 | 未裁切覆蓋在 z=0 採樣（無遮擋）；牆面裁切是二值多邊形、只取 z=0.9 m、2D 視線、人不遮擋、最遠 14 m。閘門只有 r004 的 3／8 台 `VALIDATED`，**`live` 來源 0／8**（`docs/evaluation/F2_WALL_GATE_20261122.json:1`），E3 重播的場景上下文指定 `live`（`e3_f4_run.py:136-137`），因此沒有做牆面裁切。Office 射線腳本屬另一個場景、需要 Blender 網格、有自己的資料契約。 |
| 4 | §1 鏡頭／區域連通圖 | `configs/q1q5/graphs/r004/camera_graph_v3_1.json:1`、`region_graph_v3_1.json:1`；載入 `src/amidst/q1q5/graphs.py:174`、有效權限 `:151-164`；候選產生 `src/amidst/q1q5/candidates.py:71-79`；B1 重播用 v3（`e3_f4_run.py:325`） | 需修改 | 兩張圖 `approval_status` 都是 `DRAFT`。v3_1：7 台（沒有 `CAM_ENTRY`）、22 條有向轉移、`relation` 全 `UNKNOWN`；20 條 `TOPOLOGICAL_ONLY`，2 條（W1↔W2）檔案寫 `APPROVED_WALKABLE` 但是零邊轉移，程式的有效權限是 `UNKNOWN`；候選產生器兩類都排除。區域圖 6 邊 `state` 全 `UNKNOWN`、`TOPOLOGICAL_ONLY`。契約規定 `TOPOLOGICAL_ONLY` 邊不得用於路線、路徑長度或可通行證明（`docs/contracts/Q1_Q2_FIRST_DEMO_V1.md:493`）。 |
| 5 | §1 通行時間分布 | 退路是每跳固定時間窗 `src/amidst/q1q5/physical_prediction.py:174-191`（參數 `:37-47`，標 `PROPOSED`，只供展示推測） | 沒有 | 圖的 `nominal_path_length_m` 全是 `null`，展示推測因此走「每跳 1–8 s」參數，不是分布。契約第一版的 Q5 候選窗不依路徑長度或速度縮窗（`Q1_Q2_FIRST_DEMO_V1.md:1029`）。模擬器速度（走 1.2、跑 2.5 m/s，`sim.mjs:3`）可作設定值來源。 |
| 6 | §2 人物偵測 | RT-DETR R18 轉接器與離線索引 `src/amidst/q1q5/detection_index.py:48`、`:196`；即時版 `src/amidst/live_mode/detector.py:53` | 可直接用 | 凍結偵測可重播：E8 包 `local/evidence/e8-pack-20261128/pack/part2/ticks/`（包的 `MANIFEST.sha256` 檔 SHA-256 `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be`），每 tick 有框、分數、顏色比例與地面點。`part2` 沒有影像，也分不出「已推論且沒有合格框」和「沒有評估」（缺的鏡頭填 `[]`，`scripts/evaluation/build_e8_colab_pack.py:137-139`）；`part1/frames/` 只有決策點附近的影像。偵測器沒有在本場景微調。 |
| 7 | §2 腳點地面投影＋不確定度 | `Projector.ground` `src/amidst/live_mode/tracker.py:48-60`；框底截斷檢查 `scripts/demo_estimate.py:72-74`。可借用：固定平面的雅可比共變異數 `scripts/projection_uncertainty_model.py:273-345` | 需修改 | 現行把框底中心投到 z=0，只回一個點；腳被遮擋時照投（只有 demo 估計檢查出框）。室外地面 `top_z_m` 是 −0.06。共變異數程式屬研究腳本，單位與資料契約不同。矩陣乘法走平台 BLAS，跨平台最後幾位不同（[#795](https://github.com/Polalalabear/amidst/issues/795) 仍開著，`src/` 修法依 D422 延後）。 |
| 8 | §2、§5 外觀量測（向量） | 紅藍比例 `src/amidst/live_mode/color.py:28-49`；上半身 HSV `src/amidst/q1q5/hsv_color.py:48-96`；手工色度描述子（32 維）`src/amidst/research_accuracy/association.py:38-39`；重新取得只准紅藍比例 `src/amidst/live_mode/relock.py:19`、`:40` | 需修改 | 沒有學習式嵌入或屬性（背包、胸章）。手工描述子屬舊研究線，介面綁自己的資料契約。 |
| 9 | §2 鏡頭內短時 tracklet（所有人） | 單一種子、單鏡頭 IoU 串接 `src/amidst/q1q5/linker.py:149-181`；demo 本地軌跡政策 `src/amidst/q1q5/demo_local_tracks.py:10-11`。可借用：逐鏡頭逐時刻的多人指派＋歧義隔離 `src/amidst/research_accuracy/pixel.py:206` | 需修改 | `LocalLinker` 需要核定（或明確開啟的 `DEMO_DEFAULT`）參數集，且只跟被選中的一個人。`pixel.py` 的版本綁舊研究線的 v1 偵測器與資料型別。覆蓋紀錄（§2 第 5 點）在索引層有（`detection_index.py:117-120` 的 `frame_state`），E8 包沒有帶出來。 |
| 10 | §3 多人同時追蹤與互斥 | 同鏡頭互斥＋跨鏡 1.0 m 合併 `src/amidst/live_mode/people.py:48-86`（`SAME_M` `:25`）；貪婪配對 `people.py:92-132` | 需修改 | 貪婪、單一假設；2 s 沒看到就刪除軌跡（盲區無記憶）；不用外觀。LIVE 上游只替紅／藍偵測投影地面點（`tracker.py:89-100`），所以決策器雖收任何有投影的候選，實際只拿得到紅／藍。B1 本身不使用這個模組（Agent 決策器會用，`src/amidst/live_mode/service_decider.py:188-193`；預設關閉的 relock 也引用）。track id 不是身分。 |
| 11 | §4 地面信念分布（線上粒子／多假設） | 最接近：盲區假設 `src/amidst/blind_hypothesis/engine.py:899`；展示用下一鏡頭推測 `src/amidst/q1q5/physical_prediction.py:194` | 沒有 | 盲區假設需要**起點和終點兩端觀測**，是事後補洞，不是線上濾波；排序明言不是機率（`src/amidst/blind_hypothesis/engine.py:60`）；設定只有 Office 場景（`configs/blind_hypothesis_v1.json:1`），呼叫端是 Office demo 後端與 `src/amidst/workbench/`（非現行）。 |
| 12 | §4 運動受 navmesh 約束、盲區擴散 | 格點與測地可達 `src/amidst/blind_hypothesis/engine.py:540`、`:739` | 需修改 | 演算法可借用（不穿牆的格點、前後向可達區），但是模組內部類別、依賴第 2 列的地圖。展示用半徑是「最高速度 × 經過時間」的圓（`scripts/demo_estimate.py:97-105`），前端另做牆面射線裁切。 |
| 13 | §4 負證據 | 修剪重跑 `src/amidst/blind_hypothesis/pruning.py:151`；檢索結果轉負證據 `src/amidst/blind_hypothesis/retrieval_evidence.py:169`；格點遮罩 `src/amidst/blind_hypothesis/engine.py:1295-1313`；鏡頭層級降分 `src/amidst/q1q5/attention_ranking.py:249-256` | 需修改 | 兩種模組**確實存在**。盲區版是硬刪除（侵蝕後的可見區整塊移除），要求 `SOURCE_MESH_RAYCAST` 可見性（`src/amidst/blind_hypothesis/engine.py:61`），r004 沒有這種輸入。排名版看的是覆蓋摘要：最後觀測以來該鏡頭沒有任何人框，且 `coverage_end_us − max(候選窗起點, 最後觀測時刻)` 達到可設定門檻（預設 2 s）時，覆蓋已到窗末就歸零，否則乘降分係數（預設 0.2）；不看可視區。兩者都不是 (1 − P_D) 軟更新。 |
| 14 | §5 本場景 re-ID／屬性模型與標註資料 | 只有明確宣告沒有：`src/amidst/research_accuracy/association.py:144`、`src/amidst/product/appearance.py:139`（`trained_reid` 為 `False`） | 沒有 | 沒有訓練管線或權重。用渲染標籤訓練目前沒有授權（[§3](#3-和專案規則的衝突)）。 |
| 15 | §6 離線全局最佳化（min-cost flow／平滑） | 最接近：舊研究線的指派 `src/amidst/research_accuracy/pixel.py:133`；兩觀測間 Top-K 路徑與通行時間過濾 `src/amidst/graph/engine.py:343-351` | 沒有 | 以 `min_cost_flow`、`network_simplex`、`viterbi`、`kalman`、`particle`、`forward_backward` 等詞搜尋 `src`、`scripts`，沒有全局關聯或平滑器。`networkx` 已是相依套件（`pyproject.toml:11`）。 |
| 16 | §7 Q3 問句解析 | `src/amidst/q1q5/nl_query_parse.py:408`；規則版 `src/amidst/q1q5/q3_rules.py:41` | 可直接用 | API → LOCAL → RULES 只在 `mode='API'` 時成立，預設是 `RULES`（`nl_query_parse.py:408`、`:423`）。詞彙是封閉的；付費路徑經 `GuardedNlClient`。 |
| 17 | §7 Q1 結構化查詢 | `src/amidst/q1q5/q1_search.py:54`；`src/amidst/q1q5/core_query.py:516` | 可直接用 | 查的是偵測索引＋顏色，不是信念；改查信念是擴充。 |
| 18 | §7 Q2 文字描述找初始目標（看圖） | 最接近：句子只解析成紅／藍 `src/amidst/live_mode/track_sentence.py:13-20`；唯一候選自動當種子 `src/amidst/live_mode/server.py:223-231` | 沒有 | 看圖模型現有用法是拿參考裁切圖比對（`src/amidst/q1q5/agent_service.py:91-96`），不是用文字描述在畫面中定位人。 |
| 19 | §7 看圖模型傳輸、場景上下文、付費護欄 | 受控傳輸 `src/amidst/live_mode/service_decider.py:48-76`；場景上下文 `src/amidst/q1q5/scene_context.py:148`；護欄 `src/amidst/q1q5/api_budget.py:173`、`:261`；請求建構 `agent_service.py:114`、`:207` | 可直接用 | 「可直接用」限於受控傳輸、場景上下文與 `ApiGuard`。請求建構器接受注入的 transport 與 JPEG bytes，**本身不驗證影像來源、也不強制 ApiGuard**；`build_body` 允許 `include_scene=False`，帶 `previous_response_id` 的續接請求也不重送場景前綴（`agent_service.py:118`、`:126-130`）。所以沿用它不保證每個決策請求符合 D340，接入條件見 [§3](#3-和專案規則的衝突)。場景上下文含連通圖、覆蓋多邊形、核定等級與 `physical_walkability: UNKNOWN`（`scene_context.py:183`）。 |
| 20 | §7 非同步似然比（不覆寫狀態、可回溯套用） | 回傳的是「選誰」`src/amidst/q1q5/agent_service.py:29-41`、`:207-225`。LIVE：背景執行緒問、答案回來時檢查該人仍連續，才做一次性修正 `service_decider.py:125-133`、`:200-237`。E8 實驗：直接重設追蹤器 `src/amidst/evaluation/e8_handoff.py:93-115` | 需修改 | LIVE 已有非同步、逾時退回與過期檢查；兩條路徑都是覆寫狀態，沒有似然比介面、沒有回溯套用。`evaluation` 套件不可被推論程式依賴。D340 的 Agent 模式讓 Agent 決定；本設計收窄成證據，用到產品模式要改規則文字。 |
| 21 | §8 可追溯 | 影格與觀測 ID `src/amidst/q1q5/detection_index.py:117`、`:178`；決策紀錄 `src/amidst/q1q5/q5_controller.py:420-437`、串接紀錄 `:438-448`；估計的來源欄位 `scripts/demo_estimate.py:103-108`；正規雜湊 `src/amidst/q1q5/store.py:22` | 需修改 | ID、雜湊與紀錄慣例可沿用；沒有「一次信念更新由哪些觀測造成」的紀錄格式。 |
| 22 | §9 基準：B1 控制器與輸出列格式 | `scripts/evaluation/e3_f4_run.py:40-41`（設定）、`:269`（重播）→ `src/amidst/live_mode/server.py:290`（`_infer_tracking`）→ `src/amidst/live_mode/tracker.py:118-178` | 可直接用 | 範圍：**作為凍結基準**。`tracking`（`state`、`active_cam`、`est_xy`、`lost_ticks`、`box`）只是評分輸入的一部分：評分還要對齊的 `tick`、GT a-log、tick 長度與影像尺寸；下一台命中另要 `ranking` 與決策點（`scripts/evaluation/e3_f4_score.py:172-190`）。分布要另存。E8 28 段 B1：跟對率 0.7534、錯人 130.2 s（錯鏡 84.4 s）、失聯 138.4 s、盲區誤鎖 117.2 s（`report/data/group_results.csv:26`）。不改 B1 本體。 |
| 23 | §9 端到端評分器 | `src/amidst/evaluation/e3_scoring.py:101`、`:183`、`:360`；隔離測試 `tests/evaluation/test_e3_scoring.py:157` | 可直接用 | 範圍：**純評分函式**。檔案 SHA-256 `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08`（預登釘選），只在評分端讀 GT；E3 的原始 GT 檔已在 D448 清理時刪除，第 0 階段改用重建檔 `local/evidence/e3-gt-rebuilt-20261130/`（不是 E8 釘選原檔；`SHA256SUMS` 的 SHA-256 `e608060e8e3f944337ab86b9990c839a5d09ec62e25eb113a978043f15e83385`），通過 G0c／G0d（[§5](#5-最小可行路徑)）。 |
| 24 | §9 分元件量測與信念校準 | 下一台命中（決策點對齊後續第一個可見鏡頭）`e3_f4_score.py:186-190`、`e3_scoring.py:298`；重新取得段落 `e3_scoring.py:145`；單格精確率／召回率 `:331`。可借用：地面接觸誤差與局部軌跡 ID 交換 `src/amidst/engineering/local_evaluation.py:215`、`:248`；外觀檢索 recall@k `src/amidst/research_accuracy/appearance_evaluation.py:81-95` | 需修改 | 重新取得時間不等於換鏡延遲。可借用的兩組屬舊研究線、有自己的資料契約，且 IDF1 為 `N/A`。本次沒有找到信念負對數似然、可信區域覆蓋率與似然比校準。 |
| 25 | §9 程式化生成劇本與渲染 | 路線設定 `configs/evaluation/e6_routes_v1.json:1` → 編譯 `scripts/evaluation/e3_cases/e6_routes.mjs:25-41` → 瀏覽器錄製 `scripts/evaluation/e3_cases/record.mjs:1`；場景 `frontend/live-mode/src/world.mjs:12-52`；Blender 渲染 `scripts/render_r004_natural_walk_sample.py:1` | 需修改 | 管線能從路線資料產生影像與 GT，但路點是人手寫的，沒有可控相似人數／遮擋／盲區長度的生成器。兩種畫面來源要分開報告。 |
| 26 | §9 未用於設計的驗證集 | 資料分離與雜湊檢查 `scripts/evaluation/check_e6_data_separation.py:1` | 需修改 | 檢查方式可沿用，但寫死 E6 規格；現有 28 段都看過，只能做探索。 |
| 27 | §6、§8 UI：顯示地面機率分布 | 單點＋不確定半徑 `scripts/demo_estimate.py:97-105`；俯視投影 `frontend/workbench-v2/core-search-track-model.mjs:770-786`；3D 圓盤／牆面裁切扇形 `frontend/workbench-v2/scene3d-view.mjs:78-98`、`scene3d-model.mjs:65-85` | 需修改 | 只能畫一個中心和一個範圍，沒有熱圖、粒子或多峰（`uncertainty.mjs` 會驗證回應的不確定度欄位，本次沒有找到繪製可達區域多邊形的程式）。展示欄位 `display_estimate` 只供顯示，不回送推論。新功能只加在 workbench-v2。 |
| 28 | §6 UI：「當下所知」與「事後最佳」模式 | 沒有對應欄位或切換（以 `hindsight`、`offline_smooth`、`smooth`、`heatmap` 搜尋 `frontend/workbench-v2`、`frontend/live-mode/src`） | 沒有 | 需要先有第 11、15 列的輸出；API 回應要帶模式欄位，介面固定標示。 |

**總結（28 項）：可直接用 6（#6、16、17、19、22、23，各自限於限制欄寫明的範圍）；需修改 15（#2、3、4、7、8、9、10、12、13、20、21、24、25、26、27）；沒有 7（#1、5、11、14、15、18、28）。** 可直接用的都在邊緣（偵測、查詢、請求通道、基準與評分）；設計的核心（信念狀態、通行時間、外觀模型、全局最佳化、模式輸出）沒有現成實作。

## 3. 和專案規則的衝突

| 衝突 | 規則來源 | 現況與需要什麼 |
| --- | --- | --- |
| 幾何進入推論的範圍 | 幾何檔 `must_not_enter` 含 `RUNTIME_INFERENCE`、`CANDIDATE_RANKING`；D346 例外只放行 `occluders_full_height`、`door_openings`，指定經 `amidst.q1q5.scene_context` 序列化並附來源 SHA-256（檔案第 12–25 行；`scene_context.py:122`、`:125-145` 強制檢查）；牆面裁切另要通過同來源閘門（`live` 0／8） | D456 授權靜態幾何作**軟先驗**（核心文件分岔 b1）；硬排除（b2）沒有授權。實作時沿用 D346 的欄位限定、序列化與來源雜湊方式；目前例外只放行兩個欄位，navmesh 需要的欄位要在實作時依同一方式處理（改檔與檢查尚未做） |
| 實體可通行 `UNKNOWN`、拓撲邊的用途 | [DEVELOPMENT_RULES](../specs/DEVELOPMENT_RULES.md)（walkability 重大問題先停下詢問；圖邊只是配置宣告）；契約 §1、`Q1_Q2_FIRST_DEMO_V1.md:493` | 未驗證的牆面、草稿拓撲和缺邊維持未知，不作硬排除。D456 確認幾何可當軟先驗；推論先驗不等於實體可通行授權，「實體可通行 `UNKNOWN`」不變 |
| GT 用途 | DEVELOPMENT_RULES：GT 僅供模擬匯出、評估、除錯顯示，不得進入推論、圖、排序或分數；契約 Q-12：評估結果不得回填圖、ROI、排序等推論端（`Q1_Q2_FIRST_DEMO_V1.md:1233`） | 第 0 階段 oracle（`scripts/evaluation/tracker_stage0.py`，GT 只在評分端讀取）與之後的 oracle 消融只在隔離評估端；評分結果不回填圖、排名、索引、Agent 或參數 |
| 用渲染標籤訓練供推論使用的權重 | 同上；現有條文沒有授權 | **需使用者先決定用途**；即使隔離訓練與評估資料，也要先取得決定 |
| 產品範圍 | 契約 §1 第一版排除同色干擾、ByteTrack／OSNet／ReID、跨鏡身分確認、3D 重現與接地（`Q1_Q2_FIRST_DEMO_V1.md:118`）；Q5 來源時間只往前、切鏡由觀測驅動（`:1027-1028`）；決策紀錄禁止回填時間（`q5_controller.py:420-422`） | 產品若要加同色歧義驗收、ReID、地面重建或事後軌跡，要改契約。事後平滑走獨立輸出，保留原決策與紀錄。決策紀錄 D451（[#93 留言](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7260689310)）記下使用者說明：契約不必看得太重，這些是第一版以外的額外工作（Line 2／研究延伸，不影響已交付的 B1 demo 與報告）。D456：錄製 demo 可用事後最佳（介面並列「當下所知」，即時模式只用濾波）；N6 納入預訓練 re-ID 作評估組，是對契約 §1 的偏離（不進 demo 產品路徑，身分仍 `UNCONFIRMED`，記錄在[核心文件 §11](../specs/TRACKING_ARCHITECTURE.md#11-分岔決定與風險)） |
| 身分 | `identity_verdict` 一律 `UNCONFIRMED` | 追蹤代號不當身分 |
| 付費看圖模型與 Agent | `ApiGuard`（付費前 dry-run、核准的額度與用途、帳本）；D340（[DEVELOPMENT_RULES](../specs/DEVELOPMENT_RULES.md) 第 113–133 行）：每個決策請求必附場景上下文與各項來源 SHA-256、缺項標 `SCENE_CONTEXT_INCOMPLETE`、GT／渲染軌跡／visibility／depth／劇本與真實人物影像不得送出、回應格式驗證、逾時或不合法時規則兜底、身分 `UNCONFIRMED` | 這些都是接入條件，只掛 ApiGuard 不夠；第 19 列元件不全部代為檢查，由呼叫端實作。若用非同步似然比取代產品 Agent 的決策角色，要先改規則（第 20 列） |

## 4. 靜態幾何可行性檢查

量的是「地面矩形扣除線段緩衝後的連通分量」，只讀已提交的靜態幾何檔，沒有讀影像或 GT，**不是推論輸入，也不等於可行走面**。環境 shapely 2.1.2；輸入 SHA-256 `f654c9935c1aed58c2215dfadddc92590dec554f81fce453ad9e7c84f9269342`。

```python
import json
from shapely.geometry import LineString, box
from shapely.ops import unary_union
d = json.load(open('docs/evaluation/R004_SCENE_GEOMETRY_2D_V1.json'))
floors = unary_union([box(f['x_m'][0], f['y_m'][0], f['x_m'][1], f['y_m'][1]) for f in d['floors']])
walls = unary_union([LineString([s['a'], s['b']]) for s in d['clearance_segments']])
for r in (0.25, 0.30):  # 0.25 = 模擬器牆距；0.30 = 模擬器人際半徑，用在牆面只是敏感度測試
    free = floors.difference(walls.buffer(r))
    parts = sorted(getattr(free, 'geoms', [free]), key=lambda p: -p.area)
    print(r, round(floors.area, 1), round(free.area, 1), [(round(p.area, 1), [round(v, 1) for v in p.bounds]) for p in parts])
```

| 半徑 | 地面聯集 | 扣除後 | 連通分量面積（m²） |
| --- | --- | --- | --- |
| 0.25 m | 306.6 | 267.9 | 252.1、13.5、1.4、0.7、0.3 |
| 0.30 m | 306.6 | 261.1 | 246.6、12.7、1.2、0.5、0.1 |

- 這個計算很便宜，但**只扣線段緩衝**：三個小分量落在車輛線段範圍內（約 x −9.9～−6.1、y −3.95～−2.05），是障礙物內部沒有被扣掉。真正的 navmesh 要另外扣除障礙內部。
- r = 0.25 m 時 13.5 m² 的分量（x 17.8–22.1、y 7.2–10.8，在 R102 地面矩形內）和主區不連通，`door_openings` 沒有 R102 的門。區域圖的 `E_PORTAL_R102` 只宣告 `CORR_N`↔`R102` 的拓撲關係（`UNKNOWN`、`TOPOLOGICAL_ONLY`，契約也要求維持如此），和這個幾何結果可以同時成立。
- 幾何檔有地面高度與門洞高度，缺的是做多身高可視機率所需的完整 3D 遮擋幾何（本文沒有讀 `.blend`）。

## 5. 最小可行路徑

原則（2026-11-30 依第 0 階段結果調整順序）：第 0 階段判定「N3／N5 提前」與「建議做 N6」，運動限制（N1／N2 判準）不給優先（[結果表](#第-0-階段結果與影響)）。使用者決定（[D456](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7264968306)）**N6 外觀（含預訓練 re-ID 評估組）與 N5 先做**，這兩項都不需要新追蹤器；之後建議先做 N1 最小追蹤器骨架。**順位 2 以後仍是提案，待使用者決定。**初版的順序是先做不需影像、不花錢的步驟 1–2；那條路仍然可行，而且仍是「世界信念比 B1 好」這個核心主張的唯一直接檢驗。調整後的代價是前兩項需要影像，N5 可能需要付費或本機模型。

**兩個評估入口要分開：**

- **A（不需要 GT）**：用 E8 凍結包驗證 B1 重播與新追蹤器的輸出格式。不產生任何成效數字。
- **B（完整比較）**：需要 GT。E3 的原始 GT 已在 2026-11-30 清理（D448）時刪除；第 0 階段依預登 [§7.7](TRACKER_FIRST_REDESIGN_20261130.md#77-附註2026-11-30算數字之前e3-gt-以重建檔替代) 附註改用決定性重建檔（`scripts/evaluation/e3_gt_rebuild.mjs` → `local/evidence/e3-gt-rebuilt-20261130/`，`MANIFEST.json` 的 SHA-256 `95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e`），通過 G0a–G0d。步驟 2–4 的 28 段評分在技術上可以沿用這組 GT（是否沿用由屆時的預先登記決定），結果要標 `gt_pinned_to_e8_r1: false`（重建檔不是 E8 釘選原檔；非目標角色的位置只有部分段落有逐位元核對，框沒有）。若只接受原檔，改做 E6 12 段並更新範圍與基準數字（28 段的 B1 數字不能拿來比）。

下表依順位排列（1 是 D456 的決定，2 以後是建議）；「步驟」是編號（本文其他節引用的就是它），不是順序。

| 順位 | 步驟 | 做什麼 | 沿用（表中列號） | 要新做 | 前提／關卡 |
| --- | --- | --- | --- | --- | --- |
| 已完成 | 0 | B1 錯誤拆解與 oracle 上限（[#846](https://github.com/Polalalabear/amidst/pull/846) `b98434e6`，探索性） | #6、22、23 | 已做：`scripts/evaluation/tracker_stage0.py`、`e3_gt_rebuild.mjs` | 結果見下表 |
| 1 | 7a | N6 屬性與 re-ID **評估組**：量 T、A、B 分不分得開（屬性：背包、胸章、色相量測；re-ID 列為另一組） | #8、25 | 屬性量測、固定的裁切評估集、分辨力與似然比校準指標 | D456：屬性與 re-ID 評估組一起先做；re-ID 是對契約 §1 的偏離，只作評估。完整影格現存 E6 12 段（`local/evidence/e6-formal-20261127/pixels/`，SHA-256 不適用：本文只確認存在）與 E3-C1、C2（E8 Vega 包的 `pack/frames/`）；其餘 14 段 E3 影格隨 D448 刪除，另一條工作線正在重產與驗收（[#845](https://github.com/Polalalabear/amidst/issues/845)，本文更新時尚未完成）。E8 包 `part1/frames/` 只有決策點附近、畫了選項字母的影像。角色標籤只在評估端使用；E3 影格的標籤要靠重建 GT（非目標角色的框沒有逐位元核對） |
| 1 | 8a | N5：兩兩比較提問（可回答「看不出來」）、打亂順序、校準圖 | #19、20 的傳輸與護欄 | 兩兩比較請求、校準資料集、校準指標 | D456：和 7a 一起先做。不依賴新追蹤器。本機模型或付費（走 ApiGuard），用看圖模型時要滿足 [§3](#3-和專案規則的衝突) 的 D340 接入條件 |
| 2 | 1 | 孿生 v0（不需新授權版）：標定視錐覆蓋、地面投影誤差、通行時間**下界** = 直線距離下限 ÷ 速度上限 | #3 的未裁切覆蓋、#7、模擬器速度作設定值 | 覆蓋格點、投影不確定度、明示的速度假設 | 只用標定、來源綁定的 RGB 偵測、明示的速度假設；未驗證牆面、草稿圖與缺邊維持未知，不作硬排除。下界不是通行時間分布 |
| 2 | 2 | **N1 最小骨架**：多人聯合追蹤＋地面信念（線上），**只用正觀測**；輸出 B1 格式的 `tick`／`tracking`／`ranking` 與分布 | #6、10（跨鏡合併）、21 的 ID 慣例、22 | 信念濾波、聯合關聯、更新紀錄 | 離線重播凍結偵測；0 推論、0 付費。入口 A 可先做；成效比較走入口 B，結果只算探索。N1 在第 0 階段判準下沒有升優先，但 N3（步驟 8b）需要它 |
| 3 | 3 | 軟負證據 | #13 的概念、#3 | P_D 模型（含偵測門檻）、時間相關處理、**覆蓋紀錄** | 需要可獨立稽核、和凍結包同 source／run／clock／hash 的逐鏡頭逐格評估紀錄；無法證明評估過的格不做負更新（E8 包本身分不出來） |
| 3 | 8b | N3：看圖模型的非同步似然比接入追蹤器，晚到的答案回溯套用 | #19、20 | 似然比介面、增量校準、回溯套用 | 依賴步驟 2 與 8a；付費與 D340 條件同 8a |
| 4 | 4 | 固定延遲／整段平滑；workbench-v2 顯示分布與模式 | #15 的相依套件、27 | 平滑器、API 模式欄位、熱圖 | 分岔 (a) 已決定（D456）：錄製 demo 可用事後最佳、介面並列「當下所知」，即時模式只用濾波；事後結果獨立輸出，不改原決策紀錄 |
| 4 | 5a | navmesh 軟先驗、首次抵達的通行時間分布 | #2、3 的裁切與射線、12 | r004 地圖產生器（扣障礙內部）、運動模型 | 分岔 (b1) 已授權（D456，只作軟先驗）；沿用 D346 的欄位、序列化與來源限制；`TOPOLOGICAL_ONLY` 邊仍不得當路線依據 |
| 未授權 | 5b | 幾何硬排除 | 同 5a | 幾何逐一核對與例外處理 | 分岔 (b2) 沒有授權（D456 只核准軟先驗；第 0 階段也沒有給它優先） |
| N1 有結果後 | 6 | 生成未用於設計的驗證劇本，凍結後做一次正式比較 | #25、26、23、24 | 劇本生成器、元件指標 | D451：N1 有結果後再渲染。錄製前先凍結門檻 |
| 需決定 | 7b | 本場景 re-ID／屬性模型的訓練或微調 | #8、25 | 訓練資料、模型、校準 | 渲染標籤的訓練用途要使用者決定（[§3](#3-和專案規則的衝突)）；需要大量影像（現存影格以外要重新產生） |

能沿用的主要是偵測、資料格式、追溯慣例、基準與評分（兩端的輸入輸出）；**缺的是中間的狀態估計本身**。步驟 1–4、6 不依賴 navmesh：只用視錐覆蓋和速度假設就能做，沒有牆面限制。

### 第 0 階段結果與影響

定義、門檻與結果以 [`TRACKER_FIRST_REDESIGN_20261130.md`](TRACKER_FIRST_REDESIGN_20261130.md) §7–§8 為準（[#846](https://github.com/Polalalabear/amidst/pull/846)，已合併 `b98434e6`；本文初版寫成時只有預先登記，head `18921719`）。數字取自 [`report/tracker/data/stage0/`](../../report/tracker/data/stage0/) 的 JSON。**探索性**：同一批 28 段、沒有多重比較校正、E3 GT 是重建檔。

| 預登的量與門檻 | 結果 | 預登判定 | 對本路徑的意義（本文的解讀與界線） |
| --- | --- | --- | --- |
| （`GRAPH_UNREACHABLE`＋`TOO_FAST`）秒 ÷ 錯鏡秒 ≥ 40% | 2.6%（0.0＋2.2 s／84.4 s）；逐步鏈敏感度 S1 50.0%，S2 2.6%、S3 9.5%／2.6%、S4 25.6% | N1／N2：**此判準不給優先**（不是停止） | 步驟 1–2 不因這個判準升優先；`GRAPH_UNREACHABLE` 如預登所述在結構上為 0。S1 的結論相反，顯示限制套在哪裡很重要；要用 S1 當依據需另立預先登記 |
| `POSSIBLE` 的比例 | 97.4%（82.2 s）：其中留在原鏡頭 18.2 s；61.4 s 離最後一次跟對超過 2 s | 無門檻 | 包含 B1 留在原鏡頭的情形，不能直接歸因為外觀問題；仍未再拆解 |
| （`SAME_COLOR_A`＋`SAME_COLOR_B`）秒 ÷ 同鏡頭錯人秒 ≥ 40% | 97.8%（A 33.4＋B 11.4／45.8 s） | N6：**建議做**，re-ID 列入選項，仍需使用者決定 | 對應步驟 7a（D456：先做，含 re-ID 評估組）。B1 只用紅色候選做關聯，這個比例不能說明更強外觀分得開 T、A、B；步驟 2 的互斥能解多少也沒有量 |
| 盲區誤鎖組成（鎖到誰、怎麼開始） | 117.2 s：鎖到 A 48.5%、B 43.9%、`TARGET_NEAR` 5.1%、沒有人 2.6%；從前一個錯誤延續 58.0%、沒有顯示之後 34.6%、從跟對帶過去 7.3% | 描述，無門檻 | 多數鎖在另外兩個同色系的人，是步驟 2 的互斥與步驟 3 的「不在任何畫面」狀態要拿來檢驗的錯誤；沒有量任一方法的效果。「從前一個錯誤延續」只描述段開始前一格的類別；框下的人依 GT 判定（E3 非目標框沒有逐位元核對，可見性不含人遮人） |
| 完美 oracle 錯人秒下降 r | 70.7%（130.2 → 38.2 s；95% 區間 62.6–88.0%）；受限前兩名 62.1% | r > 60%：**N3／N5 提前** | 步驟 8a 先行、8b 排在步驟 2 之後。仍剩錯人 38.2 s、盲區誤鎖 63.0 s |

限制：oracle 的下降集中在 E3（錯人 114.0 → 36.6 s；E6 16.2 → 1.6 s），E6 失聯秒由 53.4 增為 61.2 s；「前兩名」限含紅色的候選。oracle 是零延遲、「E8 交接重播的詢問觸發與套用方式（`e8_handoff.py:75-115`）下依 GT 誠實回答」的貪婪上限（預登自己註明不是最優策略上限），**不是本設計信念追蹤器的上限**；本次沒有驗證 N3 的晚答回溯套用，也沒有驗證 N5 的兩兩比較與信心校準。

## 6. 沒有驗證的事

- 沒有執行任何追蹤器、推論、評分、測試套件或渲染；所有「可沿用」是靜態閱讀的判斷。
- 沒有讀 `.blend`，不知道能否直接匯出 3D 可視機率與 navmesh。
- `local/` 下只確認檔案與資料夾是否存在、讀過一筆偵測紀錄的欄位；沒有讀 GT 內容。
- 公開方法名稱只作為可選方向，沒有在本專案評估過，也沒有引用其效能數字。
- 「沒有」的判定來自 `src`、`scripts`、前端的關鍵字與模組閱讀（審查者另搜尋 `configs`、`notebooks`），不是窮舉證明。
