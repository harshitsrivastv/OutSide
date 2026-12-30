import {connect, MiB} from 'virtax'
import {randomBytes,createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {setTimeout as wait} from 'node:timers/promises'

export const sha = buf=>createHash('sha256').update(buf).digest('hex')
const uid=()=>randomBytes(5).toString('hex')
const sources=['__init__','analytics','review','worker'].map(name=>[name+'.py',readFileSync(new URL('../outside/'+name+'.py',import.meta.url))])
export const version=sha(Buffer.concat(sources.map(([,bytes])=>bytes))).slice(0,16)
const base='/tmp/outside/'
const log=console.log
export async function client(config) {
  const apiKey=process.env.VIRTAX_API_KEY || (config.keyFile && readFileSync(config.keyFile,'utf8').trim())
  if(!apiKey)throw Error('Set VIRTAX_API_KEY or supply --key-file at login.')
  if(!config.endpoint || !/^(?:https:\/\/[a-z0-9.-]+\/?|(?:127\.0\.0\.1|localhost))$/i.test(config.endpoint))
    throw Error('Use a localhost SSH tunnel or the HTTPS DNS endpoint of your cluster.')
  return connect({endpoint:config.endpoint,apiKey})
}
async function poll(c,m,file,timeout=120000) {
  const fs=c.machine.fs
  for(let start=Date.now();Date.now()-start<timeout;){
    if(await fs.exists(m,base+file))return fs.readText(m,base+file)
    if(await fs.exists(m,base+'failed'))throw Error('Worker failed. '+await fs.readText(m,base+'failed'))
    await wait(180)
  }
  throw Error('Worker timed out waiting for '+file)
}
export async function isolated(c,from,options,job) {
  let m
  try {
    m=await c.machine.create({...options,from})
    m=await c.machine.until(m,'running',{signal:AbortSignal.timeout(90000)})
    if(m.devices.some(d=>d.kind==='net'))throw Error('A worker must have no network interface.')
    return await job(m)
  } finally {
    if(!m)await c.disk.remove(from.disk)
    else{
      const now=await c.machine.get(m)
      if(now.phase!=='stopped'||now.wanted!=='stopped'){
        await c.machine.stop(m,{force:true,wait:true,signal:AbortSignal.timeout(40000)})
      }
      const removed=await c.machine.remove(m,{disks:'boot'})
      if(removed.left.length)throw Error('Remaining disks require review. '+removed.left.join(' '))
      log('Released    '+m.id+' + boot disk')
    }
  }
}
export async function prepare(c,architecture){
  architecture??=(await c.node.list()).find(n=>n.kind==='worker'&&n.has?.architecture)?.has.architecture ?? (process.arch==='arm64'?'arm64':'x86-64')
  const name='outside-seed-'+uid()
  const labels={app:'outside',build:version}
  log('Preparing   Python worker · 1 vCPU · 512 MiB')
  const disk=await c.disk.fromImage('docker.io/library/python:3.13-alpine',{architecture,name,labels})
  let image
  try{
    image=await c.image.oci(disk,{signal:AbortSignal.timeout(600000)})
  }catch(e){await c.disk.remove(disk);throw e}
  let pt
  try{
    return await isolated(c,image,{name,labels,cpus:1,memory:MiB(512),devices:[],
      command:['/bin/sh'],args:['-c','cd /tmp && while [ ! -f /tmp/boot ]; do sleep 0.1; done; exec /usr/local/bin/python3 -u -m outside.worker']},async m=>{
      const fs=c.machine.fs
      await fs.mkdir(m,'/tmp/outside')
      for(const [name,bytes] of sources)await fs.write(m,base+name,bytes)
      await fs.write(m,'/tmp/boot','go')
      if(await poll(c,m,'ready',30000)!=='outside-v1')throw Error('Wrong worker version')
      if(await fs.exists(m,base+'request.zip'))throw Error('Template already contains user input')
      const flush=await c.machine.exec(m,['/bin/sync'])
      if(flush.code)throw Error('Worker disk sync failed')
      log('Snapshot    Python ready · no match data')
      pt=await c.machine.capture(m,{name:'outside-'+uid(),labels})
      await c.waitForReady(pt,{signal:AbortSignal.timeout(120000)})
      log('Point       '+pt.id)
      return pt.id
    })
  }catch(e){if(pt)await c.point.remove(pt);throw e}
}
export async function template(c,id){
  if(!id)throw Error('Run outside prepare first.')
  const pt=await c.point.get(id)
  if(pt.labels?.app!=='outside'||pt.kind!=='oci')throw Error('This is not a OutSide worker point.')
  return pt
}
export async function run(c,id,input){
  const pt=await template(c,id)
  if(pt.labels.build!==version)throw Error('Worker changed. Run outside retire and outside prepare.')
  log('Point       '+pt.id)
  const start=performance.now()
  const options={name:'outside-job-'+uid(),labels:{app:'outside',build:version}}
  const disk=await c.disk.copy(pt.disks.boot,options)
  let from
  try {
    await c.waitForReady(disk,{signal:AbortSignal.timeout(90000)})
    from=await c.image.oci(disk)
  } catch(e) {await c.disk.remove(disk);throw e}
  Object.assign(options,{cpus:1,memory:MiB(512),devices:[],command:['/bin/sleep'],args:['900']})
  return isolated(c,from,options,async m=>{
    const fs=c.machine.fs
    const ms=Math.round(performance.now()-start)
    log('Booted      '+m.id+' · '+ms+' ms')
    if(!(await fs.exists(m,'/tmp/outside')))await fs.mkdir(m,'/tmp/outside')
    for(const [name,bytes] of sources) {
      if(!(await fs.exists(m,base+name)) || sha(await fs.read(m,base+name))!==sha(bytes))
        await fs.write(m,base+name,bytes)
    }
    if(await fs.exists(m,base+'request.zip')||await fs.exists(m,base+'done'))throw Error('Dirty worker refused')
    log('Isolation   No network device · private boot disk')
    await fs.write(m,base+'request.zip',input,{mode:0o600})
    const x=await c.machine.exec(m,['/bin/sh','-ec','cd /tmp && /usr/local/bin/python3 -m outside.worker outside/request.zip outside/answer.zip && sha256sum outside/answer.zip'],{signal:AbortSignal.timeout(180000)})
    if(x.code!==0)throw Error('Analysis returned '+x.code+' '+Buffer.from(x.errors).toString().slice(-600))
    const digest=Buffer.from(x.output).toString().trim().split(' ')[0]
    const output=Buffer.from(await fs.read(m,base+'answer.zip'))
    if(sha(output)!==digest)throw Error('Worker result digest mismatch')
    log('Verified    '+digest.slice(0,16)+' · SHA-256')
    return {output,proof:{engine:'virtax',point:pt.id,machine:m.id,boot_ms:ms,build:version,input:sha(input),output:digest,network_devices:0}}
  })
}
