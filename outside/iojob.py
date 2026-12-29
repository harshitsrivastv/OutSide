"""Local vision and delivery. Only derived observations and optional events cross the VM boundary."""
import argparse,sys,os,zipfile,json,shutil,gzip,tempfile
from pathlib import Path
from .review import file_hash
from .analytics import load,dump
ROOT=Path(__file__).resolve().parents[1]
def package(a):
    from .tracking import video_info,build,read
    from .calibrate import calibrations
    if a.example:
        edits=load(ROOT/'examples/final-review.json')
        with gzip.open(ROOT/'examples/final-tracks.json.gz','rt') as f:cache=json.load(f)
    else:edits={}
    if a.source:
        source=Path(a.source)
        meta=video_info(source)
        sha=file_hash(source)
    elif a.example:
        meta=cache['raw']['meta'];sha=edits['input_sha256']
        print('Sample      Bundled observations only · PDF and tables · no footage')
    else:raise ValueError('Missing video')
    m=meta;duration=m['frames']/m['fps']
    print(f"Source      {m['width']} × {m['height']}   {m['frames']:,} frames   {duration:.2f} s",flush=True)
    if m['width']%2 or m['height']%2:raise ValueError('Use an even-sized, constant-frame-rate MP4.')
    if a.example:
        if sha!=edits['input_sha256']:raise ValueError('The reviewed example is tied to one exact file. Omit --example for new footage.')
        raw=cache['raw'];pitch=cache['pitch']
        if raw['meta']!=m:raise ValueError('Decoded frame metadata mismatch')
        print('Evidence    Reviewed clip · cached model tracks + pitch landmarks',flush=True)
    else:
        from .detect import run
        if a.review:
            edits=load(a.review)
            if edits.get('input_sha256')!=sha:raise ValueError('The review file must name this input_sha256')
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            for mode,stride in [('player',3),('pitch',10),('ball',4)]:
                run(source,folder/(mode+'.jsonl'),a.models,mode,stride,a.device)
            raw=build(source,folder,edits);pitch=list(read(folder/'pitch.jsonl'))
            if a.review and edits.get('raw_sha256')!=file_hash(folder/'tracks.json'):
                raise ValueError('Different model track IDs. Review the new output or use a matching detection cache.')
            if a.save_raw:shutil.copyfile(folder/'tracks.json',a.save_raw)
    fits=calibrations(pitch,m)
    packet=dict(raw=raw,edits=edits,sha256=sha,fits=fits,pitch_samples=len(pitch),cache=a.example,attack_right=a.attack_right)
    with zipfile.ZipFile(a.request,'x',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        if a.events:
            start=2084. if a.example else a.start
            if start is None:raise ValueError('Provide --start in seconds on the match clock for the event feed')
            packet['events']=dict(period=a.period,start=start,end=start+duration)
            for k in ['events','lineups','three-sixty']:
                path=Path(a.events)/(k+'.json')
                if k=='three-sixty' and not path.is_file():z.writestr(k+'.json','[]')
                else:z.write(path,k+'.json')
        z.writestr('input.json',json.dumps(packet,separators=(',',':')))
    print(f"Transfer    {Path(a.request).stat().st_size/1048576:.2f} MiB of observations · no video",flush=True)
def finish(a):
    from .render import render
    from .report import write
    dest=Path(a.dest);folder=dest/'data';folder.mkdir()
    with zipfile.ZipFile(a.answer) as z:
        if sum(i.file_size for i in z.infolist())>512*1024**2:raise ValueError('Results exceed local size limit')
        result=json.loads(z.read('result.json'))
        receipt=result['receipt']
        if file_hash(a.request)!=receipt['input']:raise ValueError('Result belongs to another job')
        for file,expected in receipt['files'].items():
            if Path(file).name!=file or not file.endswith(('.json','.csv')):raise ValueError('Invalid member name')
            p=folder/file;p.write_bytes(z.read('data/'+file))
            if file_hash(p)!=expected:raise ValueError(f'Checksum failed for {file}')
    s=result['vision']
    print(f"Coverage    {s['ball_frames']:,} ball frames · {s['calibrated']} calibrated views",flush=True)
    if result.get('match'):print(f"Event feed  {len(result['match']['passes']):,} passes · {len(result['match']['minutes'])} phase rows",flush=True)
    tr=load(folder/'tracking.json')
    write(dest/'report.pdf',result,a.source)
    print('Report      report.pdf + data/',flush=True)
    artifacts=['report.pdf']
    if a.source:
        render(a.source,tr,dest/'marked.mp4')
        artifacts.append('marked.mp4')
        print('Playback    marked.mp4 · source frame count verified',flush=True)
    receipt.update(runtime=a.runtime,output={k:file_hash(dest/k) for k in artifacts})
    dump(dest/'receipt.json',receipt)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('cmd',choices=['package','finish'])
    for name in ['source','request','answer','dest','events','models','review','runtime','save-raw']:p.add_argument('--'+name)
    p.add_argument('--device',default='auto');p.add_argument('--example',action='store_true')
    p.add_argument('--attack-right',choices=['A','B'])
    p.add_argument('--period',type=int,default=1,choices=range(1,5));p.add_argument('--start',type=float)
    a=p.parse_args()
    (package if a.cmd=='package' else finish)(a)
if __name__=='__main__':main()
