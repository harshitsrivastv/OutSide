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
def on_field(P,H,hull,margin):
    x,y=P
    for (a,b),(c,d) in zip(hull,hull[1:]+hull[:1]):
        if (c-a)*(y-b)-(d-b)*(x-a)<-margin*math.hypot(c-a,d-b):return
    x,y,z=[r[0]*x+r[1]*y+r[2] for r in H]
    if abs(z)<1e-8:return
    if 0<=x/z<=105 and 0<=y/z<=68:return round(x/z,2),round(y/z,2)

def compute(data,out):
    tr=apply(data['raw'],data['edits']);tr['sha256']=data['sha256']
    frames,balls,tracks=timeline(tr)
    m=tr['meta'];h=m['height'];w=m['width'];fps=m['fps']
    field=[];fits=[];footprints=[];suggestions=[];near=[]
    for cal in data['fits']:
        i=cal['frame'];s=cal['s']
        if not frames.get(i) or any(a<=i<b for a,b in data['edits'].get('exclude',[])):continue
        fits.append(cal);sides=defaultdict(list)
        for tid,team,(x,y,r,b),c,it in frames[i]:
            if b>=h*.995:continue
            loc=on_field(((x+r)/2,b),cal['h'],cal['hull'],.11*w)
            if loc is None:continue
            if team in ('A','B'):sides[team].append(loc)
            field.append(dict(frame=i,s=s,track=tid,team=team,x_m=loc[0],y_m=loc[1],interpolated=it))
        for side,pts in sides.items():
            if not 3<=len(pts)<=10:continue
            xx,yy=zip(*pts)
            r=dict(frame=i,s=s,team=side,seen=len(pts),span_x=round(max(xx)-min(xx),2),span_y=round(max(yy)-min(yy),2))
            if data.get('attack_right'):
                r['shape']=shape(pts if side==data['attack_right'] else [(105-x,68-y) for x,y in pts])
            footprints.append(r)
    for i,(a,b,*_) in sorted(balls.items()):
        candidates=sorted((math.hypot(a-(l+r)/2,b-d)/max(1,d-y),tid,side) for tid,side,(l,y,r,d),c,it in frames.get(i,[]) if side in 'AB')
        if not candidates or candidates[0][0]>.48 or len(candidates)>1 and candidates[1][0]-candidates[0][0]<.15:continue
        dist,tid,side=candidates[0]
        if near and near[-1]['track']==tid and i-near[-1]['end']<=max(1,fps*.17) and not any(near[-1]['end']<c<=i for c in tr['cuts']):
            near[-1].update(end=i,x2=a,y2=b,count=near[-1]['count']+1)
        else:near.append(dict(start=i,end=i,track=tid,team=side,x1=a,y1=b,x2=a,y2=b,count=1))
    near=[r for r in near if r['count']>=max(2,round(fps*.12))]
    for l,r in zip(near,near[1:]):
        n=l['end'];k=r['start']
        if l['track']==r['track'] or k-n>fps*2.5 or any(n<c<=k for c in tr['cuts']):continue
        if sum(i in balls for i in range(n,k+1))<.7*(k-n+1):continue
        suggestions.append(dict(start_s=round(n/fps,3),end_s=round(k/fps,3),origin=l['track'],target=r['track'],
            review='possible pass' if l['team']==r['team'] else 'possible turnover',
            start_x_px=l['x2'],start_y_px=l['y2'],end_x_px=r['x1'],end_y_px=r['y1']))
    summary=dict(**m,tracks=len(tracks),player_frames=len(frames),ball_frames=len(balls),
        ball_sources=dict(Counter(b[4] for b in balls.values())),calibrated=len(fits),attempts=data['pitch_samples'],
        median_loo_m=med(r['median_loo_m'] for r in fits),positions=len(field),reviewed=bool(data['edits']),
        candidates=len(suggestions),input_sha256=tr['sha256'],cache=data.get('cache',False))
    dump(out/'tracking.json',tr);dump(out/'vision.json',summary);dump(out/'calibration.json',fits)
    dump(out/'visible-shape.json',footprints)
    for key,rows in [('field',field),('tracks',tracks),('proximity',near),('review-queue',suggestions)]:
        if rows:table(out/(key+'.csv'),rows)
    if balls:table(out/'ball.csv',[dict(frame=i,s=round(i/fps,3),x_px=x,y_px=y,confidence=None if typ!='model' else c,source=typ) for i,(x,y,c,_,typ) in sorted(balls.items())])
    return dict(vision=summary,tracks=tracks,field=field,candidates=suggestions,footprints=footprints)
def process(source,target):
    with tempfile.TemporaryDirectory() as td:
        base=Path(td);out=base/'tables';out.mkdir()
        with zipfile.ZipFile(source) as z:
            data=json.loads(z.read('input.json'))
            for key in ('events','three-sixty','lineups'):
                if key+'.json' in z.namelist():(base/(key+'.json')).write_bytes(z.read(key+'.json'))
        result=compute(data,out)
        if data.get('events'):
            result['match']=stats(base,out,**data['events'])
        result['receipt']=dict(input=file_hash(source),files={p.name:file_hash(p) for p in out.iterdir()})
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
            z.writestr('result.json',json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')))
            for path in sorted(out.iterdir()):z.write(path,'data/'+path.name)
def serve():
    base=Path('/tmp/outside');base.mkdir(exist_ok=True)
    (base/'ready').write_text('outside-v1')
    while not (base/'run').exists():time.sleep(.08)
    try:
        process(base/'request.zip',base/'answer.zip')
        (base/'done').write_text(file_hash(base/'answer.zip'))
    except Exception:
        (base/'failed').write_text(traceback.format_exc()[-2000:])
    while True:time.sleep(15)
if __name__=='__main__':
    import sys
    if len(sys.argv)==1:serve()
    else:process(*sys.argv[1:])
