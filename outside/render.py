"""Draw directly on the native video canvas. Keep the input audio and constant presentation rate."""
import subprocess, functools, sys
from PIL import Image, ImageDraw, ImageFont
from .tracking import *
from .review import file_hash
FONT=str(Path(__file__).resolve().parents[1]/'assets'/'Sans720.ttf')
INK=(32,25,13)
# OpenCV uses BGR. Keep the border one physical pixel at 1080p.
WHITE=(255,255,255)
BLUE=(160,63,19)
COLORS={'A':WHITE,'B':BLUE}
LIME=(66,255,200)

def shirt_or_track(t,ordinal):
    token=str(t.get('label','')).partition(' ')[0]
    if token.isascii() and token.isdecimal() and len(token)<=2 and int(token)>0:
        return str(int(token))
    return str(100+ordinal)

def team_color(tid,team):
    # The two reviewed keeper tracks have their own kit group.
    if team=='K' and tid=='GK2':return BLUE
    return COLORS.get(team,WHITE)

@functools.lru_cache(1024)
def badge(txt,sz,color):
    f=ImageFont.truetype(FONT,sz)
    x,y,r,b=f.getbbox(txt)
    pad=max(1,round(sz*.15))
    w=max(sz,r-x+pad*2);h=sz
    im=Image.new('RGB',(w,h),color[::-1])
    ImageDraw.Draw(im).text(((w-r+x)//2-x,(h-b+y)//2-y),txt,font=f,
                            fill=(INK if color==WHITE else WHITE)[::-1])
    return np.array(im)[:,:,::-1].copy()

def intersect(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def cut_data(track):
    m=track['meta']
    return track['edit_record'].get('cuts',track['cuts'])
def prepare(track):
    from .worker import timeline
    frames,balls,_=timeline(track)
    return frames,balls
class Overlay:
    def __init__(self,track,focus=None):
        self.tr=track;self.focus=focus
        self.names={t['id']:shirt_or_track(t,i) for i,t in enumerate(track['tracks'],1)}
        if focus and focus not in self.names:raise ValueError('Unknown track. Try one of '+', '.join(self.names))
        self.frames,self.balls=prepare(track);self.cuts=set(cut_data(track))
        self.slots={}
    def draw(self,im,i):
        h,w=im.shape[:2];s=w/1920;fs=max(11,round(18*h/1080));lw=max(1,round(h/1080))
        rows=self.frames[i]
        if self.focus:rows=[r for r in rows if r[0]==self.focus]
        ball=self.balls.get(i)
        if i in self.cuts:self.slots.clear()
        reserved=[(0,0,int(w*.40),int(h*.108))]
        if ball:
            bx,by=map(round,ball[:2]);reserved.append((bx-27*s,by-27*s,bx+27*s,by+27*s))
        bodies=[];boxes=[]
        for tid,team,box,c,it in rows:
            x,y,r,b=[round(z) for z in box]
            x=max(1,x-2);r=min(w-2,r+2);y=max(1,y-2);b=min(h-2,b+2)
            if r<=x or b<=y:continue
            bodies.append((x,y,r,b))
            color=team_color(tid,team)
            cv.rectangle(im,(x,y),(r,b),color,lw,cv.LINE_8)
            boxes.append((tid,color,x,y,r,b))
        for tid,color,x,y,r,b in sorted(boxes,key=lambda z:(len(self.names[z[0]]),z[0])):
            tag=badge(self.names[tid],fs,color)
            th,tw=tag.shape[:2]
            choices=[(x,y-th+1),(r-tw+1,y-th+1),(x,b),(r-tw+1,b),(x,y)]
            scored=[]
            for k,(a,d) in enumerate(choices):
                a=max(0,min(w-tw,a))
                if d<0 or d+th>h:continue
                bb=(a,d,a+tw,d+th)
                if any(intersect(bb,q)>0 for q in reserved):continue
                over=sum(intersect(bb,q) for q in bodies)
                scored.append((over+tw*th*.13*k-(10 if k==self.slots.get(tid) else 0),k,bb))
            if scored:
                _,k,bb=min(scored);a,d,aa,dd=bb
                self.slots[tid]=k;im[d:dd,a:aa]=tag;reserved.append(bb)
        if ball:
            rad=max(7,round(17*s))
            for j in range(i-1,max(-1,i-9),-1):
                if j not in self.balls or j+1 in self.cuts:break
                p,q=map(round,self.balls[j][:2])
                if math.hypot(bx-p,by-q)>rad+2:
                    cv.circle(im,(p,q),max(1,round(s*(8-i+j)*.53)),LIME,-1,cv.LINE_AA)
            cv.circle(im,(bx,by),rad,INK,lw+3,cv.LINE_AA)
            cv.circle(im,(bx,by),rad,LIME,lw+1,cv.LINE_AA)
        return im
def render(source,track,out,focus=None):
    src=Path(source).resolve();out=Path(out).resolve()
    if src==out or out.exists():raise FileExistsError(f'Refusing to overwrite {out}')
    if track.get('sha256') and file_hash(src)!=track['sha256']:raise ValueError('Source differs from the analysis input')
    m=track['meta'];overlay=Overlay(track,focus)
    cap=cv.VideoCapture(str(src));temp=out.with_suffix('.partial.mp4')
    command=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f"{m['width']}x{m['height']}",'-r',str(m['fps']),'-i','pipe:0','-i',str(src),'-map','0:v:0','-map','1:a:0?','-c:v','libx264','-threads','4','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-t',str(m['frames']/m['fps']),'-movflags','+faststart',str(temp)]
    proc=subprocess.Popen(command,stdin=subprocess.PIPE)
    try:
        for i in range(m['frames']):
            ok,frame=cap.read()
            if not ok:raise ValueError(f'Frame {i} missing')
            proc.stdin.write(memoryview(overlay.draw(frame,i)))
        proc.stdin.close()
        if proc.wait():raise RuntimeError('FFmpeg did not finish')
        if video_info(temp)['frames']!=m['frames']:raise RuntimeError('Frame count mismatch')
        temp.replace(out)
    finally:
        cap.release()
        if proc.poll() is None:proc.kill();proc.wait()
        temp.unlink(missing_ok=True)
if __name__=='__main__':render(sys.argv[1],load(sys.argv[2]),*sys.argv[3:])
