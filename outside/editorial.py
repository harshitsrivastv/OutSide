"""A4 match edition. Photographs stay on the client. The base charts use the original coordinates."""
from io import BytesIO
from reportlab.lib.utils import ImageReader
from .report import (Book, W,H,L,R,D,ASSETS,home,away,ink,muted,white,grid,
                     pdfmetrics,simpleSplit,HexColor,each,chunk,clock)
blue='#007DBB'
gold='#FFC438'
navy='#07365A'
from reportlab.pdfbase.ttfonts import TTFont
serif='LiberationSerif'
pdfmetrics.registerFont(TTFont(serif,str(ASSETS/'LiberationSerif-Regular.ttf')))

class Edition(Book):
    def __init__(self,file,data,source=None):
        super().__init__(file,data)
        self.source=source
        self.c.setCreator('OutSide')
        self.c.setTitle((' v '.join(self.teams) if self.m else 'Video review')+' | OutSide match report')
        self.c.setSubject('Football analysis and tracking evidence')
        self.sections=[]
        self.indexed=bool(self.m)
        self._plan()

    def _plan(self):
        if not self.m:return
        m=self.m
        self.contents=[[],[],[]]
        i=3
        def add(col,name,n=1):
            nonlocal i
            if n:
                self.contents[col].append((name,i,i+n-1))
                i+=n
        add(0,'The selected play')
        add(0,'Tracking audit')
        add(0,'Pass by pass',len(chunk(m['clip']['passes'],16)))
        add(0,'The two teams')
        complete=[r for r in m['observed'] if r['seen']==10]
        add(0,'Defensive shape',int(any(r['phase']=='OOP' for r in complete)))
        add(0,'With and without the ball',int(bool(complete)))
        add(0,'Pressing')
        for t in self.teams:add(1,t+' passing')
        add(1,'Line breaks')
        add(1,'Turnovers')
        add(1,'The players')
        for t in self.teams:
            rows=each(each(m['players'],'team',t),'phase','IP')
            add(1,t+' player maps',1+len(chunk(rows,6)))
        for t in self.teams:
            rows=each(m['minutes'],'team',t)
            pairs=min(len(each(rows,'phase','IP')),len(each(rows,'phase','OOP')))
            add(2,t+' by minute',(pairs+35)//36)
        add(2,'Methods and sources')
        self.last=i

    def _leaf(self,name):
        if self.n:self.c.showPage()
        self.n+=1;self.sections.append(name)
        key='page'+str(self.n)
        self.c.bookmarkPage(key)
        self.c.addOutlineEntry(name,key,level=0,closed=False)
        self.rect(0,0,W,H,white)

    def _logo(self,x,y,k,col):
        for j in range(3):self.line(x+j*5*k,y+1*k,x+(6+j*5)*k,y-12*k,col,3.1*k)
        self.txt(x+23*k,y,'OutSide',14*k,col,True)

    def _footer(self):
        if self.m:
            self.c.drawImage(str(ASSETS/'statsbomb.png'),L,H-821,54,8.65,mask='auto')
            self.txt(L+61,821,'Open Data',8.2,muted)
        else:self.txt(L,821,'OutSide   /   Video analysis',9,ink,True)
        self.txt(W/2,821,str(self.n),9.8,ink,True,'c')
        if self.indexed and self.n!=2:
            self.arrow((R-75,818),(R-66,818),navy,1.1,3.3)
            self.txt(R,821,'Back to index',8.7,navy,True,'r')
            self.c.linkAbsolute('Back to index','page2',(R-89,H-833,R,H-801),thickness=0)

    def para(self,x,y,s,w=D,sz=11,col=muted,leading=None):
        size=sz*1.075
        self.c.setFont(serif,size);self.c.setFillColor(HexColor(col))
        for line in simpleSplit(s,serif,size,w):
            self.c.drawString(x,H-y,line);y+=leading or size*1.31
        return y

    def caption(self,y,title,txt):
        # Titles sit in one of the three columns. The explanation spans the other two.
        count=simpleSplit(title,'bold',12.1,146)
        for i,k in enumerate(count):self.txt(L,y+18+i*15.4,k,12.1,navy,True)
        end=self.para(L+181,y+18,txt,D-181,10.6,ink,14.1)
        self.line(L+167,y+7,L+167,max(y+40,end-10,y+23+(len(count)-1)*15.4),navy,.8)

    def start(self,section,title='',sub=''):
        items=[x.strip() for x in section.split('/')]
        name=title or 'The selected play'
        if items[0] in ['Appendix','Players'] and len(items)>2:
            name+='   /   '+' '.join(items[1:])
        self._leaf(name)
        self._footer()
        self._logo(L+1,39,.88,navy)
        if not title:
            self.txt(R,40,section.replace('    /    ','   /   '),9,navy,True,'r',362)
            self.line(L,53,R,53,navy,.65)
            return
        # The coloured tab is aligned to the last column, flush with the paper edge.
        w=148; x=R-w
        yellow=self.n%2==0
        bg,fg=(gold,navy) if yellow else (blue,white)
        self.rect(x,0,w,85,bg)
        self.txt(x+10,37,items[0].upper(),8.5,fg,True,width=w-20)
        self.txt(x+10,68,'  /  '.join(items[1:]),13.7,fg,True,width=w-20)
        self.txt(L,83,title,26,navy,True,width=x-L-15)
        self.line(L,95,L+min(x-L-12,pdfmetrics.stringWidth(title,'bold',26)),95,navy,.85)
        if sub:self.para(L,116,sub,D,10.7,ink,14.1)

    def _picture(self,frame,x,y,w,h,cx=.5,top=.12):
        if not self.source:return False
        import cv2
        cap=cv2.VideoCapture(str(self.source))
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES,max(0,min(int(frame),self.v['frames']-1)))
            ok,src=cap.read()
        finally:cap.release()
        if not ok:return False
        rows,cols=src.shape[:2]
        sy=round(rows*top)
        rr=rows-sy
        ww=min(cols,round(rr*w/h));hh=min(rr,round(ww*h/w))
        sx=min(cols-ww,max(0,round(cx*cols-.5*ww)))
        sy+=(rr-hh)//2
        ok,jpg=cv2.imencode('.jpg',src[sy:sy+hh,sx:sx+ww],[cv2.IMWRITE_JPEG_QUALITY,96])
        if not ok:return False
        self.c.drawImage(ImageReader(BytesIO(jpg.tobytes())),x,H-y-h,w,h)
        return True

    def _tint(self,x,y,w,h,a,b):
        # A soft mask keeps the full photograph visible under the cover type.
        from PIL import Image
        ramp=Image.new('RGBA',(1,512))
        ramp.putdata([(0,21,47,round(255*(a+(b-a)*j/511))) for j in range(512)])
        self.c.drawImage(ImageReader(ramp),x,H-y-h,w,h,mask='auto')

    def _fallback(self,x,y,w,h):
        self.rect(x,y,w,h,navy)
        self.c.saveState()
        path=self.c.beginPath();path.rect(x,H-y-h,w,h);self.c.clipPath(path,stroke=0)
        cx=x+w*.45;cy=y+h*.39
        self.line(x,cy,x+w,cy,'#237099',1.25)
        self.dot(cx,cy,w*.29,None,'#237099',1.25)
        self.dot(cx,cy,4,white)
        self.line(x+w*.12,y+h*.12,x+w*.78,y+h*.12,'#237099',1.25)
        self.rect(x+w*.21,y+h*.12,w*.48,h*.105,None,'#237099',1.25)
        self.c.restoreState()

    def _front(self):
        self._leaf('OutSide   /   Match report')
        if self._picture(1183 if self.final else self.v['frames']*.6,0,0,W,H,.534 if self.final else .5):
            self._tint(0,0,W,240,.74,0)
            self._tint(0,315,W,H-315,0,.96)
        else:self._fallback(0,0,W,H)
        self._logo(L+1,66,1.47,white)
        self.txt(R,63,'MATCH REPORT' if self.m else 'VIDEO REPORT',10,white,True,'r')
        self.rect(L,524,52,5,gold)
        if self.final:
            self.txt(L,562,'2022 FIFA WORLD CUP FINAL',12,white,True)
        else:self.txt(L,562,'FOOTBALL ANALYSIS',12,white,True)
        titles=self.teams if self.m else ['Video','analysis']
        for i,s in enumerate(titles):
            self.txt(L-2,637+68*i,('v ' if i and self.m else '')+s,62,white,True,width=D)
        if self.final:
            self.txt(L,779,'Lusail Stadium     /     18 December 2022',13,white,True)
        else:
            self.txt(L,779,f"{self.v['frames']:,} frames    /    {self.v['width']} × {self.v['height']}",13,white,True)
        if self.m:self.c.linkAbsolute('Open index','page2',(0,0,W,H),thickness=0)

    def _index(self):
        self._leaf('Index')
        step=(D-148)/2
        self.rect(L,0,148,188,blue);self.txt(L+8,166,'Index',30,white,True)
        self.rect(R-148,541,148,H-541,gold)
        self._logo(R-129,795,1.01,navy)
        self.txt(W/2,821,'2',10,ink,True,'c')
        for k,col in enumerate(self.contents):
            x=L+k*step
            if k:self.line(x-18,227,x-18,733,navy,.85)
            for j,(name,a,b) in enumerate(col):
                y=238+71*j
                self.line(x+1,y-10,x+1,y+1,blue,1.8)
                self.txt(x+8,y,name,10.35,navy,True,width=143)
                self.para(x+8,y+24,f'Page {a}' if a==b else f'Pages {a} - {b}',137,10.3,ink)
                self.c.linkAbsolute(name,'page'+str(a),(x,H-y-34,x+154,H-y+17),thickness=0)

    def _feature(self,players=False):
        a,b=self.m['summary']
        self._leaf('The players' if players else 'The two teams')
        fg,bg=(navy,gold) if players else (white,blue)
        frame=(430 if players else 475) if self.final else self.v['frames']*(.72 if players else .27)
        if not self._picture(frame,0,0,371,H,.697 if players and self.final else .54):
            self._fallback(0,0,371,H)
        self.rect(L,471,150,H-471,bg)
        self.rect(405,0,152,152,blue if players else gold)
        self.txt(L+10,519,'The',25,fg,True)
        self.txt(L+10,550,'players' if players else 'two teams',25,fg,True,width=130)
        if players:
            n=len({s['pid'] for s in self.m['players']})
            self.para(L+10,594,'The maps show where players received the ball, carried it, passed or shot. Use the averages to compare their roles in and out of possession.',128,11.6,fg,17.9)
            self.txt(L+10,804,f'{n} players',12,fg,True)
        else:
            self.para(L+10,594,'Compare how high each side pressed, where the defenders stood and which passing lanes opened up when the ball changed hands.',128,11.6,fg,17.9)
            self.txt(L+10,804,'Team analysis',12,fg,True)
        x=405
        self.txt(x,202,'On the ball' if players else 'Match figures',17,navy,True)
        self.line(x,213,R,213,navy,.8)
        for j,team in enumerate([a,b]):
            y=250+231*j;side=team['name']
            self.txt(x,y,side,14,navy,True,width=150)
            if players:
                q=[r for r in self.m['players'] if r['team']==side and r['phase']=='IP']
                if not q:continue
                r=max(q,key=lambda z:z['touches'])
                top=max(q,key=lambda z:z['completed'])
                from .report import fmt
                items=[(r['touches'],'recorded actions by '+fmt(r['player'])),(top['completed'],'passes completed by '+fmt(top['player']))]
            else:
                items=[(team['shots'],f"shots, including {team['goals']} goals"),(team['complete'],f"completed passes from {team['passes']} attempts")]
            for i,(val,desc) in enumerate(items):
                self.txt(x,y+39+82*i,str(val),25,blue,False)
                self.para(x,y+58+82*i,desc,149,10.4,ink,13.6)
        self.line(x,711,R,711,navy,.65)
        self.para(x,733,'Counts cover the supplied events. Penalty shootout kicks are excluded.',150,10.1,ink,13.6)
        self.txt(x,818,str(self.n),9.4,ink,True)
        self.txt(R,818,'Back to index',9,navy,True,'r')
        self.c.linkAbsolute('Index','page2',(R-100,10,R,40),thickness=0)

    def _back(self):
        self._leaf('OutSide   /   Credits')
        if self._picture(209 if self.final else self.v['frames']*.4,0,0,W,H,.46,.31):
            self._tint(0,0,W,H,.22,.8)
        else:self.rect(0,0,W,H,navy)
        self._logo(L+1,416,2.0,white)
        self.rect(L,678,42,4,gold)
        self.txt(L,716,'Match analysis',13,white,True)
        self.para(L,742,'Match events and 360 snapshots provided by StatsBomb Open Data.',300,11.2,white)
        if self.final and self.source:
            self.para(L,788,'Match photography from the supplied FIFA broadcast excerpt.',370,10.6,white)
        self.c.linkAbsolute('Return to index','page2',(0,0,W,H),thickness=0)

    def build(self):
        self._front()
        if self.m:
            self._index()
            self.cover()
        self.vision()
        if self.m:
            self.passage()
            self._feature()
            self.shapes();self.phase();self.pressure()
            self.passing();self.breaks();self.losses()
            self._feature(True)
            self.players();self.appendix();self.methods()
            self._back()
            if self.n!=self.last:raise ValueError('Index and report pagination disagree')
        else:
            self.camera_samples();self.review()
        self.c.save()
