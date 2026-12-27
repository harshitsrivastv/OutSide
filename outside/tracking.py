"""Camera-aware multi-object association with local optical flow, team appearance and conservative gaps."""
from pathlib import Path
from collections import defaultdict,Counter
import cv2 as cv, numpy as np, json, math
from scipy.optimize import linear_sum_assignment
from .detect import video_info
from .analytics import dump,load
cv.setNumThreads(2)

def read(path):
    with open(path) as fp:
        for line in fp:yield json.loads(line)
def centre(b):return np.array([(b[0]+b[2])/2.,(b[1]+b[3])/2.])
def foot(b):return np.array([(b[0]+b[2])/2.,b[3]])
def grass(rgb):
    b,g,r=cv.split(rgb)
    return (g.astype(float)>1.06*r)&(g.astype(float)>1.04*b)&(g>45)
def torso(f,b):
    x,y,r,d=map(round,b[:4]);h=d-y;w=r-x
    region=f[y+int(.17*h):y+int(.56*h),x+int(.23*w):r-int(.23*w)]
    if region.size==0:return None
    px=region[~grass(region)]
    if len(px)<5:px=region.reshape(-1,3)
    return np.median(px,axis=0)
def cluster(samples):
    # Deterministic two-medoid refinement. Order by apparent luminance, lighter kit first.
    a=np.array(samples,dtype=float)
    if len(a)<2:return np.array([[220.,220,220],[40,40,40]])
    m=np.array([np.percentile(a,85,axis=0),np.percentile(a,15,axis=0)])
    for _ in range(15):
        idx=np.linalg.norm(a[:,None]-m,axis=2).argmin(axis=1)
        for k in range(2):
            if (idx==k).sum():m[k]=np.median(a[idx==k],axis=0)
    return np.array(sorted(m,key=lambda x:-x.mean()))

def motion(prev,gray,active):
    # Track textured turf and players in a half-size view. Residual motion is learned per track.
    if prev is None:return np.zeros(2),{},False
    pts=cv.goodFeaturesToTrack(prev,260,.008,10)
    if pts is None:return np.zeros(2),{},True
    ids=list(active)
    a=np.array([centre(active[i]['box'])*.5 for i in ids],np.float32).reshape(-1,1,2)
    src=np.concatenate([pts,a])
    target,ok,err=cv.calcOpticalFlowPyrLK(prev,gray,src,None,winSize=(25,25),maxLevel=4)
    good=(ok[:,0]>0)&(err[:,0]<26)
    delta=2*(target-src).reshape(-1,2)
    bg=delta[:len(pts)][good[:len(pts)]]
    cut=len(bg)<max(5,.1*len(pts)) and np.mean(cv.absdiff(prev,gray))>24
    motion=np.median(bg,axis=0) if len(bg) else np.zeros(2)
    local={idx:delta[j] for j,idx in enumerate(ids,len(pts)) if good[j] and np.linalg.norm(delta[j]-motion)<110}
    return motion,local,cut

