"""Read-only dependency-aware planning; never launches jobs or certifies releases."""
def ready(tasks,limit=2):
    if not 1<=limit<=4: raise ValueError('worker bound')
    ids={t['id']:t for t in tasks}
    if len(ids)!=len(tasks): raise ValueError('duplicate task')
    eligible=[]
    for t in tasks:
        if t['state']!='queued': continue
        if all(d in ids and ids[d]['state']=='accepted' for d in t['deps']): eligible.append(t)
    slots=max(0,limit-sum(t['state']=='running' for t in tasks))
    return [t['id'] for t in sorted(eligible,key=lambda t:(t['priority'],t['id']))[:slots]]
