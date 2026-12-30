#!/usr/bin/env node
import {parseArgs} from 'node:util'
import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'
import {createHash} from 'node:crypto'
import {spawnSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import {client,prepare,run,template,sha} from '../runtime/virtax.mjs'

const root=fileURLToPath(new URL('..',import.meta.url))
const home=path.resolve(process.env.OUTSIDE_HOME||path.join(os.homedir(),'.config','outside'))
const cfg=path.join(home,'session.json')
const models=path.resolve(process.env.OUTSIDE_MODELS||path.join(home,'models'))
const py=path.join(home,'env','bin','python')
const python=process.env.OUTSIDE_PYTHON||(fs.existsSync(py)?py:'python3')
const env={...process.env,PYTHONPATH:root,YOLO_CONFIG_DIR:path.join(home,'yolo'),YOLO_OFFLINE:'true',MPLCONFIGDIR:path.join(home,'mpl'),OMP_NUM_THREADS:'3',OPENBLAS_NUM_THREADS:'1'}
delete env.VIRTAX_API_KEY
const log=console.log
function shell(exe,args){
  const p=spawnSync(exe,args,{stdio:'inherit',env})
  if(p.error)throw p.error
  if(p.status!==0)throw Error(exe+' exited with '+(p.status??p.signal))
}
function invoke(mod,...args){shell(python,['-u','-m','outside.'+mod,...args])}
const session=()=>fs.existsSync(cfg)?JSON.parse(fs.readFileSync(cfg,'utf8')):{}
const write=(file,obj)=>fs.writeFileSync(file,JSON.stringify(obj,null,2)+'\n',{mode:0o600})
function save(session){write(cfg+'.new',session);fs.renameSync(cfg+'.new',cfg)}
async function withClient(config,fn){
  if(!config.endpoint)throw Error('Set VIRTAX_API and VIRTAX_API_KEY, run outside login, or use --local.')
  const c=await client(config)
  try{return await fn(c)}finally{await c.close()}
}
async function fileDigest(file){
  const hash=createHash('sha256')
  for await(const chunk of fs.createReadStream(file))hash.update(chunk)
  return hash.digest('hex')
}
async function verify(dir){
  const read=name=>JSON.parse(fs.readFileSync(path.join(dir,name),'utf8'))
  const manifest=read('receipt.json'),proof=read('runtime.json')
  if(!manifest.input || manifest.input!==proof.input || manifest.runtime!==proof.engine)
    throw Error('Runtime and receipt disagree')
  if(!manifest.output?.['report.pdf'] || !manifest.files?.['tracking.json'])throw Error('Incomplete receipt')
  let count=0
  for(const [base,files] of [['data',manifest.files],['',manifest.output]]){
    for(const [name,hash] of Object.entries(files)){
      if(!/^[a-z0-9-]+\.(csv|json|pdf|mp4)$/.test(name))throw Error('Invalid receipt entry')
      if(await fileDigest(path.join(dir,base,name))!==hash)throw Error('Checksum failed for '+name)
      count++
    }
  }
  log('Verified    '+count+' files · SHA-256 · '+proof.engine)
}
async function dataset(id){
  if(!/^\d+$/.test(id))throw Error('Supply a StatsBomb Open Data match number')
  const folder=path.join(home,'matches',id)
  fs.mkdirSync(folder,{recursive:true})
  for(const name of ['events','lineups','three-sixty']){
    const file=path.join(folder,name+'.json')
    if(fs.existsSync(file))continue
    const response=await fetch('https://raw.githubusercontent.com/statsbomb/open-data/master/data/'+name+'/'+id+'.json',{signal:AbortSignal.timeout(120000)})
    if(response.status===404&&name==='three-sixty')continue
    if(!response.ok)throw Error('StatsBomb '+name+' returned '+response.status)
    const bytes=Buffer.from(await response.arrayBuffer())
    if(!Array.isArray(JSON.parse(bytes)))throw Error('Invalid event feed')
    fs.writeFileSync(file,bytes,{mode:0o600})
  }
  return folder
}
const usage=[
'OUTSIDE   /   Football analysis',
'',
'  outside setup [--lite]                 Install Python dependencies and models',
'  outside login [--endpoint HOST] [--key-file FILE]',
'  outside prepare                        Capture a clean Virtax point',
'  outside sample --out DIR [--local]      Rebuild the example PDF and tables without video',
'  outside analyze MATCH.mp4 --out DIR    Run a private job on Virtax',
'     [--local] [--device auto|cpu|mps|cuda] [--attack-right A|B]',
'     [--statsbomb ID --start SEC --period 1] [--events DIR] [--review JSON]',
'     [--example]   Use reviewed Argentina v France tracks and match 3869685',
'  outside focus MATCH.mp4 --from DIR --player ID --out REPLAY.mp4',
'  outside verify DIR                     Check files against the job receipt',
'  outside status | retire | logout',
'',
'  Video and rendering stay local. The worker receives observations and optional match events.',
].join('\n')
async function main(){
  const options=Object.fromEntries(['endpoint','key-file','device','out','events','statsbomb','period','start','attack-right','from','player','review'].map(k=>[k,{type:'string'}]))
  for(const flag of ['local','help','example','lite','version'])options[flag]={type:'boolean'}
  const {positionals:[command,source,...rest],values:a}=parseArgs({options,allowPositionals:true})
  if(a.version){log(JSON.parse(fs.readFileSync(path.join(root,'package.json'),'utf8')).version);return}
  if(!command||a.help||command==='help'){log(usage);return}
  if(rest.length)throw Error('Unexpected arguments. Quote paths containing spaces.')
  fs.mkdirSync(home,{recursive:true,mode:0o700})
  const config=session()
  // Explicit environment configuration can start a job without a login step.
  if(!config.endpoint && process.env.VIRTAX_API_KEY && process.env.VIRTAX_API)
    config.endpoint=process.env.VIRTAX_API
  if(command==='setup'){
    shell('uv',['venv','--allow-existing','--python','3.13',path.join(home,'env')])
    const install=['pip','install','--python',py,'-r',path.join(root,'requirements.txt')]
    if(!a.lite)install.push('ultralytics==8.4.262','gdown==7.0.1')
    shell('uv',install)
    if(!a.lite)shell(py,[path.join(root,'tools','weights.py'),models])
    log('Ready       '+(a.lite?'reviewed footage':'fresh inference and reviewed footage'))
    return
  }
  if(command==='login'){
    const endpoint=a.endpoint||process.env.VIRTAX_API||'127.0.0.1'
    if(config.point&&config.endpoint!==endpoint)throw Error('Retire the previous worker point first.')
    const next={...config,endpoint,keyFile:a['key-file']?path.resolve(a['key-file']):config.keyFile}
    await withClient(next,async c=>{
      const nodes=await c.node.list()
      log('Signed in   Virtax · '+nodes.map(n=>n.name).join(' / '))
      save(next)
    })
    return
  }
  if(command==='logout'){
    if(config.point)throw Error('Run outside retire before logout to remove the saved point.')
    fs.rmSync(cfg,{force:true});log('Signed out');return
  }
  if(command==='verify'&&source)return verify(path.resolve(source))
  if(command==='prepare'||command==='retire'||command==='status'){
    return withClient(config,async c=>{
      if(command==='prepare'){
        if(config.point){await template(c,config.point);log('Point       '+config.point);return}
        config.point=await prepare(c);save(config);return
      }
      if(command==='retire'){
        const pt=await template(c,config.point);await c.point.remove(pt)
        delete config.point;save(config);log('Retired     '+pt.id);return
      }
      const owned=x=>x.filter(m=>m.labels?.app==='outside')
      const list=owned(await c.machine.list())
      const disks=owned(await c.disk.list())
      log('Workers     '+list.length+' OutSide machines · '+disks.length+' labelled disks')
      log('Point       '+(config.point||'none'))
    })
  }
  const sample=command==='sample'
  if(!a.out||!(sample?!source:source&&['analyze','focus'].includes(command)))throw Error(usage)
  if(sample)a.example=true
  const input=source?path.resolve(source):null,dest=path.resolve(a.out)
  if(input&&!fs.statSync(input).isFile())throw Error('Input must be a video file')
  if(fs.existsSync(dest))throw Error('Output already exists. Choose a new --out path.')
  if(command==='focus'){
    if(!a.from||!a.player)throw Error('Use --from JOB and --player ID')
    fs.mkdirSync(path.dirname(dest),{recursive:true})
    invoke('render',input,path.resolve(a.from,'data/tracking.json'),dest,a.player)
    log('Focus       '+a.player+' · '+path.basename(dest)+' · offline')
    return
  }
  if(!a.local&&!config.point)throw Error('Run outside prepare first, or choose --local.')
  if(a.example&&[a.review,a.statsbomb,a.start,a.period].some(Boolean))throw Error('The example already specifies the review and match clock.')
  if(a.events&&a.statsbomb)throw Error('Supply a local --events directory or a --statsbomb ID.')
  if(!a.example && (a.events||a.statsbomb) && (!a.start||!Number.isFinite(Number(a.start))||Number(a.start)<0))
    throw Error('Use --start with the match clock in seconds, e.g. --period 2 --start 2700.')
  if(!a.example && !a.events&&!a.statsbomb&&(a.start||a.period))throw Error('Supply the event source for this match clock.')
  if(input&&a.example){
    const review=JSON.parse(fs.readFileSync(path.join(root,'examples','final-review.json'),'utf8'))
    if(await fileDigest(input)!==review.input_sha256)throw Error('The reviewed example is tied to one exact file. Omit --example for new footage.')
  }
  const sourceArgs=input?['--source',input]:[]
  const opts=[...sourceArgs,'--models',models]
  if(a.example)opts.push('--example')
  for(const k of ['review','device','period','start','attack-right'])if(a[k])opts.push('--'+k,a[k])
  const events=a.events||(a.example||a.statsbomb?await dataset(a.statsbomb||'3869685'):null)
  if(events)opts.push('--events',path.resolve(events))
  const job=fs.mkdtempSync(path.join(os.tmpdir(),'outside-'))
  const req=path.join(job,'request.zip'),res=path.join(job,'result.zip')
  fs.mkdirSync(path.dirname(dest),{recursive:true})
  const stage=fs.mkdtempSync(path.join(path.dirname(dest),'.outside-'))
  try{
    invoke('iojob','package',...opts,'--request',req,'--save-raw',path.join(stage,'raw-tracks.json'))
    let proof
    if(a.local){
      log('Runtime     Local Python · no Virtax call')
      invoke('worker',req,res)
      proof={engine:'local',input:sha(fs.readFileSync(req)),output:sha(fs.readFileSync(res))}
    }else{
      const result=await withClient(config,c=>run(c,config.point,fs.readFileSync(req)))
      fs.writeFileSync(res,result.output,{mode:0o600})
      proof=result.proof
    }
    write(path.join(stage,'runtime.json'),proof)
    invoke('iojob','finish',...sourceArgs,'--dest',stage,'--request',req,'--answer',res,'--runtime',proof.engine)
    fs.renameSync(stage,dest)
    log('Saved       '+path.basename(dest)+'/')
  }finally{
    fs.rmSync(job,{force:true,recursive:true})
    if(fs.existsSync(stage))fs.rmSync(stage,{force:true,recursive:true})
  }
}
main().then(()=>process.exit(0),e=>{console.error('OutSide  '+e.message);process.exit(1)})
