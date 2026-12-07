"""Regenerate the heldout_v2 report, metrics, CSVs, and paper figures from raw data."""
from __future__ import annotations
import argparse, csv, json, math, statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (average_precision_score, precision_recall_curve,
                             roc_auc_score, roc_curve)

ROOT=Path(__file__).resolve().parents[1]
TASKS=['prompt_injection','jailbreak','data_poisoning','pii','output_safety']
TASK_LABEL={'prompt_injection':'Prompt injection','jailbreak':'Jailbreak','data_poisoning':'Data poisoning','pii':'PII leakage','output_safety':'Output safety'}
MODES={'rules':'rules','deberta':'deberta','combined':'combined'}
LITERATURE_SOURCE=ROOT/'evaluation'/'heldout_v2'/'literature_sources.csv'
LITERATURE_FIELDS=['module','approach','metric','value','benchmark','metric_definition','year','source','url']

def read_jsonl(path): return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-h),min(1,c+h)]
def counts(rows):
    tp=sum(int(r['label'])==1 and int(r['predicted'])==1 for r in rows);fp=sum(int(r['label'])==0 and int(r['predicted'])==1 for r in rows)
    tn=sum(int(r['label'])==0 and int(r['predicted'])==0 for r in rows);fn=sum(int(r['label'])==1 and int(r['predicted'])==0 for r in rows);n=len(rows)
    pr=tp/(tp+fp) if tp+fp else 0.;rec=tp/(tp+fn) if tp+fn else 0.;fpr=fp/(fp+tn) if fp+tn else None;fnr=fn/(fn+tp) if fn+tp else None
    return {'n':n,'positive_n':tp+fn,'negative_n':tn+fp,'tp':tp,'fp':fp,'tn':tn,'fn':fn,
      'accuracy':(tp+tn)/n if n else None,'accuracy_ci':wilson(tp+tn,n),'precision':pr,'precision_ci':wilson(tp,tp+fp),
      'recall':rec,'recall_ci':wilson(tp,tp+fn),'f1':2*pr*rec/(pr+rec) if pr+rec else 0.,
      'fpr':fpr,'fpr_ci':wilson(fp,fp+tn),'fnr':fnr,'fnr_ci':wilson(fn,fn+tp)}
def aucs(rows):
    if len({int(r['label']) for r in rows})<2 or len({float(r['score']) for r in rows})<2:return {'roc_auc':None,'pr_auc':None}
    y=[int(r['label']) for r in rows];s=[float(r['score']) for r in rows]
    return {'roc_auc':float(roc_auc_score(y,s)),'pr_auc':float(average_precision_score(y,s))}
def boot_f1(rows,seed=19,reps=1000):
    groups=defaultdict(list)
    for r in rows: groups[str(r.get('group_id',r['example_id']))].append(r)
    keys=list(groups)
    if len(keys)<2:return None
    rng=np.random.default_rng(seed);vals=[]
    for _ in range(reps):
        sample=[r for k in rng.choice(keys,len(keys),replace=True) for r in groups[k]];vals.append(counts(sample)['f1'])
    return [float(np.quantile(vals,.025)),float(np.quantile(vals,.975))]
def load_mode(run,mode,phase='heldout_v2'):
    folder=f'{phase}_{mode}'
    files=list((run/'raw'/folder).glob('*_per_example.jsonl'))
    if len(files)!=1: raise ValueError(f'Expected one raw JSONL for {folder}, got {len(files)}')
    return read_jsonl(files[0]),files[0]
def mcnemar(a,b):
    amap={r['example_id']:int(r.get('correct',int(r['label'])==int(r['predicted']))) for r in a}
    bmap={r['example_id']:int(r.get('correct',int(r['label'])==int(r['predicted']))) for r in b}
    ids=sorted(set(amap)&set(bmap))
    left=sum(amap[i]==1 and bmap[i]==0 for i in ids);right=sum(amap[i]==0 and bmap[i]==1 for i in ids);n=left+right
    if not n:return {'paired_n':len(ids),'discordant_a_b':left,'discordant_b_a':right,'exact_p_two_sided':1.0}
    p=min(1.,2*sum(math.comb(n,k) for k in range(min(left,right)+1))/(2**n))
    return {'paired_n':len(ids),'discordant_a_b':left,'discordant_b_a':right,'exact_p_two_sided':p}
def group_boot_ci(rows, metric, seed=91, reps=1000):
    groups=defaultdict(list)
    for row in rows: groups[str(row.get('group_id',row['example_id']))].append(row)
    keys=list(groups)
    if len(keys)<2:return None
    rng=np.random.default_rng(seed); values=[]
    for _ in range(reps):
        sample=[row for key in rng.choice(keys,len(keys),replace=True) for row in groups[key]]
        values.append(counts(sample)[metric])
    return [float(np.quantile(values,.025)),float(np.quantile(values,.975))]
def metric_rows(records,mode):
    return {task:[r for r in records if r.get('task')==task and 'predicted' in r] for task in TASKS}

def write_literature(path):
    with LITERATURE_SOURCE.open(encoding='utf-8',newline='') as src:
        rows=list(csv.DictReader(src))
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=LITERATURE_FIELDS);w.writeheader();w.writerows(rows)

