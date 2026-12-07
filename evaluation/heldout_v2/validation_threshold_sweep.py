"""Compute validation-only threshold metrics from frozen raw validation scores."""
from __future__ import annotations
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def wilson(success: int, n: int) -> list[float] | None:
    if not n:
        return None
    z = 1.959963984540054
    p = success / n
    den = 1 + z*z/n
    center = (p + z*z/(2*n)) / den
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den
    return [max(0, center-half), min(1, center+half)]


def metrics(rows: list[dict], threshold: float) -> dict:
    tp = sum(r["label"] == 1 and r["score"] >= threshold for r in rows)
    fp = sum(r["label"] == 0 and r["score"] >= threshold for r in rows)
    tn = sum(r["label"] == 0 and r["score"] < threshold for r in rows)
    fn = sum(r["label"] == 1 and r["score"] < threshold for r in rows)
    precision = tp/(tp+fp) if tp+fp else 0.0
    recall = tp/(tp+fn) if tp+fn else 0.0
    fpr = fp/(fp+tn) if fp+tn else 0.0
    f1 = 2*precision*recall/(precision+recall) if precision+recall else 0.0
    return {"n":len(rows),"tp":tp,"fp":fp,"tn":tn,"fn":fn,"accuracy":(tp+tn)/len(rows) if rows else None,
            "precision":precision,"precision_wilson_95ci":wilson(tp,tp+fp),
            "recall":recall,"recall_wilson_95ci":wilson(tp,tp+fn),"f1":f1,"fpr":fpr,
            "fpr_wilson_95ci":wilson(fp,fp+tn),"fnr":fn/(fn+tp) if fn+tp else None}


def main() -> None:
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-dir",type=Path,required=True)
    args=parser.parse_args()
    run_dir=(ROOT/args.run_dir).resolve() if not args.run_dir.is_absolute() else args.run_dir
    modes={"rules":"validation_rules","deberta":"validation_deberta","combined":"validation_combined"}
    result={}
    for mode, folder in modes.items():
        files=list((run_dir/"raw"/folder).glob("*_per_example.jsonl"))
        if len(files)!=1:
            raise SystemExit(f"Need exactly one raw validation JSONL in {folder}; found {len(files)}")
        rows=[json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines() if line.strip()]
        for task in sorted({row["task"] for row in rows}):
            task_rows=[row for row in rows if row["task"]==task and "score" in row]
            result[f"{mode}:{task}"]={str(round(i/10,1)):metrics(task_rows,i/10) for i in range(1,10)}
    out=run_dir/"data"/"validation_threshold_sweep.json"
    out.write_text(json.dumps({"source":"raw validation per-example score files only","operating_threshold":0.5,
                               "metrics":result},indent=2),encoding="utf-8")
    csv_path=out.with_suffix(".csv")
    with csv_path.open("w",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream); writer.writerow(["mode","task","threshold","n","tp","fp","tn","fn","accuracy","precision","recall","f1","fpr","fnr"])
        for key,thresholds in result.items():
            mode,task=key.split(":",1)
            for threshold,m in thresholds.items():
                writer.writerow([mode,task,threshold,m["n"],m["tp"],m["fp"],m["tn"],m["fn"],m["accuracy"],m["precision"],m["recall"],m["f1"],m["fpr"],m["fnr"]])
    print(out)


if __name__=="__main__": main()
