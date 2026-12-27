"""StatsBomb event/360 adapter, with period-aware match clock and independently auditable tables."""
import csv, json, math, itertools, statistics, collections
from pathlib import Path

PITCH=(105.,68.)
DEAD={'Throw-in','Corner','Free Kick','Kick Off','Goal Kick'}
LIVE={'Pass','Shot','Carry','Dribble','Ball Recovery','Interception','Miscontrol','Dispossessed','Ball Receipt*'}
TOUCH={'Pass','Shot','Dribble','Ball Recovery','Interception','Miscontrol','Dispossessed','Ball Receipt*','Clearance'}
BREAK={'Foul Committed','Foul Won','Half End','Injury Stoppage','Offside','Referee Ball-Drop'}
def load(f):
    return json.loads(Path(f).read_text())
def dump(f,data):
    Path(f).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False))
def table(f,rows,columns=None):
    with open(f,'w',encoding='utf-8',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=columns or list(rows[0]),extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)
def tm(e):
    h,m,s=e['timestamp'].split(':')
    return round(int(h)*3600+60*int(m)+float(s)+[0,0,45,90,105,120][e['period']]*60,3)
def clock(t):
    return f'{int(t//60):02}:{int(t%60):02}'
def med(values):
    a=[x for x in values if x is not None]
    return round(statistics.median(a),2) if a else None
def avg(values):
    a=[x for x in values if x is not None]
    return round(sum(a)/len(a),2) if a else None
def ratio(a,b):
    return round(a/b,2) if b else None
def xy(loc,flip=False):
    if not loc:return None,None
    x,y=loc[:2]
    if flip:x,y=120-x,80-y
    return round(x*105/120,4),round(y*68/80,4)
def cut_lines(points):
    """Constrained minimum within-band squared error along the attack axis."""
    p=sorted(points)
    if len(p)<7:return None
    n=len(p);s=[0.];ss=[0.]
    for x,y in p:s.append(s[-1]+x);ss.append(ss[-1]+x*x)
    def loss(a,b):return ss[b]-ss[a]-(s[b]-s[a])**2/(b-a)
    choices=[(loss(0,i)+loss(i,j)+loss(j,n),i,j) for i in range(2,min(n-2,6)) for j in range(i+2,min(n,i+6)) if n-j<=4]
    if not choices:return None
    _,i,j=min(choices)
    lines=[p[:i],p[i:j],p[j:]]
    means=[sum(x for x,y in g)/len(g) for g in lines]
    if min(means[1]-means[0],means[2]-means[1])<3:return None
    return lines
def shape(points):
    groups=cut_lines(points)
    if groups is None:return None
    x,y=zip(*points);g=[statistics.mean(a for a,b in line) for line in groups]
    depth=max(x)-min(x);width=max(y)-min(y)
    return dict(seen=len(points),back_m=round(g[0],2),back_mid_m=round(g[1]-g[0],2),
                mid_front_m=round(g[2]-g[1],2),width_m=round(width,2),length_m=round(depth,2),
                envelope_m2=round(width*depth,2),bands='-'.join(str(len(a)) for a in groups))
def bypass(a,b,opponents):
    """Opponents arrive facing their own attacking direction. Map into passer coordinates."""
    if b[0]<=a[0]:return 0
    groups=cut_lines(opponents)
    if not groups:return None
    result=0
    for group in groups:
        if len(group)<2:continue
        x=105-statistics.mean(i[0] for i in group)
        if a[0]+1<=x<=b[0]-1:
            y=a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0])
            span=[68-k[1] for k in group]
            if min(span)<=y<=max(span):result+=1
    return result
def action(ev):
    kind=ev['type']['name']
    if kind in ('Interception','Dribbled Past'):return True
    if kind=='Duel':return ev.get('duel',{}).get('type',{}).get('name')=='Tackle'
    return kind=='Foul Committed' and not ev.get('foul_committed',{}).get('offensive',False)
def periodminute(row):return row['period'],int(row['time_s']//60)
def ppda(team,passes,actions):
    numer=sum(p['team']!=team and p['x_m']<=63 for p in passes)
    denom=sum(a['team']==team and a['x_m']>=42 for a in actions)
    return numer,denom,ratio(numer,denom)
