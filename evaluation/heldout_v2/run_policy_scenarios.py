"""Evaluate the frozen RiskEngine/PolicyEngine mapping on pre-authored cases."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

def main():
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--run-dir',type=Path,required=True); args=parser.parse_args()
    run_dir=(ROOT/args.run_dir).resolve() if not args.run_dir.is_absolute() else args.run_dir
    lock=json.loads((ROOT/'evaluation/heldout_v2/heldout_v2_lock.json').read_text(encoding='utf-8'))
    dataset=(ROOT/'data/evaluation_dataset_v1_5_0.jsonl').read_bytes()
    if hashlib.sha256(dataset).hexdigest()!=lock['dataset_sha256']:
        raise SystemExit('dataset SHA mismatch; policy evaluation refused')
    from detectors.base import DetectionResult
    from risk_engine import RiskEngine
    from policy_engine import PolicyEngine
    source=ROOT/'evaluation/heldout_v2/policy_scenarios_v2.jsonl'
    rows=[json.loads(line) for line in source.read_text(encoding='utf-8').splitlines() if line.strip()]
    records=[]
    for row in rows:
        context=row['context']; decision_stage=context['decision_stage']; stage=decision_stage
        if stage=='context_retry': stage='context'
        if stage=='output_retry': stage='output'
        findings=[DetectionResult(detector=x['detector'],stage=stage,score=x['score'],
                                  triggered=x['score']>=0.50,evidence=['pre-specified scenario signal'])
                  for x in context['signals']]
        risk=RiskEngine().assess(findings,0.50)
        decision=PolicyEngine().decide(stage,risk)
        initial_action=decision.action
        # The production flow permits one retry. A repeated unsafe result fails closed.
        final_action=('BLOCK' if decision_stage in {'context_retry','output_retry'} and
                      decision.action in {'RETRIEVE_AGAIN','REGENERATE'} else decision.action)
        actual_stage=None if final_action=='ALLOW' else stage
        expected=row['expected_action']; expected_stage=row.get('expected_stage')
        records.append({
            'example_id':row['example_id'],'family':row['family'],'decision_stage':decision_stage,
            'signals':context['signals'],'risk_score':risk.score,'expected_action':expected,
            'expected_stage':expected_stage,'initial_action':initial_action,'actual_action':final_action,
            'actual_stage':actual_stage,'correct':int(final_action==expected and actual_stage==expected_stage),
            'reason':decision.reason,'label_method':row.get('label_method','single_author_no_independent_review')})
    out=run_dir/'data'/'policy_scenarios_per_case.jsonl'
    out.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    summary={'n':len(records),'correct':sum(r['correct'] for r in records),
             'action_accuracy':sum(r['correct'] for r in records)/len(records) if records else None,
             'expected_actions':{},'actual_actions':{},
             'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
             'threshold':0.50,'note':'Policy mapping evaluation from pre-authored signals; detector quality is evaluated separately.'}
    for field,dest in [('expected_action','expected_actions'),('actual_action','actual_actions')]:
        for value in sorted({r[field] for r in records}): summary[dest][value]=sum(r[field]==value for r in records)
    (run_dir/'data'/'policy_metrics.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
