import {test} from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync, writeFileSync, existsSync, rmSync, mkdirSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {spawnSync} from 'node:child_process'
import {isolated, run, prepare, sha, version} from '../runtime/virtax.mjs'

function rig({net=false,failCreate=false,badHash=false,downloadFailure=false}={}){
  const calls=[], input=Buffer.from('request data'), output=Buffer.from('verified results')
  const files=new Map(), labels={app:'outside',build:version}
  const point={id:'point',kind:'oci',labels,disks:{boot:'seed'}}
  const c={
    node:{list:async()=>[{kind:'worker',has:{architecture:'arm64'}}]},
    disk:{
      fromImage:async(ref,o)=>{assert.equal(o.architecture,'arm64');return 'imported'},
      copy:async(d)=>{assert.equal(d,'seed');calls.push('copy');return 'private'},
      remove:async d=>calls.push('disk '+d)
    },
    point:{get:async()=>point},
    waitForReady:async()=>{},
    image:{oci:async disk=>{
      if(downloadFailure)throw Error('registry offline')
      return {disk}
    }},
    machine:{
      create:async opts=>{
        calls.push('create')
        if(failCreate)throw Error('capacity')
        assert.deepEqual(opts.devices,[])
        return {id:'test-worker'}
      },
      until:async m=>({...m,devices:net?[{kind:'net'}]:[]}),
      get:async()=>({phase:'running',wanted:'running'}),
      stop:async(m,o)=>{assert.equal(o.wait,true);calls.push('stop')},
      remove:async(m,o)=>{assert.equal(o.disks,'boot');calls.push('removed');return {left:[]}},
      capture:async()=>{calls.push('capture');return point},
      fs:{
        exists:async(m,f)=>files.has(f),
        mkdir:async(m,f)=>files.set(f,true),
        write:async(m,f,b)=>{
          files.set(f,b)
          if(f==='/tmp/boot')files.set('/tmp/outside/ready','outside-v1')
        },
        readText:async(m,f)=>files.get(f),
        read:async(m,f)=>files.get(f)
      },
      exec:async(m,cmd)=>{
        if(cmd[0]==='/bin/sync')return {code:0}
        assert.deepEqual(files.get('/tmp/outside/request.zip'),input)
        files.set('/tmp/outside/answer.zip',output)
        return {code:0,output:Buffer.from(badHash?'wrong':sha(output))}
      }
    }
  }
  return {c,calls,files,input,output}
}
test('the seed has no match input and its machine is released',async()=>{
  const {c,calls,files}=rig()
  assert.equal(await prepare(c),'point')
  assert.deepEqual(calls,['create','capture','stop','removed'])
  assert.ok(!files.has('/tmp/outside/request.zip'))
})
test('failed seed import cleans up only the new disk',async()=>{
  const {c,calls}=rig({downloadFailure:true})
  await assert.rejects(prepare(c),/registry offline/)
  assert.deepEqual(calls,['disk imported'])
})
test('per-job boot disk, checked bytes and no network',async()=>{
  const {c,calls,input,output}=rig()
  const result=await run(c,'point',input)
  assert.deepEqual(result.output,output)
  assert.equal(result.proof.output,sha(output))
  assert.equal(result.proof.network_devices,0)
  assert.deepEqual(calls,['copy','create','stop','removed'])
})
for(const [label,opts,pattern] of [['network',{net:true},/network interface/],['corrupt result',{badHash:true},/digest mismatch/]]){
  test(label+' causes rejection and cleanup',async()=>{
    const {c,calls,input}=rig(opts)
    await assert.rejects(run(c,'point',input),pattern)
    assert.deepEqual(calls,['copy','create','stop','removed'])
  })
}
test('machine creation failure cleans up only the private copy',async()=>{
  const {c,calls}=rig({failCreate:true})
  await assert.rejects(isolated(c,{disk:'private'},{},async()=>{}),/capacity/)
  assert.deepEqual(calls,['create','disk private'])
})
test('wrong video, absent point and missing clock fail before a job or download',t=>{
  const dir=mkdtempSync(join(tmpdir(),'outside-test-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  const sample=join(dir,'other.mp4')
  writeFileSync(sample,'not the example')
  const cli=(...args)=>spawnSync(process.execPath,['bin/outside.mjs',...args],{encoding:'utf8',env:{...process.env,OUTSIDE_HOME:dir,VIRTAX_API_KEY:''}})
  const reject=(...args)=>cli('analyze',sample,'--out',join(dir,'result'),...args)
  assert.match(reject('--local','--example').stderr,/one exact file/)
  assert.match(reject().stderr,/outside prepare/)
  assert.match(reject('--local','--statsbomb','1').stderr,/--start/)
  assert.ok(!existsSync(join(dir,'matches')))
  assert.ok(!existsSync(join(dir,'result')))
  assert.equal(cli('--help').status,0)
  mkdirSync(join(dir,'data'))
  writeFileSync(join(dir,'data','tracking.json'),'{}')
  writeFileSync(join(dir,'report.pdf'),'bytes')
  writeFileSync(join(dir,'receipt.json'),JSON.stringify({input:'a',runtime:'local',files:{'tracking.json':sha('{}')},output:{'report.pdf':sha('bytes')}}))
  writeFileSync(join(dir,'runtime.json'),JSON.stringify({input:'a',engine:'local'}))
  assert.equal(cli('verify',dir).status,0)
  writeFileSync(join(dir,'report.pdf'),'changed')
  assert.match(cli('verify',dir).stderr,/Checksum failed/)
})
