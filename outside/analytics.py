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
def stats(folder,output,period=1,start=2084,end=2124):
    folder=Path(folder); output=Path(output);output.mkdir(exist_ok=True,parents=True)
    ev=sorted((e for e in load(folder/'events.json') if e['period']<=4),key=lambda e:e['index'])
    lu=load(folder/'lineups.json');teams=[i['team']['name'] for i in ev if i['type']['name']=='Starting XI']
    if len(teams)!=2:raise ValueError('Expected two starting XIs')
    info={p['player_id']:dict(name=p.get('player_nickname') or p['player_name'],number=p['jersey_number'],team=t['team_name'])
          for t in lu for p in t['lineup']}
    def identity(pid):
        return info.get(pid,{}).get('name','')
    freeze={s['event_uuid']:s['freeze_frame'] for s in load(folder/'three-sixty.json')}
    passes=[];press=[];actions=[];moves=[];touch=[];positions=[];shots=[];observed=[];turns=[];snapshots=[];seen=set()
    byminute=collections.defaultdict(lambda:collections.defaultdict(list))
    counter=collections.Counter()
    boundaries=collections.defaultdict(list)
    prior=None
    for e in ev:
        phase=e['period'];t=tm(e);tag=e['type']['name'];team=e['team']['name'];pid=e.get('player',{}).get('id')
        key=(phase,int(t//60));byminute[key]['time'].append(t)
        if tag in BREAK and not any(v.get('advantage') for v in e.values() if isinstance(v,dict)):
            boundaries[phase].append(t);prior=None
        if not e.get('location') or pid is None:continue
        opp=teams[1-teams.index(team)]
        x,y=xy(e['location'])
        row=dict(period=phase,time_s=t,clock=clock(t),team=team,player=identity(pid),pid=pid,x_m=x,y_m=y,event=e['id'])
        incontrol=e['possession_team']['name']==team
        pa=e.get('pass',{});typ=pa.get('type',{}).get('name','Open play')
        ok=not pa.get('outcome')
        if typ in DEAD:boundaries[phase].append(t);prior=None
        if tag=='Pressure':
            q=dict(**row,duration_s=round(e.get('duration',0),3));press.append(q);byminute[key]['press'].append(q)
        if action(e):
            a=dict(**row,action=tag);actions.append(a);byminute[key]['actions'].append(a)
        # Event positions are not continuous locations. Distinguish both phases.
        if tag not in ('Injury Stoppage','Player Off','Player On','Substitution','Shield','Referee Ball-Drop'):
            positions.append(dict(**row,phase='IP' if incontrol else 'OOP',kind=tag))
        if tag=='Ball Receipt*' and e.get('ball_receipt',{}).get('outcome'):continue
        if tag=='Ball Recovery' and e.get('ball_recovery',{}).get('recovery_failure'):continue
        if tag=='Interception' and e.get('interception',{}).get('outcome',{}).get('name') in ('Lost','Lost In Play','Lost Out'):continue
        if tag in TOUCH:touch.append(dict(**row,kind=tag))
        if tag not in LIVE:continue
        fr=freeze.get(e['id'],[])
        # Use only attacking actions to avoid ambiguous dual-event orientation.
        two=[]
        if tag in ('Pass','Carry','Shot','Dribble') and typ not in DEAD:
            for other,side in enumerate((team,opp)):
                pts=[xy(a['location'],bool(other)) for a in fr if a['teammate']==(other==0) and not a['keeper']]
                two.append(pts)
                if len(pts)>10:continue
                sid=(phase,side,int(t))
                phase_name='OOP' if other else 'IP'
                valid=shape(pts) if incontrol else None
                if not valid or sid in seen:continue
                seen.add(sid)
                snap=dict(period=phase,time_s=t,team=side,phase=phase_name,event=e['id'],**valid)
                snapshots.append(snap)
                observed.append(dict(**snap,points=pts))
                byminute[key]['shape'].append(snap)
        if tag=='Pass':
            x1,y1=xy(pa['end_location']);to=pa.get('recipient',{}).get('id')
            lines=bypass((x,y),(x1,y1),two[1]) if ok and two and len(two[1])<=10 else None
            p=dict(**row,end_s=round(t+e.get('duration',0),3),to=identity(to),to_id=to,end_x_m=x1,end_y_m=y1,
                result=pa.get('outcome',{}).get('name','Complete'),method=typ,lines=lines,
                distance_m=round(math.hypot(x1-x,y1-y),2))
            passes.append(p);byminute[key]['passes'].append(p)
        if tag=='Shot':
            p=dict(**row,result=e['shot']['outcome']['name'],xg=e['shot']['statsbomb_xg'])
            shots.append(p)
        if tag in ('Pass','Carry','Ball Recovery','Dribble','Ball Receipt*','Interception','Shot','Dispossessed','Miscontrol'):
            cur=dict(**row,kind=tag)
            if prior and prior['team']!=team and phase==prior['period'] and 0<=t-prior['time_s']<=8:
                turns.append(dict(**cur,lost_by=prior['player'],lost_team=prior['team'],lost_pid=prior['pid'],last_s=prior['time_s'],
                    last_x_m=prior['x_m'],last_y_m=prior['y_m'],loss_kind=prior['kind']))
            prior=cur
            moves.append(cur)
        if tag=='Shot' or e.get('out') or pa.get('outcome',{}).get('name') in ('Out','Pass Offside','Injury Clearance'):
            boundaries[phase].append(t+.0001);prior=None
    for n,r in enumerate(turns):
        side=r['team'];now=r['time_s'];per=r['period']
        stop=turns[n+1]['time_s'] if n+1<len(turns) and turns[n+1]['period']==per else 1e6
        stop=min(stop,next((b for b in boundaries[per] if b>now),1e6))
        seq=[m for m in moves if m['team']==side and m['period']==per and now<=m['time_s']<min(stop,now+10.001)]
        result=[s['result'] for s in shots if s['event'] in {m['event'] for m in seq}]
        r['next_10s']='Shot / '+result[0] if result else 'Lost again' if stop<=now+10 and n+1<len(turns) and turns[n+1]['period']==per and stop==turns[n+1]['time_s'] else 'Play stopped' if stop<=now+10 else 'No shot observed'
        r['next_events']=' | '.join(f"{x['clock']} {x['player']} {x['kind']}" for x in seq[:8])
        r['passes_10s']=sum(m['kind']=='Pass' for m in seq)
        delay=next((p['time_s']-now for p in press if p['team']!=side and p['period']==per and now<=p['time_s']<=min(stop,now+5)),None)
        r['pressure_delay_s']=round(delay,3) if delay is not None else None
        byminute[periodminute(r)]['regains'].append(r)
    for per in set(p for p,m in byminute):
        minutes=[m for p,m in byminute if per==p]
        for m in range(min(minutes),max(minutes)+1):byminute[(per,m)]
    minute=[]
    for (per,m),d in sorted(byminute.items()):
        for team in teams:
            num,den,value=ppda(team,d['passes'],d['actions'])
            rr=[i for i in d['regains'] if i['team']==team]
            reacted=[i for i in d['regains'] if i['lost_team']==team]
            for ph in ('IP','OOP'):
                ss=[s for s in d['shape'] if s['team']==team and s['phase']==ph]
                entry=dict(period=per,minute_start=m,team=team,phase=ph,n=len(ss),full_views=sum(s['seen']==10 for s in ss))
                for k in ['back_m','back_mid_m','mid_front_m','width_m','length_m','envelope_m2']:entry[k]=med(s[k] for s in ss)
                if ph=='OOP':entry.update(opp_passes=num,def_actions=den,ppda=value,regains=len(rr),regain_m=med(r['x_m'] for r in rr),
                    press_m=med(p['x_m'] for p in d['press'] if p['team']==team),counterpress_s=med(r['pressure_delay_s'] for r in reacted))
                else:entry.update(opp_passes=None,def_actions=None,ppda=None,regains=None,regain_m=None,press_m=None,counterpress_s=None)
                minute.append(entry)
    network=[];players=[];teamstats=[]
    for team in teams:
        ap=[p for p in passes if p['team']==team];pr=[p for p in press if p['team']==team]
        rec=[r for r in turns if r['team']==team];ls=[r for r in turns if r['lost_team']==team]
        pp=ppda(team,passes,actions)
        teamstats.append(dict(name=team,passes=len(ap),complete=sum(p['result']=='Complete' for p in ap),
          breaks=sum(bool(p['lines']) for p in ap),assessed=sum(p['lines'] is not None for p in ap),pressure=len(pr),
          height=med(p['x_m'] for p in pr),ppda=pp,regains=len(rec),losses=len(ls),high=sum(i['x_m']>=70 for i in rec),
          reaction=med(i['pressure_delay_s'] for i in ls),reactions=sum(i['pressure_delay_s'] is not None for i in ls),
          shots=len([s for s in shots if s['team']==team]),goals=sum(s['team']==team and s['result']=='Goal' for s in shots)))
        for (fr,to),count in collections.Counter((p['player'],p['to']) for p in ap if p['result']=='Complete' and p['to']).most_common():
            network.append(dict(team=team,player=fr,recipient=to,count=count))
        for pid,player in info.items():
            if player['team']!=team:continue
            pos=[p for p in positions if p['pid']==pid]
            if not pos:continue
            for ph in ('IP','OOP'):
                arr=[p for p in pos if p['phase']==ph]
                players.append(dict(team=team,pid=pid,number=player['number'],player=player['name'],phase=ph,samples=len(arr),
                    x_m=avg(i['x_m'] for i in arr),y_m=avg(i['y_m'] for i in arr),
                    touches=sum(i['pid']==pid for i in touch),completed=sum(i['pid']==pid and i['result']=='Complete' for i in ap),
                    attempted=sum(i['pid']==pid for i in ap),losses=sum(i['lost_pid']==pid for i in ls),regains=sum(i['pid']==pid for i in rec)))
    tables={'passes':passes,'network':network,'contacts':touch,'pressure':press,'actions':actions,'turnovers':turns,'shape':snapshots,
            'positions':positions,'players':players,'minutes':minute,'shots':shots}
    for name,data in tables.items():
        if data:table(output/(name+'.csv'),data)
    clip={k:[p for p in a if p['period']==period and start<=p['time_s']<end] for k,a in tables.items() if k not in ['network','players','minutes']}
    clip.update(period=period,start=start,end=end)
    dump(output/'excerpt.json',clip)
    dump(output/'summary.json',teamstats)
    dump(output/'observed.json',observed)
    return dict(**tables,summary=teamstats,clip=clip,observed=observed,info=info)
if __name__=='__main__':
    import sys
    a=stats(*sys.argv[1:])
    print(a['summary'])
