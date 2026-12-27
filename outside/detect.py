"""Run the three Roboflow football models. Never silently substitute a different model."""
import os, json, time, sys, argparse
from pathlib import Path
import cv2 as cv
import numpy as np
os.environ.setdefault('YOLO_OFFLINE','true')
cv.setNumThreads(2)

def video_info(path):
    video = cv.VideoCapture(str(path))
    if not video.isOpened(): raise ValueError(f'Cannot read {path}')
    fps = video.get(cv.CAP_PROP_FPS)
    frames = int(video.get(cv.CAP_PROP_FRAME_COUNT))
    w,h = (int(video.get(x)) for x in [cv.CAP_PROP_FRAME_WIDTH,cv.CAP_PROP_FRAME_HEIGHT])
    video.release()
    if fps<=0 or frames<=0: raise ValueError('No frames or invalid frame rate')
    return dict(fps=fps,frames=frames,width=w,height=h)

def run(source, dest, models, mode='player',stride=3, device='auto',size=1280, limit=None,model=None):
    if model is None:
        import torch
        from ultralytics import YOLO
        if device=='auto':
            device='mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
        weights=Path(models)/(mode+'.pt')
        if not weights.is_file(): raise FileNotFoundError(f'Missing {weights}. Run outside setup.')
        model=YOLO(str(weights))
    meta=video_info(source)
    w,h=meta['width'],meta['height']
    cap=cv.VideoCapture(str(source))
    out=Path(dest); out.parent.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter()
    step=0
    with out.open('w') as fp:
        for i in range(min(limit or meta['frames'],meta['frames'])):
            if not cap.grab():break
            if i%stride:continue
            ok,frame=cap.retrieve()
            if not ok: raise ValueError(f'Bad frame at {i}')
            entry={'f':i}
            if mode=='ball':
                # Overlapping crops preserve the size of a distant ball.
                cw,ch=round(.55*w),round(.56*h)
                tiles=[(x,y,cw,ch) for y in [0,h-ch] for x in [0,w-cw]]
                batch=[cv.resize(frame[y:y+ch,x:x+cw],(640,640)) for x,y,_,_ in tiles]
            elif mode=='pitch':batch=[cv.resize(frame,(640,640))]
            else:batch=[frame]
            kwargs=dict(imgsz=size if mode=='player' else 640,device=device,conf=.06 if mode!='pitch' else .2,
                        verbose=False,iou=.5)
            if device!='cpu': kwargs['half']=True
            pred=model.predict(batch,**kwargs)
            if mode=='pitch':
                if len(pred[0].boxes):
                    a=pred[0].keypoints.data[0].cpu().numpy().astype(float)
                    a[:,:2]*=[w/640,h/640]
                    entry['k']=a.round(4).tolist()
                else:entry['k']=[]
            else:
                data=[]
                for k,row in enumerate(pred):
                    for x,y,r,b,c,label in row.boxes.data.cpu().tolist():
                        if mode=='ball':
                            xx,yy,cw,ch=tiles[k]
                            x,r=xx+x*cw/640,xx+r*cw/640
                            y,b=yy+y*ch/640,yy+b*ch/640
                        data.append([round(x,2),round(y,2),round(r,2),round(b,2),round(c,4),int(label)])
                entry['boxes']=data
            print(json.dumps(entry,separators=(',',':')),file=fp,flush=True)
            if step%25==0:print(f'{mode}  {i}/{meta["frames"]}  {time.perf_counter()-start:.1f}s',flush=True)
            step+=1
    cap.release()
    if not step: raise RuntimeError('No frames decoded')
    print(f'{mode}  {step} samples in {time.perf_counter()-start:.1f}s',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['source','dest','models','mode']:p.add_argument(name)
    p.add_argument('--stride',type=int,default=3);p.add_argument('--size',type=int,default=1280)
    p.add_argument('--device',default='auto')
    run(**vars(p.parse_args()))
