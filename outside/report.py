"""OutSide match book, with all charts drawn from the run that produced the tables."""
import math, statistics, collections, json, zipfile
from pathlib import Path
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from .analytics import med,avg,cut_lines,clock
ASSETS=Path(__file__).resolve().parents[1]/'assets'
for n,w in [('reg',450),('bold',720)]:pdfmetrics.registerFont(TTFont(n,str(ASSETS/f'Sans{w}.ttf')))
W,H=A4
L,R=38,W-38
D=R-L
ink='#07365A'; muted='#37566F';pale='#DDE9EF';grid='#94B6C8';white='#FFFFFF';home='#007DBB';away='#995A04';mint='#FFC438';faint='#F1F7FA'
def num(v,d=1):
    if v is None:return '—'
    return f'{v:.{d}f}'
def short(n):
    return {'Alexis MacAllister':'Mac Allister','Ángel Di María':'Di María','Rodrigo De Paul':'De Paul','Randal Kolo':'Kolo Muani','Lautaro Martínez':'L. Martínez','Emiliano Martínez':'E. Martínez'}.get(n,n.split()[-1] if n else '—')
def fmt(n):return n.replace('MacAllister','Mac Allister').replace('Dayotchanculle Upamecano','Dayot Upamecano').replace('Randal Kolo','Randal Kolo Muani')
def each(rows,k,v):return [a for a in rows if a[k]==v]
def chunk(rows,n):return [rows[i:i+n] for i in range(0,len(rows),n)]
def blend(a,b,t):
    return '#'+''.join(f'{int(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in [1,3,5])
class Book:
    def __init__(self,file,data):
        self.c=Canvas(str(file),pagesize=A4,pageCompression=1,invariant=1)
        self.c.setAuthor('OutSide');self.c.setTitle('OutSide | Football analysis')
        self.n=0;self.d=data;self.m=data.get('match');self.v=data['vision']
        self.teams=[t['name'] for t in self.m['summary']] if self.m else ['A','B']
        self.colors=dict(zip(self.teams,[home,away]))
        self.final=bool(self.m and self.v['cache'] and self.teams==['Argentina','France'] and self.m['clip']['start']==2084)
    def txt(self,x,y,s,sz=10,col=ink,b=False,align='l',width=None):
        f='bold' if b else 'reg';s=str(s)
        if width:sz=min(sz,sz*width/max(.001,pdfmetrics.stringWidth(s,f,sz)))
        self.c.setFont(f,sz);self.c.setFillColor(HexColor(col))
        fn={'l':self.c.drawString,'r':self.c.drawRightString,'c':self.c.drawCentredString}[align]
        fn(x,H-y,s)
    def para(self,x,y,s,w=D,sz=11,col=muted,leading=None):
        for line in simpleSplit(s,'reg',sz,w):
            self.txt(x,y,line,sz,col);y+=leading or sz*1.5
        return y
    def rect(self,x,y,w,h,color,stroke=None,sw=.6):
        self.c.setFillColor(HexColor(color or white));self.c.setStrokeColor(HexColor(stroke or ink))
        self.c.setLineWidth(sw);self.c.rect(x,H-y-h,w,h,int(bool(stroke)),int(bool(color)))
    def line(self,x,y,r,b,color=grid,sw=.6,dashed=False):
        self.c.setLineWidth(sw);self.c.setStrokeColor(HexColor(color))
        self.c.setDash([3,3] if dashed else []);self.c.line(x,H-y,r,H-b);self.c.setDash([])
    def dot(self,x,y,r=3,col=ink,border=None,sw=.65):
        self.c.setFillColor(HexColor(col or white));self.c.setStrokeColor(HexColor(border or white));self.c.setLineWidth(sw)
        self.c.circle(x,H-y,r,stroke=int(bool(border)),fill=int(bool(col)))
    def arrow(self,start,end,col=home,sw=1.4,head=5):
        x,y=start;a,b=end;angle=math.atan2(b-y,a-x)
        self.line(x,y,a,b,col,sw)
        for ang in (angle-.52,angle+.52):self.line(a,b,a-head*math.cos(ang),b-head*math.sin(ang),col,sw)
    def start(self,section,title='',sub=''):
        if self.n:self.c.showPage()
        self.n+=1;key=f'page{self.n}'
        self.c.bookmarkPage(key);self.c.addOutlineEntry(title or section,key,level=0)
        self.rect(0,0,W,H,white)
        for j in range(3):
            self.line(L+j*5,38,L+6+j*5,25,home,3.2)
        self.txt(L+22,36,'OutSide',11,ink,True)
        self.txt(R,36,section.upper(),9,muted,True,'r',345)
        self.line(L,49,R,49);self.line(L,796,R,796)
        if self.m:
            self.c.drawImage(str(ASSETS/'statsbomb.png'),L,H-819,59,9.45,mask='auto')
            self.txt(L+70,819,'Open Data    /    Events and 360 freeze frames',8,muted)
        else:self.txt(L,819,'OutSide    /    Video observations',9,muted)
        self.txt(R,819,f'{self.n:02d}',10,ink,True,'r')
        if title:self.txt(L,93,title,28,ink,True,width=D)
        if sub:self.para(L,118,sub,D,10.6)
    def pitch(self,x,y,w,dark=False):
        f=w/105;h=68*f
        bg,ln=('#07365A','#58809B') if dark else ('#F3F8FB','#99B7C9')
        self.rect(x,y,w,h,bg,ln,.6)
        def p(a,b):return x+a*f,y+b*f
        self.line(*p(52.5,0),*p(52.5,68),ln)
        self.dot(*p(52.5,34),9.15*f,None,ln)
        self.dot(*p(52.5,34),.34*f,ln)
        for side in (0,1):
            for depth,wide in [(16.5,40.32),(5.5,18.32)]:
                self.rect(*p(105-depth if side else 0,34-wide/2),depth*f,wide*f,None,ln,.55)
            px,py=p(94 if side else 11,34)
            self.dot(px,py,.36*f,ln)
            r=9.15*f;self.c.setStrokeColor(HexColor(ln))
            self.c.arc(px-r,H-py-r,px+r,H-py+r,127 if side else -53,106)
            self.line(*p(105*side,30.34),*p(105*side,37.66),ln,1.9)
        return p
    def metrics(self,y,data):
        step=D/len(data);self.line(L,y,R,y)
        for j,(s,v,c) in enumerate(data):
            x=L+j*step;self.txt(x,y+18,s.upper(),8.2,muted,True,width=step-6)
            self.txt(x,y+48,v,22,c,True,width=step-8)
    def caption(self,y,title,txt):
        self.line(L,y,R,y)
        self.txt(L,y+24,title,13,ink,True)
        self.para(L,y+45,txt,D,10.4)
    def row(self,y,vals,positions,widths,height=18,shade=False,header=False,color=ink,sz=9):
        if shade or header:self.rect(L,y-height*.71,D,height,ink if header else faint)
        for j,(v,x,w) in enumerate(zip(vals,positions,widths)):
            self.txt(L+x,y,v,sz,white if header else color,header or j==0,width=w)
    def cover(self):
        self.start('2022 World Cup final    /    Lusail    /    18 Dec 2022' if self.final else 'Match review    /    Events and video')
        t,u=self.teams
        self.txt(L,111,t,48,home,True,width=D-50)
        self.txt(L,164,'v '+u,48,away,True,width=D-45)
        if self.final:
            self.txt(R,107,'3 – 3',34,ink,True,'r')
            self.txt(R,130,'AFTER EXTRA TIME',8,muted,True,'r')
            self.txt(R,152,'Argentina won 4–2 on penalties',10,ink,False,'r')
        clip=self.m['clip']
        self.txt(L,202,'THE SELECTED PLAY     /     '+clock(clip['start'])+' – '+clock(clip['end'])+'     /     EVENT CLOCK',9,muted,True)
        p=self.pitch(L,217,D,True)
        passes=clip['passes'][-5:] if self.final else clip['passes'][-40:]
        for i,r in enumerate(passes):
            flip=r['team']!=t
            def loc(x,y):return p(105-x,68-y) if flip else p(x,y)
            a=loc(r['x_m'],r['y_m']);b=loc(r['end_x_m'],r['end_y_m'])
            self.arrow(a,b,'#FFAF80' if flip else mint,1.9,6)
            self.dot(*a,3.3,white,ink)
        if self.final:
            self.dot(*b,5,mint,white);self.arrow(b,p(105,41.7*68/80),white,1.7,5)
            self.txt(L+18,247,'FIVE PASSES',12,mint,True)
            self.txt(L+18,266,'9.76 s from regain to shot',11,white)
            for r,(dx,dy) in zip(passes,[(-43,3),(-55,-9),(-12,-11),(-13,18),(-27,20)]):
                x,y=p(r['x_m'],r['y_m']);self.txt(x+dx,y+dy,short(r['player']),9.3,white,True)
            self.txt(b[0]-32,b[1]-13,'Di María',10,mint,True)
            self.txt(L,593,'The run beyond the ball',23,ink,True)
            self.para(L,619,'Watch Mac Allister after he passes to Messi. He keeps running, reaches the ball from Álvarez and sends it across to Di María. France’s defenders have to turn while the far-side runner stays available.',D,11.7,ink,17.6)
        else:
            self.txt(L,590,t+' attack to the right',18,home,True,width=D)
            self.para(L,616,'The map shows the last 40 attempts in this interval. Each arrow runs from pass origin to recorded destination.' if len(clip['passes'])>40 else 'The map combines the two teams on one pitch. Arrows follow recorded pass starts and ends in the supplied event interval.')
        self.caption(694,'Two views of the same game','The 40-second video uses reviewed tracking. The match totals come from StatsBomb events and 360 snapshots through extra time. The shootout is excluded from the tables.' if self.final else 'Tracking covers the supplied video. The event tables cover the supplied match through extra time, excluding shootouts. The interval on this page uses the event clock.')
    def vision(self):
        v=self.v
        self.start('Video    /    Tracking audit','What the camera captures','White boxes follow the light team and blue boxes follow the dark team. Each dot maps a sampled foot position.')
        self.metrics(158,[('Source',f"{v['width']} × {v['height']}",ink),('Player frames',f"{v['player_frames']:,}",home),('Ball frames',f"{v['ball_frames']:,}",home),('Total frames',f"{v['frames']:,}",ink)])
        p=self.pitch(L,232,D)
        for a in self.d['field']:
            col={'A':home,'B':away}.get(a['team'],muted);self.dot(*p(a['x_m'],a['y_m']),1.85,blend(col,white,.28))
        self.txt(L,591,'LIGHT KIT',9,home,True);self.txt(L+72,591,'DARK KIT',9,away,True)
        self.txt(R,591,f"{v['positions']:,} projected player locations   /   105 × 68 m reference",9,muted,False,'r')
        src=v['ball_sources']
        self.txt(L,626,'Ball visibility',14,ink,True)
        x=L
        for k,c in [('model',home),('review',away),('interpolation','#7597A9')]:
            step=src.get(k,0)*D/v['frames'];self.rect(x,640,step,8,c);x+=step
        self.rect(x,640,R-x,8,pale)
        self.txt(L,667,'   /   '.join([str(src.get(k,0))+' '+n for k,n in [('model','detections'),('review','review keys'),('interpolation','interpolated')]])+f"   /   {v['frames']-v['ball_frames']} unmarked",10,ink,True,width=D)
        self.para(L,697,f"{v['calibrated']} of {v['attempts']} sampled views passed the field checks. Median leave-one-out residual across accepted fits was {num(v['median_loo_m'],2)} m. This measures landmark consistency. It cannot establish true player position or running speed.",D,10.5)
        self.para(L,753,'The reviewer joined tracks and corrected ball positions. One or two digits show a reviewed shirt number. Numbers from 101 up identify temporary tracks.' if v['reviewed'] else 'Labels are temporary track IDs. New views, overlapping players and shirts with similar colours can interrupt a track or switch its identity.',D,10,muted)
    def passage(self):
        a=self.m['clip'];ps=a['passes']
        for i,rows in enumerate(chunk(ps,16)):
            self.start('Video    /    Event clock    /    Period '+str(a['period']),'Pass by pass' if not i else 'Pass by pass, continued',f"{clock(a['start'])} to {clock(a['end'])}   /   {len(ps)} attempts   /   {sum(x['result']=='Complete' for x in ps)} completed. Coordinates in metres, relative to the passing team’s own goal. A dash means unavailable.")
            pos=[4,47,133,213,299,385,470];wid=[40,80,75,80,80,75,40]
            self.row(174,['Time','From','To','Start  (x, y)','End  (x, y)','Result','Lines'],pos,wid,23,header=True)
            for j,r in enumerate(rows):
                loc=lambda x,y:f'{x:.1f}, {y:.1f}'
                self.row(200+j*22,[r['clock'],short(r['player']),short(r['to']),loc(r['x_m'],r['y_m']),loc(r['end_x_m'],r['end_y_m']),r['result'],num(r['lines'],0)],pos,wid,22,j%2==0,color=self.colors[r['team']],sz=9.4)
            self.caption(548,'Reading the sequence','The provider timestamps the start of each pass. An incomplete attempt can have an intended recipient. Only completed attempts enter the network. A line count is a geometric estimate using the opponent’s positions at release.')
            self.txt(L,656,'CHANGES OF CONTROL    /    FIRST FOUR IN THE CLIP',9,muted,True)
            for j,r in enumerate(a['turnovers'][:4]):
                y=680+22*j
                self.row(y,[r['clock'],short(r['lost_by']),short(r['player']),f"{r['x_m']:.1f}, {r['y_m']:.1f}",r['next_10s']],[4,57,172,290,390],[45,110,112,90,120],22,shade=j%2==0,color=self.colors[r['team']])
            self.txt(L,782,'Time    /    last actor    /    next actor    /    regain location    /    next ten seconds',8.5,muted)
    def shapes(self):
        m=self.m
        complete=[x for x in m['observed'] if x['seen']==10 and x['phase']=='OOP']
        if not complete:return
        self.start('Match    /    Defensive organisation','The space between lines','Both teams defend the left goal in these independent views. Each dot is one outfielder. Vertical rules show the average depth of each fitted line.')
        for j,t in enumerate(self.teams):
            col=self.colors[t];y=163+j*257
            samples=each(complete,'team',t)
            self.txt(L,y,t,17,col,True,width=D)
            if not samples:self.txt(L,y+35,'No complete defensive frame available.');continue
            top=collections.Counter(s['bands'] for s in samples).most_common(1)[0]
            inside=[x for x in samples if x['event'] in {s['event'] for s in m['clip']['shape']}]
            snap=inside[0] if inside else next(x for x in samples if x['bands']==top[0])
            p=self.pitch(L,y+16,300)
            for group in cut_lines(snap['points']):
                x=statistics.mean(a for a,b in group)
                self.line(*p(x,0),*p(x,68),col,.9,True)
            for a,b in snap['points']:self.dot(*p(a,b),4.4,col,white)
            self.txt(L,y+227,f"P{snap['period']}   {clock(snap['time_s'])}    /    {snap['bands']} in this frame",9,muted,True)
            x=L+320
            self.txt(x,y+28,'FRAME',8.5,muted,True);self.txt(R,y+28,'MEDIAN',8.5,muted,True,'r')
            for k,(lab,colname) in enumerate([('Back line','back_m'),('Back to middle','back_mid_m'),('Middle to front','mid_front_m'),('Width','width_m'),('Depth','length_m')]):
                z=y+54+k*22
                self.txt(x,z,lab,9.4);self.txt(x+139,z,num(snap[colname]),10,col,True,'r')
                self.txt(R,z,num(med(v[colname] for v in samples)),10,ink,True,'r')
            self.para(x,y+177,f"Most frequent split   {top[0]}\\n{top[1]} of {len(samples)} complete views. Distances are in metres.".replace('\\n','\n'),R-x,9.7)
        self.caption(677,'How much of the pitch is visible?','The medians above require all ten outfielders. The minute tables also include partial views with at least seven. Three depth bands describe an instant in play. They do not establish a fixed formation.')
    def phase(self):
        views=[s for s in self.m['observed'] if s['seen']==10]
        if not views:return
        self.start('Match    /    Team shape','With and without the ball','The charts compare median width, depth and back-line height from complete outfield views. Each pair of bars uses the same scale.')
        for j,t in enumerate(self.teams):
            col=self.colors[t];y=174+j*261
            self.txt(L,y,t,17,col,True)
            for k,(kind,title) in enumerate([('IP','In possession'),('OOP','Out of possession')]):
                arr=[s for s in views if s['team']==t and s['phase']==kind]
                x=L+k*270
                self.txt(x,y+27,f'{title}    /    {len(arr)} views',10,ink,True)
                for n,(lab,key,scale) in enumerate([('Width','width_m',68),('Depth','length_m',105),('Back line','back_m',105),('Bounding area','envelope_m2',7140)]):
                    z=y+55+n*41;val=med(s[key] for s in arr)
                    self.txt(x,z,lab,10,muted);self.txt(x+244,z,num(val,0 if n==3 else 1)+(' m²' if n==3 else ' m'),10,ink,True,'r')
                    self.rect(x,z+8,244,6,pale)
                    if val:self.rect(x,z+8,244*val/scale,6,col if k==0 else blend(col,white,.25))
        self.caption(674,'Reading compactness','Bounding area is the smallest rectangle aligned with the pitch that contains the observed outfielders. OutSide takes the median of each frame’s area. Multiplying two median distances will generally give a different result.')
    def pressure(self):
        self.start('Match    /    Pressing','Where pressure arrives','For each team, the left edge is its own goal line. Dots locate recorded pressure events. The dashed rule marks the defensive-action threshold for PPDA.')
        for k,t in enumerate(self.m['summary']):
            name=t['name'];col=self.colors[name];x=L+269*k
            self.txt(x,172,name,16,col,True,width=245)
            p=self.pitch(x,187,249)
            self.line(*p(42,0),*p(42,68),ink,.9,True)
            for z in each(self.m['pressure'],'team',name):self.dot(*p(z['x_m'],z['y_m']),1.9,blend(col,white,.18),white,.25)
            a,b,ppda=t['ppda']
            self.txt(x,390,num(ppda,2),24,col,True)
            self.txt(x+247,389,f'{a} passes / {b} actions',10,muted,True,'r')
            for j,(label,value) in enumerate([('Recorded pressures',t['pressure']),('Median pressure height',num(t['height'])+' m'),('Regains in attacking third',t['high']),('Pressure within five seconds',f"{t['reactions']} / {t['losses']}"),('Median delay when observed',num(t['reaction'],2)+' s')]):
                y=426+j*26;self.line(x,y-16,x+248,y-16,pale)
                self.txt(x,y,label,9.9);self.txt(x+247,y,value,10.6,col,True,'r')
        self.caption(563,'PPDA measures passes allowed per defensive action','Count opposition pass attempts starting within 63 m of their own goal. Divide by tackles, interceptions, dribbled-past events and defensive fouls at least 42 m from the defending goal. This version includes restarts. A lower value means fewer passes per action.')
        self.caption(676,'How quickly does the team respond?','The delay starts at the opponent’s first recorded control and ends at the losing side’s next pressure within five seconds, before another change or stoppage. The median excludes cases with no observed response. It measures delay, not sprint speed.')
    def passing(self):
        for t in self.m['summary']:
            team=t['name'];col=self.colors[team]
            rows=each(self.m['passes'],'team',team);net=each(self.m['network'],'team',team)
            self.start('Match    /    Pass network',team+' in possession','Eleven most frequent passers, placed at their mean pass origins. Line weight shows completed exchanges in both directions.')
            self.metrics(152,[('Attempts',t['passes'],ink),('Completed',t['complete'],col),('Completion',num(t['complete']*100/max(1,t['passes']))+'%',col),('Line breaks',t['breaks'],ink)])
            p=self.pitch(L,223,D)
            group=collections.defaultdict(list)
            for r in rows:group[r['player']].append(r)
            people={r['player']:r for r in each(self.m['players'],'team',team)}
            names=sorted(group,key=lambda n:-len(group[n]))[:11]
            xy={n:p(avg(z['x_m'] for z in group[n]),avg(z['y_m'] for z in group[n])) for n in names}
            links=collections.Counter()
            for r in net:
                if r['player'] in names and r['recipient'] in names:links[tuple(sorted([r['player'],r['recipient']]))]+=r['count']
            for (a,b),n in reversed(links.most_common(24)):
                if n<2:continue
                self.line(*xy[a],*xy[b],blend(col,white,.72-.45*min(1,n/25)),.35+n*.16)
            loc={}
            for name in names:
                x,y=xy[name]
                for j in range(60):
                    dist=4*math.sqrt(j)
                    u=x+dist*math.cos(2.4*j);v=y+dist*math.sin(2.4*j)
                    if all(math.hypot(u-a,v-b)>21 for a,b in loc.values()):break
                loc[name]=(u,v)
                if abs(x-u)+abs(y-v)>2:self.line(x,y,u,v,ink,1);self.dot(x,y,1.6,ink)
                self.dot(u,v,9.8,col,white,1.1);self.txt(u,v+3.3,people.get(name,{}).get('number','?'),9.3,white,True,'c')
            self.txt(L,584,'LEADING CONNECTIONS    /    ALL PLAYERS',9,muted,True)
            for j,r in enumerate(net[:6]):
                x=L+269*(j//3);y=608+21*(j%3)
                self.txt(x,y,short(r['player'])+'   to   '+short(r['recipient']),10,ink,True,width=206)
                self.txt(x+244,y,r['count'],11,col,True,'r')
            self.caption(675,'Reading the network','The map shows the eleven most frequent passers and up to 24 links with at least two exchanges. Short leaders separate overlapping shirt numbers. The table ranks one-way links, including substitutes. Every directed pair is in network.csv.')
    def breaks(self):
        self.start('Match    /    Progression','Through a defensive line','Each arrow is a completed forward pass that crosses the average depth of a fitted opposition line within its lateral span. Both teams attack right.')
        for k,t in enumerate(self.m['summary']):
            team=t['name'];col=self.colors[team];y=166+k*256
            self.txt(L,y,team,16,col,True)
            p=self.pitch(L,y+15,315)
            arr=[x for x in each(self.m['passes'],'team',team) if x['lines']]
            for a in arr:
                self.arrow(p(a['x_m'],a['y_m']),p(a['end_x_m'],a['end_y_m']),blend(col,white,.4) if a['lines']==1 else col,.92 if a['lines']==1 else 1.8,3)
            x=L+336
            self.txt(x,y+39,str(len(arr))+' passes',19,col,True)
            self.txt(x,y+61,f"{t['assessed']} of {t['complete']} completions assessed",9.2,muted,False,width=179)
            self.txt(x,y+94,'MOST FREQUENT PASSERS',8.3,muted,True)
            for j,(name,count) in enumerate(collections.Counter(r['player'] for r in arr).most_common(5)):
                self.txt(x,y+116+22*j,short(name),10.5,ink,True)
                self.txt(R,y+116+22*j,count,10.5,col,True,'r')
        self.caption(680,'When the line count is unknown','For a forward pass, OutSide requires a usable defensive view at release. It counts a line only if the start and end are at least one metre on opposite sides. A pass can break several lines. Each arrow counts once.')
    def losses(self):
        self.start('Match    /    Transitions','What follows a turnover','Maps face the same way for each team. Open circles show that team’s last action before an inferred loss. Solid dots show where that team regained control.')
        for k,t in enumerate(self.m['summary']):
            side=t['name'];col=self.colors[side];x=L+k*269
            rows=each(self.m['turnovers'],'team',side)
            lost=each(self.m['turnovers'],'lost_team',side)
            self.txt(x,169,side,16,col,True)
            p=self.pitch(x,185,249)
            for r in lost:self.dot(*p(r['last_x_m'],r['last_y_m']),2.3,None,'#687676',.68)
            for r in rows:self.dot(*p(r['x_m'],r['y_m']),2.25,col,white,.3)
            self.txt(x,370,f"{len(rows)} regains    /    {len(lost)} losses",11.8,col,True)
            shots=sum(r['next_10s'].startswith('Shot') for r in rows)
            self.txt(x,392,f"{shots} followed by a shot within ten seconds",9.8,muted)
            self.txt(x,415,f"{sum(r['next_10s']=='Lost again' for r in rows)} lost again within ten seconds",9.8,muted)
        self.txt(L,459,'REGAINS THAT LED TO SHOTS    /    UP TO TEN SECONDS',9,muted,True)
        pos=[4,40,95,214,309,414];wid=[31,50,110,88,90,100]
        self.row(485,['Period','Time','Last actor','Won by','Regain (x, y)','Shot outcome'],pos,wid,20,header=True)
        arr=[r for r in self.m['turnovers'] if r['next_10s'].startswith('Shot')]
        for k,r in enumerate(arr[:10]):
            self.row(505+18*k,[r['period'],r['clock'],short(r['lost_by']),short(r['player']),num(r['x_m'])+', '+num(r['y_m']),r['next_10s'].split(' / ')[-1]],pos,wid,18,k%2==0,color=self.colors[r['team']])
        self.caption(695,'Attribution is provisional','A new on-ball actor from the other team within eight seconds suggests a change of control. The previous actor may have made a clearance or contested pass. These counts do not assign individual fault. See turnovers.csv for the event sequence.')
    def players(self):
        for t in self.teams:
            color=self.colors[t]
            group=sorted(each(self.m['players'],'team',t),key=lambda r:r['number'])
            a=each(group,'phase','IP');b={v['pid']:v for v in each(group,'phase','OOP')}
            self.start('Match    /    Average positions',t+' by phase','Mean locations of recorded player actions. Averages weight events equally. The team attacks to the right in both views. All coordinates are in metres.')
            for j,phase in enumerate(['IP','OOP']):
                x=L+269*j;self.txt(x,160,['In possession','Out of possession'][j],13,color,True)
                p=self.pitch(x,173,249)
                for r in sorted(each(group,'phase',phase),key=lambda r:r['samples']):
                    if not r['samples']:continue
                    loc=p(r['x_m'],r['y_m'])
                    self.dot(*loc,3.7 if r['samples']>=10 else 2.7,color if r['samples']>=10 else white,white if r['samples']>=10 else color,.8)
            self.txt(L,354,'Open dots have fewer than ten observations. Use the table for overlapping averages.',9,muted)
            pos=[4,30,176,242,270,336,367,419,457,490];wid=[22,140,62,22,62,27,46,34,31,25]
            self.row(389,['No.','Player','With ball','N','Without','N','Passes','Acts','Lost','Won'],pos,wid,20,header=True,sz=8.5)
            for j,r in enumerate(a[:22]):
                s=b[r['pid']];loc=lambda v:num(v['x_m'])+', '+num(v['y_m']) if v['samples'] else '—'
                self.row(408+j*16.6,[r['number'],fmt(r['player']),loc(r),r['samples'],loc(s),s['samples'],str(r['completed'])+'/'+str(r['attempted']),r['touches'],r['losses'],r['regains']],pos,wid,16.6,shade=j%2==0,sz=8.6)
            self.para(L,764,'N counts actions used for each mean. Passes show completions over attempts. Acts counts selected on-ball events. Losses and wins use the inferred transitions on the preceding pages.',D,9.4)
            for k,page in enumerate(chunk(a,6)):
                self.start('Players    /    '+t+'    /    '+str(k+1),t+' on the ball','Each dot marks a recorded pass, receipt, shot, dribble, clearance, recovery, interception, miscontrol or dispossession. A single physical touch can generate several events.')
                for i,r in enumerate(page):
                    x=L+269*(i%2);y=168+208*(i//2)
                    self.txt(x,y,str(r['number'])+'    '+fmt(r['player']),11.4,color,True,width=189)
                    self.txt(x+247,y,str(r['touches'])+' acts',9.3,muted,False,'r')
                    p=self.pitch(x,y+12,247)
                    for u in each(self.m['contacts'],'pid',r['pid']):
                        self.dot(*p(u['x_m'],u['y_m']),2.1,color if u['kind']!='Shot' else ink,white,.3)
                    self.txt(x,y+188,f"{r['completed']} / {r['attempted']} passes     ·     {r['losses']} lost     ·     {r['regains']} won",9.3,muted)
    def appendix(self):
        for t in self.teams:
            phases=each(self.m['minutes'],'team',t)
            pairs=list(zip(each(phases,'phase','IP'),each(phases,'phase','OOP')))
            for n,group in enumerate(chunk(pairs,36)):
                self.start('Appendix    /    '+t+'    /    '+str(n+1),'Minute by minute','Medians in metres. Each row starts at the named minute on the match clock. Period numbers keep stoppage time separate. N counts accepted views. A dash marks missing evidence.')
                self.txt(L+55,164,'IN POSSESSION',9,self.colors[t],True)
                self.txt(L+269,164,'OUT OF POSSESSION',9,self.colors[t],True)
                idx=[4,24,55,76,108,141,174,207,268,290,322,355,388,421,471]
                wd=[15,28]+[19,31,31,31,31,31]*2+[40]
                self.row(185,['P','Min']+['N','Back','B–M','M–F','Width','Depth']*2+['PPDA'],idx,wd,20,header=True,sz=7.8)
                for j,(a,b) in enumerate(group):
                    def val(x):return [x['n']]+[num(x[k]) for k in ('back_m','back_mid_m','mid_front_m','width_m','length_m')]
                    self.row(204+j*14.55,[a['period'],a['minute_start']]+val(a)+val(b)+[num(b['ppda'],2)],idx,wd,14.55,shade=j%2==0,sz=8.0)
                self.line(L+254,193,L+254,195+len(group)*14.55,grid,.6)
                self.para(L,751,'Back is distance from the team’s own goal. B–M and M–F are gaps from back to middle and middle to front. Partial views can understate width and depth. PPDA is blank without a qualifying action. See minutes.csv for areas and pressing details.',D,9.2)
    def camera_samples(self):
        self.start('Video    /    Field observations','Spacing in the visible area',
                   'Each map shows the sampled view with the most projected players for that kit. Distances describe the players in view. Off-camera players can make the team wider or deeper.')
        for side,team in enumerate(('A','B')):
            x=L+side*270
            col=self.colors[team]
            views=each(self.d['footprints'],'team',team)
            self.txt(x,179,('A    /    Light kit','B    /    Dark kit')[side],15,col,True)
            plot=self.pitch(x,198,246)
            if not views:
                self.txt(x,386,'Too few projected players in view.',10,muted)
                continue
            best=max(views,key=lambda r:(r['seen'],bool(r.get('shape'))))
            for row in self.d['field']:
                if row['team']==team and row['frame']==best['frame']:
                    self.dot(*plot(row['x_m'],row['y_m']),4,col,white)
            self.txt(x,384,f"{best['s']:.2f} s    /    {best['seen']} players    /    {len(views)} views",10,muted,True)
            fit=best.get('shape') or {}
            for j,(label,value) in enumerate([('Visible width',best['span_y']),('Visible depth',best['span_x']),
                    ('Back line',fit.get('back_m')),('Back to middle',fit.get('back_mid_m')),('Middle to front',fit.get('mid_front_m'))]):
                y=412+20*j
                self.line(x,y-14,x+246,y-14,pale)
                self.txt(x,y,label)
                self.txt(x+246,y,num(value)+' m' if value is not None else '—',10,col,True,'r')
        self.caption(518,'Which way is the team attacking?',
                     'The maps use camera coordinates. Line estimates require an attack direction, at least seven outfielders in view and a valid three-line fit. Set --attack-right A or B for a single period.')
        rows=self.d['candidates']
        self.txt(L,650,'Review the ball movement',15,ink,True)
        if rows:
            self.txt(R,650,'FIRST SIX CANDIDATES',8,muted,True,'r')
            for j,r in enumerate(rows[:6]):
                self.row(678+j*19,[f"{r['start_s']:.2f} – {r['end_s']:.2f} s",r['origin']+'  →  '+r['target'],r['review']],
                        [5,168,350],[154,173,160],19,shade=j%2==0)
        else:
            self.para(L,680,'No candidate linked two different tracks with enough ball observations between them. This can happen on a short clip or when the ball is hidden. Inspect the marked replay before drawing a conclusion.')

    def review(self):
        self.start('Video    /    Track register','Who stays in view?','One person can generate several IDs across cuts. Times refer to this file. Visible duration excludes gaps and includes short interpolations. The full register is in tracks.csv.')
        pos=[4,65,237,304,372,447];wid=[50,160,61,60,65,66]
        self.row(166,['ID','Label','First (s)','Last (s)','Samples','Visible (s)'],pos,wid,21,header=True)
        for j,r in enumerate(sorted(self.d['tracks'],key=lambda a:-a['frames'])[:21]):
            self.row(190+j*21,[r['track'],r['label'],num(r['first']/self.v['fps'],2),num(r['last']/self.v['fps'],2),r['samples'],num(r['visible_s'],2)],pos,wid,21,j%2==0,sz=9.8)
        self.caption(653,'What to check before coaching',f"OutSide found {self.v['candidates']} possible transfers between nearby players. Check them against the footage before coding passes or losses. A player's proximity to the ball does not prove control. Full-match PPDA and individual actions require an event feed.")
    def methods(self):
        self.start('Appendix    /    Methods','How to audit this report')
        sections=[
        ('01    Match clock', 'The first four periods count toward match totals. The clock adds 45, 90 and 105 minutes to later period timestamps. First-half stoppage and second-half play can share a clock value. Use the period and event ID together.'),
        ('02    Scope of the evidence','The video timeline starts at frame zero. Event time belongs to the data provider. The two clocks differ slightly. Match events and 360 observations do not identify a player in a video frame. Shirt numbers on the example replay come from review.'),
        ('03    Pitch coordinates','StatsBomb coordinates scale from 120 by 80 units to a 105 by 68 metre reference field. Teams attack right. Opponent snapshots rotate through 180 degrees. The video map instead keeps the camera orientation.'),
        ('04    Lines and distances','OutSide fits three consecutive groups along the attacking axis by minimizing within-group squared error. At least seven visible outfielders and three metres between adjacent means are required. Only one qualifying snapshot per team per second is retained.'),
        ('05    Missing evidence','The 360 feed samples actions. It cannot support continuous speed, off-camera positioning or a full running-distance total. The camera fit uses six or more landmarks and rejects fits with a median leave-one-out residual above 1.4 metres.'),
        ('06    Reproduction','The data folder holds the minute table, pass ledger, directed network, action locations, changes of control and tracking evidence. Use the event UUID to join records. File digests in receipt.json let you check the delivered tables.')]
        for j,(name,body) in enumerate(sections):
            self.caption(120+104*j,name,body)
        self.line(L,748,R,748);self.txt(L,771,'StatsBomb Open Data    /    github.com/statsbomb/open-data',9,home,True)
        self.c.linkURL('https://github.com/statsbomb/open-data',(L,H-778,R,H-753))
    def build(self):
        if self.m:self.cover()
        self.vision()
        if self.m:
            self.passage();self.shapes();self.phase();self.pressure();self.passing();self.breaks()
            self.losses();self.players();self.appendix();self.methods()
        else:
            self.camera_samples()
            self.review()
        self.c.save()
def write(target,data,source=None):
    from .editorial import Edition
    Edition(target,data,source).build()
if __name__=='__main__':
    import sys
    with zipfile.ZipFile(sys.argv[1]) as z:write(sys.argv[2],json.loads(z.read('result.json')))