def features(source,records,meta,options):
    cap=cv.VideoCapture(str(source));last=None;feats=[];colors=[]
    w,h=meta['width'],meta['height']
    for i in range(meta['frames']):
        if not cap.grab():break
        if i not in records:continue
        ok,frame=cap.retrieve()
        if not ok:raise ValueError('Incomplete video')
        down=cv.resize(frame,(max(1,w//2),max(1,h//2)))
        view=grass(down).mean()
        blocked=any(a<=i<b for a,b in options.get('no_wide',[]))
        players=[]
        for b in records[i]:
            x,y,r,d,conf,kind=b
            height=d-y
            if kind==0 or conf<.21 or height<h*.022 or height>h*.39 or (r-x)<4:continue
            if view<.22 or blocked:continue
            if d>h*.996 and height<h*.055:continue
            col=torso(frame,b)
            if col is None:continue
            region=down[int((y+height*.45)/2):int(min(h,d+.21*height)/2),max(0,int((x-height*.32)/2)):int((r+height*.32)/2)]
            if not region.size or grass(region).mean()<.12:continue
            if kind==2 and conf>.65:colors.append(col)
            players.append((b,col))
        feats.append((i,players,view))
    cap.release()
    return feats,cluster(colors)

def associate(source,records,meta,options):
    feats,palette=features(source,records,meta,options)
    print('Kit colours BGR',palette.round().tolist(),flush=True)
    active={};seq=0;hist=defaultdict(list);tags=defaultdict(list);last=None;cuts=[]
    cap=cv.VideoCapture(str(source));counter=0
    for frame,det,view in feats:
        while counter<=frame:
            if not cap.grab():raise ValueError('Incomplete video during optical flow')
            counter+=1
        ok,pixels=cap.retrieve()
        if not ok:raise ValueError('Frame decode failed')
        gray=cv.cvtColor(cv.resize(pixels,(meta['width']//2,meta['height']//2)),cv.COLOR_BGR2GRAY)
        drift,flows,cut=motion(last,gray,active)
        if cut or not det:
            if active:cuts.append(frame)
            active={}
        last=gray
        for p in active.values():p['lag']+=1
        current=[]
        for b,color in det:
            x,y,r,d,score,kind=b
            dist=np.linalg.norm(palette-color,axis=1)
            team='AB'[np.argmin(dist)] if kind==2 else ('R' if kind==3 else 'K')
            if abs(dist[0]-dist[1])<20 and kind==2:team='U'
            current.append((b,color,team))
        ids=list(active);cost=np.full((len(ids),len(current)),999.)
        for j,t in enumerate(ids):
            p=active[t];old=p['box'];ht=max(22,old[3]-old[1]);ref=centre(old)
            step=drift+p['vel']
            delta=flows.get(t,step)
            pred=ref+.75*delta+.25*step
            for k,(b,col,team) in enumerate(current):
                dc=centre(b)-pred
                ds=np.hypot(dc[0],dc[1]*1.25)/ht
                dh=abs(math.log((b[3]-b[1])/ht))
                if ds>min(1.4,.67+.17*p['lag']) or dh>.72:continue
                clash=.95 if p['team']!=team and 'U' not in (team,p['team']) else 0
                cost[j,k]=ds+.45*dh+min(.45,np.linalg.norm(col-p['color'])/440)+clash
        matches={k:ids[j] for j,k in zip(*linear_sum_assignment(cost)) if cost[j,k]<1.02}
        used=set()
        for k,(b,col,team) in enumerate(current):
            x,y,r,d,score,kind=b
            if k in matches:
                t=matches[k];p=active[t]
                v=.58*p['vel']+.42*(centre(b)-centre(p['box'])-drift)
                col=.72*p['color']+.28*col
                if team=='U':team=p['team']
            else:
                if score<.41:continue
                seq+=1;t=seq;v=np.zeros(2)
            active[t]=dict(box=b,team=team,color=col,vel=v,lag=0)
            hist[t].append([frame,*b[:5]])
            tags[t].append(team);used.add(t)
        for t in list(active):
            if t in used:continue
            if active[t]['lag']>=4:del active[t];continue
            p=active[t];disp=drift+p['vel'];p['box']=(np.array(p['box'][:4])+np.tile(disp,2)).tolist()
    cap.release()
    tracks=[];ct=Counter()
    for track,r in hist.items():
        if len(r)<3:continue
        team=Counter(tags[track]).most_common(1)[0][0]
        ct[team]+=1;tid=f'{team}{ct[team]:02d}'
        tracks.append(dict(id=tid,team=team,samples=r))
    return tracks,cuts,palette.tolist()
def expand(tracks,meta):
    byframe=defaultdict(list)
    for tr in tracks:
        r=np.array(tr['samples'],float)
        if not len(r):continue
        times=r[:,0].astype(int)
        # Suppress single-frame box jitter without smoothing across a long occlusion.
        points=r[:,1:5].copy()
        if len(r)>2:
            stable=((times[2:]-times[:-2])<=meta['fps']*.28)
            points[1:-1][stable]=(.2*points[:-2]+.6*points[1:-1]+.2*points[2:])[stable]
        for k,i in enumerate(times):
            end=(times[k+1] if k+1<len(times) and times[k+1]-i<=max(3,meta['fps']*.4) else i+1)
            for j in range(i,end):
                u=(j-i)/(end-i)
                b=points[k]*(1-u)+u*points[min(k+1,len(r)-1)]
                byframe[j].append((tr['id'],tr['team'],b,r[k,5],j!=i))
    return byframe

def ball_path(raw,secondary,meta,blocked):
    pool=defaultdict(list)
    for data,weight in [(raw,1.),(secondary,.9)]:
        for i,boxes in data.items():
            if any(a<=i<b for a,b in blocked):continue
            for b in boxes:
                x,y,r,d,c,cls=b;w=meta['width'];h=meta['height']
                if cls or c<.12 or d-y>h*.043 or r-x>w*.024 or y<h*.08:continue
                pool[i].append([i,(x+r)/2,(y+d)/2,c*weight])
    # Support from other frames suppresses one-off stadium and field markings.
    best=[];fps=meta['fps'];scale=meta['width']/1920
    for i in sorted(pool):
        quality=[]
        for frame,x,y,c in pool[i]:
            votes=[]
            for j in range(max(i-7,0),i+8):
                if j==i or not pool.get(j):continue
                diff=max(1,abs(i-j))
                votes.append(max(s*math.exp(-.5*((a-x)**2+(b-y)**2)/(scale*(12+16*diff))**2) for _,a,b,s in pool[j]))
            val=c+.60*sum(sorted(votes,reverse=True)[:4])
            if votes and max(votes)>.12 and val>.58:quality.append((val,[i,x,y,c]))
        if quality:best.append(max(quality)[1])
    return [[i,round(x,2),round(y,2),round(c,4)] for i,x,y,c in best]
def interpolate_ball(samples,meta):
    result={}
    for k,(i,x,y,conf) in enumerate(samples):
        result[i]=[x,y,conf,False]
        if k==0:continue
        n,a,b,s=samples[k-1]
        if i-n>meta['fps']*.21 or np.hypot(x-a,y-b)>(i-n)*meta['width']*.025:continue
        for j in range(n+1,i):
            u=(j-n)/(i-n)
            result[j]=[round(a+u*(x-a),2),round(b+u*(y-b),2),min(conf,s),True]
    return result

def build(source,folder,options=None,reuse=False):
    path=Path(folder); meta=video_info(source); options=options or {}
    primary={r['f']:r['boxes'] for r in read(path/'player.jsonl')}
    secondary={r['f']:r['boxes'] for r in read(path/'ball.jsonl')} if (path/'ball.jsonl').exists() else {}
    if reuse and (path/'tracks-raw.json').exists():raw=load(path/'tracks-raw.json')
    else:
        tracks,cuts,palette=associate(source,primary,meta,options)
        raw=dict(meta=meta,tracks=tracks,cuts=cuts,palette=palette)
        dump(path/'tracks-raw.json',raw)
    ball=ball_path(primary,secondary,meta,options.get('no_wide',[]))
    result=dict(**raw,ball=ball)
    dump(path/'tracks.json',result)
    print(len(raw['tracks']),'tracks;',len(ball),'ball detections;',len(interpolate_ball(ball,meta)),'frames with ball',flush=True)
    return result
