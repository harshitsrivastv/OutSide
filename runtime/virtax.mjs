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
