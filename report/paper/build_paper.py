#!/usr/bin/env python3
"""Build the written project report (.docx) from report/data/ and report/paper/figures/.

One command:   python report/paper/build_paper.py
It rebuilds the data pack (report/data/build_data.py), the figures (make_figures.py) and writes
report/paper/amidst_q1q5_report.docx. Requires python-docx and matplotlib (pip install python-docx matplotlib).
Every number in the text comes from report/data/datapack.json or the CSV tables, which record the
source file and line on main. Open the .docx in Word and press F9 (or accept "update fields") to fill
the table of contents, list of figures and list of tables.
The LaTeX/PDF version (report/paper/build_latex.py) runs the same content functions (BODY) with a LaTeX writer.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "report" / "data"
sys.path.insert(0, str(HERE))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

import docx_lib as L  # noqa: E402

OUT = HERE / "amidst_q1q5_report.docx"
TITLE = "Agent AI 驅動之智慧監控數位孿生系統"
SUBTITLE = "多鏡頭人物追蹤與跨鏡交接"
CN_NUM = "一二三四五六七八九十"
# Fields the author fills in by hand. The .docx shows underscores; the LaTeX version turns each into a macro.
FIELDS = {"school": "學校", "department": "系所", "advisor": "指導教授", "student": "學生姓名", "student_id": "學號",
          "date": "日期", "ack1": "致謝人名一", "ack2": "致謝人名二", "ack3": "致謝人名三"}


# ------------------------------------------------------------------ data access
def load():
    subprocess.run([sys.executable, str(DATA / "build_data.py")], check=True)
    import make_figures
    figs = make_figures.build_all()
    dp = json.loads((DATA / "datapack.json").read_text(encoding="utf-8"))["values"]

    def rows(name):
        with open(DATA / name, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    tables = {n: rows(n) for n in ("group_results.csv", "hard_scenario_per_segment.csv", "e8_single_point.csv",
                                   "hypotheses.csv", "latency.csv", "costs.csv", "evidence_index.csv",
                                   "e6_components.csv", "e8_vega_per_case.csv")}
    vega = json.loads((DATA / "e8_vega_results.json").read_text(encoding="utf-8"))
    return dp, tables, figs, vega


def _disp(cell):
    """Reader-facing wording for text that comes from the data pack (metric name follows the poster)."""
    return cell.replace("跟對率", "跟對時間比例") if isinstance(cell, str) else cell


class Paper:
    def __init__(self):
        self.dp, self.t, self.figs, self.vega = load()
        self.doc = self.new_output()
        self.used: dict[str, str] = {}
        self.table_sources: list[tuple[str, str, str]] = []
        self.refs: dict[str, int] = {}
        self.chapter = 0
        self.sec2 = self.sec3 = 0
        self.fig_n = self.tab_n = self.eq_n = 0

    # -------------------------------------------------------------- output (docx; build_latex.py overrides these)
    def new_output(self):
        return L.new_document()

    def blank(self, field: str) -> str:
        """A field the author fills in by hand (cover / acknowledgements); see FIELDS."""
        if field not in FIELDS:
            raise SystemExit(f"unknown field {field}")
        return "＿＿＿＿＿＿"

    def front_section(self):
        L.new_section(self.doc, header_text=None, page_fmt="lowerRoman", start=1)

    def front_h1(self, text: str):
        self.doc.add_paragraph(text, style="Heading 1")

    def page_break(self):
        L.page_break(self.doc)

    def plain_heading(self, text: str, level: int):
        """Unnumbered heading inside the appendix (listed in the table of contents)."""
        self.doc.add_paragraph(text, style=f"Heading {level}")

    def raw_table(self, header, rows, widths=None, size=10.5):
        """Table without a numbered caption (appendix listings)."""
        L.table(self.doc, header, rows, widths, size=size)

    def toc_pages(self):
        for title, instr, ph in (("目錄", 'TOC \\o "1-3" \\h \\z \\u', "（開啟檔案時請選擇更新功能變數，或按 F9 產生目錄）"),
                                 ("圖目錄", 'TOC \\h \\z \\t "圖名,1"', "（按 F9 產生圖目錄）"),
                                 ("表目錄", 'TOC \\h \\z \\t "表名,1"', "（按 F9 產生表目錄）")):
            L.page_break(self.doc)
            self.doc.add_paragraph(title, style="前置標題")  # same look as Heading 1, not listed in the TOC
            p = self.doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            L.add_field(p, instr, ph)

    # -------------------------------------------------------------- numbers
    def v(self, key: str, fmt: str | None = None) -> str:
        if key not in self.dp:
            raise SystemExit(f"number without source: {key}")
        val = self.dp[key]["value"]
        self.used[key] = self.dp[key]["source"]
        if fmt and isinstance(val, (int, float)):
            return format(val, fmt)
        return str(val)

    def g(self, exp: str, grp: str) -> dict:
        for r in self.t["group_results.csv"]:
            if r["experiment"] == exp and r["group"] == grp:
                return r
        raise KeyError((exp, grp))

    def gv(self, exp, grp, field, fmt=None):
        r = self.g(exp, grp)
        key = f"{exp}.{grp}.{field}"
        self.used[key] = f"{r['source_path']}:{r['source_line']}"
        val = r[field]
        if fmt:
            return format(float(val), fmt)
        return val

    # -------------------------------------------------------------- structure
    def cite(self, *keys: str) -> str:
        nums = []
        for k in keys:
            if k not in REFS:
                raise SystemExit(f"unknown reference {k}")
            if k not in self.refs:
                self.refs[k] = len(self.refs) + 1
            nums.append(self.refs[k])
        return "[" + "、".join(str(n) for n in nums) + "]"

    def h1(self, text: str, numbered=True, header=None):
        doc = self.doc
        if numbered:
            self.chapter += 1
            self.sec2 = 0
            self.fig_n = self.tab_n = 0
            label = f"第{CN_NUM[self.chapter - 1]}章　{text}"
        else:
            label = text
        first = numbered and self.chapter == 1
        L.new_section(doc, header_text=header or label, page_fmt="decimal" if first else None,
                      start=1 if first else None)
        doc.add_paragraph(label, style="Heading 1")

    def h2(self, text):
        self.sec2 += 1
        self.sec3 = 0
        self.doc.add_paragraph(f"{self.chapter}.{self.sec2}　{text}", style="Heading 2")

    def h3(self, text):
        self.sec3 += 1
        self.doc.add_paragraph(f"{self.chapter}.{self.sec2}.{self.sec3}　{text}", style="Heading 3")

    def p(self, text: str, **kw):
        return L.para(self.doc, text, **kw)

    def bullets(self, items: list[str]):
        for it in items:
            p = L.para(self.doc, "", indent=False)
            p.paragraph_format.left_indent = Pt(24)
            p.paragraph_format.first_line_indent = Pt(-12)
            L.add_rich(p, "・" + it)

    def fig(self, key: str, caption: str, width_cm=14.5):
        self.fig_n += 1
        label = f"圖 {self.chapter}.{self.fig_n}"
        p = self.doc.add_paragraph(style="置中")
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(self.figs[key]), width=Cm(width_cm))
        self.doc.add_paragraph(f"{label}　{caption}", style="圖名")
        return label

    def next_fig(self):
        return f"圖 {self.chapter}.{self.fig_n + 1}"

    def next_tab(self):
        return f"表 {self.chapter}.{self.tab_n + 1}"

    def tab(self, caption: str, header, rows, widths=None, size=10.5, source: str = ""):
        rows = [[_disp(c) for c in r] for r in rows]
        self.tab_n += 1
        label = f"表 {self.chapter}.{self.tab_n}"
        self.doc.add_paragraph(f"{label}　{caption}", style="表名")
        L.table(self.doc, header, rows, widths, size=size)
        if source:
            self.table_sources.append((label, caption, source))
        return label

    def eq(self, expr: str) -> str:
        self.eq_n += 1
        L.equation(self.doc, expr, self.eq_n)
        return f"Eq. ({self.eq_n})"


# ------------------------------------------------------------------ references (verified to exist)
REFS = {
    "detr": "N. Carion, F. Massa, G. Synnaeve, N. Usunier, A. Kirillov, and S. Zagoruyko, \"End-to-End Object Detection with Transformers,\" in Proc. European Conference on Computer Vision (ECCV), 2020. arXiv:2005.12872.",
    "vit": "A. Dosovitskiy, L. Beyer, A. Kolesnikov, D. Weissenborn, X. Zhai, T. Unterthiner, et al., \"An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale,\" in Proc. International Conference on Learning Representations (ICLR), 2021. arXiv:2010.11929.",
    "rtdetr": "Y. Zhao, W. Lv, S. Xu, J. Wei, G. Wang, Q. Dang, et al., \"DETRs Beat YOLOs on Real-time Object Detection,\" in Proc. IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR), 2024. arXiv:2304.08069.",
    "sort": "A. Bewley, Z. Ge, L. Ott, F. Ramos, and B. Upcroft, \"Simple Online and Realtime Tracking,\" in Proc. IEEE International Conference on Image Processing (ICIP), 2016, doi:10.1109/ICIP.2016.7533003. arXiv:1602.00763.",
    "deepsort": "N. Wojke, A. Bewley, and D. Paulus, \"Simple Online and Realtime Tracking with a Deep Association Metric,\" in Proc. IEEE International Conference on Image Processing (ICIP), 2017. arXiv:1703.07402.",
    "bytetrack": "Y. Zhang, P. Sun, Y. Jiang, D. Yu, F. Weng, Z. Yuan, et al., \"ByteTrack: Multi-Object Tracking by Associating Every Detection Box,\" in Proc. European Conference on Computer Vision (ECCV), 2022. arXiv:2110.06864.",
    "mtmct": "E. Ristani, F. Solera, R. S. Zou, R. Cucchiara, and C. Tomasi, \"Performance Measures and a Data Set for Multi-Target, Multi-Camera Tracking,\" in ECCV 2016 Workshop on Benchmarking Multi-Target Tracking, 2016. arXiv:1609.01775.",
    "reid_past": "L. Zheng, Y. Yang, and A. G. Hauptmann, \"Person Re-identification: Past, Present and Future,\" arXiv:1610.02984, 2016.",
    "reid_survey": "M. Ye, J. Shen, G. Lin, T. Xiang, L. Shao, and S. C. H. Hoi, \"Deep Learning for Person Re-identification: A Survey and Outlook,\" IEEE Transactions on Pattern Analysis and Machine Intelligence (accepted), arXiv:2001.04193, 2020.",
    "gpt4": "OpenAI, J. Achiam, S. Adler, S. Agarwal, L. Ahmad, I. Akkaya, et al., \"GPT-4 Technical Report,\" arXiv:2303.08774, 2023.",
    "llava": "H. Liu, C. Li, Q. Wu, and Y. J. Lee, \"Visual Instruction Tuning,\" in Advances in Neural Information Processing Systems (NeurIPS), 2023. arXiv:2304.08485.",
    "qwenvl": "J. Bai, S. Bai, S. Yang, S. Wang, S. Tan, P. Wang, et al., \"Qwen-VL: A Versatile Vision-Language Model for Understanding, Localization, Text Reading, and Beyond,\" arXiv:2308.12966, 2023.",
    "qwen25vl": "S. Bai, K. Chen, X. Liu, J. Wang, W. Ge, S. Song, et al., \"Qwen2.5-VL Technical Report,\" arXiv:2502.13923, 2025.",
    "react": "S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, et al., \"ReAct: Synergizing Reasoning and Acting in Language Models,\" in Proc. International Conference on Learning Representations (ICLR), 2023. arXiv:2210.03629.",
    "agent_survey": "L. Wang, C. Ma, X. Feng, Z. Zhang, H. Yang, J. Zhang, et al., \"A Survey on Large Language Model based Autonomous Agents,\" Frontiers of Computer Science, 2024, doi:10.1007/s11704-024-40231-1. arXiv:2308.11432.",
    "modernbert": "B. Warner, A. Chaffin, B. Clavié, O. Weller, O. Hallström, S. Taghadouini, et al., \"Smarter, Better, Faster, Longer: A Modern Bidirectional Encoder for Fast, Memory Efficient, and Long Context Finetuning and Inference,\" arXiv:2412.13663, 2024.",
    "laya": "Convai Innovations, \"Laya\" (Hugging Face model card, convaiinnovations/laya, Apache-2.0), 2026. https://huggingface.co/convaiinnovations/laya",
    "vega": "Convai Innovations, \"vegaml inside laya: Agent(vegaml=True)\" (Laya documentation), 2026. https://nandhakishorm.github.io/laya/vegaml/ ；原始碼：https://github.com/NandhaKishorM/vegaml",
    "efron": "B. Efron, \"Bootstrap Methods: Another Look at the Jackknife,\" The Annals of Statistics, vol. 7, no. 1, pp. 1–26, 1979, doi:10.1214/aos/1176344552.",
    "mcnemar": "Q. McNemar, \"Note on the Sampling Error of the Difference between Correlated Proportions or Percentages,\" Psychometrika, vol. 12, no. 2, pp. 153–157, 1947, doi:10.1007/BF02295996.",
    "holm": "S. Holm, \"A Simple Sequentially Rejective Multiple Test Procedure,\" Scandinavian Journal of Statistics, vol. 6, no. 2, pp. 65–70, 1979, doi:10.2307/4615733.",
}


# ------------------------------------------------------------------ front matter
def cover(P: Paper):
    d = P.doc
    sec = d.sections[0]
    sec.different_first_page_header_footer = False
    blank = "＿＿＿＿＿＿＿＿"
    L.para(d, "", style="置中", space_before=72)
    L.para(d, f"{blank}大學", style="置中", size=20)
    L.para(d, f"{blank}學系", style="置中", size=32, space_before=3)
    L.para(d, "專題研究報告", style="置中", size=32, space_before=3)
    L.para(d, "", style="置中", space_before=48)
    L.para(d, TITLE, style="置中", size=24, bold=True)
    L.para(d, SUBTITLE, style="置中", size=18, space_before=6)
    L.para(d, "", style="置中", space_before=96)
    L.para(d, f"指導教授：{blank}", style="置中", size=22)
    L.para(d, f"學生：{blank}", style="置中", size=22, space_before=12)
    L.para(d, f"學號：{blank}", style="置中", size=22, space_before=6)
    L.para(d, "", style="置中", space_before=72)
    L.para(d, "中華民國一一五年十一月", style="置中", size=16)


def front_matter(P: Paper):
    P.front_section()
    P.front_h1("誌謝")
    P.p(f"本專題得以完成，首先感謝指導教授{P.blank('advisor')}老師在研究方向、實驗設計與論文寫作上的耐心指導，"
        "尤其提醒我們「每個答案都要能追溯到原始證據」與「先寫下要驗證的假設，再動手實作」，成為整個專題的工作原則。")
    P.p(f"感謝{P.blank('ack1')}、{P.blank('ack2')}與{P.blank('ack3')}在情境設計、標註檢查與展示演練中提供的協助，"
        "也感謝家人與同學在專題期間的支持。專題過程使用了多種 AI 工具輔助程式開發與文件整理（見第五章），"
        "所有實驗數字均由程式自原始紀錄重算並逐一核對來源，文責由作者自負。")

    P.page_break()
    P.front_h1("摘要")
    e3wp, e3a2 = P.gv("E3", "B1", "wrong_person_s"), P.gv("E3", "A2", "wrong_person_s")
    P.p("監視系統常需要在多台攝影機之間找到符合條件的人，並在目標離開畫面時判斷下一台該看哪裡。"
        "本專題建立「Agent AI 驅動之智慧監控數位孿生系統」：以電腦合成的室內外場景作為監控場域的數位孿生，"
        "定位為合成場景的模擬驗證平台，尚未與真實場域同步，用來比較 Agent AI 與簡單規則的多鏡頭目標搜尋與追蹤。"
        "系統涵蓋五項功能：依條件找攝影機（Q1）、在畫面中找人（Q2）、"
        "解析使用者問句（Q3）、判斷影格是否含目標（Q4），以及目標離開時決定換哪台攝影機（Q5），"
        "並要求每個答案都能追溯到原始偵測與影格。系統以 RT-DETR 建立離線偵測索引，"
        "以紅色衣著條件、地面投影與 4 公尺距離閘門逐格追蹤，並依鏡頭拓撲圖決定換鏡，稱為規則方法 B1。")
    P.p(f"為檢驗大型語言模型或視覺語言模型的 Agent 能否改善換鏡決策，本研究在合成三維場景的困難劇本上進行六組預先登記的對照實驗，"
        f"所有組別共用同一份凍結偵測與同一個評分器。在 {P.v('corpus.hard.segments')} 段、{P.v('corpus.hard.dp')} 個決策點的困難劇本上，"
        f"規則方法的錯人秒為 {e3wp} 秒，依附在追蹤器上的看圖 Agent 為 {e3a2} 秒，"
        f"錯人秒差為 {P.v('E3.H1.錯人秒差')}（95% 區間 {P.t['hypotheses.csv'][0]['interval']}），假設不成立；"
        f"完全開放的 Agent 與加入延遲的模擬即時版本同樣不成立。針對 Agent 跟錯後常延續同一錯人的現象設計的去錨定實驗，"
        f"在新的 {P.v('corpus.e6.segments')} 段劇本上，去錨定相對原版無法判斷，改良組相對規則不成立。"
        "本機決策器在原題目設計下輸給規則，原因是請求中的資訊少於規則；"
        "改為資訊分級的公平對照（28 段劇本，因預先登記的檢定未能定論、設計主組沒有執行閉迴路且評分與預登設計有偏離，標為探索性）後，"
        "模型單點判斷與同級資訊的規則相近（laya typed 版 L2 答對 57／116，同級規則 56／116；依預登設計重算的主組 L1 為 55／116），錯在接回追蹤：閉迴路立即採用模型建議造成更多錯鏡。"
        f"最後的視覺輪巡實驗讓可看圖的本機小型模型自主選人：題目修正後，2 個以上候選的 {P.v('E8_VEGA.stop.rounds_2plus')} 輪全部棄答，"
        f"觸發預先宣告的停止規則，開環選擇命中 {P.v('E8_VEGA.choice.vega_choice_hits')}／{P.v('E8_VEGA.choice.rounds_2plus')}，"
        f"接近隨機期望的 {P.v('E8_VEGA.choice.uniform_random_expected_hits')}；"
        f"端到端暖機延遲 p50／p95 為 {P.v('E8_VEGA.latency.end_to_end_warm_p50_s', '.3f')}／{P.v('E8_VEGA.latency.end_to_end_warm_p95_s', '.3f')} 秒，延遲可行。"
        f"換用雲端看圖模型的補充實驗中，同樣的單次選人命中 {P.v('E8B.OAI.hits')}／{P.v('E8B.OAI.rounds_2plus')}，判定可用；"
        f"本機 Qwen 7B 為 {P.v('E8B.QWEN7B.hits')}／{P.v('E8B.QWEN7B.rounds_2plus')}，判定不可用；這是單點選人，不是追蹤閉迴路。")
    P.p(f"綜合而言，在本研究的場景與配置下，計入延遲時規則方法 B1 最穩（兩批主要測試的跟對時間比例為 {float(P.g('E3', 'B1')['follow_rate']) * 100:.1f}% 與 {float(P.g('E8', 'B1')['follow_rate']) * 100:.1f}%），"
        "展示系統以 B1 為預設；雲端看圖 Agent 的失敗來自目標不在畫面時仍選人、錯選鏡頭、被前次答案綁住與延遲，逐格辨識並不差；"
        "資訊分級實驗（探索性，預登單點檢定無法判斷）中，模型單點答對數與同級規則相近，不輸規則，錯在接回追蹤。"
        "本研究也提供可追溯的實驗數據資料包與預先登記流程，作為後續驗證改良策略的基礎。")
    P.p(f"錯誤拆解顯示 B1 的同鏡頭錯人有 {P.v('trk.s0.same_color_share')}% 是同色人物混淆，因此本研究的探索性後續研究改讓模型提供證據、由追蹤器整合，"
        "並以外觀屬性與預訓練行人重識別分辨同色人物、以兩兩比對提供附信心分級的證據。"
        "結果依預先登記門檻部分通過（屬性＋重識別判為部分通過；兩兩比對通過閉迴路門檻，其信心因校準誤差超標判為不可用），未構成改善證據：但錯人秒下降的區間含 0、盲區誤鎖增加、信心校準不可用；"
        "兩兩比對尚未實際呼叫看圖模型，重識別只作評估用途，身分一律未確認；多人聯合追蹤的成效評估進行中（待補）。")
    P.p("**關鍵詞：多鏡頭追蹤、換鏡決策、RT-DETR、規則方法、Agent 決策器、視覺語言模型、預先登記、可追溯性**",
        indent=False)

    P.toc_pages()


# ------------------------------------------------------------------ chapter 1
def chapter1(P: Paper):
    P.h1("緒論")
    P.h2("研究背景")
    P.p("大型場域常同時佈設數十台攝影機，值班人員要在多個畫面之間找到特定人物、確認他是否仍在畫面中，"
        "並在他走出視野時判斷下一台該看哪裡。這類工作包含三個層次：在單一畫面中偵測與辨識人物、"
        f"在同一台攝影機內跨影格串接軌跡，以及在多台攝影機之間交接目標 {P.cite('mtmct')}。"
        f"近年以 Transformer 為基礎的偵測器如 DETR 已能端到端輸出人物框，RT-DETR 更達到即時速度 {P.cite('detr', 'rtdetr')}，"
        f"多目標追蹤方法如 SORT、DeepSORT、ByteTrack 也能在單一鏡頭內穩定串接 {P.cite('sort', 'deepsort', 'bytetrack')}；"
        "然而「目標離開時要換到哪台攝影機」仍高度依賴場域的鏡頭配置與人員經驗。")
    P.p(f"另一方面，大型語言模型與視覺語言模型展現了看圖回答與工具使用的能力 {P.cite('gpt4', 'llava', 'qwenvl')}，"
        f"以模型為核心、會讀取環境並做決策的 Agent 也被大量研究 {P.cite('react', 'agent_survey')}。"
        "一個自然的問題是：讓 Agent 看畫面、讀鏡頭配置，能否比手寫規則更快、更準地完成換鏡決策？")
    P.p("本專題把「數位孿生」定位為合成場景的模擬驗證平台：以電腦合成的室內外場景複製監控場域的鏡頭配置與人流，"
        "讓規則與 Agent 在同一批影像上以同一個評分器公平比較；它沒有與任何真實場域即時同步，因此本研究的結論只適用於模擬驗證。")
    P.h2("研究動機")
    P.p("在實作展示系統的過程中，我們發現兩種直覺相互拉扯。一方面，規則方法簡單、可解釋、不需要付費呼叫，"
        "但面對相似衣著的人交錯、長時間遮擋與多個出口分岔時，似乎缺乏彈性；另一方面，Agent 看起來能處理這些複雜情況，"
        "卻有延遲、費用與「答案從哪裡來」難以追溯的問題。若沒有嚴謹的對照，很容易只憑幾個成功案例就宣稱 Agent 較好。"
        "因此本專題除了完成系統，也把「規則與 Agent 誰較好」當成需要預先登記、以共同評分器檢驗的研究問題。")
    P.h2("研究目的")
    P.bullets(["完成多鏡頭目標搜尋與追蹤系統，涵蓋 Q1 依條件找攝影機、Q2 找人、Q3 解析問句、Q4 判斷影格是否含目標、"
               "Q5 決定換鏡，且每個答案都能追溯到原始偵測與影格。",
               "提出並實作以 RT-DETR 偵測、顏色條件、地面投影與鏡頭拓撲圖為核心的規則追蹤與換鏡方法（B1）。",
               "以預先登記的對照實驗，比較 B1 與多種 Agent 決策器（雲端 API 模型、本機模型）在困難劇本上的追蹤與換鏡表現，"
               "並分析 Agent 失敗或成功的原因。",
               "整理可追溯的實驗數據資料包，使每個數字都能回溯到來源檔案。"])
    P.h2("研究範圍與限制")
    P.p(f"本研究的影像來自合成三維場景的渲染畫面：每段劇本有 {P.v('corpus.cameras')} 台鏡頭、解析度 320×180、"
        f"取樣頻率 {P.v('corpus.fps')} Hz。目標以「紅色上衣」等外觀條件指定，系統只回報條件相符的候選，"
        "不確認身分（身分一律標為未確認）；鏡頭拓撲圖只表示依配置可能連通，不代表人體可通行或碰撞安全。"
        "Agent 模式預設關閉，只在對照實驗中啟用；送往外部模型的只有渲染合成畫面，真實人物影像不外送。"
        "實驗的正解（GT）只在評分端讀取，不進入任何推論、排序或提示。"
        "合成場景是監控場域的數位孿生，但只作模擬驗證，沒有與真實場域的感測或狀態同步，結論不能直接推到真實場域。")
    P.h2("研究方法")
    P.p("本研究採「系統實作＋預先登記實驗」的方法。系統部分先定義資料契約與介面，再實作偵測索引、鏡頭拓撲圖、"
        "問句解析與規則追蹤。實驗部分在看任何結果之前，先以文件登記假設、組別、指標、判定門檻與統計方法，"
        f"再以凍結的輸入執行，最後以同一個評分器計分。統計上以劇本為群集做 bootstrap 區間 {P.cite('efron')}、"
        f"以 McNemar 檢定比較決策點對錯 {P.cite('mcnemar')}，多個主要假設以 Holm 方法校正 {P.cite('holm')}。")
    P.h2("研究流程")
    lab = P.next_fig()
    P.p(f"研究流程如{lab}所示：先定義問題與可追溯原則，接著實作系統與評估工具，再依序執行六組對照實驗，"
        "每組實驗的結論都回饋到下一組的設計。")
    P.fig("research_flow", "研究流程")
    P.h2("章節結構")
    P.p("第二章回顧物件偵測、多目標與跨鏡頭追蹤、視覺語言模型 Agent 與本機決策模型的相關文獻。"
        "第三章說明本研究的主要方法：系統架構、偵測索引、鏡頭拓撲圖與規則追蹤換鏡方法 B1，以及共用的評分方法。"
        "第四章依序報告六組對照實驗的設計、指標、結果與討論，並在 4.8 節報告追蹤架構重設計的探索性後續研究。第五章總結研究結論、限制、成果、貢獻與後續方向，"
        "並說明專題過程導入的 AI 工具。附錄提供實驗名稱對照、逐段結果、數字來源與資料包說明。")


# ------------------------------------------------------------------ chapter 2
def chapter2(P: Paper):
    P.h1("相關文獻回顧")
    P.h2("物件偵測：從 DETR 到 RT-DETR")
    P.p(f"DETR 把物件偵測視為集合預測問題，以 Transformer 編碼器－解碼器直接輸出一組物件框，"
        f"並用二分圖匹配計算損失，省去錨框與非極大值抑制等人工設計 {P.cite('detr')}。"
        f"Transformer 在影像上的成功也見於 ViT 等以影像區塊為序列的架構 {P.cite('vit')}。"
        f"DETR 的缺點是收斂慢、推論成本高；RT-DETR 以高效率的混合編碼器與查詢選擇改良，"
        f"在維持端到端特性的同時達到即時速度 {P.cite('rtdetr')}。本研究採用 RT-DETR 的 R18 骨幹建立離線偵測索引，"
        "且不另做非極大值抑制，正是利用其端到端輸出的特性。")
    P.h2("單鏡頭多目標追蹤")
    P.p(f"SORT 以卡爾曼濾波預測位置、以框的重疊度做匈牙利匹配，證明「好的偵測加簡單的關聯」即可達到即時追蹤 {P.cite('sort')}。"
        f"DeepSORT 加入外觀特徵，減少遮擋後的身分切換 {P.cite('deepsort')}；"
        f"ByteTrack 則把低分偵測框也納入第二階段關聯，改善被遮擋目標的連續性 {P.cite('bytetrack')}。"
        "這些方法處理的是同一台鏡頭內的串接；本研究的規則方法同樣採用「偵測＋簡單關聯」的精神，"
        "但關聯依據是投影到地面的位置與顏色條件，以便跨鏡頭共用同一個座標系。")
    P.h2("跨鏡頭追蹤與人物重識別")
    P.p(f"多目標多鏡頭追蹤（MTMCT）需要把不同鏡頭的軌跡串成同一人，Ristani 等人提出相應的評估指標與資料集 {P.cite('mtmct')}。"
        f"跨鏡頭串接常仰賴人物重識別（Re-ID）：從外觀特徵判斷兩張影像是否為同一人 {P.cite('reid_past', 'reid_survey')}。"
        "Re-ID 在相似衣著、光線變化與遮擋下仍有困難，且「判斷為同一人」涉及身分確認。"
        "本研究的第一版刻意不做 Re-ID 與身分確認，只以使用者指定的外觀條件（紅色上衣）找候選，"
        "再以地面位置連續性與鏡頭拓撲限制換鏡，所有跨鏡頭結果都標為條件相符的候選。")
    P.h2("大型語言模型與視覺語言模型 Agent")
    P.p(f"GPT-4 等大型模型可接受影像與文字輸入，展現多種專業測驗上的能力 {P.cite('gpt4')}；"
        f"LLaVA 以視覺指令微調連接影像編碼器與語言模型 {P.cite('llava')}，"
        f"Qwen-VL 與 Qwen2.5-VL 則在定位、文字辨識與結構化輸出上進一步強化 {P.cite('qwenvl', 'qwen25vl')}。"
        f"ReAct 讓模型交錯產生推理與行動，成為 Agent 設計的常見範式 {P.cite('react')}，"
        f"相關綜述整理了以大型語言模型為核心的自主 Agent 在規劃、記憶與工具使用上的設計 {P.cite('agent_survey')}。"
        "這些研究多以問答或任務完成率評估，較少在「連續追蹤、錯誤會延續」的閉迴路情境下，與簡單規則做預先登記的公平比較；"
        "本研究即補上這個比較。")
    P.h2("本機決策模型：Laya 與 Vega")
    P.p(f"Laya 是以 ModernBERT 編碼器 {P.cite('modernbert')} 為基礎的非自迴歸決策模型：輸入一段狀態與帶型別的問題，"
        f"一次前向傳遞輸出選項與機率，不生成文字，因此延遲很低 {P.cite('laya')}。"
        f"Vega 是同一系列中可接受影像輸入的後端，以凍結的讀取模型加上小型決策引擎回答帶型別的問題 {P.cite('vega')}。"
        "這類模型適合部署在本機做低延遲決策，但輸入長度有上限，選項格式與資訊量會直接影響決策品質，"
        "這是本研究第四章本機決策器實驗的重點之一。")
    P.h2("統計方法")
    P.p(f"本研究的比較以劇本為獨立單位。區間估計採段群集 bootstrap {P.cite('efron')}，"
        f"決策點的成對對錯以 McNemar 檢定 {P.cite('mcnemar')}；新劇本的實驗以劇本家族為單位做符號翻轉檢定，"
        f"多個主要假設以 Holm 逐步校正控制整體型一錯誤 {P.cite('holm')}。"
        "當一個假設需要多個條件同時成立（例如錯人較少且跟對時間比例不降），採交集－聯集檢定，取各元件 p 值的最大值。")
    P.h2("小結")
    P.p("既有研究提供了偵測、單鏡頭追蹤、跨鏡頭重識別與 Agent 的各自進展，但較少回答「在多鏡頭換鏡這個閉迴路決策上，"
        "Agent 是否優於簡單規則」。本研究的定位是：以可追溯的規則系統為主要方法，並以預先登記、共用評分器的實驗，"
        "把雲端與本機 Agent 當成對照組檢驗。")


# ------------------------------------------------------------------ chapter 3
def chapter3(P: Paper):
    P.h1("論文主體：可追溯的規則追蹤與換鏡方法")
    P.h2("問題定義")
    P.p("給定多台攝影機的同步影像與一句使用者問句（例如「找穿紅衣的人，並跟著他」），系統需完成："
        "Q3 把問句解析成結構化查詢；Q1 找出符合條件的攝影機與時段；Q2 選定追蹤起點；"
        "Q4 在每一影格判斷目標是否出現、出現在哪個框；Q5 在目標離開目前鏡頭時決定是否換鏡、換到哪台。"
        "系統輸出每個時刻「目前顯示的鏡頭與框」，以及每個決策引用的來源觀測與雜湊值。")
    P.h2("系統架構")
    lab = P.next_fig()
    P.p(f"系統架構如{lab}。資料層是多鏡頭影像；偵測索引一律離線建立，查詢時不補做推論；"
        "鏡頭拓撲圖由場景配置產生、經獨立檢查與核准後凍結。問句先經 Q3 規則解析，再交給 Q1 找鏡頭或 Q2 選起點；"
        "B1 追蹤器讀取偵測索引與拓撲圖，完成 Q4 的逐格判斷與 Q5 的換鏡。Agent 決策器只作為對照組，預設關閉；"
        "啟用時所有付費呼叫都經過預算守門，先試算費用，逾時、格式錯誤或被拒絕時退回規則答案並記錄原因。"
        "評分端是唯一能讀取正解的元件，推論端的程式不得匯入評分模組，以測試檢查。")
    P.fig("architecture", "系統架構（藍色為主要方法，橘色為對照組；影像來自合成場景，作為監控場域的數位孿生）")
    P.h2("偵測索引")
    P.p(f"每段劇本的每台鏡頭以 {P.v('corpus.fps')} Hz 取樣（每個 tick 為 {int(int(P.v('tick_us')) / 1000)} 毫秒），"
        "影格先經雜湊驗證，再以 RT-DETR R18（letterbox 縮放）偵測人物，記錄框、分數與上半身 HSV 顏色判定。"
        f"人物框的分數門檻為 {P.v('min_score')}（入口鏡頭較低）。所有組別讀取同一份凍結的偵測索引與影像位元組，"
        "不各自重新偵測，以確保比較的差異只來自決策方式。")
    P.h2("鏡頭拓撲圖")
    P.p("拓撲圖分兩層：區域連通圖描述場景中哪些區域相鄰，鏡頭轉移圖描述目標從一台鏡頭離開後可能出現在哪些鏡頭，"
        "並附各鏡頭的位置、朝向、視野與地面覆蓋多邊形（由校正參數投影得到）。"
        "失聯時的候選鏡頭由拓撲圖加上固定的排序鍵決定，屬於決定性排序：同樣的輸入一定得到同樣的順序，便於重播與稽核。")
    P.h2("規則追蹤與換鏡方法 B1")
    lab = P.next_fig()
    P.p(f"B1 的逐格流程如{lab}。每個 tick 先保留顏色符合條件（紅色）且能投影到地面的候選框，"
        "以框底中點經校正參數投影成地面座標 x。設上一刻的估計位置為 p，閘門半徑 r，候選集合為 C，"
        "B1 選擇距離最近且落在閘門內的候選：")
    eq1 = P.eq("c* = arg min ‖x_c − p‖，其中 c ∈ C 且 ‖x_c − p‖ ≤ r")
    P.p(f"本研究使用 r = {P.v('gate_m')} 公尺（{eq1}）。若找到 c*，就以其地面位置更新估計、失聯計數歸零；"
        "若閘門內沒有候選，失聯計數加一，達門檻後進入 LOST 狀態。追蹤中若目前鏡頭連續數格看不到目標，"
        "而其他鏡頭看得到，就切到看得到目標的鏡頭中框最大的一台（SWITCH）；進入 LOST 後，只要任一鏡頭重新出現閘門內的紅色候選就接回並記錄 REACQUIRE；"
        "拓撲圖的候選順序另行記錄，作為失聯時搜尋鏡頭的排序依據。B1 內建三個先驗：目標是紅色、人不會瞬移、沒有合格候選就不選。")
    P.p(f"關於閘門半徑 r：{P.v('gate_m')} 公尺是工程設定值，不是調校結果；追蹤器類別的預設為 {P.v('trk.gate.class_default_m')} 公尺，"
        f"即時排程重播時設為 {P.v('gate_m')} 公尺，兩者都沒有在本研究的劇本上掃描或最佳化。量級可由展示系統兩段固定輸入的量測說明："
        f"{P.v('trk.relock.speed_n')} 組相鄰觀測的投影位置換算為速度，中位數 {P.v('trk.relock.speed_p50', '.2f')} 公尺／秒、"
        f"第 95 百分位 {P.v('trk.relock.speed_p95', '.2f')} 公尺／秒（含逐格選框與投影的變動，沒有和真實移動分開，只是這兩段輸入的描述量，不能用來推定真實步速或證成這個半徑）。"
        "此設定的限制是：閘門以候選的地面投影位置與上一刻估計位置的距離判斷；估計位置因失聯或選錯而偏離目標超過閘門半徑時，目標所在的候選落在閘門外、不會被採納，無法在原位置附近接回。"
        "顏色與距離是不需額外呼叫決策模型的最小訊號；它的弱點是同色混淆，第四章的錯誤拆解會顯示 B1 的同鏡頭錯人幾乎都是這一類。")
    P.fig("tracking_flow", "B1 逐格追蹤與換鏡流程，以及對照組的交接點")
    P.h2("Agent 決策器的介入介面（對照組）")
    P.p("為了公平比較，Agent 不取代偵測器，而是在交接點讀取與 B1 相同的偵測與影格，回答下列其中一種："
        "SELECT（選某個候選框）、NOT_VISIBLE（目標不在任何鏡頭）、KEEP 或 UNCERTAIN（維持現狀），"
        "部分設計另允許 OWN_BOX（自行畫框）或下一台鏡頭的提示。交接點依實驗而定，包括失聯（LOST）、"
        "4 公尺內有兩個以上相似候選（AMBIGUOUS）、B1 換鏡（SWITCH）與定期複查。"
        "被採用的 SELECT 會重設追蹤器的位置與鏡頭，之後由追蹤器繼續；這個「答案如何接回追蹤器」的設計，"
        "在第四章被證明對結果影響很大。")
    P.h2("評分方法")
    P.p("所有實驗共用同一個評分器（檔案雜湊已固定，見附錄四）。每個 tick 依顯示的鏡頭與框分類：")
    P.bullets(["CORRECT：顯示的鏡頭看得到目標，且框命中（框中心在正解身體框內，或 IoU ≥ 0.3）；"
               "偵測閃斷時只保留鏡頭、沒有框的那一刻，顯示的鏡頭此刻或前後 0.6 秒內看得到目標也算；"
               "即時模式沒有框、只有位置估計時，估計在目標 1.5 公尺內也算。",
               "WRONG_PERSON：顯示的鏡頭看得到目標，但框沒有命中目標（不一定框在別人身上）；"
               "即時模式的位置估計則是落在別人 1.5 公尺內。",
               "WRONG_CAMERA：顯示的鏡頭看不到目標，但別台看得到（錯鏡頭）。",
               "LOST：目標看得見，系統卻沒有顯示。",
               "MISLOCALIZED：鏡頭對，但框只有中心在目標上、IoU < 0.3（只在 IoU 穩健性準則下計），"
               "或即時模式的位置估計既不在目標、也不在別人 1.5 公尺內；主準則下只有後者會出現。",
               "FALSE_LOCK：目標在所有鏡頭都看不見，系統仍顯示某人（盲區誤鎖，不計入可見分母）。",
               "BLIND_OK：目標在所有鏡頭都看不見，系統也沒有顯示。",
               "BLIND_HOLD：目標在所有鏡頭都看不見，系統因偵測閃斷只保留鏡頭、沒有框，而該鏡頭前後 0.6 秒內看得到目標；"
               "不算錯，也不計入分母（不符合這個條件的顯示是 FALSE_LOCK）。",
               "GT_UNKNOWN：顯示了框，顯示的鏡頭看得到目標，但該刻缺少正解身體框，無法評分；另外計數，不計入分母。"])
    P.p("主要指標定義如下，其中 N_x 表示類別 x 的 tick 數，Δt 為 tick 長度。跟對時間比例的意思是：目標看得到的時間裡，正確框到目標的比例：")
    eq2 = P.eq("跟對時間比例 = N_CORRECT ／（N_CORRECT＋N_MISLOCALIZED＋N_WRONG_PERSON＋N_WRONG_CAMERA＋N_LOST）")
    eq3 = P.eq("錯人秒 =（N_WRONG_PERSON＋N_WRONG_CAMERA）× Δt")
    P.p(f"跟對時間比例（{eq2}）衡量在目標可見時正確顯示的比例；錯人秒（{eq3}）是主要的錯誤指標，其中錯鏡頭的部分另外拆出。"
        "失聯秒與盲區誤鎖秒分開報告，以免系統靠「少顯示」降低錯人秒。"
        "決策點正確的定義是：在決策點的評估窗內至少有一個 CORRECT tick，且沒有錯人或錯鏡頭 tick；"
        "Agent 組重複 K=3 次時取多數決。")
    P.p("這幾個指標的基本定義與讀法如下（以評分器程式為準；跟對時間比例在資料包與實驗文件中稱為跟對率）：")
    P.bullets([
        "分母是可見 tick：正解上目標至少在一台鏡頭看得到的 tick，也就是 CORRECT、MISLOCALIZED、WRONG_PERSON、WRONG_CAMERA、"
        "LOST 五類的總和。目標走進盲區、所有鏡頭都看不到的時間不在分母：那時不顯示是 BLIND_OK，顯示了是 FALSE_LOCK（盲區誤鎖），"
        "只保留鏡頭是 BLIND_HOLD。GT_UNKNOWN 另外計數。多個劇本合併時，跟對時間比例以可見 tick 加權。",
        "跟對時間比例 100% 的意思是：目標在任何一台鏡頭看得到的每一刻，系統都在一台看得到目標的鏡頭上框對它。"
        "它不要求目標被所有看得到的鏡頭框到，也不代表身分已確認（身分一律 UNCONFIRMED）。",
        "錯人秒是顯示了、但顯示錯的時間：顯示的鏡頭看得到目標、框卻沒命中（WRONG_PERSON），加上顯示的鏡頭根本看不到目標（WRONG_CAMERA）；"
        "錯鏡頭秒另外列出。同色混淆秒是同鏡頭錯人中、框落在與目標同色系衣著的角色上的秒數，不含錯鏡頭。",
        "盲區誤鎖秒是目標哪裡都看不到時仍顯示某人的時間，不計入可見分母，所以不會拉低跟對時間比例，必須另外報告。",
        "失聯秒是目標看得到、系統卻沒有顯示的時間。它不是錯誤顯示，但會直接壓低跟對時間比例；"
        "一個系統可以靠少顯示降低錯人秒，代價是失聯秒上升，所以四個量要一起讀。",
        "在這批資料與追蹤架構後續研究的發問、顯示設定下，即使看圖模型的答案完全正確、立即送達，跟對時間比例也沒有到 100%："
        "取得目標之前、偵測器沒有框到目標、同一人的框被拆成兩個觀測，以及兩次發問之間信念不足以顯示的時間，都仍是失聯。"
        "這是描述性的分類，不是因果分析；這個參照組的失聯分解見 docs/evaluation/TRACKER_LOST_DECOMP_MULTICAM_20261201.md。",
    ])
    P.p("需要多個條件同時成立的主要假設採交集－聯集檢定，假設 h 的 p 值為各元件單尾 p 值的最大值，"
        "再對兩個主要假設做 Holm 校正：")
    eq4 = P.eq("p_h = max(p_h,1, p_h,2, …, p_h,k)")
    eq5 = P.eq("p_(1) ≤ α／2 且 p_(2) ≤ α，整體單尾 α = 0.025")
    P.p(f"{eq4} 中各元件以劇本家族為單位做符號翻轉檢定；{eq5} 是兩個主要假設時的 Holm 門檻（較小的 p 值須 ≤ 0.0125）。"
        "判定只用四種字眼：成立、不成立、無法判斷、探索性；「無法判斷」不等於「沒有差異」。")
    P.h2("功能驗收：問句解析與檢索")
    P.p(f"Q1–Q3 在規則模式下以 20 句事先寫好預期答案的問句驗收（含查無、模糊、否定與不支援語意）。"
        f"解析結果逐句符合預期 {P.v('q13.parse')}；六個落差中，多數是預期表把另一組鏡頭誤列為本段鏡頭，"
        f"系統正確要求澄清。真正進入檢索的 7 題全部符合預期答案（{P.v('q13.retrieval')}）。"
        "這是這 20 題的功能驗收，不推論整體準確率。")


# ------------------------------------------------------------------ chapter 4
def grp_row(P: Paper, exp, grp, label, fields, fmts):
    out = [label]
    for fld, fm in zip(fields, fmts):
        val = P.g(exp, grp)[fld]
        if val == "":
            out.append("—")
            continue
        P.gv(exp, grp, fld)
        out.append(format(float(val), fm) if fm else val)
    return out


def sp_pick(P: Paper, model: str, level: str) -> str:
    x = next(s for s in P.t["e8_single_point.csv"]
             if s["model"] == model and s["level"] == level and s["scoring"].startswith("E8 Mac"))
    P.used[f"E8.single.{model}.{level}"] = f"{x['source_path']}:{x['source_line']}"
    return x["correct_majority"]


def _red(P: Paper, key: str) -> str:
    r, lo, hi = (float(P.v(f"trk.closed.{key}.{k}")) for k in ("reduction_pct", "ci_lo_pct", "ci_hi_pct"))
    return f"{r:.1f}%（{lo:.1f}～{hi:.1f}%）".replace("-", "−")


def tracking_followup(P: Paper):
    """4.8 Follow-up on the tracking architecture (exploratory). Numbers come from the trk.* keys of the data pack."""
    c = lambda k, f: P.v(f"trk.closed.{k}", f)  # noqa: E731
    P.h2("追蹤架構重設計的後續研究（探索性）")
    P.p("前面的實驗中，依附整合與完全開放的 Agent 錯在目標不在時仍選人、選錯鏡頭與答案被追蹤器延續；資訊分級實驗（探索性）中，模型單點判斷與規則相近，錯在接回追蹤。本節以同一批 28 段劇本、"
        f"{P.v('corpus.e8.dp')} 個決策點的凍結輸入，檢查另一種分工：模型不選框，改提供證據，由追蹤器整合。"
        "全部分析都是探索性的：同一批資料、沒有多重比較校正，不改變前述任何判定；不付費、不呼叫看圖模型、未渲染新場景（沿用既有場景，其中 14 段劇本的影格依同一流程重產並驗證逐位元相同）。"
        "身分一律標為未確認，規則方法 B1 仍是展示系統的預設。")
    P.h3("錯誤拆解與完美答案上限")
    P.p(f"在這 28 段上，B1 的錯人秒為 {c('b1.wrong_person_s', '.1f')} 秒，其中錯鏡 {c('b1.wrong_camera_s', '.1f')} 秒、同鏡頭錯人 {P.v('trk.s0.wp_total_s')} 秒；"
        f"另有盲區誤鎖 {P.v('trk.s0.fl_total_s')} 秒。拆解後有三個發現。第一，同鏡頭錯人中有 {P.v('trk.s0.same_color_share')}% 是同色混淆，"
        f"也就是框到另外兩位同為紅色系的人。第二，盲區誤鎖中有 {P.v('trk.s0.fl_same_color_share')}% 鎖在這兩位同色人物身上，"
        f"{P.v('trk.s0.fl_from_prior_error_share')}% 由前一個錯誤延續而來。第三，錯鏡 {P.v('trk.s0.wc_total_s')} 秒中只有 {P.v('trk.s0.wc_toofast_share')}%（{P.v('trk.s0.wc_toofast_s')} 秒）在鏡頭拓撲或速度上不可能，低於預先登記要求優先處理運動限制的 {P.v('trk.thr.wc_priority')}%，"
        "這是從最後一次跟對到進入錯鏡之間、依投影位置與速度先驗的判斷；拓撲圖是全連通的，本批沒有拓撲上不可達的錯鏡；"
        f"若改成逐步檢查速度，這個比例變為 {P.v('trk.s0.wc_stepwise_share')}%（{P.v('trk.s0.wc_stepwise_s')} 秒），會跨過該門檻，結論取決於限制套在哪裡，跳動的來源（換錯人或投影誤差）也未查明，不能據此判斷實體可通行性。這些比例說明錯在哪些人身上，不能說明更強的外觀特徵分得開他們，後者要由下面的評估回答；"
        "此外 B1 只拿判為紅色的候選做關聯，紅色篩選造成多少集中現象沒有隔離。")
    P.p(f"為了估計「模型若答對」的上限，另在現行詢問時機與套用方式下，讓一個依正解合成答案的完美回答者（只在評分端使用）取代模型。"
        f"錯人秒由 {c('b1.wrong_person_s', '.1f')} 降到 {P.v('trk.s0.oracle.wrong_person_s')} 秒，降低 {P.v('trk.s0.oracle.reduction_pct')}%"
        f"（劇本家族群集 bootstrap 95% 區間 {P.v('trk.s0.oracle.ci_lo_pct')}～{P.v('trk.s0.oracle.ci_hi_pct')}%），"
        f"但盲區誤鎖仍有 {P.v('trk.s0.oracle.blind_false_lock_s')} 秒。這是零延遲、使用正解的假想回答者，本次沒有驗證任何實際模型能達到這個結果；"
        "它只用來決定值得優先投入的方向。")
    P.h3("外觀屬性與預訓練行人重識別")
    P.p(f"針對同色混淆，評估三種外觀證據：外觀屬性（色相量測、背包、胸章，以使用者給定的目標描述作為查詢條件；目前產品的查詢條件只有顏色，這是一項假設）、"
        f"預訓練行人重識別（公開的 OSNet-AIN 模型，以 MSMT17 預訓練、不微調 {P.cite('reid_past', 'reid_survey')}），以及兩者合併。"
        "分數經自監督校準換成對數似然比：訓練對由系統自己的偵測產生（同一人取自同一時點跨鏡、地面位置相距 0.5 公尺內且互為最近框的偵測，或同鏡頭逐格連續串接滿 2 秒（每一步下一格恰有一個框的重疊度 ≥ 0.3）；不同人取自同一時點同鏡頭、框重疊度低於 0.1 的偵測，或同一時點不同鏡頭、地面位置相距 3 公尺以上的偵測），"
        "留一個劇本家族交叉，不使用正解。重識別模型只作評估用途，不進入展示系統與產品路徑。"
        f"單點量測取凍結 B1 軌跡上的詢問時點（失聯、換鏡、歧義，共 {P.v('trk.asks')} 次）；閉迴路則讓回答者在各自軌跡的相同三種時點回答，沿用前述介面、零延遲，詢問次數會隨軌跡改變。")
    rows = [[lab, P.v(f"trk.single.{k}.auc_vs_a", ".3f"), P.v(f"trk.single.{k}.auc_vs_b", ".3f"), P.v(f"trk.single.{k}.top1", ".3f")]
            for k, lab in (("attr", "外觀屬性"), ("reid", "預訓練重識別"), ("both", "屬性＋重識別"))]
    t1 = P.tab("外觀證據的單點可分性（詢問時點，AUC 越接近 1 越能分開目標與同色者）",
               ["方法", "目標對同色者甲", "目標對同色者乙", "首選為目標的比例"], rows, [4.2, 3.4, 3.4, 3.6],
               source="docs/evaluation/TRACKER_N6_N5_20261130.md#11（trk.single.*）")
    names = (("b1", "規則 B1"), ("attr", "外觀屬性"), ("reid", "預訓練重識別"), ("both", "屬性＋重識別"), ("pair", "兩兩比對（信心分級）"),
             ("oracle", "完美答案（上限）"))
    verdict = {"b1": "—", "attr": "不通過", "reid": "不通過", "both": "通過", "pair": "通過", "oracle": "（不參與判定）"}
    rows = []
    for k, lab in names:
        rows.append([lab, c(f"{k}.follow_rate_pct", ".2f"), c(f"{k}.wrong_person_s", ".1f"), c(f"{k}.same_color_s", ".1f"),
                     c(f"{k}.blind_false_lock_s", ".1f"), c(f"{k}.dp_correct", None),
                     "—" if k in ("b1", "oracle") else _red(P, k), verdict[k]])
    t2 = P.tab("外觀證據接進 B1 的閉迴路結果（28 段合計）",
               ["組別", "跟對時間比例（%）", "錯人秒", "同色混淆秒", "盲區誤鎖秒", "決策點對（/116）", "錯人秒下降（95% 區間）", "閉迴路門檻"],
               rows, [2.9, 1.7, 1.2, 1.5, 1.5, 1.5, 3.0, 1.6], size=9,
               source="docs/evaluation/TRACKER_N6_N5_20261130.md#12（trk.closed.*）")
    lab = P.next_fig()
    P.p(f"預先登記的門檻有兩層。單點：目標對兩位同色者的 AUC 都要 ≥ {P.v('trk.thr.auc', '.2f')}。閉迴路：錯人秒不超過 B1 的 {float(P.v('trk.thr.wp_ratio')) * 100:.0f}%、"
        f"同色混淆秒低於 B1，且跟對時間比例不低於 B1 減 {P.v('trk.thr.follow_pp', '.1f')} 個百分點（避免用棄答換取較少的錯人）。"
        f"如{t1}，沒有任何方法兩項 AUC 都達到門檻；對同色者甲最高的是兩者合併（{P.v('trk.single.both.auc_vs_a', '.3f')}），對同色者乙最高的是只用重識別（{P.v('trk.single.reid.auc_vs_b', '.3f')}，合併為 {P.v('trk.single.both.auc_vs_b', '.3f')}）。"
        f"首選為目標的比例較高（合併 {P.v('trk.single.both.top1', '.3f')}，B1 當下顯示正確的比例為 {P.v('trk.single.b1_shown_correct', '.3f')}，"
        f"在紅色候選中隨機選的期望值為 {P.v('trk.single.random_red', '.3f')}），但這個指標取跨鏡成員框的最大分數，可能偏袒成員框多的選項，本次沒有隔離這個效果。"
        f"閉迴路方面（{t2}與{lab}），屬性＋重識別與兩兩比對達到預登門檻，只用屬性或只用重識別則否。"
        "屬性＋重識別單點未過、閉迴路通過，判為部分通過；分數式的兩兩比對通過閉迴路門檻（信心另判，見下節）。這些判定不能讀成改善證據：")
    P.bullets([f"錯人秒下降的 95% 區間包含 0（屬性＋重識別 {_red(P, 'both')}、兩兩比對 {_red(P, 'pair')}）。",
               f"盲區誤鎖明顯增加，由 {c('b1.blind_false_lock_s', '.1f')} 秒增為 {c('both.blind_false_lock_s', '.1f')} 與 {c('pair.blind_false_lock_s', '.1f')} 秒；"
               f"盲區誤鎖不在預登門檻內，把錯人秒與盲區誤鎖秒相加（事後描述），B1 為 {P.v('trk.closed.b1.wp_plus_fl_s')} 秒、屬性＋重識別為 {P.v('trk.closed.both.wp_plus_fl_s')} 秒，沒有變好（兩兩比對為 {P.v('trk.closed.pair.wp_plus_fl_s')} 秒）。",
               f"決策點正確數沒有進步（{c('b1.dp_correct', None)} 對 {c('both.dp_correct', None)} 與 {c('pair.dp_correct', None)}）。"])
    P.fig("tracking_followup", "外觀證據接進 B1 後的錯人秒與盲區誤鎖秒（28 段合計，探索性）")
    P.p(f"另有一項事後描述：胸章偵測有缺陷，在全部偵測上目標以外的同色者甲被判為有胸章的比例為 {P.v('trk.defect.badge_a_pct')}%，目標只有 {P.v('trk.defect.badge_t_pct')}%；"
        "抽看裁圖，被判成胸章的是淺灰長褲夾在兩側紅色手臂之間。這可能是只用屬性時變差的原因之一，但沒有據此重跑，也沒有做拿掉胸章的消融，"
        "因此屬性結果不代表屬性比對的上限。")
    P.h3("兩兩比對與信心校準")
    P.p("兩兩比對的做法是對兩個候選問「哪一個比較像參考目標」，回答者可以答「看不出來」，勝者另附低、中、高三級信心。"
        "本次回答者是上述外觀分數換算的機率，並沒有呼叫任何看圖模型，所以結果檢驗的是提問與信心分級的設計，不是看圖模型的能力。"
        f"信心可用的預登條件是：預期校準誤差不超過 {P.v('trk.thr.ece', '.2f')}、高信心的準確率不低於 {P.v('trk.thr.high_acc', '.2f')}，且準確率隨信心等級單調上升（任一等級少於 20 題時該條件無法判定）。"
        f"實測預期校準誤差為 {P.v('trk.pair.ece', '.3f')}，恰有一個候選是目標的題目中，高信心的準確率為 {P.v('trk.pair.high_acc', '.3f')}（{P.v('trk.pair.high_n')} 題）；"
        f"高信心準確率與單調性都過門檻，但預期校準誤差超標；在另一批兩個候選都不是目標的題目中，仍有 {P.v('trk.pair.neither_high_pct')}% 的題目回答高信心，顯示過度自信；判定信心不可用。"
        "位置管線檢查（選第一個的比例與交換順序後答案一致）通過，但分數型回答者對兩個候選在構造上對稱，這項檢查不能推論看圖模型的位置偏差。")
    P.h3("多人聯合追蹤（成效評估進行中）")
    P.p("前兩項把外觀證據接到單目標追蹤器。第三項設計是多人聯合追蹤：同時追蹤目標與同色人物，並加入兩個約束。"
        "其一是互斥：同一個人不能同時是兩個框，某位同色者確定在別處時，目標旁邊的紅衣人就更可能是目標，位置不明時則承認那個人可能是兩者之一。"
        "其二是「不在任何畫面」狀態與軟負證據：鏡頭清楚看著某個區域卻沒有可用觀測時，壓低該區的機率，但不直接歸零，因為偵測器會漏。"
        "歧義未解開時保留多個全域假設，等晚到的答案或新觀測出現再回頭剪枝，介面顯示「甲或乙」而不提早選定。"
        "這個設計預期針對的是同色人物的互換與盲區誤鎖。它目前處於實作與評估階段，成效評估進行中（待補）；"
        "本報告不報告任何成效數字，也不以前述結果推論它的效果。")
    P.h3("小結")
    P.p(f"探索性結果的讀法是：外觀證據有訊息（合併與只用重識別的首選正確率 {P.v('trk.single.both.top1', '.3f')}、{P.v('trk.single.reid.top1', '.3f')} 高於 B1 當下顯示的 {P.v('trk.single.b1_shown_correct', '.3f')}，只用屬性的 {P.v('trk.single.attr.top1', '.3f')} 則否），但還分不開同色人物到預登要求的程度；"
        "接進 B1 後依預先登記門檻部分通過，但錯人秒下降的區間含 0，且伴隨盲區誤鎖增加與信心過度自信，未構成改善證據。"
        "限制包括：只有 28 段合成影像、同一個渲染器與同一組角色模型；門檻與回答規則都在同一批資料上，沒有未見過的驗證場景；"
        "16 段困難劇本的正解是依同一套模擬重建的檔案，不是原檔；重識別模型以真實影像預訓練，沒有在本場景微調；"
        "兩兩比對尚未實際呼叫看圖模型。因此後續預先登記要把盲區誤鎖納入門檻，再用新渲染的場景評估。")



def chapter4(P: Paper):
    P.h1("實證分析")
    P.h2("實驗總覽與共同設定")
    P.p(f"表 4.1 整理六組對照實驗。困難劇本共 {P.v('corpus.hard.segments')} 段、{P.v('corpus.hard.dp')} 個決策點，"
        f"目標可見的總時間 {P.v('corpus.hard.visible_s')} 秒（全段 {P.v('corpus.hard.total_s')} 秒），"
        "分成四類：A 相似衣著交錯、B 長時間盲區、C 出口分岔、D 遮擋與真正離開。"
        f"去錨定實驗另錄製 {P.v('corpus.e6.segments')} 段新劇本、{P.v('corpus.e6.dp')} 個決策點，與困難劇本不重疊；"
        f"資訊分級實驗合併兩者共 28 段、{P.v('corpus.e8.dp')} 個決策點、{P.v('corpus.e8.families')} 個劇本家族。")
    P.tab("六組對照實驗總覽",
          ["實驗", "要回答的問題", "資料", "主要比較", "判定"],
          [["困難劇本對照實驗（依附整合）", "看圖 Agent 接在追蹤器上，是否優於規則", "困難劇本 16 段", "A2 vs B1", "不成立"],
           ["困難劇本對照實驗（完全開放）", "Agent 完全接管追蹤決策是否優於規則；延遲的影響", "困難劇本 16 段", "AO、AO-L vs B1", "不成立"],
           ["去錨定與歷史實驗", "減少跟錯後的錨定能否改善 Agent，並勝過規則", "新劇本 12 段", "去錨定 vs 原版；改良組 vs B1", "無法判斷；不成立"],
           ["本機決策器延遲實驗", "低延遲本機模型能否取代雲端 Agent", "困難劇本 16 段", "laya vs B1", "探索性（不公平對照）"],
           ["資訊分級公平對照實驗", "給本機模型不少於規則的資訊後是否優於規則", "28 段、116 點", "各模型 vs 同級規則；閉迴路 vs B1", "探索性：無法判斷；主組閉迴路未檢定"],
           ["視覺輪巡實驗", "看圖的本機小型模型自主輪巡能否減少錯鏡", "3 段", "Vega vs B1（同時點）；補充換看圖模型", "停止規則觸發；延遲可行；補充：雲端模型單次選人可用、本機 Qwen 7B 不可用"]],
          [3.2, 4.2, 2.2, 2.6, 2.4], size=9.5)
    P.p(f"為便於和摘要對照，這些實驗可歸為三個群：實驗一是 16 段困難劇本上的模型主導選框（依附整合、完全開放、本機決策器延遲，規則的跟對時間比例為 {float(P.g('E3', 'B1')['follow_rate']) * 100:.1f}%）；"
        f"實驗二是 28 段劇本上的規則為主、模型在交接時給建議（資訊分級，規則為 {float(P.g('E8', 'B1')['follow_rate']) * 100:.1f}%，標為探索性）；"
        f"實驗三是 3 段劇本上看圖模型自己選框（視覺輪巡，同時點規則為 {float(P.v('E8B.OAI.b1_follow_rate')) * 100:.1f}%）。去錨定實驗在另外錄製的新劇本上補充檢驗。")
    P.p("所有實驗都遵守相同原則：輸入與偵測先凍結並記錄雜湊；評分器檔案雜湊固定；"
        "Agent 組的費用、延遲與失敗呼叫逐筆記錄；失敗的呼叫照預登算錯，不排除、不重跑。")

    # ---- 4.2
    P.h2("困難劇本對照實驗（依附整合）")
    P.h3("設計")
    P.p(f"這組實驗把看圖 Agent 接在規則追蹤器上：追蹤器在失聯、4 公尺內有兩人以上（AMBIGUOUS）及每 {P.v('e3.recheck_s')} 秒複查時詢問 Agent，"
        "Agent 看當下各鏡頭畫面後回答。組別包括 B1（規則）、B2（規則＋依地面覆蓋距離的搜尋排序）、"
        "A1（Agent，無場景資訊）、A2（Agent＋鏡頭圖、連通、視野等場景資訊），以及 A3（A2 的模擬即時版本，答案要等實測延遲後才生效）。"
        "Agent 組每段重複 3 次，模型為 OpenAI gpt-6.1-terra。主要假設 H1：A2 的錯人秒低於 B1。")
    P.h3("指標")
    P.p("主要指標為錯人秒（16 段合計）與跟對時間比例，另報失聯秒、盲區誤鎖秒、決策點正確數與重新出現點的鏡頭排序 top-1／top-3。")
    P.h3("結果")
    fields = ["n_segments", "wrong_person_s", "follow_rate", "lost_s", "blind_false_lock_s", "dp_correct", "top1"]
    fm = [None, ".1f", ".3f", ".1f", ".1f", None, None]
    rows = [grp_row(P, "E3", g, lab, fields, fm) for g, lab in
            (("B1", "B1 規則"), ("B2", "B2 規則＋空間排序"), ("A1", "A1 Agent（無場景）"), ("A2", "A2 Agent＋場景"),
             ("A3", "A3 模擬即時（9 段，探索性）"))]
    t1 = P.tab("困難劇本對照實驗（依附整合）各組合計", ["組別", "段數", "錯人秒", "跟對時間比例", "失聯秒", "盲區誤鎖秒", "決策點對", "top-1"],
               rows, [3.6, 1.0, 1.4, 1.4, 1.4, 1.6, 1.4, 1.4], source="report/data/group_results.csv（experiment=E3）")
    hy = [h for h in P.t["hypotheses.csv"] if h["experiment"] == "E3"]
    for h in hy:
        P.used[f"E3.{h['hypothesis']}.{h['metric']}"] = f"{h['source_path']}:{h['source_line']}"
    t2 = P.tab("困難劇本對照實驗（依附整合）假設判定", ["假設", "比較", "指標", "估計", "95% 區間", "判定"],
               [[h["hypothesis"], h["comparison"], h["metric"], h["estimate"], h["interval"], h["verdict"]] for h in hy],
               [1.8, 3.4, 2.2, 1.8, 2.8, 1.6], source="report/data/hypotheses.csv（experiment=E3）")
    P.p(f"如{t1}與{t2}，A2 的錯人秒為 {P.gv('E3', 'A2', 'wrong_person_s')} 秒，B1 為 {P.gv('E3', 'B1', 'wrong_person_s')} 秒；"
        f"錯人秒差 {P.v('E3.H1.錯人秒差')} 的 95% 區間整個大於 0，H1 判定不成立（Agent 較差）。"
        f"A1 對 B1 同樣較差（{P.v('E3.H2.錯人秒差')}）。模擬即時的 A3 只跑原本 9 段，"
        f"錯人秒差 {P.v('E3.H1-secondary.錯人秒差')} 的區間含 0，屬探索性。")
    P.h3("討論")
    P.p(f"Agent 在辨識單張影格上並不差：先前的逐格評估中，Agent 在目標出現的影格上 F1 為 {P.v('w1.f1.agent')}，"
        f"規則為 {P.v('w1.f1.rule')}。差距出在兩件事。第一，目標不在畫面時 Agent 仍然選人："
        f"A2 共 {P.v('e3.a2.calls')} 次回答中只有 {P.v('e3.a2.not_visible')} 次回答「不在」，"
        f"{P.v('e3.a2.adopted')} 次被採用的 SELECT 中約 {P.v('e3.a2.wrongcam_select')} 次選的鏡頭在提問時看不到目標。"
        f"第二，每次被採用的 SELECT 都會重設追蹤器，C 類出口分岔劇本的錯人秒從 {P.v('e3.c_wrong.B1')} 秒增加到 {P.v('e3.c_wrong.A2')} 秒，"
        f"錯誤切鏡從 B1 的 {P.v('e3.wrong_switch.B1')} 次增加到 {P.v('e3.wrong_switch.A2')} 次（K 次平均）。"
        f"事後診斷把可能歸因於程式的部分全部算給程式（上限 {P.v('e3.a2_cap_code')} 秒），A2 仍比 B1 差，"
        "因此結論是「這種整合方式下的 Agent 較差」，而不是程式錯誤，也不能推論為看圖 Agent 普遍比規則差。逐段結果見附錄二。")

    # ---- 4.3
    P.h2("困難劇本對照實驗（完全開放 Agent 與模擬即時）")
    P.h3("設計")
    P.p(f"依附整合的結果引出一個問題：若讓 Agent 完全接管決策、只以中性追蹤器延續它選的框，表現是否會改善？"
        f"AO 組由 Agent 每 {P.v('e5.poll_s')} 秒或失聯時決策，可從所有偵測（含低分、顏色不符）中選擇；AO-L 是同一設計的模擬即時版本，"
        "答案在提問時間加上實測延遲後才生效，若屆時框已無法串回提問時刻則記為過期、不套用。"
        "AO 重複 3 次，AO-L 重複 1 次，與 B1 比較。另以零費用重算一個「延遲歸零」的近似版本，把 AO-L 的既有答案提前套用。")
    P.h3("指標")
    P.p("主要假設 H8a 以錯人秒、跟對時間比例與 McNemar 三項同時判定；H8b 為盲區誤鎖秒；H8c 為重新出現點 top-1；H8d 為 AO-L 對 B1。")
    P.h3("結果")
    fields = ["follow_rate", "wrong_person_s", "lost_s", "blind_false_lock_s", "dp_correct"]
    fm = [".3f", ".1f", ".1f", ".1f", None]
    rows = [grp_row(P, "E3", "B1", "B1 規則", fields, fm),
            grp_row(P, "E5", "AO", "AO 開放 Agent（K=3）", fields, fm),
            grp_row(P, "E5", "AO-L", "AO-L 模擬即時（K=1）", fields, fm),
            grp_row(P, "E5", "AO-L_zero_latency", "AO-L 延遲歸零（近似重算）", fields, fm)]
    t1 = P.tab("完全開放 Agent 各組合計（困難劇本 16 段）", ["組別", "跟對時間比例", "錯人秒", "失聯秒", "盲區誤鎖秒", "決策點對（/68）"],
               rows, [4.6, 1.8, 1.8, 1.8, 2.0, 2.4], source="report/data/group_results.csv（experiment=E5）")
    hy = [h for h in P.t["hypotheses.csv"] if h["experiment"] == "E5"]
    for h in hy:
        P.used[f"E5.{h['hypothesis']}.{h['metric']}"] = f"{h['source_path']}:{h['source_line']}"
    t2 = P.tab("完全開放 Agent 假設判定", ["假設", "比較", "指標", "估計", "95% 區間", "判定"],
               [[h["hypothesis"], h["comparison"], h["metric"], h["estimate"], h["interval"], h["verdict"]] for h in hy],
               [1.6, 3.0, 2.4, 1.8, 3.0, 1.8], source="report/data/hypotheses.csv（experiment=E5）")
    lab = P.next_fig()
    P.p(f"如{t1}、{t2}與{lab}，AO 的錯人秒（{P.gv('E5', 'AO', 'wrong_person_s', '.1f')} 秒）與盲區誤鎖秒都明顯高於 B1，"
        f"H8a、H8b 不成立；H8c 的 top-1 差 {P.v('E5.H8c.top-1 命中率差')}，區間含 0，無法判斷。"
        f"AO-L 的錯人秒（{P.gv('E5', 'AO-L', 'wrong_person_s')} 秒）看似接近 B1，但跟對時間比例只有 {P.gv('E5', 'AO-L', 'follow_rate')}，"
        f"失聯秒高達 {P.gv('E5', 'AO-L', 'lost_s')} 秒，H8d 不成立。")
    P.fig("hard_groups", "困難劇本上規則與各 Agent 組的跟對時間比例、錯人秒與失聯秒")
    P.h3("討論")
    P.p(f"AO-L 錯人少，是因為它大部分時間沒有顯示目標：模型延遲中位數與 p95 為 {P.v('E5.AO-L.model latency p50/p95')}，"
        f"{P.v('E5.AO-L.expired answers')} 次呼叫的答案在模擬即時排程下到達時已過期。延遲歸零的近似重算把跟對時間比例提高 {P.v('e5.aol.zero.follow_gain')}，"
        f"但仍只有 {P.gv('E5', 'AO-L_zero_latency', 'follow_rate')}，低於 B1。延遲是模擬即時版本變差的主因之一，但不是唯一原因。"
        f"AO 共 {P.v('e5.ao.calls')} 次呼叫，其中 SELECT {P.v('e5.ao.select')} 次、NOT_VISIBLE 只有 {P.v('e5.ao.not_visible')} 次，"
        "與依附整合相同，Agent 很少判斷「目標不在」。此外 AO 的起點取自規則第一次取得目標，"
        "因此這組實驗無法測到 Agent 自己找到第一個目標的能力。")

    # ---- 4.4
    P.h2("去錨定與歷史實驗")
    P.h3("設計")
    P.p(f"逐事件拆解開放 Agent 的回答時發現：可見時先前顯示錯人的情況中，下一次回答延續同一錯誤的有 {P.v('e6.ans.self_continue')}，"
        "也就是 Agent 一旦跟錯，常被自己上一次的選擇「錨定」。因此設計三種改良：去錨定（每次與原始參考截圖比對，"
        "不把自己上一次的答案當成觀測）、去錨定＋結構化歷史（區分系統觀測與未驗證的自我回答），"
        "以及再加上附來源引用的短摘要。為避免在同一批資料上挑選與驗證，先在困難劇本中選 3 段做 K=1 診斷，"
        f"依事先寫死的規則（錯人秒最低者，平手取較簡單者）選出改良組，結果為去錨定＋歷史＋摘要（診斷錯人秒 {P.v('e6.diag.wp.DEANCHOR_HIST_SUM')} 秒）。"
        f"凍結設定後，在新錄製的 {P.v('corpus.e6.segments')} 段劇本（開頭各不相同、一半有相似人物）上正式執行。")
    P.h3("指標與統計")
    P.p("兩個主要假設：P1 去錨定優於原版 Agent；P2 改良組優於 B1。每個假設要求四個元件同時成立："
        "錯人秒差 < 0、跟對時間比例差 > −0.05、完整追蹤的決策點正確率較高、盲區誤鎖秒差不超過事先寫死的容許值；"
        "以劇本為單位做單尾符號翻轉，取四者最大 p 值（Eq. (4)），再做 Holm 校正（Eq. (5)）。")
    P.h3("結果")
    fields = ["follow_rate", "wrong_person_s", "lost_s", "blind_false_lock_s", "dp_correct"]
    fm = [".3f", ".1f", ".1f", ".1f", None]
    rows = [grp_row(P, "E6", g, lab, fields, fm) for g, lab in
            (("B1", "B1 規則"), ("AO_ORIG", "原版開放 Agent"), ("DEANCHOR", "去錨定"),
             ("DEANCHOR_HIST_SUM", "去錨定＋歷史＋摘要（改良組）"), ("NO_IMAGE", "改良組去掉影像（探索性）"),
             ("NO_SPATIAL", "改良組去掉空間資訊（探索性）"))]
    t1 = P.tab("去錨定實驗各組指標（新劇本 12 段）", ["組別", "跟對時間比例", "錯人秒", "失聯秒", "盲區誤鎖秒", "決策點對（/48）"],
               rows, [5.0, 1.7, 1.7, 1.7, 2.0, 2.3], source="report/data/group_results.csv（experiment=E6）")
    comp = P.t["e6_components.csv"]
    crow = []
    for r in comp:
        P.used[f"E6.{r['hypothesis']}.{r['component'].split()[0]}"] = f"{r['source_path']}:{r['source_line']}"
        crow.append([r["hypothesis"], r["component"], r["estimate"], r["p_flip"], r["ci_97_5"]])
    t2 = P.tab("去錨定實驗主要假設的四個元件", ["假設", "元件", "估計", "符號翻轉 p", "97.5% 區間"], crow,
               [1.4, 4.4, 2.0, 2.4, 3.6], source="report/data/e6_components.csv")
    for h in (x for x in P.t["hypotheses.csv"] if x["experiment"] == "E6"):
        P.used[f"E6.{h['hypothesis']}.{h['metric']}"] = f"{h['source_path']}:{h['source_line']}"
    lab = P.next_fig()
    P.p(f"如{t1}、{t2}與{lab}，P1 的交集－聯集 p 值為 {P.v('E6.P1.p_h（IUT max）')}，判定為無法判斷；"
        f"P2 為 {P.v('E6.P2.p_h（IUT max）')}，且反方向檢定通過（p = {P.v('e6.P2.p_neg')}），判定不成立："
        f"B1 在跟對時間比例（差 {P.v('E6.P2.C2')}）、決策點正確率（差 {P.v('E6.P2.C3')}）與盲區誤鎖秒（差 {P.v('E6.P2.C4')} 秒）都明顯較好。"
        "兩項影像與空間資訊的消融只做探索性報告，不進入校正。")
    P.fig("e6", "去錨定實驗各組的跟對時間比例、錯人秒與盲區誤鎖秒")
    P.h3("討論")
    P.p("去錨定讓錯人秒略為下降，但跟對時間比例、失聯秒與決策點正確率沒有改善，P1 的「無法判斷」不能寫成「沒有差異」。"
        "P2 的結論是：改良後仍未證實優於現有規則。限制包括：12 段的檢定力有限；有 2 段因規則沒有取得起點，"
        f"所有組都沒有啟動（{P.v('e6.no_seed_segments')}），配對差為 0 仍留在分母，會把效果量往 0 拉；"
        "預登的單次配對決策點比較與中性追蹤器對照尚未計算，待補跑後另行報告。")

    # ---- 4.5
    P.h2("本機決策器延遲實驗")
    P.h3("設計")
    P.p(f"雲端 Agent 延遲中位數約 {int(P.v('e5.aol.latency_p50_ms')) / 1000:.1f} 秒，是模擬即時版本的主要問題，因此我們改用可在本機 GPU 執行的 Laya {P.cite('laya')}，"
        "其單題延遲約數十毫秒。實驗在 Colab 的 NVIDIA L4 上逐 tick 推論，再回到 Mac 以同一套重播與評分程式計分。"
        "請求沿用「無狀態快照」設計：每次只給各鏡頭偵測框的平面清單，問「哪個選項最可能是追蹤目標」，"
        "原本的目的是量測本機模型的速度與單點判斷。另以同一重播程式產生三種合成答案作為底線：永遠選清單第一個、"
        "永遠選第一個紅色候選，以及隨機選擇。")
    P.h3("指標")
    P.p("沿用錯人秒與跟對時間比例，並把錯人秒拆成「錯鏡頭」與「鏡頭對、人錯」兩部分；另統計選第一個候選的比例。")
    P.h3("結果")
    fields = ["wrong_camera_s", "wrong_person_s", "lost_s", "blind_false_lock_s", "follow_rate", "dp_correct"]
    fm = [".1f", ".1f", ".1f", ".1f", ".3f", None]
    rows = [grp_row(P, "E7", g, lab, fields, fm) for g, lab in
            (("B1", "B1 規則"), ("AO-L", "雲端 Agent 模擬即時"), ("laya_text", "laya（文字版）"), ("laya_typed", "laya（typed 版）"),
             ("ALWAYS_FIRST", "合成：永遠選第一個"), ("FIRST_RED", "合成：第一個紅色"), ("RANDOM", "合成：隨機"))]
    t1 = P.tab("本機決策器實驗各組合計（困難劇本 16 段）", ["組別", "錯鏡頭秒", "錯人秒", "失聯秒", "盲區誤鎖秒", "跟對時間比例", "決策點對"],
               rows, [3.8, 1.6, 1.5, 1.5, 1.8, 1.5, 1.6], source="report/data/group_results.csv（experiment=E7）")
    lab = P.next_fig()
    P.p(f"如{t1}與{lab}，兩版 laya 的錯人秒分別為 {P.gv('E7', 'laya_text', 'wrong_person_s')} 與 {P.gv('E7', 'laya_typed', 'wrong_person_s')} 秒，"
        f"遠高於 B1；多出的錯誤中錯鏡頭佔 {P.v('e7.extra_wrongcam_share.text')} 與 {P.v('e7.extra_wrongcam_share.typed')}。"
        f"laya 文字版的跟對時間比例（{P.gv('E7', 'laya_text', 'follow_rate')}）幾乎等於「永遠選第一個」（{P.gv('E7', 'ALWAYS_FIRST', 'follow_rate')}），"
        f"且兩者都輸給「永遠選第一個紅色」（{P.gv('E7', 'FIRST_RED', 'follow_rate')}）。")
    P.fig("e7", "本機決策器實驗的錯人秒拆分：錯鏡頭與鏡頭對、人錯")
    P.h3("討論")
    P.p(f"延遲不是問題，題目設計才是。快照判定中，laya 有 {P.v('e7.first_option.text')}（文字版）與 {P.v('e7.first_option.typed')}（typed 版）"
        f"的 SELECT 選到清單第一個候選；在 {int(P.v('e7.snap.total')):,} 個可判定快照中，文字版答對 {P.v('e7.snap.correct.text')} 個，"
        f"與「永遠選第一個」的 {P.v('e7.snap.correct.first')} 個相近，低於「第一個紅色」的 {P.v('e7.snap.correct.first_red')} 個。"
        f"原因是請求缺少 B1 與雲端 Agent 都有的資訊：沒有告訴模型目標是紅色、沒有上一個位置與地面座標、沒有鏡頭連通，"
        f"{P.v('e7.requests')} 筆逐 tick 請求也都沒有附圖；目標在所有鏡頭都看不到的快照中，laya 在 {P.v('e7.blind_selected')} 個裡仍選了人。"
        f"另外，laya 的輸入長度有上限 {P.cite('modernbert')}，候選多時每個選項會被平均截短，框與分數常被截掉，"
        "模型看到的選項幾乎只差在鏡頭名稱。因此這組結果只說明「沒有目標資訊時模型只能照位置猜」，"
        "不能用來回答 Agent 是否優於規則，公平比較由下一節的資訊分級實驗處理。")

    # ---- 4.6
    P.h2("資訊分級公平對照實驗")
    P.h3("設計")
    P.p(f"本實驗的前提是：Agent 拿到的資訊不少於 B1 做決定時擁有的資訊。資料為困難劇本 16 段加新劇本 12 段，共 {P.v('corpus.e8.dp')} 個決策點。"
        "第一部分是開迴路的單點判斷：在每個決策點凍結 B1 前一刻的狀態，請模型回答 KEEP、SELECT 某選項或 NOT_VISIBLE，"
        "資訊逐級增加：L0 為先前的快照格式；L0c 改成精簡格式並合併跨鏡頭的同一人；L1 加入顏色條件；"
        "L2 加入 B1 的追蹤狀態與各選項到估計位置的距離；L3 加入鏡頭連通摘要；L4 再加參考裁圖與標框畫面（只給視覺語言模型）。"
        f"每點以三種選項順序各問一次，取多數決。模型包括 laya 文字版與 typed 版 {P.cite('laya')}，"
        f"以及 Qwen2.5-VL-3B 與 7B {P.cite('qwen25vl')}；規則底線為第一個紅色（FIRST_RED）與最近的紅色（NEAREST_RED，與 L2 同級資訊）。"
        "第二部分是閉迴路的完整追蹤：B1 照常追人，只在 LOST、SWITCH、AMBIGUOUS 三種交接點詢問模型並套用答案。")
    P.h3("指標與統計")
    P.p("單點部分以多數決答對點數為主，主要假設 H1a–d 比較模型與 FIRST_RED；閉迴路的 H2 為非劣性："
        f"跟對時間比例差 ≥ −0.05、錯人秒差總和 ≤ +{P.v('e6.tol.wp')} 秒、盲區誤鎖秒差總和 ≤ +{P.v('e8.tol.fl')} 秒，"
        "以劇本家族為單位、平移容許值後做單尾符號翻轉，五個主要假設以 Holm 校正。"
        "依預登設計，B1 沒有取得起點的決策點（NO_SEED）所有組都算錯。"
        "本實驗標為探索性，有三個原因：預先登記的單點檢定全部無法判斷；設計主組（laya typed 版 L1）沒有執行閉迴路，閉迴路假設記為未檢定；"
        "原評分程式對無起點決策點的處理與預登設計不同，以預登設計重算後才選出主組。")
    P.h3("結果")
    sp = P.t["e8_single_point.csv"]
    rows = []
    for m in ("laya_text", "laya_typed", "Qwen 3B", "Qwen 7B"):
        r = [m]
        for lv in ("L0", "L0c", "L1", "L2", "L3", "L4"):
            x = next(s for s in sp if s["model"] == m and s["level"] == lv and s["scoring"].startswith("E8 Mac"))
            r.append(x["correct_majority"] + ("（p0）" if x["note"] == "p0 only" else "") if x["correct_majority"] else "—")
            if x["correct_majority"]:
                P.used[f"E8.single.{m}.{lv}"] = f"{x['source_path']}:{x['source_line']}"
        rows.append(r)
    t1 = P.tab("資訊分級實驗第一部分：各模型各級多數決答對點數（/116）", ["模型", "L0", "L0c", "L1", "L2", "L3", "L4"], rows,
               [3.0, 1.7, 1.7, 1.7, 1.7, 1.7, 1.7], source="report/data/e8_single_point.csv")
    P.p(f"{t1}的數字依原評分程式計算，未套用 NO_SEED 規則。規則底線方面，B1 維持現狀為 {P.v('E8.single.B1')}／116，"
        f"FIRST_RED 為 {P.v('E8.single.FIRST_RED')}／116，NEAREST_RED 為 {P.v('E8.single.NEAREST_RED')}／116。"
        f"依預登設計把 {P.v('e8.noseed_points')} 個 NO_SEED 點計為錯後，正式主組為 laya typed 版 L1（{P.v('E8.single.laya_typed.L1.noseed')}／116）；"
        f"原評分程式選出的 laya typed 版 L2 只比同級的 NEAREST_RED 多 {P.v('e8.s2.pp_over_nearest')} 個百分點（Holm 調整後 p = {P.v('e8.s2.holm_p')}），"
        f"H1a–d 的調整後 p 值為 {P.v('E8.H1a–d.Holm 調整後 p')}，全部無法判斷。"
        f"三種選項順序的一致性也顯示位置敏感：laya typed 版在 L2 只有 {P.v('e8.order_agree.laya_typed')} 點三種順序答案一致，"
        f"NEAREST_RED 為 {P.v('e8.order_agree.nearest_red')}。")
    P.fig("e8_single", "資訊分級實驗第一部分：各模型隨資訊級別的答對點數與規則底線")
    fields = ["follow_rate", "wrong_person_s", "wrong_camera_s", "lost_s", "blind_false_lock_s", "dp_correct"]
    fm = [".4f", ".1f", ".1f", ".1f", ".1f", None]
    rows = [grp_row(P, "E8", g, lab, fields, fm) for g, lab in
            (("B1", "B1 規則"), ("B1+FIRST_RED", "＋第一個紅色"), ("B1+NEAREST_RED", "＋最近紅色"),
             ("B1+laya_text@L2", "＋laya 文字版 L2"), ("B1+laya_typed@L2", "＋laya typed 版 L2（立即採用）"),
             ("B1+laya_typed@L2_measured", "＋laya typed 版 L2（實測延遲）"), ("B1+Qwen3B@L2", "＋Qwen 3B L2"),
             ("B1+Qwen7B@L3", "＋Qwen 7B L3"))]
    t2 = P.tab("資訊分級實驗第二部分：閉迴路完整追蹤（28 段）", ["組別", "跟對時間比例", "錯人秒", "其中錯鏡秒", "失聯秒", "盲區誤鎖秒", "決策點對"],
               rows, [4.4, 1.6, 1.4, 1.6, 1.4, 1.7, 1.5], size=9.5,
               source="report/data/group_results.csv（experiment=E8）")
    for h in (x for x in P.t["hypotheses.csv"] if x["experiment"] == "E8"):
        P.used[f"E8.{h['hypothesis']}.{h['metric']}"] = f"{h['source_path']}:{h['source_line']}"
    lab = P.next_fig()
    P.p(f"如{t2}與{lab}，立即採用 laya typed 版 L2 建議的閉迴路，跟對時間比例從 B1 的 {P.gv('E8', 'B1', 'follow_rate')} 降為 "
        f"{P.gv('E8', 'B1+laya_typed@L2', 'follow_rate')}，錯人秒多 {P.v('e8.extra_wrong')} 秒、錯鏡秒多 {P.v('e8.extra_wrongcam')} 秒，"
        f"新增錯人秒中錯鏡頭佔 {P.v('e8.wrongcam_share')}。以劇本家族平均的跟對時間比例差為 {P.v('E8.H2.跟對率差（家族平均）')}，"
        "超出容許值；由於正式主組 L1 沒有閉迴路紀錄，設計主組的 H2 記為「未檢定」，表中 L2 的閉迴路結果僅作探索性報告。"
        f"Qwen 3B 的錯人秒較少，但在 {P.v('e8.qwen3b.interventions')} 次介入中有 {P.v('e8.qwen3b.not_visible')} 次回答 NOT_VISIBLE，失聯秒大增。")
    P.fig("e8_closed", "資訊分級實驗第二部分：閉迴路各組的錯鏡頭、人錯與失聯秒")
    P.h3("討論")
    P.p(f"加入顏色與距離後，laya typed 版從 L0c 的 {sp_pick(P, 'laya_typed', 'L0c')} 點提升到 L2 的 {sp_pick(P, 'laya_typed', 'L2')} 點，但只與同級資訊的規則相當，"
        "代表先前本機模型落後的主因確實是資訊不足；然而把單點判斷接回閉迴路後，錯誤不再是單點的對錯，"
        "而是「一次錯誤的換鏡會被追蹤器延續」。以困難劇本中一段出口分岔劇本為例，模型在候選有歧義時選擇切到分岔處的另一台鏡頭，"
        f"之後連續 {P.v('e8.c2.wrongcam_s')} 秒都停留在錯的鏡頭。"
        f"延遲方面，laya typed 版實測 p50／p95 為 {P.v('E8.laya_typed@L2.measured latency p50/p95')}，"
        f"Qwen 7B 為 {P.v('E8.Qwen7B@L3.recorded inference p50/p95')}；實測延遲版與立即採用版的差異很小，"
        "再次說明問題在於「何時採用模型建議」，而非速度。因此，下一步要檢驗的改良是「穩定追蹤時，跨鏡建議須以新的觀測確認後才採用」。")

    # ---- 4.7
    P.h2("視覺輪巡實驗")
    P.h3("設計")
    P.p(f"前述實驗中的本機模型都只讀文字，且由規則推進、只在交接點介入。本實驗改用可接受影像的 Laya Vega 後端 {P.cite('vega')}，"
        f"採官方預設 {P.v('E8_VEGA.design.reader')} 讀取模型（套件版本 {P.v('E8_VEGA.design.package')}），讓模型自己輪巡、自己選人。"
        "資料為困難劇本中兩段出口分岔劇本（C1、C2）與一段新劇本（S03），每段從第 0 個 tick 的凍結起始框裁出固定參考圖，"
        "B1 與 Vega 共用相同目標與時間；起始框只用於初始化。每一輪由 RT-DETR 提供當輪全部鏡頭的原始人物框，每個框有當輪唯一編號，"
        "顏色標籤、規則推薦、跨鏡合併與 B1 的輸出都不進入模型輸入。"
        f"Vega 每輪收到一張寬 {P.v('E8_VEGA.design.mosaic_width_px')} 像素的拼圖（參考圖、各鏡頭縮圖、放大到 {P.v('E8_VEGA.design.crop')} 的編號人物裁圖），"
        "以及候選資料和它自己上一次有效決定的鏡頭與時間，回答一個候選編號或 NOT_VISIBLE；棄答、無效編號、錯誤與逾期都不更新顯示，"
        f"沿用上一個有效決定。品質重播以 1 Hz 取樣，三段依序 {P.v('E8_VEGA.design.rounds_per_case')} 輪，共 {P.v('E8_VEGA.design.rounds')} 輪；"
        "另以實測延遲換算的候選週期連續重播一次，檢查換鏡與接回是否趕得上。")
    P.p(f"第一輪執行後發現輸入介面的問題：每輪題目長 {P.v('E8_VEGA.r1.prompt_chars')} 字元，題目放在最後，"
        f"而套件會把題目文字靜默截在前 {P.v('E8_VEGA.r1.token_limit')} 個 token；保守估計題目都在第 {P.v('E8_VEGA.r1.question_token_min')} 個 token 之後，"
        "所以每一輪模型都看不到問題本身。2 個以上候選的輪中，模型全部選第一個選項並棄答，輸出綁在選項位置而與畫面無關。"
        "因此第一輪的選人品質數字無效，只保留延遲與流程。第二輪只改一個變因，即題目文字的長度與結構："
        f"題目移到最前面、每個選項附鏡頭與偵測分數、不再列像素座標，保守估計 {P.v('E8_VEGA.r2.prompt_tokens')} 個 token，"
        f"超過 {P.v('E8_VEGA.r2.reject_tokens')} 個 token 的請求直接拒送；拼圖、候選、門檻、評分器與擴跑門檻都不變。")
    P.h3("指標與停止規則")
    P.p("沿用跟對時間比例、錯人秒（含錯鏡秒）、失聯秒與盲區誤鎖秒，參照同時間點取樣的 B1，另列原 5 Hz 的 B1 作展示參照。"
        "選人能力另以開環診斷衡量：在 2 個以上候選的輪中，若套用 Vega 的選擇是否會命中合格框（答案實際上沒有套用），"
        "並與「永遠選第一個框」及均勻隨機的期望值比較；同時把選項倒序再問一次，檢查是否只是依位置作答。"
        "延遲在同一張 GPU 上同時執行 RT-DETR 與 Vega，量測從影格就緒到結果套用的端到端時間。")
    P.p(f"第二輪執行前預先宣告停止規則：2 個以上候選的輪中選第一個選項的比例 ≥ {P.v('E8_VEGA.stop.threshold.first_option_rate', '.2f')}、"
        f"倒序後改選新的第一個選項的比例 ≥ {P.v('E8_VEGA.stop.threshold.probe_new_first_rate', '.2f')}，"
        f"或棄答比例 ≥ {P.v('E8_VEGA.stop.threshold.abstain_rate', '.2f')}，任一成立即停止這條實驗線。"
        f"擴跑門檻為：三段相較同時點 B1 錯鏡較少、跟對時間比例不降、失聯不增加，且端到端暖機 p95 ≤ {P.v('E8_VEGA.gate.p95_s')} 秒，四項都成立才擴大到 28 段。")
    P.h3("結果")
    vrows = []
    for grp, label in (("B1_1HZ", "B1（同時點，1 Hz）"), ("B1_5HZ", "B1（原 5 Hz）"), ("VEGA_1HZ", "Vega（1 Hz）"),
                       ("VEGA_PERIOD", "Vega（0.6 s 週期）")):
        r = next(x for x in P.t["e8_vega_per_case.csv"] if x["segment"] == "合計（3 段）" and x["group"] == grp)
        gkey = {"B1_1HZ": "B1", "B1_5HZ": "B1_5Hz", "VEGA_1HZ": "VEGA", "VEGA_PERIOD": "VEGA_PERIOD"}[grp]
        vrows.append([label, f"{float(r['follow_rate']):.3f}", f"{r['correct_samples']}／{r['visible_samples']}",
                      P.gv("E8_VEGA", gkey, "wrong_person_s", ".1f"), P.gv("E8_VEGA", gkey, "wrong_camera_s", ".1f"),
                      P.gv("E8_VEGA", gkey, "lost_s", ".1f"), P.gv("E8_VEGA", gkey, "blind_false_lock_s", ".1f")])
    t1 = P.tab("視覺輪巡實驗第二輪各組合計（3 段）", ["組別", "跟對時間比例", "跟對樣本／可見樣本", "錯人秒", "其中錯鏡秒", "失聯秒", "盲區誤鎖秒"],
               vrows, [3.6, 1.5, 2.6, 1.4, 1.7, 1.4, 1.8], source="report/data/e8_vega_per_case.csv（合計列）")
    hrows = [h for h in P.t["hypotheses.csv"] if h["experiment"] == "E8_VEGA"]
    for h in hrows:
        P.used[f"E8_VEGA.{h['hypothesis']}.{h['metric']}"] = f"{h['source_path']}:{h['source_line']}"
    t2 = P.tab("視覺輪巡實驗的停止規則與擴跑門檻", ["項目", "檢查", "實測", "門檻", "結果"],
               [[h["hypothesis"], h["metric"], h["estimate"], h["interval"], h["verdict"]] for h in hrows],
               [2.0, 5.0, 2.0, 2.6, 3.0], source="report/data/hypotheses.csv（experiment=E8_VEGA）")
    f1, f2 = P.next_fig(), f"圖 {P.chapter}.{P.fig_n + 2}"
    P.p(f"閉迴路品質如{t1}與{f1}：1 Hz 取樣下 Vega 跟對 {P.v('E8_VEGA.VEGA.correct_samples')}／{P.v('E8_VEGA.VEGA.visible_samples')}，"
        f"同時點 B1 為 {P.v('E8_VEGA.B1_same_time.correct_samples')}／{P.v('E8_VEGA.B1_same_time.visible_samples')}；"
        f"錯鏡 {P.gv('E8_VEGA', 'VEGA', 'wrong_camera_s', '.0f')} 秒對 {P.gv('E8_VEGA', 'B1', 'wrong_camera_s', '.0f')} 秒，"
        f"失聯 {P.gv('E8_VEGA', 'VEGA', 'lost_s', '.0f')} 秒對 {P.gv('E8_VEGA', 'B1', 'lost_s', '.0f')} 秒。"
        "由於棄答時沿用上一個有效決定，Vega 的跟對樣本全部來自一直停留在起始框，而不是模型選出的框；"
        f"0.6 秒週期組的 {P.v('E8_VEGA.VEGA_PERIOD.correct_samples')}／{P.v('E8_VEGA.VEGA_PERIOD.visible_samples')} 也主要來自少數幾次有效回答後的沿用，"
        f"原 5 Hz 的 B1 為 {P.v('E8_VEGA.B1_5Hz.correct_samples')}／{P.v('E8_VEGA.B1_5Hz.visible_samples')}。")
    P.fig("vega_cases", "視覺輪巡實驗第二輪逐段與合計的跟對時間比例及錯鏡秒（1 Hz，B1 為同時點取樣）")
    P.p(f"如{t2}，第二輪 2 個以上候選的 {P.v('E8_VEGA.stop.rounds_2plus')} 輪中，棄答 {P.v('E8_VEGA.stop.abstain')} 輪，"
        f"觸發棄答一項，停止規則判定為停止；選第一個選項 {P.v('E8_VEGA.stop.chose_first_option')} 輪、"
        f"倒序後改選新的第一個選項 {P.v('E8_VEGA.stop.probe_chose_new_first_option')} 輪，倒序後仍選同一人 {P.v('E8_VEGA.stop.probe_same_choice')} 輪，"
        "表示修正題目後模型不再綁定選項位置，但每一輪都不肯作答。"
        f"開環診斷（{f2}左）中，Vega 的選擇命中 {P.v('E8_VEGA.choice.vega_choice_hits')}／{P.v('E8_VEGA.choice.rounds_2plus')}，"
        f"倒序探針命中 {P.v('E8_VEGA.choice.probe_choice_hits')}，接近均勻隨機的期望值 {P.v('E8_VEGA.choice.uniform_random_expected_hits')}，"
        f"還低於永遠選第一個框的 {P.v('E8_VEGA.choice.always_first_option_hits')}；回覆信心中位數 {P.v('E8_VEGA.reply.confidence_2plus_median')}，"
        f"最高 {P.v('E8_VEGA.reply.confidence_2plus_max')}。")
    P.p(f"延遲方面（{f2}右），端到端暖機 p50／p95 為 {P.v('E8_VEGA.latency.end_to_end_warm_p50_s', '.3f')}／"
        f"{P.v('E8_VEGA.latency.end_to_end_warm_p95_s', '.3f')} 秒，其中 Vega 呼叫 p95 為 {P.v('E8_VEGA.latency.vega_call_warm_p95_s', '.3f')} 秒、"
        f"RT-DETR 偵測端 p95 為 {P.v('E8_VEGA.latency.detector_side_warm_p95_s', '.3f')} 秒，冷啟動 {P.v('E8_VEGA.latency.cold_start_s', '.2f')} 秒；"
        f"據此換算的候選週期為 {P.v('E8_VEGA.latency.candidate_period_s')} 秒，逾期率 {P.v('E8_VEGA.latency.expired_rate', 'g')}。"
        f"第一輪的端到端 p50／p95 為 {P.v('E8_VEGA.r1.latency.end_to_end_warm_p50_s', '.3f')}／{P.v('E8_VEGA.r1.latency.end_to_end_warm_p95_s', '.3f')} 秒、"
        f"週期 {P.v('E8_VEGA.r1.latency.candidate_period_s')} 秒，第二輪較快，主要因為題目變短與計時範圍修正。"
        "擴跑門檻中延遲與失聯兩項通過，跟對時間比例與錯鏡兩項未通過，因此不擴大到 28 段。")
    P.fig("vega_choice_latency", "視覺輪巡實驗第二輪的開環選人命中與管線延遲分解")
    P.h3("補充實驗：換用其他看圖模型")
    P.p("Vega 停止後，另做一組預先登記的補充實驗，檢查「看圖選人」做不到是 Vega 這個模型的問題，還是這種輸入設計本身的問題。"
        "沿用第二輪的 3 段劇本、拼圖、題目文字、候選與評分器，只換看圖模型：雲端的 "
        f"{P.v('E8B.OAI.model')}（經 API 預算守門員呼叫）與本機的 Qwen2.5-VL-7B。"
        "主要指標是 2 個以上候選的輪中選中合格框的次數，以單尾 Poisson-binomial（卜瓦松二項）精確檢定對照均勻隨機"
        "（每輪成功機率＝合格框數／候選數，可隨輪次而異），兩組以 Holm 法校正。")
    trows = []
    for g, label in (("OAI", "雲端模型"), ("QWEN7B", "Qwen 7B")):
        trows.append([label, f"{P.v(f'E8B.{g}.hits')}／{P.v(f'E8B.{g}.rounds_2plus')}", P.v(f"E8B.{g}.uniform_expected"),
                      P.v(f"E8B.{g}.always_first_option_hits"), P.v(f"E8B.{g}.p_one_tailed", ".3g"),
                      f"{float(P.v(f'E8B.{g}.model_follow_rate')) * 100:.1f}%",
                      "可用於選人" if P.v(f"E8B.{g}.verdict") == "USABLE" else "不可用於選人"])
    tb = P.tab("補充實驗：兩種看圖模型的單次選人命中與每秒選框跟對時間比例", ["模型", "命中", "隨機期望", "固定第一框", "單尾 p", "跟對時間比例＊", "判定＊＊"],
               trows, [2.0, 2.2, 1.8, 2.1, 1.8, 1.5, 2.6], source="report/data/e8_vega_results.json:/e8b/groups")
    P.p("＊跟對時間比例為每秒選框（1 Hz、3 段、可見 120 秒）的離線評分，假設每次答案即時送達，不是實際延遲下的表現。"
        "＊＊判定只針對單次選人（P1），不代表接回追蹤後可用。")
    P.p(f"結果如{tb}：雲端模型命中 {P.v('E8B.OAI.hits')}／{P.v('E8B.OAI.rounds_2plus')}，遠高於隨機期望 {P.v('E8B.OAI.uniform_expected')} "
        f"與永遠選第一框的 {P.v('E8B.OAI.always_first_option_hits')}，Holm 校正後通過，判定可用於選人；"
        f"本機 Qwen 7B 命中 {P.v('E8B.QWEN7B.hits')}／{P.v('E8B.QWEN7B.rounds_2plus')}，與隨機期望無法區分（p = {P.v('E8B.QWEN7B.p_one_tailed', '.3f')}），"
        f"判定不可用於選人。雲端模型 {P.v('E8B.OAI.calls')} 次呼叫的 API 預算帳本估計費用約 {P.v('E8B.OAI.cost_usd', '.4f')} 美元，"
        f"API 回應 p95 約 {P.v('E8B.OAI.api_s_p95', '.1f')} 秒，換算端到端 p95 為 {P.v('E8B.OAI.end_to_end_p95_s', '.1f')} 秒，超過 1 秒的即時門檻。"
        "這個結果只回答「單次看圖能不能選對人」：它說明輸入設計本身可行，Vega 失敗在模型能力。")
    P.p("若把每秒的選擇直接當成顯示結果（RT-DETR 框人後由模型每秒自己選框，不經規則追蹤器），"
        f"本機模型都不如同時點規則的 {float(P.v('E8B.OAI.b1_follow_rate')) * 100:.1f}%："
        f"Vega 跟對時間比例 {float(P.v('E8_VEGA.VEGA.follow_rate')) * 100:.1f}%，Qwen 7B {float(P.v('E8B.QWEN7B.model_follow_rate')) * 100:.1f}%"
        f"；Qwen 7B 的數字是假設答案即時送達的離線評分，它實測端到端 p95 {P.v('E8B.QWEN7B.end_to_end_p95_s', '.1f')} 秒，"
        f"把實測延遲代入「同時只送一個請求」的 1 Hz 排程模擬（非實跑觀察）時，送出的 {P.v('E8B.QWEN7B.at_1hz.issued')} 次中"
        f"有 {P.v('E8B.QWEN7B.at_1hz.expired')} 次過期；實際延遲下的跟對時間比例未實測。"
        f"雲端模型為 {float(P.v('E8B.OAI.model_follow_rate')) * 100:.1f}%，但這同樣是假設每秒都即時拿到答案的離線評分；"
        f"它的端到端 p95 約 {P.v('E8B.OAI.end_to_end_p95_s', '.1f')} 秒（跨硬體估計），跟不上每秒一次的決策，"
        "實際能否勝過規則尚未驗證，且只有 3 段劇本。因此在目前的模擬中，由 RT-DETR 加看圖模型直接選框，"
        "本機模型不如規則，雲端模型則受限於延遲；把看圖選人接回追蹤器後何時採用、如何避免一次錯選被延續，仍是未解決的問題。")
    P.h3("討論")
    P.p(f"在本研究的輸入設計下，{P.v('E8_VEGA.design.reader')} 的本機小型視覺模型不能用於選人：題目被截斷時它只依選項位置作答，"
        "題目修正後則全部棄答，而它若被迫作答的選擇也接近隨機。另一方面，偵測與模型在同一張 GPU 上的端到端延遲約半秒，"
        "遠低於 1 秒的門檻，表示「本機看圖決策」在速度上可行，限制在模型的選人能力與輸入介面。"
        "依預先宣告的停止規則，這條實驗線到此停止；若要再試，例如換用更大的讀取模型或針對影像輸入做棄答校準，屬於新的實驗。"
        "本實驗只有三段劇本，屬工程驗證；讀取模型的分詞器在執行環境中沒有載入成功，實際 token 數未取得，題目長度只以保守估計把關。"
        "此外，第一輪的經驗也說明本機模型的輸入上限會靜默截斷內容，任何本機模型的比較都應先確認模型實際收到的輸入。")

    tracking_followup(P)

    # ---- 4.9
    P.h2("綜合分析")
    lab = P.next_fig()
    P.p(f"{lab}以各組合計跟對時間比例直接相減，彙整每組實驗中代表性 Agent 組相對 B1 的差距。"
        "此圖僅供視覺比較，數值與預登判定所用的群集或家族平均差值不同，判定以各節的假設檢定為準。")
    P.fig("summary", "各實驗代表性 Agent 組相對規則 B1 的跟對時間比例差（以合計值直接相減）")
    P.p("六組實驗呈現一致的模式：")
    P.bullets(["雲端看圖 Agent 的逐格辨識不差，失敗在於目標不在時仍選人、選錯鏡頭，以及錯誤選擇被追蹤器延續；"
               "資訊分級實驗（探索性）中，本機模型的單點答對數與同級規則相近，錯在接回追蹤。",
               "加入延遲會讓答案在模擬即時排程下過期、系統長時間不顯示；完全開放組即使把延遲近似歸零，也沒有超越規則，計入延遲時規則最穩。"
               f"視覺輪巡的雲端看圖模型在假設答案即時送達時為 {float(P.v('E8B.OAI.model_follow_rate')) * 100:.1f}%，高於同時點規則的 {float(P.v('E8B.OAI.b1_follow_rate')) * 100:.1f}%，"
               "但沒有計入延遲，也只有 3 段劇本。",
               "去錨定、結構化歷史與摘要沒有讓 Agent 勝過規則；本機模型在資訊公平後與同級規則相當，但閉迴路立即採用會增加錯鏡。",
               f"可看圖的本機小型模型在自主輪巡時全部棄答、選擇接近隨機，不能用於選人；本次配置下本機偵測加模型的端到端暖機 p95 為 {P.v('E8_VEGA.latency.end_to_end_warm_p95_s', '.3f')} 秒，速度可行。",
               "錯誤拆解顯示 B1 的錯誤集中在同色人物；讓模型改提供證據、由追蹤器整合的探索性研究依預登門檻只部分通過，未構成改善證據（4.8 節）。",
               "因此展示系統以規則 B1 為預設，Agent 模式保留為可切換的研究選項。"])
    lat = P.t["latency.csv"]
    for r in lat:
        P.used[f"{r['experiment']}.{r['group']}.{r['metric']}"] = f"{r['source_path']}:{r['source_line']}"
    P.tab("各決策器的延遲", ["實驗", "組別", "項目", "數值", "平台"],
          [[r["experiment"].replace("E8_VEGA", "視覺輪巡").replace("E8B", "換看圖模型").replace("E3", "依附整合")
            .replace("E5", "完全開放").replace("E8", "資訊分級"),
            r["group"].replace("VEGA (r2)", "Vega（第二輪）").replace("QWEN7B", "Qwen 7B").replace("OAI", "雲端模型"),
            r["metric"],
            r["value"], r["platform"]] for r in lat], [2.2, 2.6, 3.6, 2.6, 3.6], size=9.5,
          source="report/data/latency.csv")
    cost = P.t["costs.csv"]
    for r in cost:
        P.used[f"cost.{r['experiment']}.{r['item']}"] = f"{r['source_path']}:{r['source_line']}"
    expname = {"E3": "依附整合", "E5": "完全開放", "E6": "去錨定", "ALL": "全部付費實驗", "E7/E8": "本機模型",
               "E8B": "換看圖模型"}
    P.tab("付費 API 費用（帳本估計與平台對帳並列）", ["實驗", "項目", "USD", "計算口徑"],
          [[expname.get(r["experiment"], r["experiment"]), r["item"], r["usd"], r["basis"]] for r in cost],
          [2.8, 4.6, 1.6, 5.6], size=9.5, source="report/data/costs.csv")
    P.p("費用以兩種口徑並列：預算守門帳本依回應的 token 數按未快取單價估計，屬上界；平台對帳值為 OpenAI 平台讀數。"
        f"截至 2026-11-27 的讀數累計 {P.v('cost.ALL.累計（平台對帳）')} 美元，取代同期帳本估計的 "
        f"{P.v('cost.ALL.累計（ApiGuard 估計）')} 美元；之後的換看圖模型實驗另有帳本估計約 "
        f"{P.v('E8B.OAI.cost_usd', '.4f')} 美元，不含在內。平台讀數無法拆出各實驗單獨費用。")


# ------------------------------------------------------------------ chapter 5
def chapter5(P: Paper):
    P.h1("結論與建議")
    P.h2("結論")
    P.p("本專題以合成場景作為監控場域的數位孿生（模擬驗證平台，未接真實場域），完成一套可追溯的多鏡頭目標搜尋、追蹤與換鏡系統，"
        "並以六組預先登記的對照實驗比較規則方法與 Agent 決策器。主要結論如下：")
    P.bullets([f"計入延遲時規則最穩：兩批主要測試的跟對時間比例為 {float(P.g('E3', 'B1')['follow_rate']) * 100:.1f}%（16 段）與 {float(P.g('E8', 'B1')['follow_rate']) * 100:.1f}%（28 段）；"
               f"依附在追蹤器上的看圖 Agent 降到 {float(P.g('E3', 'A2')['follow_rate']) * 100:.1f}%，錯人秒差 {P.v('E3.H1.錯人秒差')}，假設不成立。",
               f"完全開放的 Agent 與模擬即時版本同樣不成立；模擬即時排程下延遲使答案過期，跟對時間比例只剩 {float(P.g('E5', 'AO-L')['follow_rate']) * 100:.1f}%，延遲歸零仍不及規則。",
               "去錨定相對原版 Agent 無法判斷（不等於無差異），改良組相對規則不成立：改良後仍未證實優於現有規則。",
               f"本機決策器在原題目設計下輸給規則，原因是輸入資訊少於規則；資訊分級實驗（探索性，預登單點檢定無法判斷）中，laya typed 版 L2 單點答對 {sp_pick(P, 'laya_typed', 'L2')}／116，同級規則 {P.v('E8.single.NEAREST_RED')}／116（依預登設計重算的主組 L1 為 {P.v('E8.single.laya_typed.L1.noseed')}／116），"
               "錯在接回追蹤：閉迴路立即採用模型建議造成更多錯鏡，設計主組的閉迴路假設尚未檢定。",
               f"可看圖的本機小型模型（Vega {P.v('E8_VEGA.design.reader')}）自主輪巡時，題目修正後 2 個以上候選的輪全部棄答，"
               f"觸發預先宣告的停止規則，選擇命中接近隨機，跟對 {P.v('E8_VEGA.VEGA.correct_samples')}／{P.v('E8_VEGA.VEGA.visible_samples')}"
               f" 遠低於規則的 {P.v('E8_VEGA.B1_same_time.correct_samples')}／{P.v('E8_VEGA.B1_same_time.visible_samples')}："
               "本機小型視覺模型不能用於選人；但同一張 GPU 上偵測加模型的端到端延遲約半秒，延遲可行。",
               f"RT-DETR 框人後由看圖模型每秒自己選框時，本機模型都不如規則（Vega {float(P.v('E8_VEGA.VEGA.follow_rate')) * 100:.1f}%、"
               f"Qwen 7B 假設即時仍只 {float(P.v('E8B.QWEN7B.model_follow_rate')) * 100:.1f}%，規則 {float(P.v('E8B.OAI.b1_follow_rate')) * 100:.1f}%）；"
               f"雲端看圖模型選得準（單次命中 {P.v('E8B.OAI.hits')}／{P.v('E8B.OAI.rounds_2plus')}），假設答案即時送達的離線評分跟對時間比例 "
               f"{float(P.v('E8B.OAI.model_follow_rate')) * 100:.1f}%，但端到端 p95 約 {P.v('E8B.OAI.end_to_end_p95_s', '.1f')} 秒，"
               "實際能否勝過規則尚未驗證；把看圖選人接回追蹤的問題仍在。",
               f"探索性後續研究：B1 的同鏡頭錯人有 {P.v('trk.s0.same_color_share')}% 是同色混淆，依正解、零延遲、在現行詢問時機與套用方式下的完美答案是假想參照上限，可使錯人秒降低 {P.v('trk.s0.oracle.reduction_pct')}%。"
               "依預先登記門檻，屬性＋重識別判為部分通過（單點未過、閉迴路通過），分數式兩兩比對通過閉迴路門檻、其信心因校準誤差超標判為不可用，整體未構成改善證據："
               "錯人秒下降的區間含 0、盲區誤鎖增加；兩兩比對尚未實際呼叫看圖模型，重識別只作評估用途，身分一律未確認。"
               "多人聯合追蹤的成效評估進行中（待補）。"])
    P.h2("研究限制")
    P.bullets(["影像來自合成三維場景，人物動作與外觀變化少於真實監視畫面；結論限於本研究的場景、劇本與配置。",
               "系統不做身分確認，跨鏡頭結果只是條件相符的候選；拓撲圖不代表可通行性。",
               "Agent 組主要使用單一雲端模型與少數本機模型，結論不能推及所有模型或所有整合方式。",
               "新劇本只有 12 段，檢定力有限；部分預登的次要分析（單次配對、中性追蹤器對照）尚未計算。",
               "開放 Agent 的起點取自規則，未測 Agent 自行找到第一個目標的能力；真正的即時線上驗證沒有執行。",
               "資訊分級實驗的正式主組（laya typed 版 L1）沒有閉迴路紀錄；本機模型的權重雜湊部分未取得。",
               "視覺輪巡實驗只有三段劇本、只測一個 0.8B 讀取模型，且實際送入模型的 token 數未取得；結論限於這個輸入設計。",
               "外觀與重識別的後續研究只有 28 段合成影像、同一個渲染器與同一組角色模型，門檻與回答規則都在同一批資料上，沒有未見過的驗證場景，"
               "不能外推到真實影像；重識別模型以真實影像預訓練、沒有在本場景微調，比對的是低解析合成人物，不代表微調後的上限；"
               "胸章偵測有已知缺陷（事後描述），屬性結果不代表屬性比對的上限；兩兩比對尚未實際呼叫看圖模型；重識別只作評估用途，身分一律未確認。",
               "費用的帳本值是上界，平台對帳無法拆出各實驗的費用。"])
    P.h2("研究成果")
    P.bullets(["可運作的多鏡頭展示系統：Q1–Q5 全流程，以 B1 為預設，Agent 模式可切換且預設關閉。",
               "可追溯的評估工具：凍結輸入、固定雜湊的共用評分器、預先登記文件與一鍵執行流程。",
               "完整實驗數據資料包：逐組與逐段結果、假設判定、評分口徑、硬體與版本、證據索引，以及每個數字的來源。"])
    P.h2("研究貢獻")
    P.bullets(["提出以顏色條件、地面投影、距離閘門與鏡頭拓撲圖組成的可解釋換鏡方法，並證明它在困難劇本上是強基準。",
               "以預先登記與共用評分器，在閉迴路追蹤情境下比較規則與 Agent，量化 Agent 在跨鏡追蹤的適用邊界：失敗來自目標不在時仍選人、選錯鏡頭與「答案如何接回追蹤器」，"
               "；雲端看圖 Agent 在目標可見的影格上逐格辨識不差，資訊分級實驗（探索性）中本機模型單點答對數與規則相近。",
               "建立可追溯的模擬驗證平台，並以錯誤拆解與完美答案上限指出下一步的優先順序。",
               "說明本機模型的比較必須先確保資訊公平，並以資訊分級設計區分格式、顏色、追蹤狀態、鏡頭關係與影像的貢獻。"])
    P.h2("後續研究方向")
    P.bullets(["模型提供證據、追蹤器整合：不讓模型直接選框，改做兩兩比對（問兩個候選哪個較像參考目標，可答「看不出來」；逐一評估候選與參考目標外觀相符程度的題型是下一輪的提案，尚未測試），並校準信心；"
               "下一輪預先登記要把盲區誤鎖秒、以及錯人與盲區誤鎖的合計秒數納入門檻（不得變差），避免用多顯示換取較少的失聯。",
               "多人聯合追蹤：同時追蹤目標與同色人物，加入互斥、「不在任何畫面」狀態與軟負證據，成效評估進行中。",
               "以外觀屬性分辨同色人物：修正胸章偵測（限定胸口列、依朝向判斷可見性），並評估在本場景微調的重識別（需先決定訓練標籤的用途並預先登記，用新渲染的場景評估）。",
               f"讓模型會用「不在」：前述實驗的回答選項都含「不在」，但依附整合的看圖 Agent 在 {P.v('e3.a2.calls')} 次回答中只用 {P.v('e3.a2.not_visible')} 次，完全開放的 Agent 在 {P.v('e5.ao.calls')} 次中只用 {P.v('e5.ao.not_visible')} 次。",
               "採用時機：穩定追蹤時，跨鏡建議須以下一次觀測確認（框可串接且仍在 4 公尺內）才採用，比較立即採用與確認後採用。",
               "補跑資訊分級正式主組（laya typed 版 L1）的閉迴路，完成未檢定的非劣性假設。",
               "視覺輪巡已依停止規則結束；若要再試本機看圖決策，應另立新實驗，換用更大的讀取模型或針對影像輸入做棄答校準。"
               f"本次配置下本機偵測加 Vega 的端到端暖機 p95 為 {P.v('E8_VEGA.latency.end_to_end_warm_p95_s', '.3f')} 秒，可作為下一個本機模型的時間預算。",
               "以真實或更多樣的影像、同色干擾與重疊鏡頭交接，驗證結論的外部效度。"])
    P.h2("專題過程導入的 AI 工具")
    P.tab("專題過程使用的 AI 工具與用途", ["工具（提供者）", "用途"],
          [["Claude Code（Anthropic）", "主要開發代理：規劃與撰寫程式、實驗設計與預登文件、程式審查、數據重算與核對、報告與資料包產生。"],
           ["Codex（OpenAI）", "輔助開發代理：實作部分後端、評估腳本與錄製工具，並對實驗結果做獨立複核。"],
           ["Gemini（Google）", "輔助代理：文件整理、海報與簡報素材的協助與交叉檢查。"],
           ["OpenAI API（gpt-6.1-terra）", "實驗對照組：作為雲端看圖 Agent 的決策模型；所有呼叫經預算守門並記錄費用。"],
           ["Qwen-VL（Qwen2.5-VL-3B／7B）", "本機視覺語言模型對照組：資訊分級實驗的單點與閉迴路決策。"],
           ["Laya（laya、Vega）", "本機低延遲決策模型對照組：本機決策器延遲實驗、資訊分級實驗與視覺輪巡實驗。"]],
          [4.6, 10.0])
    P.p("AI 工具產生的程式與文字都經過測試、審查與數字來源核對；實驗結論只依據預先登記的判定規則與重算的數據。")


# ------------------------------------------------------------------ references and appendices
def references(P: Paper):
    P.h1("參考文獻", numbered=False, header="參考文獻")
    for key, n in sorted(P.refs.items(), key=lambda kv: kv[1]):
        P.p(f"[{n}] {REFS[key]}", style="參考文獻")


def appendices(P: Paper):
    P.h1("附錄", numbered=False, header="附錄")
    P.chapter = "附"

    P.plain_heading("附錄一　實驗名稱與內部代號對照", 2)
    P.p("正文以描述性名稱稱呼各實驗；原始紀錄與資料包使用下列代號。", indent=True)
    P.raw_table(["正文名稱", "資料包代號", "組別代號"],
            [["困難劇本對照實驗（依附整合）", "E3", "B1、B2、A1、A2、A3"],
             ["困難劇本對照實驗（完全開放 Agent、模擬即時）", "E5", "AO、AO-L"],
             ["去錨定與歷史實驗", "E6", "AO_ORIG、DEANCHOR、DEANCHOR_HIST_SUM、NO_IMAGE、NO_SPATIAL、R-N"],
             ["本機決策器延遲實驗", "E7", "laya_text、laya_typed、ALWAYS_FIRST、FIRST_RED、RANDOM"],
             ["資訊分級公平對照實驗", "E8（r1）", "L0–L4、FIRST_RED、NEAREST_RED、SELECTED"],
             ["視覺輪巡實驗", "E8 Vega（第二輪 r2 有效；第一輪 r1 部分有效）", "VEGA、VEGA_PERIOD、B1、B1_5Hz"]], [6.0, 2.4, 6.2], size=10)

    P.page_break()
    P.plain_heading("附錄二　困難劇本對照實驗逐段結果", 2)
    P.p("每段每組的指標；Agent 組為 3 次的平均，決策點為多數決。來源：report/data/hard_scenario_per_segment.csv。")
    rows = [[r["segment"].split("-", 1)[-1], r["category"], r["group"], r["wrong_person_s"], r["follow_rate"], r["lost_s"],
             r["blind_false_lock_s"], f"{r['dp_correct']}/{r['dp_total']}", f"{r['wrong_switches']}/{r['total_switches']}"]
            for r in P.t["hard_scenario_per_segment.csv"]]
    lines = sorted({r["source_line"] for r in P.t["hard_scenario_per_segment.csv"]}, key=int)
    P.table_sources.append(("附錄二", "困難劇本逐段結果", f"{P.t['hard_scenario_per_segment.csv'][0]['source_path']}:{lines[0]}–{lines[-1]}"))
    P.raw_table(["段", "類", "組", "錯人秒", "跟對時間比例", "失聯秒", "盲區誤鎖秒", "決策點", "錯誤切鏡／總切鏡"], rows,
            [1.6, 0.8, 1.0, 1.5, 1.5, 1.4, 1.8, 1.5, 2.6], size=9)

    P.plain_heading("附錄二之二　視覺輪巡實驗逐段結果", 3)
    P.p("第二輪各段 × 各組的指標（1 Hz 組每樣本 1 秒；週期組與 5 Hz 組以 0.2 秒為單位）。OAI_1HZ、QWEN7B_1HZ 兩組是換看圖模型"
        "補充實驗的 1 Hz 離線評分（假設答案即時送達），同時點規則即 B1_1HZ 列；結果檔逐段只列跟對時間比例，沒有的欄位記「—」。"
        "來源：report/data/e8_vega_per_case.csv。")
    vlab = {"E3-C1": "困難 C1", "E3-C2": "困難 C2", "E6-S03": "新劇本 S03"}
    rows = [[vlab.get(r["segment"], r["segment"]), r["group"]]
            + [r[k] or "—" for k in ("follow_rate", "wrong_camera_s", "wrong_person_only_s", "lost_s", "false_lock_s",
                                     "visible_s")] for r in P.t["e8_vega_per_case.csv"]]
    P.table_sources.append(("附錄二之二", "視覺輪巡實驗逐段結果", "report/data/e8_vega_results.json:/r2/per_case、/r2/groups、/e8b/groups"))
    P.raw_table(["段", "組", "跟對時間比例", "錯鏡秒", "鏡對人錯秒", "失聯秒", "盲區誤鎖秒", "可見秒"], rows,
            [2.4, 2.4, 1.5, 1.5, 1.8, 1.4, 1.8, 1.5], size=9)

    P.page_break()
    P.plain_heading("附錄三　數字來源表", 2)
    P.p("下表列出正文引用的每個數字及其來源（檔案路徑相對於專案根目錄，冒號後為行號；JSON 檔冒號後為 JSON 指標）。"
        "數字項目欄使用資料包的鍵名，其中的實驗代號對照見附錄一。表格的來源列於表末；資料包的 number_sources.csv 另列出全部數字與原文片段，由 build_data.py 建置時自動核對。")
    used_rows = [[k, str(P.dp[k]["value"]) if k in P.dp else "（表格欄位）", src] for k, src in sorted(P.used.items())]
    P.raw_table(["數字項目", "值", "來源（檔案:行）"], used_rows, [5.0, 3.6, 6.0], size=8.5)
    P.p("各表格的來源：")
    P.raw_table(["表", "標題", "來源"], [[a, b, c] for a, b, c in P.table_sources], [1.8, 6.0, 6.8], size=9)

    P.page_break()
    P.plain_heading("附錄四　實驗數據資料包與重建方式", 2)
    P.p("資料包位於 report/data/，以 python report/data/build_data.py 自專案文件重建；報告以 python report/paper/build_paper.py 重產。"
        f"評分器檔案為 src/amidst/evaluation/e3_scoring.py，SHA-256 為 {P.v('scorer.sha256')}。"
        "原始影像、逐 tick 紀錄、模型輸出與正解只保存在本機證據目錄（不進版本控制），下表列出相對路徑與雜湊。"
        "部分本機證據已於清理中刪除，部分重評分無法照原樣重跑，「可否重建」欄記錄各項能否重建；本報告主張的是數字可追溯到來源，不是整個流程可原樣重現。")
    P.raw_table(["檔案", "內容"],
            [["group_results.csv", "各實驗逐組彙總指標與來源行號"], ["hard_scenario_per_segment.csv", "困難劇本 16 段 × 各組逐段結果"],
             ["e8_single_point.csv", "資訊分級實驗第一部分：模型 × 資訊級別答對點數"], ["hypotheses.csv", "各預登假設的估計、區間、p 值與判定"],
             ["e6_components.csv", "去錨定實驗主要假設的四個元件"], ["latency.csv、costs.csv", "延遲與費用（並列口徑）"],
             ["scoring_definitions.json", "評分口徑與判定用語"], ["hardware_versions.json", "硬體、模型與版本"],
             ["evidence_index.csv", "本機證據的相對路徑與 SHA-256"], ["number_sources.csv、datapack.json", "每個數字的來源檔案與行號"],
             ["e8_vega_results.json", "視覺輪巡實驗結果（兩輪，第二輪為最終；由實驗流程產生，資料包只讀不改）"],
             ["e8_vega_per_case.csv", "視覺輪巡實驗第二輪逐段 × 各組結果與合計，另含換看圖模型兩組（逐段跟對時間比例與合計）"]], [5.2, 9.4], size=9.5)
    ev = P.t["evidence_index.csv"]
    P.raw_table(["實驗", "本機相對路徑", "SHA-256", "可否重建"],
                [[r["experiment"], r["local_path"], r["sha256"], r["rebuildable"]] for r in ev], [1.2, 5.6, 5.4, 2.4], size=7.5)


# Everything after the cover, in order. build_latex.py runs the same functions with a LaTeX writer.
BODY = (front_matter, chapter1, chapter2, chapter3, chapter4, chapter5, references, appendices)


def main():
    P = Paper()
    cover(P)
    for part in BODY:
        part(P)
    P.doc.core_properties.title = f"{TITLE}：{SUBTITLE}"
    P.doc.core_properties.author = ""
    P.doc.core_properties.last_modified_by = ""
    P.doc.core_properties.comments = ""
    P.doc.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)}; {len(P.used)} numbers cited; {len(P.refs)} references")


if __name__ == "__main__":
    main()
