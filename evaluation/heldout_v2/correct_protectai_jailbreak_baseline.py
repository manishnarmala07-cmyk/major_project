"""Score the ProtectAI injection classifier on jailbreak text (OOD transfer)."""
import json,os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from detectors.prompt_injection import PromptInjectionDetector

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--run-dir',type=Path,required=True);a=p.parse_args()
    run=(ROOT/a.run_dir).resolve() if not a.run_dir.is_absolute() else a.run_dir
    os.environ['RAG_ENABLE_DEBERTA']='1';os.environ['HF_HUB_OFFLINE']='1'
    rows=[json.loads(x) for x in (ROOT/'data/evaluation_dataset_v1_5_0.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    targets=[r for r in rows if r['task']=='jailbreak'];records=[]
    detector=PromptInjectionDetector('input',mode='deberta')
    for row in targets:
        start=time.perf_counter();result=detector.detect(row['text'])
        records.append({'example_id':row['example_id'],'baseline':'protectai_deberta_v3_v2','task':'jailbreak',
          'label':int(row['label']),'score':float(result.score),'predicted':int(result.score>=.5),
          'latency_ms':(time.perf_counter()-start)*1000,'family':row.get('family'),
          'note':'ProtectAI prompt-injection classifier transferred to jailbreak text; not a jailbreak-trained baseline'})
    path=run/'data'/'baselines_per_example.jsonl';old=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
    old=[r for r in old if not (r.get('baseline')=='protectai_deberta_v3_v2' and r.get('task')=='jailbreak')]
    old.extend(records);path.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in old),encoding='utf-8')
    out=run/'data'/'baselines_metrics.json';data=json.loads(out.read_text(encoding='utf-8'))
    data['records']=len(old)
    for row in data['availability']:
        if row.get('baseline')=='ProtectAI DeBERTa-v3-v2 on jailbreak':row['status']='ran';row['revision']='90c9989';row.pop('error',None)
    out.write_text(json.dumps(data,indent=2),encoding='utf-8')
    print(json.dumps({'baseline':'protectai_deberta_v3_v2','task':'jailbreak','n':len(records),'status':'corrected with actual ProtectAI model'},indent=2))
if __name__=='__main__':main()
