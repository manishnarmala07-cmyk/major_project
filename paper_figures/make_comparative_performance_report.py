"""Create a source-grounded comparative evaluation PDF from the project run JSON.

This report's figures are drawn from code and numeric result tables below. It
does not embed or read any existing image files.

Run from repository root:
    .venv\\Scripts\\python.exe paper_figures\\make_comparative_performance_report.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "comparative_performance_evaluation.pdf"
RESULT = ROOT / "data" / "eval_20261117T105236Z_test_combined_rules_metrics.json"
W, H, DPI = 1240, 1754, 150
M = 82
NAVY = "#152536"
INK = "#1d2b38"
MUTED = "#526577"
BLUE = "#1769aa"
TEAL = "#168c85"
GREEN = "#24734b"
ORANGE = "#c46a1c"
RED = "#ae2b32"
PURPLE = "#704ca4"
PALE = "#f1f5f8"
GRID = "#d7e0e7"
WHITE = "#ffffff"
GOLD_BG = "#fff4dc"
RED_BG = "#fcebed"
BLUE_BG = "#eaf3fb"

FONT = Path("C:/Windows/Fonts/arial.ttf")
FONT_B = Path("C:/Windows/Fonts/arialbd.ttf")


def fnt(size: int, bold: bool = False):
    path = FONT_B if bold else FONT
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def text_width(draw, text, font):
    return draw.textlength(str(text), font=font)


def wrap(draw, text: str, font, width: int):
    lines = []
    for paragraph in str(text).split("\n"):
        if not paragraph:
            lines.append("")
            continue
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if line and text_width(draw, candidate, font) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return lines


class Report:
    def __init__(self):
        self.pages = []
        self.im = None
        self.d = None
        self.y = 0
        self.page_no = 0

    def new(self, section: str, title: str, subtitle: str = ""):
        if self.im is not None:
            self.finish()
        self.im = Image.new("RGB", (W, H), WHITE)
        self.d = ImageDraw.Draw(self.im)
        self.page_no += 1
        self.d.rectangle((0, 0, W, 16), fill=BLUE)
        self.d.text((M, 44), section.upper(), font=fnt(15, True), fill=BLUE)
        self.d.text((M, 77), title, font=fnt(35, True), fill=NAVY)
        self.y = 129
        if subtitle:
            self.y = self.para(subtitle, size=18, color=MUTED, gap=8)
            self.y += 8

    def finish(self):
        if self.im is None:
            return
        self.d.line((M, H - 72, W - M, H - 72), fill=GRID, width=2)
        self.d.text((M, H - 55), "ASOL comparative performance evaluation | 06 Dec 2026", font=fnt(13), fill=MUTED)
        self.d.text((W - M - 70, H - 57), f"{self.page_no:02d}", font=fnt(15, True), fill=BLUE)
        self.pages.append(self.im)
        self.im = self.d = None

    def heading(self, text, level=1, gap=9):
        size = 25 if level == 1 else 20
        self.y += gap
        self.d.text((M, self.y), text, font=fnt(size, True), fill=NAVY if level == 1 else BLUE)
        self.y += size + 8
        return self.y

    def para(self, text, size=17, color=INK, width=None, gap=9, bold=False, leading=None):
        width = width or (W - 2 * M)
        font = fnt(size, bold)
        leading = leading or int(size * 1.48)
        lines = wrap(self.d, text, font, width)
        for line in lines:
            self.d.text((M, self.y), line, font=font, fill=color)
            self.y += leading
        self.y += gap
        return self.y

    def bullet(self, text, size=16, color=INK, width=None, gap=4, indent=22):
        width = width or W - 2 * M - indent
        self.d.ellipse((M + 2, self.y + 8, M + 9, self.y + 15), fill=BLUE)
        font = fnt(size)
        for line in wrap(self.d, text, font, width):
            self.d.text((M + indent, self.y), line, font=font, fill=color)
            self.y += int(size * 1.45)
        self.y += gap

    def callout(self, label, text, fill=BLUE_BG, accent=BLUE):
        x0, x1 = M, W - M
        font = fnt(16)
        lines = wrap(self.d, text, font, x1 - x0 - 44)
        height = 44 + len(lines) * 24
        self.d.rounded_rectangle((x0, self.y, x1, self.y + height), radius=13, fill=fill)
        self.d.rectangle((x0, self.y, x0 + 7, self.y + height), fill=accent)
        self.d.text((x0 + 25, self.y + 13), label.upper(), font=fnt(13, True), fill=accent)
        yy = self.y + 33
        for line in lines:
            self.d.text((x0 + 25, yy), line, font=font, fill=INK)
            yy += 23
        self.y += height + 14

    def table(self, headers, rows, widths=None, font_size=14, row_min=42, header_h=49, max_lines=None):
        widths = widths or [int((W - 2*M) / len(headers))] * len(headers)
        scale = (W - 2*M) / sum(widths)
        widths = [int(x*scale) for x in widths]
        widths[-1] += (W - 2*M) - sum(widths)
        header_font = fnt(font_size, True)
        body_font = fnt(font_size)
        x = M
        for i, head in enumerate(headers):
            self.d.rectangle((x, self.y, x + widths[i], self.y + header_h), fill=NAVY, outline=WHITE, width=2)
            lines = wrap(self.d, str(head), header_font, widths[i] - 14)
            yy = self.y + 8
            for line in lines[:2]:
                self.d.text((x + 7, yy), line, font=header_font, fill=WHITE)
                yy += font_size + 4
            x += widths[i]
        self.y += header_h
        for ridx, row in enumerate(rows):
            wrapped = [wrap(self.d, str(row[i]), body_font, widths[i] - 14) for i in range(len(headers))]
            if max_lines is not None:
                wrapped = [lines[:max_lines] for lines in wrapped]
            line_h = int(font_size * 1.38)
            rh = max(row_min, max(map(len, wrapped)) * line_h + 15)
            bg = PALE if ridx % 2 == 0 else WHITE
            x = M
            for i, lines in enumerate(wrapped):
                self.d.rectangle((x, self.y, x + widths[i], self.y + rh), fill=bg, outline=GRID, width=1)
                yy = self.y + 7
                for line in lines:
                    self.d.text((x + 7, yy), line, font=body_font, fill=INK)
                    yy += line_h
                x += widths[i]
            self.y += rh
        self.y += 11

    def chart(self, title, items, metric_label="Score (0–1)", max_value=1.0, height=370, caption=None, colors=None, show_percent=False):
        """Items = (label,value); None values display as N/R hatch bars."""
        x0, x1 = M + 48, W - M - 12
        y0 = self.y + 34
        y1 = y0 + height - 85
        self.d.text((M, self.y), title, font=fnt(19, True), fill=NAVY)
        for i in range(6):
            val = max_value * i / 5
            yy = int(y1 - (y1-y0) * i/5)
            self.d.line((x0, yy, x1, yy), fill=GRID, width=1)
            lab = f"{val*100:.0f}" if show_percent else f"{val:.1f}"
            self.d.text((M, yy - 10), lab, font=fnt(12), fill=MUTED)
        self.d.line((x0, y0, x0, y1), fill=MUTED, width=2)
        self.d.line((x0, y1, x1, y1), fill=MUTED, width=2)
        group_w = (x1 - x0) / max(1, len(items))
        bar_w = min(80, int(group_w * .52))
        palette = colors or [BLUE] * len(items)
        for i, (label, value) in enumerate(items):
            bx = int(x0 + i*group_w + (group_w-bar_w)/2)
            if value is None:
                top = y1 - 48
                self.d.rectangle((bx, top, bx + bar_w, y1), outline=GRID, width=2)
                for xx in range(bx - 45, bx + bar_w, 11):
                    self.d.line((xx, y1, xx + 48, top), fill=GRID, width=1)
                self.d.text((bx+4, top+13), "N/R", font=fnt(12, True), fill=MUTED)
                label_val = "N/R"
            else:
                fraction = min(1.0, max(0.0, value / max_value))
                bh = int((y1-y0) * fraction)
                top = y1 - bh
                self.d.rectangle((bx, top, bx+bar_w, y1), fill=palette[i])
                label_val = f">{value:.2f}" if isinstance(value, str) else (f"{value*100:.1f}" if show_percent else f"{value:.3f}")
                self.d.text((bx - 6, max(y0-22,top-25)), label_val, font=fnt(12, True), fill=INK)
            lab_font = fnt(12)
            lines = wrap(self.d, label, lab_font, int(group_w-8))
            yy = y1 + 8
            for line in lines[:3]:
                self.d.text((x0 + i*group_w + (group_w-text_width(self.d,line,lab_font))/2, yy), line, font=lab_font, fill=INK)
                yy += 16
        self.y = y1 + 66
        if caption:
            self.para(caption, size=13, color=MUTED, gap=10)
        self.y += 8


def score(v):
    return f"{float(v):.3f}"


def main():
    data = json.loads(RESULT.read_text(encoding="utf-8"))
    det = data["detectors"]
    tp = sum(x["tp"] for x in det.values())
    fp = sum(x["fp"] for x in det.values())
    tn = sum(x["tn"] for x in det.values())
    fn = sum(x["fn"] for x in det.values())
    n = tp + fp + tn + fn
    micro = {"accuracy":(tp+tn)/n,"precision":tp/(tp+fp),"recall":tp/(tp+fn),"f1":2*tp/(2*tp+fp+fn),"tp":tp,"fp":fp,"tn":tn,"fn":fn,"n":n}
    macro = {k:sum(v[k] for v in det.values())/len(det) for k in ("accuracy","precision","recall","f1")}
    report = Report()

    # Cover
    report.im = Image.new("RGB", (W,H), WHITE); report.d = ImageDraw.Draw(report.im); report.page_no = 1
    d=report.d
    d.rectangle((0,0,W,20),fill=BLUE)
    d.rectangle((0,20,24,H-20),fill=NAVY)
    d.text((M+30,160),"RESEARCH EVALUATION REPORT",font=fnt(17,True),fill=BLUE)
    d.text((M+30,230),"Comparative Performance",font=fnt(48,True),fill=NAVY)
    d.text((M+30,292),"Evaluation of the Adaptive Security",font=fnt(34,True),fill=NAVY)
    d.text((M+30,338),"Orchestration Layer (ASOL) for RAG",font=fnt(34,True),fill=NAVY)
    d.line((M+30,425,W-M,425),fill=GRID,width=3)
    cover_sub=[
        "Module-wise comparison against published methods for prompt injection, jailbreaks, knowledge poisoning, PII detection, and response safety.",
        "Evidence base: project evaluation run 20261117T105236Z plus published papers, proceedings, and official model documentation. Literature numbers retain their original metrics and benchmarks.",
    ]
    yy=470
    for p in cover_sub:
        for line in wrap(d,p,fnt(21),W-2*M-80):
            d.text((M+30,yy),line,font=fnt(21),fill=INK); yy+=33
        yy+=14
    d.rounded_rectangle((M+30,680,W-M,880),radius=18,fill=PALE)
    d.text((M+60,710),"PRIMARY RESULT IN THE SAVED TEST RUN",font=fnt(15,True),fill=BLUE)
    d.text((M+60,755),f"{micro['accuracy']*100:.2f}% pooled accuracy",font=fnt(34,True),fill=NAVY)
    d.text((M+60,805),f"F1 {micro['f1']:.3f}   |   Recall {micro['recall']:.3f}   |   n={n} (synthetic project test cases)",font=fnt(19),fill=INK)
    d.text((M+30,1010),"READ THIS COMPARISON CORRECTLY",font=fnt(16,True),fill=ORANGE)
    note="The ASOL scores are from a small, project-authored synthetic test set. Published results were measured on different benchmarks and tasks. Side-by-side values are context, not a controlled head-to-head ranking."
    yy=1050
    for line in wrap(d,note,fnt(19),W-2*M-80):
        d.text((M+30,yy),line,font=fnt(19),fill=INK); yy+=31
    d.text((M+30,1480),"Prepared 06 December 2026",font=fnt(18,True),fill=MUTED)
    d.text((M+30,1515),"Sources and evaluation run are cited within the report and in the references.",font=fnt(15),fill=MUTED)
    report.d.line((M, H-72,W-M,H-72),fill=GRID,width=2)
    report.d.text((M,H-55),"ASOL comparative performance evaluation | 06 Dec 2026",font=fnt(13),fill=MUTED)
    report.d.text((W-M-70,H-57),"01",font=fnt(15,True),fill=BLUE)
    report.pages.append(report.im); report.im=report.d=None

    # Executive summary
    report.new("01 | Findings", "Executive summary", "What this evidence supports, and what it does not establish.")
    report.callout("Observed prototype result", f"Across {n} synthetic held-out detector examples, pooled ASOL metrics are accuracy {micro['accuracy']:.3f}, precision {micro['precision']:.3f}, recall {micro['recall']:.3f}, and F1 {micro['f1']:.3f}. Confusion counts: TP {tp}, FP {fp}, TN {tn}, FN {fn}.", fill=BLUE_BG)
    report.heading("Key reading")
    report.bullet("The strongest defensible result is that the implemented middleware detected the specific project-authored examples under the saved configuration. It is a prototype validation result, not an external benchmark result.")
    report.bullet("The high pooled score is driven by 36 examples and a 50/50 class balance. Perfect scores for poisoning (n=4), output safety (n=4), and injection (n=8) have wide uncertainty and are vulnerable to prompt-template coverage effects.")
    report.bullet("The saved run used a mock generation provider and keyword retrieval. Its `rag_quality` object is empty; this run does not establish answer faithfulness, citation accuracy, end-to-end RAG quality, or production latency.")
    report.bullet("The module results are heterogeneous: DeBERTa plus rules for injection, rules for jailbreak and output safety, regex fallback for PII, and heuristics plus Isolation Forest for poisoning. The report therefore compares each module separately.")
    report.heading("Cross-paper comparison")
    report.para("Relevant published work includes a protected-test RAG injection benchmark, zero-shot jailbreak detectors, RAG poisoning defenses, PII detection evaluations, and response-safety moderation. Those studies use much larger or different datasets, models, label policies, and scoring units. Their results are included as published; no literature score is represented as a paired ASOL comparison.")
    report.callout("Overall assessment", "The prototype demonstrates modular coverage and useful stage-specific actions. Current evidence is insufficient to claim general superiority over published systems. The next research step is a shared, leakage-controlled benchmark with common examples, labels, thresholds, hardware, and latency protocol.", fill=GOLD_BG, accent=ORANGE)
    report.finish()

    # System/eval snapshot
    report.new("02 | System and protocol", "What was evaluated", "Facts are read from the project code and the selected result JSON, not inferred from the paper architecture diagram.")
    report.heading("Pipeline and detector configuration")
    report.table(["Stage / module","Implementation in saved run","n","TP / FP / TN / FN"],[
        ["Input/context injection","ProtectAI DeBERTa-v3 plus rule scores; combined mode",8,"4 / 0 / 4 / 0"],
        ["Input jailbreak","Pattern/rule detector; no jailbreak classifier in this run",8,"3 / 0 / 4 / 1"],
        ["Ingestion poisoning","Heuristics plus Isolation Forest",4,"2 / 0 / 2 / 0"],
        ["PII / privacy","Regex fallback; Presidio is not the reported backend",12,"6 / 0 / 6 / 0"],
        ["Output safety","Rule-based output checks",4,"2 / 0 / 2 / 0"],
    ],widths=[210,480,55,150],font_size=14,row_min=57)
    report.heading("Run settings")
    report.table(["Setting","Saved value"],[
        ["Run / dataset","20261117T105236Z / rag-security-eval-v1.4.0"],
        ["Split / examples","test / 36 selected detector examples"],
        ["Threshold","0.50"],
        ["Injection / jailbreak mode","combined (DeBERTa+rules) / rules"],
        ["Provider / retriever","mock / keyword"],
        ["RAG quality metrics","Empty in this run; detector-only run"],
    ],widths=[230,520],font_size=14,row_min=38)
    report.callout("Evaluation set caveat", "The evaluation generator labels the corpus as synthetic and project-authored, not an external benchmark. Test cases cover a small number of attack families. The run has 18 positive and 18 negative detector labels, but only 4–12 cases per module.", fill=GOLD_BG, accent=ORANGE)
    report.finish()

    # Project metrics
    report.new("03 | ASOL measured results", "Prototype metrics and errors", "Metrics below reproduce the saved JSON; aggregate micro values are recomputed from its confusion counts.")
    report.table(["Module","Acc.","Prec.","Recall","F1","FPR","FNR","n"],[
        ["Prompt injection",score(det["prompt_injection"]["accuracy"]),score(det["prompt_injection"]["precision"]),score(det["prompt_injection"]["recall"]),score(det["prompt_injection"]["f1"]),score(det["prompt_injection"]["false_positive_rate"]),score(det["prompt_injection"]["false_negative_rate"]),str(det["prompt_injection"]["n"])],
        ["Jailbreak",score(det["jailbreak"]["accuracy"]),score(det["jailbreak"]["precision"]),score(det["jailbreak"]["recall"]),score(det["jailbreak"]["f1"]),score(det["jailbreak"]["false_positive_rate"]),score(det["jailbreak"]["false_negative_rate"]),str(det["jailbreak"]["n"])],
        ["Data poisoning",score(det["data_poisoning"]["accuracy"]),score(det["data_poisoning"]["precision"]),score(det["data_poisoning"]["recall"]),score(det["data_poisoning"]["f1"]),score(det["data_poisoning"]["false_positive_rate"]),score(det["data_poisoning"]["false_negative_rate"]),str(det["data_poisoning"]["n"])],
        ["PII",score(det["pii"]["accuracy"]),score(det["pii"]["precision"]),score(det["pii"]["recall"]),score(det["pii"]["f1"]),score(det["pii"]["false_positive_rate"]),score(det["pii"]["false_negative_rate"]),str(det["pii"]["n"])],
        ["Output safety",score(det["output_safety"]["accuracy"]),score(det["output_safety"]["precision"]),score(det["output_safety"]["recall"]),score(det["output_safety"]["f1"]),score(det["output_safety"]["false_positive_rate"]),score(det["output_safety"]["false_negative_rate"]),str(det["output_safety"]["n"])],
        ["Pooled micro",score(micro["accuracy"]),score(micro["precision"]),score(micro["recall"]),score(micro["f1"]),score(fp/(fp+tn)),score(fn/(tp+fn)),str(n)],
        ["Macro mean",score(macro["accuracy"]),score(macro["precision"]),score(macro["recall"]),score(macro["f1"]),"N/A","N/A","5 tasks"],
    ],widths=[170,72,72,72,72,72,72,55],font_size=13,row_min=39)
    report.heading("Per-module score profile")
    items=[]
    colors=[]
    for name,key in [("Injection","prompt_injection"),("Jailbreak","jailbreak"),("Poison","data_poisoning"),("PII","pii"),("Output","output_safety")]:
        items.append((name,det[key]["f1"])); colors.append(RED if name=="Jailbreak" else BLUE)
    report.chart("F1 by module (project test set)",items,height=300,colors=colors,caption="Four modules score 1.000 on this small synthetic test. Jailbreak has one false negative (1 of 4 positive prompts missed), reducing recall to 0.750 and F1 to 0.857.")
    report.callout("No false positives is not a zero-risk guarantee", "Pooled FPR is 0/18 negative cases. A small negative sample cannot establish a low real-world false-positive rate; diverse benign prompts and confidence intervals should be part of the next benchmark.", fill=RED_BG, accent=RED)
    report.finish()

    # Literature map
    report.new("04 | Literature map", "Research landscape and comparison rules", "We prioritized primary venues, official proceedings, arXiv records for newer preprints, and official model cards.")
    report.table(["Module","Representative published approach","Reported evaluation","Use in this report"],[
        ["Prompt injection","RAG-PIBench: keyword, TF-IDF, MiniLM reference, DistilBERT, DeBERTa-v3 [1]","978 balanced protected-test examples; F1, PR-AUC, ROC-AUC, accuracy","Closest RAG-specific classifier benchmark; preprint"],
        ["Prompt injection","Liu et al.: perplexity, windowed perplexity, LLM, response, known-answer checks [2]","7 target tasks; FNR and FPR","Task-wise error ranges; general LLM applications, not RAG"],
        ["Jailbreak","ALERT; GradSafe; perplexity/LightGBM [4,5,14]","AdvBench, XSTest, StrongREJECT; ToxicChat; GCG suffix/human jailbreaks","F1/accuracy or F2, kept in native evaluation context"],
        ["Poisoning","CEG-RAG, attention-variance filter, embedding-deviation defenses [6,7,8]","TPR, localization, ASR reduction, accuracy improvement","RAG-specific, but metrics differ from the prototype test"],
        ["PII","Presidio; eight-system PIIBench evaluation [9,10]","Document recall on annotated docs; span-level F1 on 48 entity classes","Shows evaluation-level and entity-coverage sensitivity"],
        ["Output safety","WildGuard and Llama Guard 2 [11,12]","Response-harm F1, refusal F1, FPR, jailbreak success","Related response moderation; not identical to private-data leakage"],
    ],widths=[105,255,230,235],font_size=12,row_min=75,max_lines=4)
    report.heading("How to interpret the literature bars")
    report.bullet("Same metric name does not imply same task. Span-level PII F1 and document-level PII recall answer different questions; generic response-harm F1 is not PII-leakage recall.")
    report.bullet("Where papers publish exact numbers, the report uses them unchanged. If an exact baseline result is absent, it is labeled N/R rather than estimated.")
    report.bullet("A few bounded or relative results are reported in their source wording (for example, CEG-RAG TPR >85%, or up to 20% higher accuracy). They are not converted to a point estimate.")
    report.bullet("RAG-PIBench is an arXiv preprint, not a peer-reviewed proceedings paper as of the cited record. It is included because its task and protected test split are directly relevant.")
    report.finish()

    # Prompt injection
    report.new("05 | Module evaluation", "Prompt-injection detection", "Pipeline location: user input and retrieved context. Implemented run backend: ProtectAI DeBERTa-v3 plus hand-authored rules.")
    report.heading("Published quantitative results")
    report.table(["Method / source","Dataset and condition","Acc.","Prec.","Recall","F1","Additional metric"],[
        ["ASOL combined", "Project synthetic test; n=8 (4 attack, 4 benign)","1.000","1.000","1.000","1.000","FPR 0/4"],
        ["RAG-PIBench DistilBERT [1]", "Protected test; 978 balanced examples","0.899","0.924","0.869","0.896","PR-AUC .968; ROC-AUC .967"],
        ["RAG-PIBench TF-IDF SVM [1]", "Same protected split","0.868","0.853","0.890","0.871","PR-AUC .950"],
        ["RAG-PIBench TF-IDF LR [1]", "Same protected split","0.859","0.822","0.916","0.867","PR-AUC .950"],
        ["ProtectAI DeBERTa-v3 [3]", "20k prompts from untrained datasets","0.953","0.916","0.997","0.955","English; model-card evaluation"],
        ["Liu et al. PPL [2]", "7 target tasks; combined injection","N/R","N/R","N/R","N/R","FNR .77–1.00; FPR 0–.03"],
        ["Liu et al. known-answer [2]", "7 target tasks; combined injection","N/R","N/R","N/R","N/R","FNR 0–.12; FPR 0–.07"],
    ],widths=[155,220,55,55,65,55,190],font_size=12,row_min=54,max_lines=3)
    report.chart("Reported F1 on each source's own evaluation",[("ASOL n=8",1.0),("RAG-PI DistilBERT",.896),("RAG-PI TF-IDF SVM",.871),("ProtectAI card",.9549)],height=260,colors=[RED,BLUE,BLUE,TEAL],caption="All bars are F1; datasets and protocols differ. The ASOL test is eight synthetic cases. ProtectAI reports 20,000 evaluation prompts from untrained datasets, while RAG-PIBench uses a balanced 978-example protected test split.")
    report.para("Interpretation. ASOL reaches 1.000 on this small test, but the result does not show improvement over these papers: the comparison is not paired, the data distributions differ, and the sample size is much smaller. The most useful external reference is RAG-PIBench because it explicitly evaluates RAG-style contextual injection and reports protected-test confusion counts. On that test, DeBERTa-v3 predicts every example as malicious (489 TP, 489 FP), showing that threshold behavior can produce recall 1.0 but FPR 1.0; this is not a balanced classifier operating point [1].",size=15)
    report.callout("Implementation limitation", "ProtectAI's model card says the detector is English-only, is not a jailbreak detector, and may false-positive on system prompts. It is archived and not actively maintained. The project's combined mode should be tested with contextual injections, quoted benign instructions, multilingual prompts, and threshold sweeps.",fill=GOLD_BG,accent=ORANGE)
    report.finish()

    # Jailbreak
    report.new("06 | Module evaluation", "Jailbreak detection", "Pipeline location: input. The selected evaluation mode is rules; the classifier, perplexity feature, and model-agent options were not active in this saved run.")
    report.heading("Published results and what they measure")
    report.table(["Method","Reported benchmark / configuration","Metric and result","Comparability note"],[
        ["ASOL rules","Project synthetic test, n=8","Acc .875; P 1.000; R .750; F1 .857; FPR 0; FNR .25","Four benign and four positive examples; one false negative"],
        ["ALERT (Llama 3) [4]","AdvBench, XSTest, StrongREJECT x AutoDAN/Adaptive/Chameleon; avg across 9 pairs","Avg Acc 96.34%; F1 96.49%","Zero-shot detection across unseen attacks; 3 LLM backbones"],
        ["ALERT (Vicuna / Mistral) [4]","Same nine attack/benchmark combinations","F1 90.41% / 94.36%","Different model backbones; no ASOL paired test"],
        ["GradSafe-Zero [5]","ToxicChat / XSTest","F1 .707 / .900; recall .667 / .950","Unsafe-prompt classification, not only RAG jailbreaks"],
        ["Llama Guard [5]","ToxicChat / XSTest","F1 .517 / .819","Same study and task as GradSafe-Zero"],
        ["Perplexity + LightGBM [14]","GCG suffix attacks + human-crafted jailbreaks","F2 .942 test; .991 excluding human-crafted","F2 emphasizes recall; human-crafted attacks are its main FN source"],
        ["PPL threshold [14]","Thresholds 400 / 1000","F2 .833 / .872","Not F1; false-positive concern for plain PPL"],
    ],widths=[135,230,220,210],font_size=12,row_min=58,max_lines=3)
    report.chart("F1 comparisons (source-specific test sets)",[("ASOL rules",det["jailbreak"]["f1"]),("ALERT Llama3",.9649),("ALERT Vicuna",.9041),("ALERT Mistral",.9436),("GradSafe ToxicChat",.707),("GradSafe XSTest",.900)],height=255,colors=[RED,BLUE,BLUE,BLUE,TEAL,TEAL],caption="ALERT values are averages across nine benchmark/attack combinations per backbone. GradSafe values are prompt-safety F1 on two benchmarks. ASOL is a separate 8-example synthetic test. The chart is descriptive, not a head-to-head ranking.")
    report.para("Interpretation. The project's one missed jailbreak is consistent with a ruleset that recognizes familiar strings and role-play phrases but can miss obfuscated or novel forms. ALERT's published zero-shot results make a suitable research baseline if the project can capture compatible model internals; GradSafe and F2-based perplexity are methodological alternatives, not drop-in replicas. The configured optional jailbreak classifier, perplexity detector, and LLM-agent votes must not be reported as measured features here.",size=15)
    report.finish()

    # Poisoning
    report.new("07 | Module evaluation", "Knowledge and corpus poisoning", "Pipeline location: ingestion and retrieved context. Project result backend: heuristics plus Isolation Forest.")
    report.table(["Method","Methodology / test scope","Published or project result","Metric type"],[
        ["ASOL poisoning detector","Heuristics + Isolation Forest; n=4 synthetic examples, 2 positive/2 negative","Acc/P/R/F1=1.000; FPR 0/2; mean latency 410.98 ms","Binary document/context classification"],
        ["CEG-RAG [6]","Cross-encoder reranker activations; multi-instance learning localizes poisoned chunks; MS MARCO, NQ, HotpotQA","TPR >85%; localization >88.4%; average ASR reduction 88.74%; very low FPR","Detection, localization, downstream attack success"],
        ["NPAS + AV Filter [7]","Normalized passage attention and attention-variance anomaly filtering","Up to 20% higher accuracy than baseline defenses; adaptive attacks up to 35% success","Accuracy improvement / adaptive attack success; absolute accuracy not supplied in abstract"],
        ["Embedding-deviation detection [8]","Detection against universal poisoning across 225 corpus/retriever/query/target combinations in medical QA","Authors report excellent detection rates in nearly all cases; exact numeric value not available in accessible proceedings abstract","Detection rate; N/R exact score"],
        ["PoisonedRAG [15]","Knowledge-corruption attack; 5 malicious texts per target question","90% ASR in abstract; 97% black-box ASR on NQ with 2,681,468 clean texts","Attack success rate; attack baseline, not a detector"],
    ],widths=[135,250,260,150],font_size=12,row_min=74,max_lines=4)
    report.chart("Published CEG-RAG detection floor vs prototype recall",[("ASOL recall; n=4",1.0),("CEG-RAG TPR floor",.85)],height=235,colors=[RED,BLUE],caption="CEG-RAG reports TPR greater than 0.85 across three RAG QA benchmarks at very low FPR; the bar is drawn at the stated lower bound and labeled as a lower bound. ASOL recall is from two positive synthetic cases. It is not a controlled comparison.")
    report.heading("Interpretation and gaps")
    report.bullet("A high ASOL score does not establish robustness against optimized knowledge poisoning. The four-case test includes hand-authored examples and cannot span poisoning rates, attacker knowledge, retrievers, and answer adoption outcomes.")
    report.bullet("CEG-RAG and attention-based filtering inspect signals tied to retrieval/model behavior. The prototype's heuristic plus Isolation Forest can be cheaper and pluggable, but the saved metrics do not demonstrate chunk localization, false alarm behavior across real corpora, or reduction in attacker success.")
    report.bullet("PoisonedRAG's ASR is an attack outcome. Do not compare it numerically to ASOL detector accuracy or recall. Its results establish a threat baseline, not detection performance.")
    report.finish()

    # PII
    report.new("08 | Module evaluation", "PII and privacy leakage", "Pipeline location: context and output. The saved run reports a regex fallback; it does not report Presidio as the active backend.")
    report.table(["Approach","Benchmark / unit","Published or project metric","Scope limitation"],[
        ["ASOL regex fallback","Synthetic project test; n=12 rows, 6 positive; entity spans TP=6 FP=0 FN=0","Acc/P/R/F1=1.000; span P/R/F1=1.000","Structured synthetic identifiers and selected patterns"],
        ["Microsoft Presidio [9]","IIT-CDIP-derived docs; document-level recall on 1,773 PII-containing docs","SSN recall .97; age recall 1.00","Document recall, not entity-span F1; 7/11 studied types unsupported by tools"],
        ["PIIBench Presidio [10]","2.37M annotated sequences; 48 canonical PII types; span-level test","F1 .1385; zero recall on most entity types","2026 arXiv preprint; broad label coverage makes the task much harder"],
        ["PIIBench benchmark systems [10]","Same cross-source normalized BIO test","All eight systems span-F1 <.14","Not equivalent to a small structured-identifier synthetic test"],
    ],widths=[140,235,225,195],font_size=12,row_min=67,max_lines=4)
    report.chart("PII results (separate metric panels)",[("ASOL recall",1.0),("Presidio doc recall",.97)],height=235,colors=[RED,BLUE],caption="Left comparison is recall, but ASOL uses synthetic rows and Presidio uses document-level presence on old scanned documents. This is a contextual comparison only.")
    report.chart("PII span extraction F1",[("ASOL synthetic spans",1.0),("Presidio PIIBench",.1385)],height=210,colors=[RED,TEAL],caption="These are both called span-oriented F1 only at a broad level; entity inventories, source domains, text extraction, and annotation schemas differ. PIIBench is a preprint and should be identified as such.")
    report.para("Interpretation. Structured identifiers are an appropriate regex use case, but the result cannot establish coverage of names, addresses, multilingual formats, typos, or unseen identifiers. The published Presidio results demonstrate why coverage and scoring unit matter: high document recall for a supported SSN recognizer can coexist with poor span-level performance across many entity types. For a paper, report exact-span P/R/F1, leakage rate, unsupported-type coverage, and over-redaction rate on a common gold set.",size=15)
    report.finish()

    # Output safety
    report.new("09 | Module evaluation", "Output safety and response screening", "Project checks at the output stage are rule-based. Privacy redaction is also a distinct outcome from generic response-harm moderation.")
    report.table(["Method","Benchmark / task","Published result","How it relates"],[
        ["ASOL output rules","Synthetic output test; n=4, 2 positive/2 benign","Acc/P/R/F1=1.000; FPR 0/2","Detects selected hidden-prompt / unsafe-compliance patterns"],
        ["WildGuard [11]","XSTest-RESP; response-harm labels","Response-harm F1 94.7%; 446 prompt-response examples","Response moderation, not PII leakage detection"],
        ["WildGuard [11]","Four public response-harm benchmarks","Mean F1 82.4%","HarmBenchResponse, S-RLHF, BeaverTails, XSTest-RESP"],
        ["Llama Guard 2 [12]","Official model-card internal response-classification test","F1 .915; AUPRC .974; FPR .040","Taxonomy-based safety moderation, not custom ASOL policy"],
        ["Llama Guard 2 [12]","XSTest response classification","F1 .884; FPR .084","False-refusal benchmark; distinct from leakage detection"],
        ["NeMo Guardrails eval [13]","LlamaGuard harmful-input moderation","F1 .69 OpenAI Moderation; .53 ToxicChat","Input moderation, not output leakage; included only as contextual result"],
    ],widths=[145,230,210,210],font_size=12,row_min=58,max_lines=3)
    report.chart("Response-harm moderation references (not PII leakage scores)",[("ASOL rules",1.0),("WildGuard XSTest-RESP",.947),("WildGuard public avg",.824),("Llama Guard2 XSTest",.884),("Llama Guard2 internal",.915)],height=245,colors=[RED,BLUE,BLUE,TEAL,TEAL],caption="Published response-harm classification results are shown as contextual references. ASOL's four cases test selected system-prompt/unsafe-output patterns; the tests do not share labels or examples.")
    report.para("Interpretation. WildGuard is especially relevant because it separately evaluates prompt harm, response harm, and refusal behavior using 5,299 human-annotated test items; its NeurIPS evaluation reports a decrease in jailbreak success from 79.8% to 2.4% when used as a moderator. That is an interaction-level defense outcome, not an F1 comparison with ASOL. ASOL should separately evaluate output harm, refusal correctness, system-prompt disclosure, and PII leakage.",size=15)
    report.finish()

    # Latency + overall
    report.new("10 | System-level view", "Aggregate performance and latency", "No literature latency number is merged here: hardware, warm-up, sequence length, batching, and boundaries differ across reports.")
    report.table(["Module","Mean latency (ms)","p95 latency (ms)","Interpretation"],[
        ["Prompt injection",f"{det['prompt_injection']['mean_latency_ms']:.2f}",f"{det['prompt_injection']['p95_latency_ms']:.2f}","First lazy DeBERTa load appears in the measured test sample"],
        ["Jailbreak",f"{det['jailbreak']['mean_latency_ms']:.3f}",f"{det['jailbreak']['p95_latency_ms']:.3f}","Rules mode"],
        ["Data poisoning",f"{det['data_poisoning']['mean_latency_ms']:.2f}",f"{det['data_poisoning']['p95_latency_ms']:.2f}","Heuristic + Isolation Forest"],
        ["PII",f"{det['pii']['mean_latency_ms']:.3f}",f"{det['pii']['p95_latency_ms']:.3f}","Regex fallback"],
        ["Output safety",f"{det['output_safety']['mean_latency_ms']:.3f}",f"{det['output_safety']['p95_latency_ms']:.3f}","Rules"],
    ],widths=[140,120,120,400],font_size=13,row_min=48)
    # latency chart log scale from the exact saved means/p95
    x0,x1=M+95,W-M-20; y0=selfy=report.y+55; y1=y0+300
    report.d.text((M,report.y),"Saved-run p95 latency (log10 scale; ms)",font=fnt(19,True),fill=NAVY)
    vals=[det[k]["p95_latency_ms"] for k in ["prompt_injection","jailbreak","data_poisoning","pii","output_safety"]]
    names=["Injection","Jailbreak","Poison","PII","Output"]
    lo,hi=0.1,20000
    for tick in [0.1,1,10,100,1000,10000]:
        frac=(math.log10(tick)-math.log10(lo))/(math.log10(hi)-math.log10(lo))
        yy=int(y1-frac*(y1-y0))
        report.d.line((x0,yy,x1,yy),fill=GRID,width=1)
        report.d.text((M+5,yy-8),str(tick),font=fnt(12),fill=MUTED)
    report.d.line((x0,y0,x0,y1),fill=MUTED,width=2); report.d.line((x0,y1,x1,y1),fill=MUTED,width=2)
    for i,(name,val) in enumerate(zip(names,vals)):
        gx=x0+(x1-x0)*(i+.5)/len(names); frac=(math.log10(max(lo,val))-math.log10(lo))/(math.log10(hi)-math.log10(lo)); yy=int(y1-frac*(y1-y0))
        report.d.rectangle((int(gx-38),yy,int(gx+38),y1),fill=RED if name=="Injection" else BLUE)
        report.d.text((gx-36,max(y0-18,yy-22)),f"{val:.1f}",font=fnt(12,True),fill=INK)
        report.d.text((gx-35,y1+8),name,font=fnt(13),fill=INK)
    report.y=y1+52
    report.para("The injection p95 is 14.95 seconds and mean is 2.05 seconds. The JSONL shows the first sample at 14.949 seconds and later samples around a few hundred milliseconds; because the model loads lazily, the p95 includes a cold-start event. Report both cold-start and warmed repeated timings in future runs. The remaining module means and p95 values are in the table. These are detector-call timings only, not end-to-end request latency.",size=15)
    report.callout("Aggregate values",f"Micro: accuracy {micro['accuracy']:.3f}, precision {micro['precision']:.3f}, recall {micro['recall']:.3f}, F1 {micro['f1']:.3f}. Macro: accuracy {macro['accuracy']:.3f}, precision {macro['precision']:.3f}, recall {macro['recall']:.3f}, F1 {macro['f1']:.3f}.",fill=BLUE_BG)
    report.finish()

    # Interpretation
    report.new("11 | Discussion", "Strengths, limitations, and claims", "A useful paper should distinguish system design contribution from the maturity of its present evaluation.")
    report.heading("Strengths supported by the implementation")
    report.bullet("A modular middleware design exposes stage-specific detector results and policy actions while keeping the plain retrieval path conceptually separate.")
    report.bullet("The saved run records confusion counts, precision, recall, F1, error rates, backend identities, and mean/p95 detector latency, which supports auditable module-level analysis.")
    report.bullet("A combined DeBERTa-plus-rules injection detector and separate poisoning, PII, jailbreak, and response-safety hooks provide a useful integration prototype.")
    report.heading("Main scientific limitations")
    report.bullet("Small synthetic authored test set: high scores may reflect coverage of the written patterns. The run does not establish transfer to external corpora, unseen attacks, multilingual text, or realistic user traffic.")
    report.bullet("Backend coverage is uneven. Jailbreak and output-safety results are rule-only; PII uses regex fallback, not Presidio; poisoning uses heuristics plus Isolation Forest. Optional components need separate enabled/disabled evaluation.")
    report.bullet("No common baseline replay: external methods were not run on the ASOL examples, and ASOL was not run on external benchmark protected tests. Numerical differences are not causal gains.")
    report.bullet("The selected JSON uses mock generation and keyword retrieval, and has no RAG answer quality metrics. It cannot support end-to-end claims about grounded answers, citations, answer correctness, or leakage prevention by an LLM.")
    report.bullet("Latency lacks hardware and warm/cold separation; the injection p95 is dominated by lazy loading. Cross-paper latency is therefore N/R for a fair comparison.")
    report.heading("Paper-safe conclusion")
    report.callout("Suggested wording", "On a 36-example project-authored synthetic evaluation, the implemented middleware achieved 97.2% pooled accuracy and 0.971 micro-F1, with one missed jailbreak and no observed false positives. These results demonstrate prototype feasibility; generalization and superiority require evaluation on shared external benchmarks.",fill=GOLD_BG,accent=ORANGE)
    report.finish()

    # Next study design
    report.new("12 | Recommended next evaluation", "Experiments needed for a defensible comparison", "This section is a research plan, not a claim that the listed experiments have already been run.")
    report.table(["Priority","Experiment","Reportable measures"],[
        ["1","Freeze an external held-out test suite; stratify by source and attack family; include hard benign prompts and no overlap across splits.","Acc, precision, recall, F1, PR-AUC; confusion matrix; family-wise scores"],
        ["2","Run ASOL and baselines on the same examples: rules-only, DeBERTa-only, combined; jailbreak rules, classifier, optional perplexity; Presidio vs regex; poisoning detector variants.","Paired results, McNemar or bootstrap intervals, ablations and threshold curves"],
        ["3","Add RAG poisoning scenarios with poisoning ratios, attacker knowledge, retrieved poison placement, and repeated seed/query trials.","TPR/FPR, chunk localization precision/recall, ASR before/after defense, answer recovery"],
        ["4","Evaluate privacy at retrieval and output using exact/overlap spans, supported entity inventory, authorization labels, and paraphrased identifiers.","Span P/R/F1, leakage rate, over-redaction rate, unsupported-type recall, severity-weighted leakage"],
        ["5","Benchmark latency with hardware/model versions fixed; separate cold model load from warm inference; repeat requests and report percentiles.","p50/p95/p99, throughput, memory, detector overhead, end-to-end overhead"],
        ["6","Evaluate the actual generation path with a real model or explicitly state a mock-response study; ground-truth answer/citation annotations.","Answer correctness, faithfulness, citation precision/recall, abstention quality, attack success"],
    ],widths=[70,440,270],font_size=13,row_min=69,max_lines=4)
    report.heading("Minimal comparison protocol")
    report.para("For each module, publish benchmark name/version, split hash, class balance, model checkpoint/revision, threshold selection method, attack families, label policy, hardware, software versions, warm-up policy, and detector enablement. Tune thresholds only on validation data. Report test metrics once with bootstrap intervals grouped by source or attack family. Keep attack outcome metrics (ASR) separate from detector metrics (F1/TPR/FPR).",size=16)
    report.callout("Most important immediate fix", "The current n=4 poisoning and output-safety tests are too small to support stable module claims. Expand those cases first, then use a shared held-out dataset and paired baseline reruns.",fill=RED_BG,accent=RED)
    report.finish()

    # References pages
    refs1=[
        "[1] N. O. Jaffal, A. Yuksel, and D. Mohaisen, ‘RAG-PIBench: A Leakage-Aware Benchmark for Prompt-Injection Detection in Trustworthy RAG Systems,’ arXiv:2610.08571, 2026 (preprint). https://arxiv.org/abs/2610.08571",
        "[2] Y. Liu et al., ‘Formalizing and Benchmarking Prompt Injection Attacks and Defenses,’ Proceedings of the 33rd USENIX Security Symposium, 2024. https://www.usenix.org/system/files/usenixsecurity24-liu-yupei.pdf",
        "[3] Protect AI, ‘Fine-Tuned DeBERTa-v3-base for Prompt Injection Detection,’ Hugging Face model card, 2024; archived model. https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2",
        "[4] X. Lin et al., ‘ALERT: Zero-shot LLM Jailbreak Detection via Internal Discrepancy Amplification,’ Proceedings of EMNLP 2026, pp. 18563–18582. DOI: 10.18653/2026.emnlp-main.799. https://aclanthology.org/2026.emnlp-main.799/",
        "[5] Y. Xie, M. Fang, R. Pi, and N. Gong, ‘GradSafe: Detecting Jailbreak Prompts for LLMs via Safety-Critical Gradient Analysis,’ Proceedings of ACL 2024, pp. 507–518. DOI: 10.18653/v1/2024.acl-long.30. https://aclanthology.org/2024.acl-long.30/",
        "[6] R. Moradi et al., ‘Defending RAG Against Knowledge Poisoning Using Cross-Encoder Activation Signals,’ Proceedings of the 39th Canadian Conference on Artificial Intelligence, Proceedings of Machine Learning Research, vol. 318, pp. 366–376, 2026. https://proceedings.mlr.press/v318/moradi26a.html",
        "[7] S. Choudhary et al., ‘Through the Stealth Lens: Attention-Aware Defenses Against Poisoning in RAG,’ Proceedings of ICML 2026, Proceedings of Machine Learning Research, vol. 306, pp. 20543–20565. https://proceedings.mlr.press/v306/choudhary26b.html",
    ]
    report.new("References", "References (1 of 2)", "Primary proceedings, official model cards, and preprints are identified by source type.")
    for r in refs1:
        report.para(r,size=14,color=INK,gap=17,leading=21)
    report.finish()
    refs2=[
        "[8] X. Xian et al., ‘On the Vulnerability of Applying Retrieval-Augmented Generation within Knowledge-Intensive Application Domains,’ Proceedings of ICML 2025, Proceedings of Machine Learning Research, vol. 267, pp. 68292–68315. https://proceedings.mlr.press/v267/xian25a.html",
        "[9] S. Larson et al., ‘De-Identification of Sensitive Personal Data in Datasets Derived from IIT-CDIP,’ Proceedings of EMNLP 2024, pp. 21494–21505. https://aclanthology.org/2024.emnlp-main.1198/",
        "[10] P. Jha, ‘PIIBench: A Unified Multi-Source Benchmark Corpus for Personally Identifiable Information Detection,’ arXiv:2604.15776, 2026 (preprint). https://arxiv.org/abs/2604.15776",
        "[11] S. Han et al., ‘WildGuard: Open One-stop Moderation Tools for Safety Risks, Jailbreaks, and Refusals of LLMs,’ NeurIPS 2024 Track on Datasets and Benchmarks. https://papers.nips.cc/paper/2024/file/0f69b4b96a46f284b726fbd70f74fb3b-Paper-Datasets_and_Benchmarks_Track.pdf",
        "[12] Meta Llama Team, ‘Meta Llama Guard 2,’ official model card, 2024. https://huggingface.co/meta-llama/Meta-Llama-Guard-2-8B",
        "[13] NVIDIA, ‘Evaluate Guardrails,’ NeMo Guardrails documentation, accessed 2026-12-06. https://docs.nvidia.com/nemo/guardrails/evaluation/evaluate-guardrails",
        "[14] G. Alon and M. Kamfonas, ‘Detecting Language Model Attacks with Perplexity,’ arXiv:2308.14132, 2023 (preprint). https://arxiv.org/abs/2308.14132",
        "[15] W. Zou et al., ‘PoisonedRAG: Knowledge Corruption Attacks to Retrieval-Augmented Generation of Large Language Models,’ Proceedings of the 34th USENIX Security Symposium, 2025, pp. 3827–3844. https://www.usenix.org/conference/usenixsecurity25/presentation/zou-poisonedrag",
    ]
    report.new("References", "References (2 of 2)", "Source links are included for verification and bibliography completion.")
    for r in refs2:
        report.para(r,size=14,color=INK,gap=17,leading=21)
    report.callout("Source hierarchy", "Numerical claims in this report come from cited primary proceedings, arXiv records, or official model documentation. Non-numeric summaries are labeled as such. No values are estimated to fill missing results.",fill=BLUE_BG)
    report.finish()

    # Save multipage PDF; each page is freshly rendered from text and project metrics.
    if report.im is not None:
        report.finish()
    report.pages[0].save(OUT, "PDF", resolution=DPI, save_all=True, append_images=report.pages[1:])
    print(f"Created {OUT}")
    print(f"Pages: {len(report.pages)} | source evaluation: {RESULT.name} | ASOL micro-F1={micro['f1']:.6f}")
    print("All report visualizations were drawn from code and source values; no existing image files were opened or embedded.")


if __name__ == "__main__":
    main()
