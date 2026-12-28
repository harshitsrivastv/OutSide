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
