"""Estimate camera projection per sampled frame, with a separate cross-validation gate."""
from .tracking import *

def landmarks():
    delta=(9.15**2-5.5**2)**.5
    left=[(0,y) for y in [0,13.84,24.84,43.16,54.16,68]]+[(5.5,24.84),(5.5,43.16),(11,34)]+[(16.5,y) for y in [13.84,34-delta,34+delta,54.16]]
    right=[(105-x,68-y) for x,y in left[::-1]]
    return np.array(left+[(52.5,y) for y in [0,24.85,43.15,68]]+right+[(43.35,34),(61.65,34)],float)
def project(h,pts):
    pts=np.array(pts,float)
    xy=np.c_[pts,np.ones(len(pts))]@h.T
    if np.min(abs(xy[:,2]))<1e-8:return None
    return xy[:,:2]/xy[:,2:]
def solve(k,w,h):
    if len(k)!=32:return
    k=np.array(k,float)
    use=(k[:,2]>=.55)&(k[:,0]>3)&(k[:,0]<w-3)&(k[:,1]>3)&(k[:,1]<h-3)
    src=k[use,:2];dest=landmarks()[use]
    if len(src)<6:return
    H,good=cv.findHomography(src,dest,cv.RANSAC,1.15)
    if H is None or good.sum()<max(6,len(src)*.72):return
    a=src[good.ravel()>0];b=dest[good.ravel()>0]
    hull=cv.convexHull(a.astype('float32'))
    if cv.contourArea(hull)<.024*w*h or np.ptp(b[:,0])<13 or np.ptp(b[:,1])<15:return
    errors=[]
    for i,p in enumerate(a):
        m=cv.findHomography(np.delete(a,i,0),np.delete(b,i,0),0)[0]
        pred=project(m,[p]) if m is not None else None
        if pred is not None:errors.append(np.linalg.norm(pred[0]-b[i]))
    if len(errors)!=len(a) or np.median(errors)>1.4 or np.percentile(errors,80)>3.2:return
    return H,hull,round(float(np.median(errors)),3),len(a)

def calibrations(records,m):
    w,h=m['width'],m['height']
    cal=[]
    for raw in records:
        i=raw['f'];sol=solve(raw['k'],w,h)
        if sol is None:continue
        H,hull,err,n=sol
        cal.append(dict(frame=i,s=round(i/m['fps'],3),inliers=n,median_loo_m=err,h=H.tolist(),hull=hull[:,0].tolist()))
    return cal
