"""Auditable, clip-specific corrections. Review instructions are data, never executable."""
from pathlib import Path
from collections import defaultdict
import math
import hashlib

def file_hash(path):
    with open(path,'rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

def apply(raw,edits):
    meta=raw['meta']
    allowed=lambda i: not any(a<=i<b for a,b in edits.get('exclude',[]))
    by_id=defaultdict(dict);teams={};lineage=defaultdict(list)
    for tr in raw['tracks']:
        tid=tr['id']
        if tid in edits.get('omit',[]) or tr['team']=='R':continue
        name=edits.get('join',{}).get(tid,tid)
        team=edits.get('teams',{}).get(name,tr['team'])
        teams[name]=team
        for row in tr['samples']:
            i=row[0]
            if not allowed(i):continue
            if i not in by_id[name] or by_id[name][i][-1]<row[-1]:by_id[name][i]=row
        if by_id[name]:lineage[name].append(tid)
    # Retain the stronger track on near-identical duplicate proposals. Never merge by proximity alone.
    grouped=defaultdict(list)
    for name,samples in by_id.items():
        for i,z in samples.items():grouped[i].append((name,z))
    for i,rows in grouped.items():
        keep=[]
        for tid,r in sorted(rows,key=lambda x:x[1][-1]+min(.24,len(by_id[x[0]])*.007),reverse=True):
            _,x,y,u,v,c=r
            area=max(1,(u-x)*(v-y));drop=False
            for other,(_,a,b,e,d,_) in keep:
                overlap=max(0,min(u,e)-max(a,x))*max(0,min(v,d)-max(y,b))
                if overlap/min(area,max(1,(e-a)*(d-b)))>(.68 if teams[tid]==teams[other] else .90):
                    drop=True;break
            if drop:del by_id[tid][i]
            else:keep.append((tid,r))
    extra=edits.get('boxes',{})
    for tid,seq in extra.items():
        for f,x,y,u,v in seq:by_id[tid][f]=[f,2*x,2*y,2*u,2*v,1.]
        teams[tid]=edits.get('teams',{}).get(tid,tid[0])
    reviewed=[dict(id=name,team=teams[name],samples=sorted(seq.values()),source_ids=lineage[name],
                   label=edits.get('labels',{}).get(name,name)) for name,seq in by_id.items() if len(seq)>=3]
    ball={row[0]:row for row in raw['ball'] if allowed(row[0]) and not any(a<=row[0]<b for a,b in edits.get('hide_ball',[]))}
    manual=edits.get('ball',[])
    for f,x,y in manual:ball[f]=[f,x*2,y*2,1.]
    # Reject a discontinuity when two reliable neighbours agree and the centre sample jumps.
    seq=sorted(ball.values())
    for j in range(1,len(seq)-1):
        f,x,y,c=seq[j];i,a,b,_=seq[j-1];k,u,v,_=seq[j+1]
        if c==1 or k-i>9:continue
        z=(f-i)/(k-i)
        if math.hypot(x-a-z*(u-a),y-b-z*(v-b))>meta['width']*.026:ball.pop(f,None)
    return dict(meta=meta,tracks=reviewed,ball=sorted(ball.values()),cuts=edits.get('cuts',raw['cuts']),palette=raw['palette'],
                edit_record=edits,manual_ball_frames=[r[0] for r in manual])