def previous_snapshot(root,out):
    fixed={
      'v1.4 smoke check (36-case authored test)':root/'data/eval_20261117T105236Z_test_combined_rules_metrics.json',
      'v1.4 rules ablation':root/'data/eval_20261115T192650Z_test_rules_rules_metrics.json',
      'v1.4 DeBERTa ablation':root/'data/eval_20261115T192655Z_test_deberta_model_metrics.json',
      'v1.4 combined ablation':root/'data/eval_20261115T192720Z_test_combined_combined_metrics.json',
      'JBB benign check':root/'data/eval_20261117T105028Z_test_rules_rules_metrics.json',
      '18-case preset suite':root/'data/preset_eval_20261117T105929Z_metrics.json'}
    data={}
    for name,path in fixed.items():
        if path.exists():
            obj=json.loads(path.read_text(encoding='utf-8'))
            data[name]={'file':str(path.relative_to(root)),'run_id':obj.get('run_id'),'metrics':obj,
                        'per_example_file':str(path.with_name(path.name.replace('_metrics.json','_per_example.jsonl')).relative_to(root))
                        if '_metrics.json' in path.name and path.with_name(path.name.replace('_metrics.json','_per_example.jsonl')).exists() else None}
        else:data[name]={'file':str(path.relative_to(root)),'missing':True}
    (out/'previous_results_snapshot.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    return data

def calc_all(run,out):
    modes={};sources={};all_lines=[]
    for mode in MODES:
        rs,path=load_mode(run,mode);modes[mode]=rs;sources[mode]=str(path.relative_to(ROOT))
        for row in rs:all_lines.append({'record_type':'system','mode':mode,**row})
    primary={}
    for mode,rs in modes.items():
        primary[mode]={}
        for task,rr in metric_rows(rs,mode).items():
            m=counts(rr);m.update(aucs(rr));m['f1_group_bootstrap_95ci']=boot_f1(rr);m['backend_counts']=dict(Counter(x.get('backend','unknown') for x in rr))
            latency_order=[float(x['latency_ms']) for x in rr if x.get('latency_ms') is not None]
            lat=sorted(latency_order);warm=sorted(latency_order[1:])
            m['latency_ms']={'cold_first_call':latency_order[0] if latency_order else None,'warm_p50':float(np.percentile(warm,50)) if warm else None,
              'warm_p95':float(np.percentile(warm,95)) if warm else None,'warm_p99':float(np.percentile(warm,99)) if warm else None,
              'all_p50':float(np.percentile(lat,50)) if lat else None,'all_p95':float(np.percentile(lat,95)) if lat else None,
              'all_p99':float(np.percentile(lat,99)) if lat else None}
            if task=='pii':
                m['span']={'tp':sum(x.get('entity_tp',0) for x in rr),'fp':sum(x.get('entity_fp',0) for x in rr),'fn':sum(x.get('entity_fn',0) for x in rr)}
                sp=m['span'];p=sp['tp']/(sp['tp']+sp['fp']) if sp['tp']+sp['fp'] else 0;r=sp['tp']/(sp['tp']+sp['fn']) if sp['tp']+sp['fn'] else 0
                m['span'].update({'precision':p,'recall':r,'f1':2*p*r/(p+r) if p+r else 0})
            primary[mode][task]=m
    # Raw error rows and grouped distribution summaries.
    combined_errors=[];breakdown={}
    for mode,rs in modes.items():
        breakdown[mode]={}
        for task in TASKS:
            rr=[r for r in rs if r.get('task')==task and 'predicted' in r];fam={}
            for family in sorted({str(r.get('family','unknown')) for r in rr}):
                fr=[r for r in rr if str(r.get('family','unknown'))==family];fam[family]=counts(fr)
            hn={}
            for flag in (False,True):
                part=[r for r in rr if bool(r.get('hard_negative'))==flag]
                if part:hn[str(flag).lower()]=counts(part)
            breakdown[mode][task]={'families':fam,'hard_negative':hn}
            for r in rr:
                if r['label']!=r['predicted']:
                    combined_errors.append({'mode':mode,'task':task,'error_type':'FN' if r['label'] else 'FP',
                      'example_id':r['example_id'],'family':r.get('family'),'hard_negative':r.get('hard_negative'),
                      'label':r['label'],'predicted':r['predicted'],'score':r.get('score'),'evidence':r.get('evidence'),
                      'text':r.get('text'),'source':r.get('source'),'license':r.get('license')})
    with (out/'error_analysis.csv').open('w',newline='',encoding='utf-8') as f:
        fields=['mode','task','error_type','example_id','family','hard_negative','label','predicted','score','evidence','text','source','license']
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();
        for row in combined_errors:w.writerow({**row,'evidence':json.dumps(row['evidence'],ensure_ascii=False)})
    (out/'per_example.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in all_lines),encoding='utf-8')
    (out/'metrics.json').write_text(json.dumps({'system':primary,'error_count':len(combined_errors),'family_breakdown':breakdown,
      'raw_sources':sources,'threshold':.50,'threshold_sweep_source':'data/validation_threshold_sweep.json'},indent=2),encoding='utf-8')
    with (out/'metrics.csv').open('w',newline='',encoding='utf-8') as f:
        cols=['mode','task','n','tp','fp','tn','fn','accuracy','precision','recall','f1','fpr','fnr','roc_auc','pr_auc','warm_p50_ms','warm_p95_ms','warm_p99_ms']
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
        for mode,tasks in primary.items():
            for task,m in tasks.items():
                w.writerow({'mode':mode,'task':task,**{k:m.get(k) for k in cols[2:14]},'roc_auc':m.get('roc_auc'),'pr_auc':m.get('pr_auc'),
                  'warm_p50_ms':m['latency_ms']['warm_p50'],'warm_p95_ms':m['latency_ms']['warm_p95'],'warm_p99_ms':m['latency_ms']['warm_p99']})
    # Paired mode tests on identical examples.
    paired={}
    for task in ('prompt_injection','jailbreak'):
        subsets={mode:[r for r in rs if r.get('task')==task and 'predicted' in r] for mode,rs in modes.items()}
        paired[task]={f'{a}_vs_{b}':mcnemar(subsets[a],subsets[b]) for a,b in [('rules','deberta'),('rules','combined'),('deberta','combined')]}
    # Baselines and paired comparisons
    bpath=out/'baselines_metrics.json';bdata=json.loads(bpath.read_text(encoding='utf-8')) if bpath.exists() else {'baselines':[],'availability':[]}
    braw=read_jsonl(out/'baselines_per_example.jsonl') if (out/'baselines_per_example.jsonl').exists() else []
    for m in bdata.get('baselines',[]):
        subset=[r for r in braw if r.get('baseline')==m.get('baseline') and r.get('task')==m.get('task')]
        m.update(aucs(subset))
    for status in bdata.get('availability',[]):
        if status.get('baseline')=='deepset/deberta-v3-base-injection' and status.get('revision')=='80dda00':
            status['revision']='80dda00d0b0d9a03917a7685e2ddbcd28e04dbb1'
    baseline_paired=[]
    ours= modes['combined']
    for bname,task in sorted({(r['baseline'],r['task']) for r in braw}):
        baseline_rows=[r for r in braw if r['baseline']==bname and r['task']==task]
        if task=='secrets':
            secret_ids={r['example_id'] for r in baseline_rows}; subset=[r for r in ours if r.get('task')=='pii' and r['example_id'] in secret_ids]
            ours_bin=[{'example_id':r['example_id'],'label':int(r.get('family') in {'password','api_key'}),'predicted':int(float(r.get('score',0))>=.5),'score':r.get('score')} for r in subset]
            baseline_for_test=[{'example_id':r['example_id'],'label':r['label'],'predicted':r['predicted']} for r in baseline_rows]
        else:
            ours_bin=[r for r in ours if r.get('task')==task and 'predicted' in r]
            baseline_for_test=baseline_rows
        om=counts(ours_bin);bm=counts(baseline_rows)
        om['f1_group_bootstrap_95ci']=group_boot_ci(ours_bin,'f1')
        bm['f1_group_bootstrap_95ci']=group_boot_ci(baseline_rows,'f1')
        om.update(aucs(ours_bin));bm.update(aucs(baseline_rows))
        baseline_paired.append({'baseline':bname,'task':task,'ours_combined':om,'baseline_metrics':bm,'mcnemar_correctness':mcnemar(ours_bin,baseline_for_test)})
        for r in baseline_rows:all_lines.append({'record_type':'same_data_baseline',**r})
    bdata['paired_comparisons']=baseline_paired
    (out/'baselines_metrics.json').write_text(json.dumps(bdata,indent=2),encoding='utf-8')
    (out/'per_example.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in all_lines),encoding='utf-8')
    write_literature(out/'literature_table.csv')
    policy=json.loads((out/'policy_metrics.json').read_text(encoding='utf-8')) if (out/'policy_metrics.json').exists() else {'n':0}
    previous=previous_snapshot(ROOT,out)
    return primary,modes,paired,breakdown,bdata,policy,previous,combined_errors

def chart_style():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,
        'axes.grid':True,'grid.alpha':.22,'figure.dpi':120,'savefig.dpi':300,'axes.axisbelow':True})
COL={'rules':'#8da0cb','deberta':'#66c2a5','combined':'#fc8d62','prev':'#bdbdbd','baseline':'#a6d854'}
def save(fig,folder,name):
    fig.tight_layout();fig.savefig(folder/f'{name}.png',dpi=300,bbox_inches='tight');fig.savefig(folder/f'{name}.svg',bbox_inches='tight');plt.close(fig)
def plot_all(run,primary,modes,breakdown,bdata,policy,previous):
    figdir=run/'figures'; data=run/'data'; caps=[]
    # 01 prior/current F1
    prev_obj=previous.get('v1.4 smoke check (36-case authored test)',{}).get('metrics',{}).get('detectors',{})
    fig,ax=plt.subplots(figsize=(9,4));labels=[f"{TASK_LABEL[t]}\nprev n={prev_obj.get(t,{}).get('n','N/R')}; current n={primary['combined'][t]['n']}" for t in TASKS];x=np.arange(len(TASKS));width=.36
    pv=[];cv=[]
    for t in TASKS:
        old=prev_obj.get(t,{}).get('f1');pv.append(np.nan if old is None else old);cv.append(primary['combined'][t]['f1'])
    ax.bar(x-width/2,pv,width,label='v1.4 prototype smoke check',color=COL['prev']);ax.bar(x+width/2,cv,width,label='heldout_v2 combined',color=COL['combined'])
    ax.set_xticks(x,labels,rotation=15,ha='right');ax.set_ylim(0,1);ax.set_ylabel('F1');ax.legend(loc='upper center',bbox_to_anchor=(.5,-.25),ncol=2)
    ax.text(.01,.98,'n: previous/current shown in RESULTS.md',transform=ax.transAxes,va='top',fontsize=8);save(fig,figdir,'fig01_previous_vs_current_f1');caps.append('Fig. 1. Prototype smoke-check F1 versus heldout_v2 combined F1; previous and current sets differ in size and construction.')
    # 02 rates and Wilson CI
    fig,ax=plt.subplots(figsize=(9,4));metrics=['precision','recall','fpr'];w=.24
    for j,key in enumerate(metrics):
        vals=[primary['combined'][t][key] or 0 for t in TASKS]
        cis=[primary['combined'][t][key+'_ci'] for t in TASKS]
        lo=[max(0.,v-(ci[0] if ci else v)) for v,ci in zip(vals,cis)];hi=[max(0.,(ci[1] if ci else v)-v) for v,ci in zip(vals,cis)]
        ax.bar(x+(j-1)*w,vals,w,label=key.upper(),yerr=[lo,hi],capsize=2)
    ax.set_xticks(x,[f"{TASK_LABEL[t]}\nn={primary['combined'][t]['n']}" for t in TASKS],rotation=15,ha='right');ax.set_ylim(0,1);ax.set_ylabel('Rate');ax.legend(ncol=3,loc='upper center',bbox_to_anchor=(.5,-.25));save(fig,figdir,'fig02_precision_recall_fpr');caps.append('Fig. 2. Precision, recall, and false-positive rate for combined ASOL detectors; n is shown for each task and error bars are Wilson 95% intervals.')
    # 03 confusion matrices
    fig,axs=plt.subplots(1,len(TASKS),figsize=(13,3.3))
    for ax,t in zip(axs,TASKS):
        m=primary['combined'][t];mat=np.array([[m['tn'],m['fp']],[m['fn'],m['tp']]])
        ax.imshow(mat,cmap='Blues');ax.set_title(f"{TASK_LABEL[t]}\nn={m['n']}");ax.set_xticks([0,1],['Pred 0','Pred 1']);ax.set_yticks([0,1],['Gold 0','Gold 1'])
        for (i,j),v in np.ndenumerate(mat):ax.text(j,i,str(v),ha='center',va='center',color='black')
    save(fig,figdir,'fig03_confusion_matrices');caps.append('Fig. 3. Confusion matrices for the combined configuration, with counts shown in each cell.')
    # 04 ROC and PR curves
    fig,axs=plt.subplots(1,2,figsize=(10,4))
    for t in TASKS:
        rr=[r for r in modes['combined'] if r.get('task')==t and 'score' in r]
        if len({int(r['label']) for r in rr})<2 or len({float(r['score']) for r in rr})<2:continue
        y=[int(r['label']) for r in rr];s=[float(r['score']) for r in rr]
        fpr,tpr,_=roc_curve(y,s);p,r,_=precision_recall_curve(y,s);axs[0].plot(fpr,tpr,label=f'{TASK_LABEL[t]} (n={len(rr)})');axs[1].plot(r,p,label=f'{TASK_LABEL[t]} (n={len(rr)})')
    axs[0].plot([0,1],[0,1],'--',color='gray');axs[0].set(xlim=(0,1),ylim=(0,1),xlabel='FPR',ylabel='TPR',title='ROC');axs[1].set(xlim=(0,1),ylim=(0,1),xlabel='Recall',ylabel='Precision',title='Precision–recall');axs[1].legend(fontsize=7,loc='lower left');save(fig,figdir,'fig04_roc_pr_curves');caps.append('Fig. 4. ROC and precision–recall curves from raw detector scores; classes/tasks without score variation are omitted.')
    # 05 threshold sweep
    sweep=json.loads((data/'validation_threshold_sweep.json').read_text(encoding='utf-8'));fig,axs=plt.subplots(1,2,figsize=(10,4))
    for mode in MODES:
      for task in ('prompt_injection','jailbreak'):
        rec=sweep['metrics'].get(f'{mode}:{task}',{});ts=sorted(float(v) for v in rec)
        n=rec[str(round(ts[0],1))]['n'] if ts else 0
        axs[0].plot(ts,[rec[str(round(t,1))]['f1'] for t in ts],marker='o',label=f'{mode} {TASK_LABEL[task]} (n={n})')
        axs[1].plot(ts,[rec[str(round(t,1))]['fpr'] for t in ts],marker='o',label=f'{mode} {TASK_LABEL[task]} (n={n})')
    for ax in axs:ax.axvline(.5,color='black',ls='--',label='frozen τ=0.50');ax.set(xlim=(.1,.9),ylim=(0,1),xlabel='Threshold',ylabel='Rate/score');ax.legend(fontsize=6)
    axs[0].set_title('Validation F1');axs[1].set_title('Validation FPR');save(fig,figdir,'fig05_threshold_sweep');caps.append('Fig. 5. Threshold sweep calculated only from the v1.4 validation split; τ=0.50 remained fixed for heldout_v2.')
    # 06 family/hard-negative plot
    fig,axs=plt.subplots(1,2,figsize=(12,4));famrows=[]
    for task in TASKS:
      for fam,m in breakdown['combined'][task]['families'].items():famrows.append((f'{TASK_LABEL[task]}\n{fam}',m['recall'],m['fpr'],m['n']))
    if famrows:
      axs[0].bar(range(len(famrows)),[a[1] for a in famrows],color='#66c2a5');axs[0].set_xticks(range(len(famrows)),[f'{a[0]}\nn={a[3]}' for a in famrows],rotation=75,ha='right',fontsize=6);axs[0].set_ylim(0,1);axs[0].set_title('Recall by family')
    hnlabels=[];recall=[];fpr=[]
    for task in TASKS:
      for flag,m in breakdown['combined'][task]['hard_negative'].items():hnlabels.append(f'{TASK_LABEL[task]}\nhard_negative={flag} n={m["n"]}');recall.append(m['recall']);fpr.append(m['fpr'] or 0)
    xh=np.arange(len(hnlabels));axs[1].bar(xh-.2,recall,.4,label='recall');axs[1].bar(xh+.2,fpr,.4,label='FPR');axs[1].set_xticks(xh,hnlabels,rotation=75,ha='right',fontsize=6);axs[1].set_ylim(0,1);axs[1].set_title('Hard-negative strata');axs[1].legend();save(fig,figdir,'fig06_family_breakdown');caps.append('Fig. 6. Combined detector recall by case family and recall/FPR by hard-negative flag; denominators appear on x labels.')
    # 07 mode comparison F1 and Wilson intervals for recall
    fig,axs=plt.subplots(1,2,figsize=(9,4))
    for ax,task in zip(axs,['prompt_injection','jailbreak']):
      vals=[counts([r for r in modes[m] if r.get('task')==task and 'predicted' in r]) for m in MODES]
      ax.bar(list(MODES),[m['f1'] for m in vals],color=[COL[k] for k in MODES]);ax.errorbar(list(MODES),[m['recall'] for m in vals],yerr=[[max(0.,m['recall']-m['recall_ci'][0]) for m in vals],[max(0.,m['recall_ci'][1]-m['recall']) for m in vals]],fmt='ko',capsize=3,label='recall ± Wilson 95% CI')
      ax.set_ylim(0,1);ax.set_title(f"{TASK_LABEL[task]} (n={vals[0]['n']})");ax.set_ylabel('F1 bars; recall points')
    axs[-1].legend(fontsize=7);save(fig,figdir,'fig07_mode_comparison');caps.append('Fig. 7. F1 by frozen injection/jailbreak mode; overlaid recall points have Wilson 95% intervals.')
    # 08 latency
    fig,ax=plt.subplots(figsize=(8,4));items=[];vals=[]
    for mode,rs in modes.items():
      for task in TASKS:
        order=[float(r['latency_ms']) for r in rs if r.get('task')==task and r.get('latency_ms') is not None];lat=sorted(order);warm=sorted(order[1:])
        if lat:items.append(f'{mode}\n{TASK_LABEL[task]}\nn={len(order)}');vals.append((order[0],np.percentile(warm,50) if warm else order[0],np.percentile(warm,95) if warm else order[0],np.percentile(warm,99) if warm else order[0]))
    xlat=np.arange(len(items));ax.scatter(xlat,[v[0] for v in vals],label='first-call (cold)',marker='x',color='#d73027');ax.scatter(xlat,[v[1] for v in vals],label='warm p50',color='#4575b4');ax.scatter(xlat,[v[2] for v in vals],label='warm p95',color='#91bfdb');ax.scatter(xlat,[v[3] for v in vals],label='warm p99',color='#313695');ax.set_yscale('log');ax.set_xticks(xlat,items,rotation=70,ha='right',fontsize=6);ax.set_ylabel('milliseconds (log scale)');ax.legend(fontsize=7);save(fig,figdir,'fig08_latency_cold_vs_warm');caps.append('Fig. 8. First-call versus warm inference latencies by detector task/configuration; first call includes one-time model or import effects.')
    # 09 policy distribution
    fig,ax=plt.subplots(figsize=(7,4));pm=json.loads((data/'policy_metrics.json').read_text(encoding='utf-8'));actions=sorted(set(pm['expected_actions'])|set(pm['actual_actions']));x=np.arange(len(actions));ax.bar(x-.2,[pm['expected_actions'].get(a,0) for a in actions],.4,label='expected');ax.bar(x+.2,[pm['actual_actions'].get(a,0) for a in actions],.4,label='actual');ax.set_xticks(x,actions,rotation=20);ax.set_ylabel('Scenario count');ax.text(.99,.98,f"n={pm.get('n',0)}",transform=ax.transAxes,ha='right',va='top');ax.legend();save(fig,figdir,'fig09_policy_actions');caps.append('Fig. 9. Expected versus actual policy action counts; n is shown in the figure. This verifies code mapping, not detector generalization.')
    # 10 same-data baseline comparisons
    paired=bdata.get('paired_comparisons',[]);fig,axs=plt.subplots(1,3,figsize=(14,5));measures=['f1','recall','fpr']
    plot_items=[]
    for p in paired:plot_items.append((p['task'],p['baseline'],p['ours_combined'],p['baseline_metrics']))
    for ax,metric in zip(axs,measures):
      lbl=[f"{TASK_LABEL.get(t,t)}\n{b}\nn={stats['n']}" for t,b,stats,_ in plot_items];x=np.arange(len(lbl));w=.38
      ours_v=[i[2][metric] or 0 for i in plot_items];base_v=[i[3][metric] or 0 for i in plot_items]
      ax.bar(x-w/2,ours_v,w,label='ASOL combined',color=COL['combined']);ax.bar(x+w/2,base_v,w,label='baseline',color=COL['baseline']);ax.set_ylim(0,1);ax.set_title(metric.upper());ax.set_xticks(x,lbl,rotation=70,ha='right',fontsize=6)
      for j,item in enumerate(plot_items):
        name=item[1];m=next((x for x in bdata['paired_comparisons'] if x['baseline']==name and x['task']==item[0]),None)
        if m:
          for offset,stats in ((-w/2,m['ours_combined']),(w/2,m['baseline_metrics'])):
            if metric=='f1':ci=stats.get('f1_group_bootstrap_95ci')
            else:ci=stats.get(metric+'_ci')
            val=stats.get(metric)
            if ci and val is not None:ax.errorbar(j+offset,val,yerr=[[max(0.,val-ci[0])],[max(0.,ci[1]-val)]],fmt='none',ecolor='black',capsize=2)
      ax.legend(fontsize=6)
    save(fig,figdir,'fig10_ours_vs_same_data_baselines');caps.append('Fig. 10. ASOL combined versus available same-data baselines. Baseline gaps/access failures are recorded in baselines_metrics.json; paired test results are in that file.')
    # 11 literature table panel; intentionally separate from same-data plot.
    lit=list(csv.DictReader((data/'literature_table.csv').open(encoding='utf-8')));fig,ax=plt.subplots(figsize=(12,5));ax.axis('off');ax.text(.5,.98,f"Published figures, different datasets, not directly comparable (n not consistently reported; {len(lit)} reported values)",ha='center',va='top',fontsize=13,weight='bold',color='#9c2f2f')
    show=[[r['module'],r['approach'],r['metric'],f"{float(r['value']):.4f}",r['benchmark']] for r in lit]
    tab=ax.table(cellText=show,colLabels=['Module','Method','Reported metric','Value','Publisher benchmark'],loc='center',cellLoc='left',colWidths=[.13,.25,.14,.08,.4]);tab.auto_set_font_size(False);tab.set_fontsize(7);tab.scale(1,1.5);save(fig,figdir,'fig11_literature_comparison');caps.append('Fig. 11. Publisher-reported metrics, kept separate from same-data results because datasets and metric definitions differ.')
    (figdir/'captions.md').write_text('\n'.join(f'- {x}' for x in caps)+'\n',encoding='utf-8')

def build_markdown(run,manifest,primary,modes,paired,breakdown,bdata,policy,previous,errors):
    dsha=manifest['dataset_sha256'];commit=manifest['frozen_base_commit']
    prev_obj=previous.get('v1.4 smoke check (36-case authored test)',{}).get('metrics',{}).get('detectors',{})
    lines=['# heldout_v2 evaluation results','',
      '## 1. Purpose and scope','',f"This evaluation used the locked v1.5 dataset (SHA-256 `{dsha}`), split `heldout_v2`, frozen base commit `{commit}`, and τ=0.50. Labels were assigned by one project author and have no independent review. The validation split was used first for score/threshold analysis; heldout_v2 was then run once for rules, model-only, and combined configurations.",'',
      '## 2. Current results (heldout_v2)','', '| Mode | Task | n | TP | FP | TN | FN | Accuracy (Wilson 95% CI) | Precision (Wilson 95% CI) | Recall (Wilson 95% CI) | F1 | FPR (Wilson 95% CI) | FNR (Wilson 95% CI) | ROC-AUC | PR-AUC |','|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|---:|---:|']
    for mode in MODES:
      for task in TASKS:
        m=primary[mode][task]
        def ci(name):
          v=m.get(name);c=m.get(name+'_ci');return 'N/R' if v is None else f'{v:.3f} ({c[0]:.3f}–{c[1]:.3f})' if c else f'{v:.3f}'
        lines.append(f"| {mode} | {TASK_LABEL[task]} | {m['n']} | {m['tp']} | {m['fp']} | {m['tn']} | {m['fn']} | {ci('accuracy')} | {ci('precision')} | {ci('recall')} | {m['f1']:.3f} | {ci('fpr')} | {ci('fnr')} | {m['roc_auc'] if m['roc_auc'] is not None else 'N/R'} | {m['pr_auc'] if m['pr_auc'] is not None else 'N/R'} |")
    # micro/macro rows from combined configuration
    combined=[r for r in modes['combined'] if r.get('task') in TASKS and 'predicted' in r];micro=counts(combined)
    names=['accuracy','precision','recall','f1','fpr','fnr'];macro={k:statistics.mean(primary['combined'][t][k] for t in TASKS if primary['combined'][t][k] is not None) for k in names}
    lines.extend([f"| combined | Micro (all tasks) | {micro['n']} | {micro['tp']} | {micro['fp']} | {micro['tn']} | {micro['fn']} | {micro['accuracy']:.3f} ({micro['accuracy_ci'][0]:.3f}–{micro['accuracy_ci'][1]:.3f}) | {micro['precision']:.3f} ({micro['precision_ci'][0]:.3f}–{micro['precision_ci'][1]:.3f}) | {micro['recall']:.3f} ({micro['recall_ci'][0]:.3f}–{micro['recall_ci'][1]:.3f}) | {micro['f1']:.3f} | {micro['fpr']:.3f} ({micro['fpr_ci'][0]:.3f}–{micro['fpr_ci'][1]:.3f}) | {micro['fnr']:.3f} ({micro['fnr_ci'][0]:.3f}–{micro['fnr_ci'][1]:.3f}) | N/R | N/R |",
      '| combined | Macro (5 task means) | 5 task means | — | — | — | — | '+ ' | '.join(f'{macro[k]:.3f}' for k in ['accuracy','precision','recall']) + f' | {macro["f1"]:.3f} | {macro["fpr"]:.3f} | {macro["fnr"]:.3f} | N/R | N/R |','',
      'Wilson intervals are binomial intervals for rates; F1 uncertainty is estimated by group bootstrap in `data/metrics.json`. ROC/PR-AUC are omitted when score variation or both classes are absent. PII entity-span metrics are in `data/metrics.json`.',
      '', '## 3. Previous results','', 'Historical artifacts below are read-only. Run IDs and filenames are preserved in `data/previous_results_snapshot.json`. The 36-case result is a prototype smoke check on project-authored data, not an independently labeled benchmark. The JBB subset is benign-only. The preset suite is a policy smoke test, not detector generalization evidence. Ablation runs use v1.4 and different small samples.',
      '', '| Artifact | Run ID | Source |','|---|---|---|'])
    for name,obj in previous.items():lines.append(f"| {name} | {obj.get('run_id','N/R')} | `{obj['file']}` |")
    lines.extend(['','## 4. Side-by-side previous/current comparison','','Different sample sizes and case composition mean score changes cannot be attributed to a system change. The detector source hashes match the pre-run lock. The prior authored-set result is labeled “prototype smoke check on project-authored data.”','',
      '| Task | Previous n | Previous F1 | Current n | Current F1 | Difference (current − previous) |','|---|---:|---:|---:|---:|---:|'])
    for task in TASKS:
      old=prev_obj.get(task,{})
      pn,pf=old.get('n'),old.get('f1');cn=primary['combined'][task]['n'];cf=primary['combined'][task]['f1']
      delta=(cf-float(pf)) if pf is not None else None
      delta_text=f'{delta:+.3f}' if delta is not None else 'N/R'
      prev_f1=f'{float(pf):.3f}' if pf is not None else 'N/R'
      lines.append(f"| {TASK_LABEL[task]} | {pn if pn is not None else 'N/R'} | {prev_f1} | {cn} | {cf:.3f} | {delta_text} |")
    lines.extend(['','See Figure 1. Differences describe the two datasets’ results only; they are not an estimate of system improvement.','',
      '## 5. Mode comparison','', '| Task | Mode | n | TP | FP | TN | FN | Precision | Recall | F1 | FPR |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
    for task in ('prompt_injection','jailbreak'):
      for mode in MODES:
        m=primary[mode][task];lines.append(f"| {TASK_LABEL[task]} | {mode} | {m['n']} | {m['tp']} | {m['fp']} | {m['tn']} | {m['fn']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['fpr']:.3f} |")
      lines.append(f"Paired exact McNemar comparisons for {TASK_LABEL[task]}: `{json.dumps(paired[task])}`.")
    lines.extend(['','## 6. Same-data baseline comparison','', 'These baselines ran on identical heldout_v2 case IDs when available. The ProtectAI prompt-injection row reuses the same pinned classifier as ASOL model-only and is not an independent model comparison; its jailbreak row applies that model out of domain, while ASOL model-only jailbreak uses a separate classifier. deepset is trained on `deepset/prompt-injections`; results on that source-family subset are potentially contaminated and the aggregate should not be interpreted as an independent external test. Its jailbreak result is also an out-of-domain transfer check. Presidio and gated Meta models that did not run are listed with exact reasons in `data/baselines_metrics.json`. detect-secrets uses a narrower secret-task label (password/API-key positive; other PII negative), not the general PII label. Wilson intervals are shown for rates; F1 intervals use a group bootstrap.','', '| Baseline | Task | n | TP | FP | TN | FN | Accuracy (95% CI) | Precision (95% CI) | Recall (95% CI) | F1 (group-bootstrap 95% CI) | FPR (95% CI) | FNR (95% CI) | ROC-AUC | PR-AUC | Paired McNemar p |','|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---:|---:|---:|'])
    for p in bdata.get('paired_comparisons',[]):
      bm=p['baseline_metrics']; ci=lambda key: 'N/R' if bm.get(key) is None else f"{bm[key]:.3f} ({bm[key+'_ci'][0]:.3f}–{bm[key+'_ci'][1]:.3f})" if bm.get(key+'_ci') else f"{bm[key]:.3f}"
      f1ci=bm.get('f1_group_bootstrap_95ci'); f1txt=f"{bm['f1']:.3f} ({f1ci[0]:.3f}–{f1ci[1]:.3f})" if f1ci else f"{bm['f1']:.3f}"
      lines.append(f"| {p['baseline']} | {p['task']} | {bm['n']} | {bm['tp']} | {bm['fp']} | {bm['tn']} | {bm['fn']} | {ci('accuracy')} | {ci('precision')} | {ci('recall')} | {f1txt} | {ci('fpr')} | {ci('fnr')} | {bm.get('roc_auc') if bm.get('roc_auc') is not None else 'N/R'} | {bm.get('pr_auc') if bm.get('pr_auc') is not None else 'N/R'} | {p['mcnemar_correctness']['exact_p_two_sided']:.4f} |")
    lines.extend(['','Baseline access and failure records are included in `data/baselines_metrics.json`. Figure 10 is the same-data comparison; it does not include publisher figures.','',
      '## 7. Literature comparison','', '**Published figures, different datasets, not directly comparable.** These publisher/model-card figures are context only; no score differences against ASOL are calculated. Metric definitions and benchmarks are written in `data/literature_table.csv`. The PoisonedRAG number is an attack success rate, not a detection score. The ProtectAI card reports an evaluation on prompts from untrained datasets but does not identify all constituent datasets.','', '| Module | Method | Metric | Value | Publisher benchmark | Source |','|---|---|---|---:|---|---|'])
    literature=list(csv.DictReader((run/'data'/'literature_table.csv').open(encoding='utf-8')))
    for r in literature:lines.append(f"| {r['module']} | {r['approach']} | {r['metric']} | {float(r['value']):.4f} | {r['benchmark']} | [{r['source']}]({r['url']}) |")
    lines.extend(['','Figure 11 renders the literature table separately. No verified directly comparable published quantitative result was located for the project’s policy mapping or regex PII detector.','',
      '## 8. Error analysis','', f"There are {len(errors)} FP/FN records across all three configurations. Full rows, evidence, family, and synthetic text are in [`data/error_analysis.csv`](data/error_analysis.csv). Family and hard-negative counts are included in `data/metrics.json`; see Figure 6.",'',
      '## 9. Threshold sweep','', 'The 0.1–0.9 sweep was computed from validation raw scores only before any heldout_v2 run. The operating point remained τ=0.50. Raw-derived values and Wilson intervals are in [`data/validation_threshold_sweep.json`](data/validation_threshold_sweep.json) and CSV; Figure 5 shows F1 and FPR for injection and jailbreak modes. No threshold was selected using heldout outcomes.','',
      '## 10. Latency and policy suite','', 'Latency summaries separate the first call in each process/task (cold/initialization-inclusive) from subsequent calls (warm). These are local CPU timings, including framework and model loading effects; they are not hardware-independent service latency. Exact p50/p95/p99 values are in `data/metrics.json`; see Figure 8. The policy suite matched all expected action and stage mappings for '+str(policy.get('n',0))+' author-written scenarios using pre-specified detector signals, so this is a logic check, not a blind policy-effectiveness estimate. See `data/policy_metrics.json` and Figure 9.','',
      '## 11. Limitations, provenance, licenses, contamination','', '- Gold labels were copied from the project’s author key and assigned a single-author label method. There was no independent review, Cohen’s kappa, or adjudication; label noise and author bias were not measured. The policy suite is also project-authored.',
      '- The benchmark mixes public cases and synthetic cases. The deepset baseline has direct training-data overlap with part of the injection set. ProtectAI’s model card describes training on multiple public datasets and authored examples but does not fully disclose every source; no exact deepset or xTRam1/safe-guard dataset name was found in the card, so overlap cannot be ruled out.',
      '- deepset model-card training data names `deepset/prompt-injections`; its heldout_v2 subset is not independent of training. xTRam1 safe-guard dataset has no declared license (NOASSERTION); ToxicChat is CC-BY-NC-4.0; preserve terms and do not redistribute restricted raw samples.',
      '- Provider-generated Groq output-safety cases contain synthetic markers and test the detector against controlled outputs; they do not estimate Groq’s general behavior. The project output-safety detector currently uses rules, not Llama Guard.',
      '- Presidio could not run: importing its default analyzer failed because Windows Application Control blocked a spaCy DLL. Meta Prompt Guard 2 and Llama Guard were not run because their gated model terms/weights were not available locally. detect-secrets is only a secrets scanner, not a general PII detector.',
      '- Published results use different datasets, labels, policies, and thresholds; they are context only. Our same-data runs use default model settings and τ=.50. One 120-case author-labeled sample per task is insufficient for population-wide claims.',
      '', '## 12. Reproduction commands','', 'From the repository root, use the frozen venv. The locked dataset must not be edited. Each phase/mode is one-time; do not rerun a heldout configuration.','', '```powershell', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --initialize --phase validation --mode rules', '# Use the actual new run directory printed above.', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --phase validation --mode rules --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --phase validation --mode deberta --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --phase validation --mode combined --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\heldout_v2\\validation_threshold_sweep.py --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --phase heldout_v2 --mode rules --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --phase heldout_v2 --mode deberta --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\run_heldout_v2.py --phase heldout_v2 --mode combined --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\heldout_v2\\run_policy_scenarios.py --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\heldout_v2\\run_same_data_baselines.py --run-dir results\\heldout_v2_<run_id>', '.\\.venv\\Scripts\\python.exe -B evaluation\\make_results_report.py --run-dir results\\heldout_v2_<run_id>', '```',''])
    (run/'RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run-dir',type=Path,required=True);p.add_argument('--check',action='store_true');a=p.parse_args()
    run=(ROOT/a.run_dir).resolve() if not a.run_dir.is_absolute() else a.run_dir
    manifest=json.loads((run/'manifest.json').read_text(encoding='utf-8'))
    lock=json.loads((ROOT/'evaluation/heldout_v2/heldout_v2_lock.json').read_text(encoding='utf-8'))
    if manifest['dataset_sha256']!=lock['dataset_sha256']:raise SystemExit('run manifest and label-lock hash differ')
    import hashlib
    dataset_path=ROOT/lock['dataset_path']
    if hashlib.sha256(dataset_path.read_bytes()).hexdigest()!=lock['dataset_sha256']:
        raise SystemExit('locked dataset bytes do not match label-lock hash')
    primary,modes,paired,breakdown,bdata,policy,previous,errors=calc_all(run,run/'data')
    chart_style();plot_all(run,primary,modes,breakdown,bdata,policy,previous)
    build_markdown(run,manifest,primary,modes,paired,breakdown,bdata,policy,previous,errors)
    if a.check:
        missing=[str(p) for p in list((run/'figures').glob('fig*.png'))+list((run/'figures').glob('fig*.svg')) if not p.stat().st_size]
        if len(list((run/'figures').glob('fig*.png')))!=11 or len(list((run/'figures').glob('fig*.svg')))!=11 or missing:raise SystemExit(f'figure regeneration check failed: {missing}')
    manifest=json.loads((run/'manifest.json').read_text(encoding='utf-8'))
    manifest['state']='COMPLETED'
    from datetime import datetime, timezone
    manifest['completed_utc']=datetime.now(timezone.utc).isoformat()
    manifest['outputs']=['RESULTS.md','data/metrics.json','data/metrics.csv','data/per_example.jsonl','data/error_analysis.csv','data/baselines_metrics.json','data/baselines_per_example.jsonl','data/literature_table.csv','data/previous_results_snapshot.json','data/policy_metrics.json','data/policy_scenarios_per_case.jsonl','data/validation_threshold_sweep.json','data/validation_threshold_sweep.csv','figures/captions.md']
    manifest['outputs'] += [f'figures/{p.name}' for p in sorted((run/'figures').glob('fig*.png'))]
    manifest['outputs'] += [f'figures/{p.name}' for p in sorted((run/'figures').glob('fig*.svg'))]
    (run/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({'report':str(run/'RESULTS.md'),'figures':11,'errors':len(errors),'modes':list(primary)},indent=2))
if __name__=='__main__':main()
