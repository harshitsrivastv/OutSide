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
