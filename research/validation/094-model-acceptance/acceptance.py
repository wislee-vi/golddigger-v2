"""Separate research evaluator; cannot grant independent human/organizational release acceptance."""
import json,math,hashlib,sys
from pathlib import Path
from collections import Counter
CLASSES={'ML01':{'down','range','up'},'ML02':{'no','yes'},'ML03':{0,1},'ML04':{0,1}}
def wilson(k,n):
 if not n:return None
 z=1.959963984540054;p=k/n;den=1+z*z/n;mid=(p+z*z/(2*n))/den;d=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den;return [max(0,mid-d),min(1,mid+d)]
def audit(k,m,dates):
 classes=CLASSES[k];c=m['challenger'];b=m['baseline'];a=c['predictions'];bb=b['predictions'];n=len(dates)
 if n<1 or any([x['day'] for x in rows]!=dates for rows in (a,bb)) or [x['label'] for x in a]!=[x['label'] for x in bb]:raise ValueError('unaligned evaluation')
 tr=m['class_counts']['train'];maj=min(tr,key=lambda y:(-tr[y],y));maj=int(maj) if k in ('ML03','ML04') else maj
 def score(rows,reported):
  accepted=correct=0;ps=[]
  for x in rows:
   y=x['label'];p=x['prediction'];pr=x['probability']
   if y not in classes or p is not None and p not in classes:raise ValueError('label domain')
   if p is not None:accepted+=1;correct+=int(p==y)
   if pr is not None:
    if type(pr) not in (int,float) or not math.isfinite(pr) or not 0<=pr<=1 or y not in (0,1):raise ValueError('probability domain')
    ps.append((pr-y)**2)
  if (reported['n'],reported['accepted'],reported['correct_accepted'])!=(n,accepted,correct):raise ValueError('reported counts mismatch')
  v=sum(ps)/len(ps) if ps else None
  if v!=reported['brier']:raise ValueError('reported brier mismatch')
  return {'accepted':accepted,'correct':correct,'coverage':accepted/n,'accepted_accuracy':correct/accepted if accepted else None,'accuracy_ci95':wilson(correct,accepted),'correct_per_opportunity':correct/n,'brier':v,'majority_accuracy_on_same_accepted_rows':sum(x['label']==maj for x in rows if x['prediction'] is not None)/accepted if accepted else None}
 ac=score(a,c);bc=score(bb,b);counts=Counter(x['label'] for x in a)
 if {str(x):y for x,y in counts.items()}!=m['class_counts']['evaluation']:raise ValueError('class count mismatch')
 reasons=[]
 if set(counts)!=classes:reasons.append('evaluation_missing_classes')
 if set(m['class_counts']['calibration'])!={str(x) for x in classes}:reasons.append('calibration_missing_classes')
 if not ac['accepted']:reasons.append('no_accepted_predictions')
 if ac['accepted'] and ac['accepted_accuracy']<=ac['majority_accuracy_on_same_accepted_rows']:reasons.append('no_improvement_over_training_majority_on_accepted_rows')
 reasons+=['no_independent_prospective_holdout','independent_reviewer_not_signed']
 return {'challenger':ac,'baseline':bc,'training_majority':maj,'majority_accuracy_all':counts[maj]/n,'evaluation_class_counts':dict(counts),'paired_accepted':sum(x['prediction'] is not None and y['prediction'] is not None for x,y in zip(a,bb)),'blockers':reasons,'production_acceptance':'BLOCKED','research_disposition':'RETAIN_RESEARCH_ONLY'}
def review(x):
 if x['scope']!='retrospective_underlying_only' or x['independent_holdout'] is not False or x['execution_authority'] is not False or x['promotion'] is not False:raise ValueError('evidence scope')
 s=x['splits'];tr,ca,ev=(s[k] for k in ('train','calibration','development_evaluation'))
 if any(not a or sorted(set(a))!=a for a in (tr,ca,ev)) or not max(tr)<min(ca)<=max(ca)<min(ev)<=max(ev)<'2026-11-25':raise ValueError('split chronology')
 if set(x['models'])!=set(CLASSES):raise ValueError('model inventory')
 return {'models':{k:audit(k,m,ev) for k,m in x['models'].items()},'other_models':{k:'BLOCKED: '+v for k,v in x['blocked'].items()},'independent_holdout':False,'independent_reviewer_signed':False,'production_certified':False,'model_promotion':False,'thresholds':'descriptive baseline checks only; no new trading or release thresholds'}
if __name__=='__main__':
 p=Path(sys.argv[1]);raw=p.read_bytes();r=review(json.loads(raw));r['input_sha256']=hashlib.sha256(raw).hexdigest();print(json.dumps(r,sort_keys=True,allow_nan=False))
