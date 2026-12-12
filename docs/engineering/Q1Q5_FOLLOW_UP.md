# Q1–Q5 驗收後續交接

先從 [#93 任務板](https://github.com/Polalalabear/amidst/issues/93) 查 `owner:*`、認領狀態與審查門檻，再對照工作 issue 的實際產出、Draft PR 的當前提交和該提交的 CI／驗收收據。做簡報從 [口試簡報手冊](../../report/slides/ORAL_PRESENTATION.md) 開始。查證結論與分母用 [研究與驗收總入口](../evaluation/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md)。

## 12 月 6 日後如何合入 main

建議現在整理工單與審查順序。第一批在 Claude 核完受審提交、當時的 main 組合通過檢查、使用者明確同意後即可合入。無須等簡報、真人計時或全部研究案。若正在錄 P06，維持 D522 到錄製及試播完成，再另議換版。每次合入只用 merge commit，由使用者操作。下表是建議順序，實際決定看 [#93](https://github.com/Polalalabear/amidst/issues/93) 與各案最新留言。

| 批次 | PR | 先核什麼 |
|---|---|---|
| 正式展示來源 | [#919](https://github.com/Polalalabear/amidst/pull/919) → [#963](https://github.com/Polalalabear/amidst/pull/963) | 先收較小的時間軸修正，再驗預錄整合。兩案同改工作台 JS、CSS。每合一案都重新核下一案的差異、祖先與 CI。[#909](https://github.com/Polalalabear/amidst/issues/909) 隨 [#919](https://github.com/Polalalabear/amidst/pull/919) 核結案，[#998](https://github.com/Polalalabear/amidst/issues/998) 與 [#999](https://github.com/Polalalabear/amidst/issues/999) 分別核正式收據及預演。 |
| 工程與索引 | [#954](https://github.com/Polalalabear/amidst/pull/954)、[#974](https://github.com/Polalalabear/amidst/pull/974)、[#976](https://github.com/Polalalabear/amidst/pull/976)、[#961](https://github.com/Polalalabear/amidst/pull/961) | 可獨立審。[#954](https://github.com/Polalalabear/amidst/pull/954) 與 [#963](https://github.com/Polalalabear/amidst/pull/963) 同改索引，[#974](https://github.com/Polalalabear/amidst/pull/974) 同改服務入口，[#961](https://github.com/Polalalabear/amidst/pull/961) 同改 API。核登記、隔離埠、[Q4 缺欄](https://github.com/Polalalabear/amidst/issues/1003)及[區域首播](https://github.com/Polalalabear/amidst/issues/1001)回歸。[#976](https://github.com/Polalalabear/amidst/pull/976) 只收已驗的隔離範圍。保留真人 [#955](https://github.com/Polalalabear/amidst/issues/955)、共帳 [#981](https://github.com/Polalalabear/amidst/issues/981)、歷史評分 [#982](https://github.com/Polalalabear/amidst/issues/982)。 |
| 先審簡報引用 | [#946](https://github.com/Polalalabear/amidst/pull/946)、[#951](https://github.com/Polalalabear/amidst/pull/951)、[#957](https://github.com/Polalalabear/amidst/pull/957)、[#958](https://github.com/Polalalabear/amidst/pull/958)、[#930](https://github.com/Polalalabear/amidst/pull/930)、[#917](https://github.com/Polalalabear/amidst/pull/917) | 核固定資料、分母、延遲與事件判準。各案獨立通過即可排入，引用記受審提交。 |
| 其餘研究與設計 | [#906](https://github.com/Polalalabear/amidst/pull/906)、[#914](https://github.com/Polalalabear/amidst/pull/914)、[#916](https://github.com/Polalalabear/amidst/pull/916)、[#920](https://github.com/Polalalabear/amidst/pull/920)、[#921](https://github.com/Polalalabear/amidst/pull/921)、[#929](https://github.com/Polalalabear/amidst/pull/929)、[#931](https://github.com/Polalalabear/amidst/pull/931)、[#932](https://github.com/Polalalabear/amidst/pull/932)、[#936](https://github.com/Polalalabear/amidst/pull/936)、[#937](https://github.com/Polalalabear/amidst/pull/937)、[#940](https://github.com/Polalalabear/amidst/pull/940)、[#956](https://github.com/Polalalabear/amidst/pull/956) | 依相依順序收方法、結果、衍生圖表。[#906](https://github.com/Polalalabear/amidst/pull/906) 交原審查者，[#931](https://github.com/Polalalabear/amidst/pull/931) 只驗離線模組。 |
| 交付與提案 | [#923](https://github.com/Polalalabear/amidst/pull/923)、[#944](https://github.com/Polalalabear/amidst/pull/944)、[#915](https://github.com/Polalalabear/amidst/pull/915)、[#918](https://github.com/Polalalabear/amidst/pull/918)、[#935](https://github.com/Polalalabear/amidst/pull/935)、[#938](https://github.com/Polalalabear/amidst/pull/938)、[#945](https://github.com/Polalalabear/amidst/pull/945)、[#987](https://github.com/Polalalabear/amidst/pull/987) | 紙本與入口跟進受審來源。Claude 核 v7 採用內容。已吸收的提案列替代位置、提交與仍須保留的素材，經確認再結案。 |
| 暫緩 | [#871](https://github.com/Polalalabear/amidst/pull/871) | 海報有衝突，重啟時再處理。 |

### 合入、換版與結案分開驗

- [隔離預演 [#999](https://github.com/Polalalabear/amidst/issues/999)](https://github.com/Polalalabear/amidst/issues/999) 的兩個順序得到相同檔案樹。[預演文件](https://github.com/Polalalabear/amidst/blob/491cfc2d9cf69f12a10c1cf5bd995ff700f35b72/docs/operations/D522_INTEGRATION_PREVIEW_20261206.md)固定在 #963 的 `b18bdc7b`。加入文件後以 `491cfc2d` 重驗，兩個順序仍一致，與正式樹差 17 個路徑。正式 `db0daddc` 只以 [#963](https://github.com/Polalalabear/amidst/pull/963) 的 `fa1ba71b` 為父，[#919](https://github.com/Polalalabear/amidst/pull/919) 的差異已套用。兩案進遠端後仍要驗祖先，不能據此直接快轉本機。保留正式樹，另在隔離副本以實際合入結果重驗。若要沿用現有 checkout，可另審以正式提交、實際 main 依序為雙親的部署候選，確認樹與實際 main 相同、兩邊均為祖先且物件完整，再另請核准。若銜接提交只留本機，之後的遠端 main 仍可能無法直接快轉。要長期共用歷史，須另審正式提交能否公開納入遠端祖先，或保留獨立部署歷史，每次依實際祖先判斷。換 pin 依[正式流程](https://github.com/Polalalabear/amidst/pull/963)，候選重跑隔離驗收，啟用後另記冒煙。歷史 24/24、18/18、21/21 只適用 D522。
- 每批前查 PR head、base、Draft、審查留言、必要檢查及自動關聯工單。每批後核合併提交、實際納入檔案及仍缺的驗收。已完成才結案，更新 [#93](https://github.com/Polalalabear/amidst/pull/93)、[#674](https://github.com/Polalalabear/amidst/pull/674) 和進度導覽。保留未完項目的負責人、條件和來源。原表及固定收據依當時版本閱讀。
- 12 月 6 日 盤點有 44 條遠端分支。33 條有開放 PR，保留到逐案結案。另保留 main、凍結的 mainline/q1q5 和五條 archive。兩條 Claude handoff 已在 main 歷史內，`claude/feat-handoff-20261206` 落後 8 筆、`claude/feat-handoff-20261206b` 落後 1 筆，先問持有人。相對 `db83db91`，`claude/feat-e4`、`claude/feat-e8` 尚有 3、2 筆獨有提交，保留查證。未啟用合入後自動刪分支。
- 每批結案後才列可刪候選。再查分支尖端、祖先、未交內容、活躍寫入及收據引用。記下保留位置，由使用者決定並執行刪除。工作副本、硬連結與研究原件依[清理總帳 §3.10](https://github.com/Polalalabear/amidst/pull/954)另核，這輪沒有刪移授權。

## 接工順序與完成條件

**新對話先讀。** 下列交接保留 D522 當時分工。12 月 6 日後續由 #961 原對話兼辦區域首播，#974 接量測及 Q4 匯入。 [逐案負責人、進度與預計產出](https://github.com/Polalalabear/amidst/issues/995#issuecomment-7450297364)按交付線整理，認領以 #93 和各 issue 最新留言為準。D522 已完成正式冒煙。保持正式服務及 #955 原狀。先核 Claude 的簡報與審查進度，補研究引用和驗收缺口，再安排主線整合及清理。#961／#962 由原對話等審查。分支一次一位寫入，變更後同步問題、PR、原冊、索引和簡報入口。未獲另行授權，不合併、刪移、換 pin 或開付費實驗。

D522 已啟用[受驗組合](REPOSITORY_AUDIT_20261205.md#工具列與時間軸組合驗收)。先查[正式 pin](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#1-目前-pin)和[啟動後冒煙](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)。本機正式樹與遠端 main 各有不同提交，勿直接 pull、重設或將本機 main 推回遠端。後續換版要先驗可快轉與完整物件，換提交就重新驗收。#955 維持原環境。

本輪 #954 已整合交接登記與 D521 收據。#963 的 Q2 測試已修，仍須原審查者驗收。#961／#962 保留原分工。研究勘誤和紙本請從[口試交接](../../report/slides/ORAL_HANDOFF.md)查最新版。

先讀[Claude 驗收順序與各 PR 待修項目](https://github.com/Polalalabear/amidst/issues/995#issuecomment-7450297364)。表內分開列出可收件、待修、人工門檻與整合順序。換提交後重查 CI 和差異，已派的修正沿用原作者。#981 的原子預留、#982 的評分口徑及 #955 的真人計時各自驗收。待審工作由原 owner 接續。新實作依 #93 查自己的 `owner:*` 與 `ready`，每條分支只交給一位寫入者。遇到審查或使用者核准門檻，先把收據與待決事項留在原工作 issue。

要認領盤點內的個別缺口，查[未結案項目的優先順序](REPOSITORY_AUDIT_20261205.md#未結案項目的優先順序)所列的既有 Draft、待決事項和可直接驗證的候選。

| 工作與責任 | 下一步與完成條件 |
| --- | --- |
| 預錄展示與畫面來源｜Demo 維護者、Claude 審查。[Draft #963](https://github.com/Polalalabear/amidst/pull/963) · [#980](https://github.com/Polalalabear/amidst/issues/980) | D522 已完成正式啟用與冒煙，收據見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)。 審查時核對 [#960 組合收據](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396)與正式播放的來源影格、時鐘及點選。 未來換版仍依 [8785 權威 pin](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#2-換-pin-流程)在同一候選跑 gate，經使用者核准後換 pin 並記啟動後冒煙。 #955 使用原固定計時候選。 |
| ApiGuard 共用帳本｜帳本維護者、Claude 先審設計。[Draft #976](https://github.com/Polalalabear/amidst/pull/976) · [#981](https://github.com/Polalalabear/amidst/issues/981) | 先確認原子保留、結算與中斷回收的責任。審查後用獨立程序、共用帳本與假 transport 重跑，原本六項預期失敗改為通過。驗證共用總額受限，只有證實未送出或取得結算依據才回收差額，狀態不明時保留上界。正式機制完成前，共用額度依 G7 手冊循序送出。 |
| E6 分母與 E8 同名輸入｜評估維護者、Claude 先審規則。[Draft #974](https://github.com/Polalalabear/amidst/pull/974) · [#982](https://github.com/Polalalabear/amidst/issues/982) | 先決定 E6 的缺值／離場口徑和 E8 的合法替換條件，再用合成缺值、相同副本、衝突副本及反序輸入驗證。若需查既有結果，以唯讀差異收據列來源 SHA、分母與影響，任何複評另存版本。歷史輸入與結果維持原件。 |
| Q1–Q3 真人計時｜#955 評估維護者、主持人與兩位獨立標註者。[Draft #961](https://github.com/Polalalabear/amidst/pull/961) · [#955](https://github.com/Polalalabear/amidst/issues/955) | 依 #961 的評估文件核對固定隔離候選、候選提交與各題錄製，收齊四份匿名計時和兩份盲標 JSON 後凍結答案簿。交付首正順位、漏查率、用時、分母與技術無效件。真人試跑限固定合成錄影，真實場域不在本輪範圍。 |
| 回件與研究資料｜各實驗維護者。[#995](https://github.com/Polalalabear/amidst/issues/995) | 從[資料入口](../../report/data/README.md)重建比較表。補跑時分開封存每批原件，逐一核對 ZIP、解壓內容、配對 ID、原始狀態和證據來源，再更新索引、表格與受影響的口試頁。 |
| 清理複核｜使用者決定是否執行。[#977 實際紀錄](https://github.com/Polalalabear/amidst/issues/977#issuecomment-7449750251) | D521 已移除 11 項 LOCAL，2 個 Git 路徑見 [#994](https://github.com/Polalalabear/amidst/pull/994)。#994 已合併。#995 已核對 8 個副本、3 個工作目錄清完。[整理總帳](https://github.com/Polalalabear/amidst/pull/954)與[口試、紙本及後續清理交接](../../report/slides/ORAL_HANDOFF.md)已更新。 |
| 研究與全專案盤點｜#944 維護者統整，各功能 owner 補收據。[Draft #944](https://github.com/Polalalabear/amidst/pull/944) · [#967](https://github.com/Polalalabear/amidst/issues/967) | 從 [六項驗收](../evaluation/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md#六項驗收)與[既有盤點](REPOSITORY_AUDIT_20261205.md#先看會影響驗收的缺口)認領缺口。新版 Q1–Q5、D79 正式窗、LIVE A/B、同條件模型對照及未見場景各依原工作線驗收。用固定輸入、提交、分母與具名收據更新相應研究頁，尚缺的證據照列。 |

## 改動後同步文件

1. **修改者先更新權威來源。** 程式、操作流程、命令、契約、資料定義、評分分母、模型／Demo 證據或驗收狀態有變動時，在同一 PR 更新該功能的操作手冊、規格或評估頁。跨分支先找該文件維護者，並在工作 issue 記錄接續的 PR。保留來源、run、clock、SHA 與驗證限制。從[開發規則](../specs/DEVELOPMENT_RULES.md)核對權責。
2. **盤點維護者更新適用的收據。** 新修正影響盤點結論時，在[本輪修正驗收](REPOSITORY_AUDIT_20261205.md#本輪修正驗收)連精確候選與驗法。[逐檔 CSV](data/repository_audit_coverage.csv)記錄固定 main 的路徑與核讀層級，只有另取固定提交重新盤點時才重作 CSV 並核對 path、blob、bytes 與核讀證據。
3. **入口維護者只更新有影響的導覽。** 研究結論或驗收邊界改變時，更新研究總入口。投影片頁序、引用、素材、建置／QA 命令、Demo 或可展示狀態改變時，同步 [口試簡報手冊](../../report/slides/ORAL_PRESENTATION.md)。使用穩定導覽連結與固定證據連結，完整數據留原文件或 CSV／JSON。
4. **作者與審查者沿用實際產出。** 作者在 PR 與 issue 保留 `AGENTS.md` 的實際產出欄位，另列受影響的文件路徑或無影響理由。審查者逐一開啟更新的連結，對照程式、命令、提交、分母與收據，協調者依核對結果更新 #93。GitHub 從預設 `main` 讀取新 PR 模板，合併後新建 PR 才有預填，既有 PR 可手動補記。[文件同步工作 #983](https://github.com/Polalalabear/amidst/issues/983)

[#984](https://github.com/Polalalabear/amidst/issues/984) 在 Draft #974 沿用既有 `checks`，依 PR 開立或後續提交的改動路徑，在檢查摘要提示作者與審查者核對文件。進 `main` 前依 #93 與 PR 手填。提示只供複核，固定盤點與收據由維護者依上述條件更新。
