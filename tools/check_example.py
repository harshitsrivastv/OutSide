"""Independent example checks. Run with Python 3 without -O."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import json,csv,argparse
parser=argparse.ArgumentParser(description='Recount the reviewed example against StatsBomb Open Data 3869685.')
parser.add_argument('directory',type=Path,help='Job directory containing data/')
parser.add_argument('events',type=Path,help='Directory containing the original events.json')
args=parser.parse_args()
if not __debug__:raise SystemExit('These checks require Python assertions. Remove -O.')
raw=args.events
d=args.directory/'data'
load=lambda p:json.loads(p.read_text(encoding='utf-8'))
csvread=lambda p:list(csv.DictReader((d/(p+'.csv')).open(encoding='utf-8')))
ev=[e for e in load(raw/'events.json') if e['period']<=4]
ps=[e for e in ev if e['type']['name']=='Pass']
p={e['event']:e for e in csvread('passes')}
assert len(p)==len(ps)==1263
for e in ps:
 row=p[e['id']]
 assert int(row['pid'])==e['player']['id']
 assert row['to_id']==str(e['pass'].get('recipient',{}).get('id',''))
 assert row['result']==e['pass'].get('outcome',{}).get('name','Complete')
 for k,loc in [('',e['location']),('end_',e['pass']['end_location'])]:
  assert abs(float(row[k+'x_m'])-loc[0]*.875)<.0001
  assert abs(float(row[k+'y_m'])-loc[1]*.85)<.0001
print(len(p),'pass IDs, origin, destination, result, passer and known recipient all match the source.')
for t in load(d/'summary.json'):
 team=t['name']
 own=lambda e:e['team']['name']==team
 pa=[e for e in ps if own(e)]
 allowed=[e for e in ps if not own(e) and e['location'][0]<=72]
 heights=[e['location'][0]*.875 for e in ev if own(e) and e['type']['name']=='Pressure']
 defending=[]
 for e in ev:
  if not own(e) or 'location' not in e or e['location'][0]<48:continue
  kind=e['type']['name']
  if kind in ('Dribbled Past','Interception') or (kind=='Duel' and e['duel']['type']['name']=='Tackle') or (kind=='Foul Committed' and not e.get('foul_committed',{}).get('offensive')):
   defending.append(e)
 a,b=len(allowed),len(defending)
 assert [a,b,round(a/b,2)]==t['ppda']
 assert [len(pa),sum('outcome' not in e['pass'] for e in pa)]==[t['passes'],t['complete']]
 assert abs(median(heights)-t['height'])<=.00501
 print(team,'attempts',len(pa),'completions',t['complete'],'PPDA',a,b,t['ppda'][2],'median pressure',t['height'])
shape=load(d/'observed.json')
group=defaultdict(list)
for r in shape:
 x,y=zip(*r['points'])
 for k,v in [('width_m',max(y)-min(y)),('length_m',max(x)-min(x)),('envelope_m2',(max(x)-min(x))*(max(y)-min(y)))]:
  assert abs(v-r[k])<=.00501
 z=sorted(x);a,b,c=map(int,r['bands'].split('-')); assert len(z)==a+b+c
 means=[sum(z[:a])/a,sum(z[a:a+b])/b,sum(z[-c:])/c]
 assert all(abs(v-r[k])<=.00501 for k,v in zip(('back_m','back_mid_m','mid_front_m'),(means[0],means[1]-means[0],means[2]-means[1])))
 group[(r['period'],int(r['time_s']/60),r['team'],r['phase'])].append(r)
mins=csvread('minutes')
for r in mins:
 obs=group[(int(r['period']),int(r['minute_start']),r['team'],r['phase'])]
 assert len(obs)==int(r['n'])
 for k in ('width_m','length_m','back_m','mid_front_m','back_mid_m','envelope_m2'):
  if obs:assert abs(float(r[k])-median(q[k] for q in obs))<=.00501
  else:assert r[k]==''
print(len(shape),'shapes checked against visible locations,',len(mins),'minute rows,',sum(r['n']=='0' for r in mins),'with no valid shape.')
clip=load(d/'excerpt.json')
assert len(clip['passes'])==14 and sum(s['result']=='Complete' for s in clip['passes'])==11
assert round(clip['shots'][0]['time_s']-clip['turnovers'][-1]['time_s'],3)==9.757
assert clip['turnovers'][-1]['next_10s']=='Shot / Goal'
assert len({r['pid'] for r in csvread('players')})==34
print('The goal follows five passes in 9.757s. There are 34 distinct players with actions.')
assert len(shape)==2632 and len(mins)==576
assert len(clip['passes'][-5:])==5 and clip['turnovers'][-1]['passes_10s']==5
assert all(x['result']=='Complete' for x in clip['passes'][-5:])
assert all(a['to_id']==b['pid'] for a,b in zip(clip['passes'][-5:],clip['passes'][-4:]))
assert clip['passes'][-1]['to_id']==clip['shots'][0]['pid']
print('All example checks passed.')
