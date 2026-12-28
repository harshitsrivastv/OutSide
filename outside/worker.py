"""No network or third party imports. This runs inside each restored Virtax machine."""
import zipfile, tempfile, os, math, json, time, traceback, statistics
from collections import defaultdict,Counter
from pathlib import Path
from .analytics import stats, table, dump, load, shape, med
from .review import apply,file_hash

def timeline(tr):
    m=tr['meta'];fps=m['fps'];cuts=set(tr['cuts'])
    balls={};frames=defaultdict(list);tracks=[]
    def bridge(i,j):return not any(i<c<=j for c in cuts)
    for k,(i,x,y,conf) in enumerate(tr['ball']):
        method='review' if i in tr['manual_ball_frames'] else 'model'
        balls[i]=[x,y,conf,False,method]
        if k:
            n,a,b,s=tr['ball'][k-1]
            if i-n>fps*.21 or math.hypot(x-a,y-b)>(i-n)*m['width']*.025 or not bridge(n,i):continue
            for j in range(n+1,i):
                u=(j-n)/(i-n)
                balls[j]=[round(a+u*(x-a),2),round(b+u*(y-b),2),min(conf,s),True,'interpolation']
    for t in tr['tracks']:
        seq=t['samples'];points=[]
        for k,(i,*r) in enumerate(seq):
            if 0<k<len(seq)-1 and seq[k+1][0]-seq[k-1][0]<=fps*.28 and bridge(seq[k-1][0],seq[k+1][0]):
                points.append([.2*a+.6*b+.2*c for a,b,c in zip(seq[k-1][1:5],r[:4],seq[k+1][1:5])])
            else:points.append(r[:4])
        n=0
        for k,(i,*r) in enumerate(seq):
            stop=seq[k+1][0] if k+1<len(seq) else i+1
            if stop-i>max(3,fps*.4) or not bridge(i,stop):stop=i+1
            for j in range(i,stop):
                u=(j-i)/(stop-i)
                box=[round(a+u*(b-a),2) for a,b in zip(points[k],points[min(k+1,len(points)-1)])]
                frames[j].append((t['id'],t['team'],box,r[-1],j!=i));n+=1
        tracks.append(dict(track=t['id'],label=t['label'],team=t['team'],first=seq[0][0],last=seq[-1][0],
                           frames=n,samples=len(seq),visible_s=round(n/fps,2)))
    return frames,balls,tracks
