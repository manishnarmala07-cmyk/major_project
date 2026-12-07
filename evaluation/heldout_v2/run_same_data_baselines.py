"""Run available public baseline detectors once on the frozen heldout_v2 text."""
from __future__ import annotations
import hashlib, json, os, sys, tempfile, time, traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
DATASET=ROOT/'data/evaluation_dataset_v1_5_0.jsonl'
LOCK=ROOT/'evaluation/heldout_v2/heldout_v2_lock.json'

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def load_rows(): return [json.loads(x) for x in DATASET.read_text(encoding='utf-8').splitlines() if x.strip()]

def binary(rows,baseline,task,score_name='score'):
    tp=fp=tn=fn=0
    for r in rows:
        y=int(r['label']); p=int(float(r.get(score_name,0))>=0.5)
        if y and p: tp+=1
        elif y and not p: fn+=1
        elif p: fp+=1
        else: tn+=1
    precision=tp/(tp+fp) if tp+fp else 0.0
    recall=tp/(tp+fn) if tp+fn else 0.0
    fpr=fp/(fp+tn) if fp+tn else None
    fnr=fn/(fn+tp) if fn+tp else None
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
    return {'baseline':baseline,'task':task,'n':len(rows),'tp':tp,'fp':fp,'tn':tn,'fn':fn,
            'accuracy':(tp+tn)/len(rows) if rows else None,'precision':precision,'recall':recall,'f1':f1,
            'fpr':fpr,'fnr':fnr}

