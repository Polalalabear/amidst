# 追蹤器主架構實驗報告（N 系列）

這個資料夾放的是一份**持續更新、有版本**的實驗報告。專案要在多支監視器畫面中追蹤一位指定的人，並在他走出一支鏡頭時判斷該切換到哪一支。原本的規則式做法（B1）常把同樣穿紅衣的路人當成目標，也會在目標走進沒有畫面的區域時繼續顯示錯誤的人；所以專案改以「追蹤器」為主架構（持續估計每個人的位置，看不到時只估計可能的範圍，再用看圖模型的比對結果修正）。這份報告把這條路線上的每個實驗都記下來：用什麼機器與環境、要回答什麼問題、做了什麼、結果如何。所有實驗都是在同一批 28 段模擬劇本上的**探索性**分析，不是對真實影像的證據；判定一律照預先登記的措辭，不誇大。

## 版本

| 版本 | 日期 | 內容 | PDF |
| --- | --- | --- | --- |
| **v1.1** | 2026-12-05 | 更正總覽瓶頸歸因（延遲×品質×門檻）；新增第 13 節彙整 P1＋P3（#903）、證據通道掃描含 τ=0.2 K 集（#906）、Agent×Re-ID 消融（#917）、N3-L 帕累托與 Mac M3 實測延遲（#916）、N6 S3 矩陣（#914）與首次鎖定後切片（#920，已關閉） | [`pdf/tracker_n_series_v1.1.pdf`](pdf/tracker_n_series_v1.1.pdf)（SHA-256: `0b96c67bd191ad1813167c91e64a4e0381e17718fbd495ced8fb3be0ce994d66`） |
| v1.0 | 2026-12-01 | 新增「總覽與客觀分析」一章；每個實驗的結果開頭先放五句以內的結論；加入看圖答案閉迴路、本機外觀暫時證據、失聯來源分解三節；加入顯示門檻掃描與答案延續；數據已搬入 `data/` | [`pdf/tracker_n_series_v1.0.pdf`](pdf/tracker_n_series_v1.0.pdf) |
| v0.1（骨架） | 2026-12-01 | 第 0 階段、最小追蹤器骨架、外觀訊號與模擬兩兩比較、雲端看圖模型兩兩比對；其餘四個實驗只有標題 | [`pdf/tracker_n_series_v0.1.pdf`](pdf/tracker_n_series_v0.1.pdf) |

各版改了什麼、對應的 commit，見 [`CHANGELOG.md`](CHANGELOG.md)。版本標記只用一個 git tag `tracker-report`，每出新版就移到新版的 commit（push 與移動 tag 之前先問使用者）；舊版 PDF 保留在 `pdf/`。

## 目錄

```
report/tracker/
  README.md        本檔
  CHANGELOG.md     每一版的內容與 commit
  latex/           tracker_n_series.tex（主檔）＋ sections/*.tex（每個實驗一個）
  pdf/             每一版一份 PDF：tracker_n_series_v<版號>.pdf
  data/<實驗>/     每個實驗的結果檔（JSON）與 MANIFEST.md（路徑與 SHA-256）；stage0、n1、n6、n5、n3、n3-l、lost-decomposition、tau-sweep、p2 已搬入
```

每個實驗一節，固定四段：**硬體與環境**、**實驗目標**、**實驗過程**、**實驗結果**。正文用描述性名稱，內部編號（N1、N5 等）只作副標，並在報告第一章附對照表。

## 重產 PDF

需要 TeX Live（`xelatex`、`latexmk`）與 macOS 內建字型（Songti TC、Heiti TC、Times New Roman）。

```bash
cd report/tracker/latex && latexmk -xelatex tracker_n_series.tex
```

產出 `latex/tracker_n_series.pdf`；定版時複製為 `pdf/tracker_n_series_v<版號>.pdf`，再用 `latexmk -c` 清掉暫存檔。

## 規則

- 數字只從 repo 結果檔（`docs/evaluation/…`）抄錄，不重算、不改判定；來源與 SHA-256 在 `data/<實驗>/MANIFEST.md`。
- GT 隔離與 LOCAL 產物照 `AGENTS.md`：LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。
- 身分一律 `UNCONFIRMED`，實體可通行性 `UNKNOWN`。
- 預登與結果的完整文件（`docs/evaluation/TRACKER_*.md`）留在原處。結果 JSON 搬進 `data/<實驗>/`，`tracker_n5_cloud.py` 的 `--frames-report` 預設已經指向新位置。之後的新實驗結果直接寫到 `data/<實驗>/`。

凍結的 `tracker_n1.py` 保留原 `--report` 預設。重產 N1 入口 A 時，從儲存庫根目錄執行下列命令。將 `N1_PACK` 設為凍結包路徑，`N1_OUT` 設為新的 LOCAL 輸出目錄，再與已收錄的 [`data/n1/entry_a.json`](data/n1/entry_a.json) 對照。

```bash
PYTHONPATH=src python scripts/evaluation/tracker_n1.py --entry A --pack "$N1_PACK" \
  --out "$N1_OUT" --report "$N1_OUT/entry_a.json"
```
