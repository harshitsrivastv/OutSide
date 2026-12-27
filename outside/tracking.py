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
