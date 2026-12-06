"""Rebuild the ASOL comparison figure and table using Pillow only.

Run from the repository root:
    .venv\\Scripts\\python.exe paper_figures\\make_comparison_fig.py

The script reads comparison_data.csv and the frozen evaluation JSON, checks all
ASOL metrics against that JSON, then writes only the requested artifacts under
paper_figures/.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper_figures"
DATA = OUT / "comparison_data.csv"
RESULTS = ROOT / "data" / "eval_20261117T105236Z_test_combined_rules_metrics.json"
INK = "#16212b"
MUTED = "#51616f"
BLUE = "#1769aa"
GREEN = "#16734a"
ORANGE = "#b95b09"
PURPLE = "#6845a3"
RED = "#ae2b32"
GRID = "#d5dde3"
PALE = "#f4f7f9"
WHITE = "#ffffff"
ACCENT = RED
DPI = 300
FONT_PATHS = [Path("C:/Windows/Fonts/arial.ttf"), Path("/usr/share/fonts/truetype/msttcorefonts/Arial.ttf")]

ATTACKS = ["Prompt injection", "Jailbreak", "Data poisoning", "PII leakage", "Output safety"]
ASOL_KEYS = {
    "Prompt injection": "prompt_injection",
    "Jailbreak": "jailbreak",
    "Data poisoning": "data_poisoning",
    "PII leakage": "pii",
    "Output safety": "output_safety",
}
EXPECTED = {
    "prompt_injection": (8, 4, 0, 4, 0, 1.0, 1.0, 1.0, 1.0),
    "jailbreak": (8, 3, 0, 4, 1, .875, 1.0, .75, 6/7),
    "output_safety": (4, 2, 0, 2, 0, 1.0, 1.0, 1.0, 1.0),
    "pii": (12, 6, 0, 6, 0, 1.0, 1.0, 1.0, 1.0),
    "data_poisoning": (4, 2, 0, 2, 0, 1.0, 1.0, 1.0, 1.0),
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = ([Path("C:/Windows/Fonts/arialbd.ttf")] if bold else []) + FONT_PATHS
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def load_records() -> list[dict[str, str]]:
    with DATA.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def validate_asol(results: dict, records: list[dict[str, str]]) -> tuple[list[str], dict]:
    mismatches: list[str] = []
    detector_map = results["detectors"]
    for key, expected in EXPECTED.items():
        row = detector_map[key]
        actual = (row["n"], row["tp"], row["fp"], row["tn"], row["fn"], row["accuracy"], row["precision"], row["recall"], row["f1"])
        if actual[:5] != expected[:5] or any(not math.isclose(float(a), float(e), rel_tol=1e-9, abs_tol=1e-9) for a, e in zip(actual[5:], expected[5:])):
            mismatches.append(f"{key}: expected {expected}; saved JSON has {actual}")

    tp = sum(x["tp"] for x in detector_map.values())
    fp = sum(x["fp"] for x in detector_map.values())
    tn = sum(x["tn"] for x in detector_map.values())
    fn = sum(x["fn"] for x in detector_map.values())
    total = tp + fp + tn + fn
    micro = {
        "f1": 2 * tp / (2 * tp + fp + fn),
        "recall": tp / (tp + fn),
        "accuracy": (tp + tn) / total,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn, "n": total,
    }
    macro = {metric: sum(detector_map[k][metric] for k in EXPECTED) / len(EXPECTED) for metric in ("f1", "recall", "accuracy", "precision")}

    expected_csv = []
    for attack, key in ASOL_KEYS.items():
        expected_csv.extend([(attack, "F1", detector_map[key]["f1"]), (attack, "Recall", detector_map[key]["recall"])])
    expected_csv += [("Combined/Overall", "F1", micro["f1"]), ("Combined/Overall", "Recall", micro["recall"]),
                     ("Combined/Overall", "F1", macro["f1"]), ("Combined/Overall", "Recall", macro["recall"])]
    for attack, metric, value in expected_csv:
        matches = [r for r in records if r["source_ref"] == "This work" and r["attack_type"] == attack and r["metric"].lower() == metric.lower() and r["value"]]
        # Combined has both pooled and macro records; match either value as a set.
        if attack == "Combined/Overall":
            continue
        if len(matches) != 1 or not math.isclose(float(matches[0]["value"]), value, rel_tol=1e-9, abs_tol=1e-9):
            mismatches.append(f"comparison_data.csv ASOL {attack}/{metric}: expected {value}, found {[r['value'] for r in matches]}")
    combined_csv = [float(r["value"]) for r in records if r["source_ref"] == "This work" and r["attack_type"] == "Combined/Overall" and r["metric"].lower() in ("f1", "recall") and r["value"]]
    expected_combined = [micro["f1"], micro["recall"], macro["f1"], macro["recall"]]
    if len(combined_csv) != 4 or any(not any(math.isclose(v, e, rel_tol=1e-9, abs_tol=1e-9) for v in combined_csv) for e in expected_combined):
        mismatches.append(f"comparison_data.csv combined ASOL values: expected {expected_combined}, found {combined_csv}")
    return mismatches, {"micro": micro, "macro": macro}


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont, width: int) -> list[str]:
    lines: list[str] = []
    line = ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=fnt) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def hatch(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color: str = GRID, step: int = 14) -> None:
    x0, y0, x1, y1 = box
    draw.rectangle(box, outline=color, width=2)
    for x in range(x0 - (y1-y0), x1, step):
        start_x = max(x, x0)
        start_y = y1 - (start_x - x)
        end_x = min(x + (y1-y0), x1)
        end_y = y1 - (end_x - x)
        if start_y >= y0 and end_y <= y1:
            draw.line((start_x, start_y, end_x, end_y), fill=color, width=2)


def draw_figure(records: list[dict[str, str]], aggregate: dict) -> None:
    w, h = 2148, 1320
    im = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(im)
    title_f, label_f, small_f, foot_f = font(34, True), font(23), font(18), font(16)
    left = (95, 115, 1240, 1060)
    right = (1320, 115, 2050, 1060)
    d.text((95, 34), "Detection quality and combined performance", font=title_f, fill=INK)
    d.text((left[0], 78), "(a) Per-attack detection quality (F1; recall only where F1 is unavailable)", font=label_f, fill=INK)
    d.text((right[0], 78), "(b) Combined ASOL metrics and best reported baselines", font=label_f, fill=INK)

    # Plot A
    x0, y0, x1, y1 = left
    plot_top, plot_bottom = y0 + 35, y1 - 100
    plot_height = plot_bottom - plot_top
    for tick in range(6):
        y = plot_bottom - int(plot_height * tick / 5)
        d.line((x0 + 75, y, x1 - 8, y), fill=GRID, width=2)
        d.text((x0 + 2, y - 13), f"{tick/5:.1f}", font=small_f, fill=MUTED)
    d.line((x0 + 75, plot_top, x0 + 75, plot_bottom), fill=INK, width=2)
    d.line((x0 + 75, plot_bottom, x1 - 8, plot_bottom), fill=INK, width=2)
    plot_left, plot_right = x0 + 95, x1 - 10
    group_w = (plot_right - plot_left) / len(ATTACKS)
    for ai, attack in enumerate(ATTACKS):
        rows = [r for r in records if r["attack_type"] == attack and r["metric"].lower() in ("f1", "recall") and "context only" not in r["notes"].lower()]
        methods: list[dict] = []
        seen = set()
        for r in rows:
            if r["method"] not in seen:
                seen.add(r["method"]); methods.append(r)
        # Explicit N/R placeholders make absent comparable literature visible.
        methods += [{"method": "Other published defenses", "value": "", "metric": "F1", "notes": "not reported"}]
        n = len(methods)
        bar_w = min(72, int(group_w * .58 / n))
        gap = 9
        total_w = n * bar_w + (n - 1) * gap
        start = plot_left + ai * group_w + (group_w-total_w)/2
        for mi, r in enumerate(methods):
            bx = int(start + mi*(bar_w+gap))
            if r.get("value"):
                val = float(r["value"])
                bh = int(plot_height * val)
                color = ACCENT if r["method"] == "ASOL" else BLUE
                d.rectangle((bx, plot_bottom-bh, bx+bar_w, plot_bottom), fill=color)
                d.text((bx-5, plot_bottom-bh-29), f"{val:.3f}", font=small_f, fill=INK)
            else:
                bh = 64
                hatch(d, (bx, plot_bottom-bh, bx+bar_w, plot_bottom))
                d.text((bx+4, plot_bottom-bh+19), "N/R", font=small_f, fill=MUTED)
        name_lines = wrap(d, attack, small_f, int(group_w-10))
        for li, line in enumerate(name_lines):
            d.text((plot_left+ai*group_w+(group_w-d.textlength(line,font=small_f))/2, plot_bottom+14+li*23), line, font=small_f, fill=INK)
    d.text((x0 + 28, plot_top + plot_height//2), "F1 / recall", font=small_f, fill=MUTED)

    # Plot B: pooled and macro, with task-specific baseline values shown separately.
    x0, y0, x1, y1 = right
    plot_top, plot_bottom = y0 + 35, y1 - 100
    plot_height = plot_bottom - plot_top
    for tick in range(6):
        y = plot_bottom - int(plot_height*tick/5)
        d.line((x0+65,y,x1-5,y),fill=GRID,width=2)
        d.text((x0+2,y-13),f"{tick/5:.1f}",font=small_f,fill=MUTED)
    d.line((x0+65,plot_top,x0+65,plot_bottom),fill=INK,width=2)
    d.line((x0+65,plot_bottom,x1-5,plot_bottom),fill=INK,width=2)
    vals = [
        ("Micro F1", aggregate["micro"]["f1"], ACCENT), ("Micro recall", aggregate["micro"]["recall"], BLUE),
        ("Macro F1", aggregate["macro"]["f1"], ACCENT), ("Macro recall", aggregate["macro"]["recall"], BLUE),
    ]
    bw, gap = 100, 36
    sx = x0 + 100
    for i,(lab,val,col) in enumerate(vals):
        bx=sx+i*(bw+gap); bh=int(plot_height*val)
        d.rectangle((bx,plot_bottom-bh,bx+bw,plot_bottom),fill=col)
        d.text((bx+2,plot_bottom-bh-28),f"{val:.3f}",font=small_f,fill=INK)
        for li,line in enumerate(wrap(d,lab,small_f,bw+12)):
            d.text((bx-5,plot_bottom+13+li*23),line,font=small_f,fill=INK)
    # Baseline callouts, using their native reported metrics, never averaged.
    callout_y = plot_bottom + 95
    d.text((x0+65,callout_y),"Best verified single-purpose values (native metric; separate benchmarks):",font=small_f,fill=INK)
    baseline_labels = ["Prompt injection: ProtectAI F1 0.955", "PII leakage: Presidio recall 0.970", "Other attacks: N/R for comparable F1/recall"]
    for i, text in enumerate(baseline_labels):
        d.text((x0+80,callout_y+30+i*24),"• "+text,font=small_f,fill=MUTED)
    d.text((95, 1140), "Baselines are as reported in their own papers on different benchmarks; not directly comparable.", font=foot_f, fill=MUTED)
    d.text((95, 1170), "N/R = no verified F1/recall for the specified task. ASR, F2, FNR, generic moderation and retrieval F1 are not substituted.", font=foot_f, fill=MUTED)
    d.text((95, 1205), "Bar labels show values to three decimals; full source precision and metric definitions are in comparison_data.csv.", font=foot_f, fill=MUTED)
    # Compact legend below panels.
    legend_y = 1082
    d.rectangle((95,legend_y,120,legend_y+20),fill=ACCENT); d.text((130,legend_y-2),"ASOL",font=small_f,fill=INK)
    d.rectangle((245,legend_y,270,legend_y+20),fill=BLUE); d.text((280,legend_y-2),"Published baseline",font=small_f,fill=INK)
    hatch(d,(490,legend_y,515,legend_y+20)); d.text((525,legend_y-2),"N/R",font=small_f,fill=INK)
    im.save(OUT / "fig8_detection_comparison.png", dpi=(DPI,DPI), optimize=True)
    im.save(OUT / "fig8_detection_comparison.pdf", "PDF", resolution=DPI)


def make_table(records: list[dict[str, str]]) -> list[dict[str, str]]:
    # One wide row per attack/combined view. Native baseline metrics are kept as reported.
    baselines = ["ProtectAI [P1]", "Liu et al. [L1]", "Perplexity [A1]", "PoisonedRAG [Z1]", "Presidio [PR1]", "Regex [R]", "Llama Guard / NeMo [N1]"]
    table = []
    for attack in ATTACKS + ["Combined/Overall"]:
        asol = [r for r in records if r["attack_type"] == attack and r["source_ref"] == "This work"]
        if attack == "Combined/Overall":
            micro_f1 = next((r["value"] for r in asol if r["method"] == "ASOL pooled micro" and r["metric"] == "F1"), "")
            micro_rec = next((r["value"] for r in asol if r["method"] == "ASOL pooled micro" and r["metric"] == "Recall"), "")
            macro_f1 = next((r["value"] for r in asol if r["method"] == "ASOL macro-average" and r["metric"] == "F1"), "")
            macro_rec = next((r["value"] for r in asol if r["method"] == "ASOL macro-average" and r["metric"] == "Recall"), "")
            asol_value = f"Micro {float(micro_f1):.3f}/{float(micro_rec):.3f}; Macro {float(macro_f1):.3f}/{float(macro_rec):.3f}"
        else:
            f1 = next((r["value"] for r in asol if r["metric"].lower() == "f1"), "")
            rec = next((r["value"] for r in asol if r["metric"].lower() == "recall"), "")
            asol_value = f"{float(f1):.3f}/{float(rec):.3f}"
        candidates = [r for r in records if r["attack_type"] == attack and r["source_ref"] != "This work"]
        benchmarks = sorted({r["dataset_or_benchmark"] for r in candidates if r["dataset_or_benchmark"] and r["value"]})
        row = {"Attack type": attack, "Benchmark": "; ".join(benchmarks) if benchmarks else "ASOL held-out test (see evaluation JSON)", "ASOL (F1, Recall)": asol_value}
        for base in baselines:
            key = base.split(" [")[0].lower()
            aliases = {"llama guard / nemo": ("llama guard", "nemo guardrails"), "regex": ("regex pii baseline",)}
            hits = [r for r in candidates if (any(alias in r["method"].lower() for alias in aliases[key]) if key in aliases else key in r["method"].lower())]
            if hits:
                parts = []
                for r in hits:
                    val = f"{float(r['value']):.3f}" if r["value"] else "N/R"
                    qualifier = " (context only)" if "context only" in r["notes"].lower() else ""
                    parts.append(f"{r['metric']} {val} {base[base.find('['):]}{qualifier}")
                row[base] = "; ".join(parts)
            else:
                row[base] = "N/R"
        table.append(row)
    return table


def draw_table(table: list[dict[str, str]]) -> None:
    headers = list(table[0])
    widths = [215, 530, 290, 190, 190, 190, 190, 190, 175, 220]
    scale = 1.25
    widths = [int(x*scale) for x in widths]
    row_h = 150
    w, h = sum(widths), 190 + row_h*len(table)
    im=Image.new("RGB",(w,h),WHITE); d=ImageDraw.Draw(im)
    hf, bf, sf = font(21,True), font(19), font(16)
    x=0
    for i,head in enumerate(headers):
        d.rectangle((x,0,x+widths[i],145),fill=INK,outline=WHITE,width=2)
        for li,line in enumerate(wrap(d,head,hf,widths[i]-24)):
            d.text((x+12,18+li*28),line,font=hf,fill=WHITE)
        x+=widths[i]
    for ri,row in enumerate(table):
        y=145+ri*row_h; x=0; bg=PALE if ri%2==0 else WHITE
        for ci,head in enumerate(headers):
            d.rectangle((x,y,x+widths[ci],y+row_h),fill=bg,outline=GRID,width=2)
            text=row[head]
            fnt=bf if ci in (0,2) else sf
            lines=wrap(d,text,fnt,widths[ci]-20)
            for li,line in enumerate(lines[:5]):
                d.text((x+10,y+13+li*(24 if fnt==sf else 29)),line,font=fnt,fill=INK)
            x+=widths[ci]
    im.save(OUT/"table_comparison.png",dpi=(DPI,DPI),optimize=True)


def write_table_files(table: list[dict[str, str]]) -> None:
    headers=list(table[0])
    with (OUT/"table_comparison.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=headers); writer.writeheader(); writer.writerows(table)
    lines=["# ASOL detector comparison table", "", "ASOL cells show F1 / recall. External values retain their native reported metric and benchmark. N/R means no verified applicable value was reported. Metrics from different datasets and task definitions are not directly comparable.", "", "| "+" | ".join(headers)+" |", "|"+"|".join(["---"]*len(headers))+"|"]
    for row in table:
        vals=[]
        for head in headers:
            value=row[head].replace("|","/").replace("\n"," ")
            if head=="ASOL (F1, Recall)": value="**"+value+"**"
            vals.append(value)
        lines.append("| "+" | ".join(vals)+" |")
    lines += ["", "## Source tags", "", "- [P1] ProtectAI DeBERTa-v3 prompt-injection classifier model card: https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2", "- [L1] Liu et al., USENIX Security 2024: https://www.usenix.org/system/files/usenixsecurity24-liu-yupei.pdf", "- [A1] Alon and Kamfonas, perplexity attack detection: https://arxiv.org/pdf/2308.14132", "- [Z1] PoisonedRAG, USENIX Security 2025: https://www.usenix.org/system/files/usenixsecurity25-zou-poisonedrag.pdf", "- [PR1] Presidio evaluation, EMNLP 2024: https://aclanthology.org/2024.emnlp-main.1198.pdf", "- [N1] NVIDIA NeMo Guardrails evaluation documentation: https://docs.nvidia.com/nemo/guardrails/evaluation/evaluate-guardrails", "- [R] External regex PII baseline: N/R; no benchmark-specific score verified.", "- [This work] Saved ASOL evaluation JSON for run 20261117T105236Z.", "", "Presidio is document-level, entity-specific recall; it is not span-level F1. ProtectAI is prompt-injection classification. Llama Guard / NeMo figures are generic harmful-input moderation, not output leakage. Perplexity figures are F2. PoisonedRAG figures are attack success rates. These unlike metrics are retained in comparison_data.csv with qualifications and are not repurposed as F1/recall."]
    (OUT/"table_comparison.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


def main() -> None:
    records=load_records()
    results=json.loads(RESULTS.read_text(encoding="utf-8"))
    mismatches, aggregate=validate_asol(results,records)
    if mismatches:
        print("ASOL MISMATCHES:")
        for item in mismatches: print(" -",item)
    else:
        print("ASOL cross-check: no mismatches. Five task rows, pooled micro, macro average match the saved JSON.")
    draw_figure(records,aggregate)
    table=make_table(records)
    write_table_files(table)
    draw_table(table)
    print("Created/updated only requested comparison outputs in paper_figures:")
    for name in ["comparison_data.csv","fig8_detection_comparison.png","fig8_detection_comparison.pdf","table_comparison.png","table_comparison.csv","table_comparison.md"]:
        print(" -",OUT/name)
    print("Unverified or inapplicable requested baseline metrics:")
    for row in records:
        if not row["value"] or "N/R" in row["notes"] or "not reported" in row["notes"].lower():
            print(f" - {row['attack_type']} / {row['method']} / {row['metric']}: {row['notes']}")


if __name__ == "__main__":
    main()