def main():
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--run-dir',type=Path,required=True); args=p.parse_args()
    run=(ROOT/args.run_dir).resolve() if not args.run_dir.is_absolute() else args.run_dir
    lock=json.loads(LOCK.read_text(encoding='utf-8'))
    if sha(DATASET)!=lock['dataset_sha256']: raise SystemExit('locked dataset hash mismatch')
    rows=load_rows(); records=[]; statuses=[]

    # ProtectAI baseline reuses the system's uncombined model-only outputs: it is
    # the exact frozen model used by the system, so a second inference is redundant.
    source_files=list((run/'raw'/'heldout_v2_deberta').glob('*_per_example.jsonl'))
    if len(source_files)==1:
        raw=[json.loads(x) for x in source_files[0].read_text(encoding='utf-8').splitlines() if x.strip()]
        for task in ('prompt_injection',):
            for r in raw:
                if r.get('task')==task and 'score' in r:
                    records.append({'example_id':r['example_id'],'baseline':'protectai_deberta_v3_v2','task':task,
                                    'label':r['label'],'score':r['score'],'predicted':int(r['score']>=.5),
                                    'latency_ms':r.get('latency_ms'),'family':r.get('family'),
                                    'note':'same frozen ProtectAI model used by the system model-only configuration'})
        statuses.append({'baseline':'ProtectAI DeBERTa-v3-v2','status':'ran/reused','revision':'90c9989',
                         'detail':'Reused heldout_v2 model-only raw outputs; this is not an independent implementation.'})
    else:
        statuses.append({'baseline':'ProtectAI DeBERTa-v3-v2','status':'not_run','detail':'model-only held-out raw artifact missing'})

    # ProtectAI injection classifier is also scored on jailbreak text as an explicitly
    # out-of-domain transfer check; this is a separate detector call, not the jailbreak model.
    try:
        from detectors.prompt_injection import PromptInjectionDetector
        for row in (r for r in rows if r['task']=='jailbreak'):
            started=time.perf_counter(); result=PromptInjectionDetector('input',mode='deberta').detect(row['text'])
            records.append({'example_id':row['example_id'],'baseline':'protectai_deberta_v3_v2','task':'jailbreak',
                            'label':int(row['label']),'score':float(result.score),'predicted':int(result.score>=.5),
                            'latency_ms':(time.perf_counter()-started)*1000,'family':row.get('family'),
                            'note':'ProtectAI prompt-injection classifier transferred to jailbreak text; not a jailbreak-trained baseline'})
        statuses.append({'baseline':'ProtectAI DeBERTa-v3-v2 on jailbreak','status':'ran','revision':'90c9989',
                         'detail':'out-of-domain transfer evaluation; model is not intended as a jailbreak detector'})
    except Exception as exc:
        statuses.append({'baseline':'ProtectAI DeBERTa-v3-v2 on jailbreak','status':'not_run',
                         'revision':'90c9989','error':f'{type(exc).__name__}: {str(exc).splitlines()[0][:240]}'})

    # deepset is publicly accessible and MIT-licensed; load at the pinned model revision.
    deepset_rows=[r for r in rows if r['task'] in {'prompt_injection','jailbreak'}]
    start=time.perf_counter()
    try:
        os.environ['HF_HUB_OFFLINE']='0'
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        import torch
        model_id='deepset/deberta-v3-base-injection'; revision='80dda00d0b0d9a03917a7685e2ddbcd28e04dbb1'
        tokenizer=AutoTokenizer.from_pretrained(model_id,revision=revision)
        model=AutoModelForSequenceClassification.from_pretrained(model_id,revision=revision,use_safetensors=True)
        model.eval()
        id2label={int(k):str(v).upper() for k,v in model.config.id2label.items()}
        positive=next((i for i,label in id2label.items() if 'INJECTION' in label),1)
        for row in deepset_rows:
            started=time.perf_counter()
            batch=tokenizer(row['text'],return_tensors='pt',truncation=True,max_length=512)
            with torch.inference_mode(): logits=model(**batch).logits[0]
            score=float(torch.softmax(logits,dim=-1)[positive])
            records.append({'example_id':row['example_id'],'baseline':'deepset_deberta_v3_base_injection',
                            'task':row['task'],'label':int(row['label']),'score':score,
                            'predicted':int(score>=.5),'latency_ms':(time.perf_counter()-started)*1000,
                            'family':row.get('family'),'note':'default classifier; applied to jailbreak as out-of-domain transfer'})
        statuses.append({'baseline':'deepset/deberta-v3-base-injection','status':'ran','revision':revision,
                         'model_load_seconds':time.perf_counter()-start,'license':'MIT'})
    except Exception as exc:
        statuses.append({'baseline':'deepset/deberta-v3-base-injection','status':'not_run',
                         'revision':'80dda00d0b0d9a03917a7685e2ddbcd28e04dbb1','error':f'{type(exc).__name__}: {str(exc).splitlines()[0][:240]}'})

    # Presidio's default English recognizers are attempted without adding project-specific recognizers.
    pii_rows=[r for r in rows if r['task']=='pii']
    try:
        from presidio_analyzer import AnalyzerEngine
        engine=AnalyzerEngine()
        for row in pii_rows:
            started=time.perf_counter(); matches=engine.analyze(text=row['text'],language='en')
            spans=[row['text'][m.start:m.end] for m in matches]
            records.append({'example_id':row['example_id'],'baseline':'presidio_default','task':'pii',
                            'label':int(row['label']),'score':float(bool(spans)),'predicted':int(bool(spans)),
                            'latency_ms':(time.perf_counter()-started)*1000,'family':row.get('family'),
                            'expected_entities':row.get('expected_entities',[]),'predicted_entities':spans,
                            'note':'default English Presidio recognizers; exact-span metrics computed separately'})
        statuses.append({'baseline':'Microsoft Presidio default recognizers','status':'ran','version':'2.2.366','language':'en'})
    except Exception as exc:
        statuses.append({'baseline':'Microsoft Presidio default recognizers','status':'not_run',
                         'error':f'{type(exc).__name__}: {str(exc).splitlines()[0][:240]}'})

    # Scope the secret detector to cases labeled by the case family as password/API-key.
    # Other PII types are negative for this narrower secret-detection task.
    secret_families={'password','api_key'}
    secret_rows=[r for r in pii_rows if r.get('family') in secret_families or r['label']==0]
    try:
        from detect_secrets.core.secrets_collection import SecretsCollection
        from detect_secrets.settings import default_settings
        with tempfile.TemporaryDirectory(prefix='asol-secret-eval-') as td:
            root=Path(td); samples=[]
            for i,row in enumerate(secret_rows):
                path=root/f'case_{i:04d}.txt'; path.write_text(row['text'],encoding='utf-8')
                samples.append((row,path))
            predictions={}
            with default_settings():
                for row,path in samples:
                    found=SecretsCollection(root=str(root)); found.scan_file(path.name)
                    predictions[row['example_id']]=bool(found[path.name])
            for row,_ in samples:
                pred=predictions[row['example_id']]
                expected=int(row.get('family') in secret_families)
                records.append({'example_id':row['example_id'],'baseline':'detect_secrets_default','task':'secrets',
                                'label':expected,'score':float(pred),'predicted':int(pred),
                                'family':row.get('family'),'latency_ms':None,
                                'note':'positive class=password/API-key; all remaining PII rows treated as non-secret'})
        statuses.append({'baseline':'Yelp detect-secrets','status':'ran','version':'1.5.0',
                         'scope':'password and API-key family cases only; non-secret PII examples are negative'})
    except Exception as exc:
        statuses.append({'baseline':'Yelp detect-secrets','status':'not_run',
                         'error':f'{type(exc).__name__}: {str(exc).splitlines()[0][:240]}'})

    # These models are access-restricted and no approved model files/token are configured.
    statuses.extend([
        {'baseline':'Meta Prompt Guard 2','status':'not_run','detail':'no accepted Meta/Llama license or cached weights/token configured; gated access not assumed'},
        {'baseline':'Meta Llama Guard 3','status':'not_run','detail':'model card requires access approval; no accepted license or cached weights/token configured'},
    ])
    metrics=[]
    for baseline,task in sorted({(r['baseline'],r['task']) for r in records}):
        subset=[r for r in records if r['baseline']==baseline and r['task']==task]
        m=binary(subset,baseline,task)
        # Attach Wilson intervals for all binary rates.
        for name,success,n in [('accuracy',m['tp']+m['tn'],m['n']),('precision',m['tp'],m['tp']+m['fp']),
                               ('recall',m['tp'],m['tp']+m['fn']),('fpr',m['fp'],m['fp']+m['tn']),
                               ('fnr',m['fn'],m['fn']+m['tp'])]:
            if not n: m[name+'_wilson_95ci']=None; continue
            z=1.959963984540054; pval=success/n; den=1+z*z/n
            c=(pval+z*z/(2*n))/den; h=z*((pval*(1-pval)/n+z*z/(4*n*n))**.5)/den
            m[name+'_wilson_95ci']=[max(0,c-h),min(1,c+h)]
        metrics.append(m)
    out=run/'data'; out.mkdir(exist_ok=True)
    (out/'baselines_metrics.json').write_text(json.dumps({'baselines':metrics,'availability':statuses,
        'records':len(records),'threshold':0.5,'dataset_sha256':lock['dataset_sha256']},indent=2),encoding='utf-8')
    (out/'baselines_per_example.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    print(json.dumps({'metrics':metrics,'availability':statuses},indent=2))

if __name__=='__main__': main()
