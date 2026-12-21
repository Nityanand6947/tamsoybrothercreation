import test from 'node:test'
import assert from 'node:assert/strict'
import {exchange} from '../server/index.js'
import {PrivateLink} from '../src/private-link.js'
import {previewDatabase,randomKey,sha} from '../tools/drive-preview.mjs'
function scene(t){
  const {db,host,env}=previewDatabase()
  t.after(()=>db.close())
  let clock=1800000000000
  const room=sha('example'),key=randomKey()
  const hostMsg={room,seat:0,key},guestMsg={room,seat:1,key:randomKey()}
  const setup={sector:2,sky:1,weather:0,car:2}
  const create={...hostMsg,host,op:'create',setup}
  const join={...guestMsg,op:'join',pin:'0382'}
  const admit={...hostMsg,op:'admit',pin:join.pin}
  const send=async (data,options={})=>{
    const url='https://ghat.example'
    const result=await exchange(new Request(url+'/api/drive',{method:'POST',
      headers:{'Content-Type':'application/json',Origin:options.origin??url},body:JSON.stringify(data)}),env,clock)
    assert.equal(result.headers.get('Cache-Control'),'private, no-store')
    return {status:result.status,...await result.json()}
  }
  return {db,env,host,hostMsg,guestMsg,setup,create,join,admit,send,clock:()=>clock,advance:ms=>clock+=ms}
}
test('Only the private host can create a room. Codes and credentials are distinct',async t=>{
  const {db,create,send,host,hostMsg,setup}=scene(t)
  for(const payload of [{...create,host:randomKey()},{...create,host:null},{...create,seat:1}])assert.equal((await send(payload)).status,403)
  assert.equal((await send(create,{origin:'https://another.example'})).status,403)
  assert.equal((await send({...create,setup:{...setup,sector:9}})).status,400)
  const result=await send(create)
  assert.equal(result.status,200)
  assert.equal(result.pin,null)
  assert.deepEqual(result.setup,setup)
  const row=JSON.stringify(db.prepare('SELECT * FROM private_drive').get())
  for(const key of [host,hostMsg.key]){
    assert.ok(!row.includes(key))
    assert.ok(!JSON.stringify(result).includes(key))
  }
  assert.equal((await send({...hostMsg,op:'sync',key:host})).status,403)
  assert.equal((await send({...create,room:sha('another')})).error,'busy')
  assert.equal((await send(create)).status,200)
})
test('Concurrent guest claims, third player lock, confirmation and direct signalling',async t=>{
  const {send,create,hostMsg,guestMsg,join,admit,clock}=scene(t)
  await send(create)
  const intruder={...join,key:randomKey(),pin:'1111'}
  const claim=await Promise.all([send(join),send(intruder)])
  assert.deepEqual(claim.map(c=>c.status).sort(),[200,403])
  const winner=claim[0].status===200?join:intruder
  const loser=winner===join?intruder:join
  assert.equal((await send({...winner,op:'sync',frame:'[42]'})).status,403)
  assert.equal((await send({...winner,op:'admit'})).status,400)
  assert.equal((await send({...admit,pin:'2222'})).error,'away')
  const sync={...hostMsg,op:'sync'}
  assert.equal((await send(sync)).pin,winner.pin)
  const start=(await send({...admit,pin:winner.pin})).start
  assert.equal(start,clock()+4700)
  assert.equal((await send(loser)).status,403)
  assert.equal((await send({...loser,op:'sync'})).status,403)
  assert.equal((await send({...winner,op:'sync',signal:'QUJD',frame:'[1,2,3]'})).start,start)
  const response=await send({...sync,frame:'[4,5,6]',signal:'REVG'})
  assert.equal(response.signal,'QUJD')
  assert.equal(response.frame,'[1,2,3]')
  assert.equal(response.mine,null)
  assert.equal((await send({...winner,op:'resume'})).mine,'[1,2,3]')
  assert.equal((await send({...winner,op:'sync',signal:null})).frame,'[4,5,6]')
  assert.equal((await send(sync)).signal,null)
  assert.equal((await send({...loser,op:'close'})).status,403)
  assert.equal((await send({...winner,op:'close'})).status,200)
  assert.equal((await send(sync)).status,403)
})
test('Waiting, expiry, replacement, revocation and cleanup are independent of browser clocks',async t=>{
  const {send,create,hostMsg,join,admit,advance}=scene(t)
  await send(create);await send(join)
  const poll={...hostMsg,op:'sync'}
  advance(46000)
  assert.equal((await send(poll)).pin,null,'A disappeared guest must not hide the invitation')
  assert.equal((await send(admit)).error,'away')
  const other={...join,key:randomKey(),pin:'1267'}
  assert.equal((await send(other)).status,200)
  assert.equal((await send({...join,op:'sync'})).status,403)
  const replacement={...create,room:sha('new'),key:randomKey(),replace:true}
  assert.equal((await send(replacement)).status,200)
  assert.equal((await send(poll)).status,403)
  for(let i=0;i<16;i++){
    advance(60000)
    const result=await send({...replacement,op:'sync'})
    assert.equal(result.status,i>=14?403:200)
  }
  await send(create);await send(join);await send(admit)
  advance(121000)
  assert.equal((await send(poll)).status,403)
  assert.equal((await send({...join,op:'resume'})).status,403)
})
test('Server rejects oversized payloads, unexpected signals, broken fields, absent provisioning',async t=>{
  const {send,create,hostMsg,join,admit,env}=scene(t)
  await send(create);await send(join);await send(admit)
  for(const extra of [{frame:'A'.repeat(1801)},{signal:'invalid!'},{signal:'a'.repeat(13000)},{frame:{}},{room:'52'},{key:'5'},{seat:2}]){
    assert.equal((await send({...hostMsg,op:'sync',...extra})).status,400)
  }
  env.GHAT_HOST_SHA256=null
  assert.equal((await send(create)).status,503)
})


test('High-rate suspension packets are negotiated only when both releases can read them',async t=>{
  for(const a of [1,2])for(const b of [1,2]){
    const {create,join,admit,send}=scene(t)
    await send({...create,motion:a})
    const guest=await send({...join,motion:b})
    const host=await send(admit)
    assert.equal(host.status,200)
    assert.equal(guest.setup.motion,a===2&&b===2?2:undefined)
    assert.equal(host.setup.motion,guest.setup.motion)
  }
})


test('A lost create or join response retries the same seat without requiring a replacement room',async t=>{
  const {db,env,host,setup}=scene(t)
  const original=globalThis.fetch
  const a=new PrivateLink({direct:false})
  const b=new PrivateLink({code:a.code,seat:1,direct:false})
  t.after(()=>{globalThis.fetch=original;a.stop();b.stop()})
  const lost=new Map()
  globalThis.fetch=async (path,options)=>{
    const data=JSON.parse(options.body)
    const response=await exchange(new Request('https://ghat.example'+path,options),env)
    if(data.op==='join'||data.op==='create'){
      if(!lost.has(data.op)){lost.set(data.op,data);throw Error('interrupted response')}
      assert.deepEqual(data,lost.get(data.op))
    }
    return response
  }
  await a.begin('create',{host,setup})
  await b.begin('join')
  assert.equal(lost.size,2)
  assert.equal(b.pin,lost.get('join').pin)
  assert.equal(db.prepare('SELECT count(*) AS n FROM private_drive').get().n,1)
  await b.leave()
  assert.equal(db.prepare('SELECT count(*) AS n FROM private_drive').get().n,0)
})

test('Closing the interface while a create request is in flight leaves no room behind',async t=>{
  const {db,env,host,setup}=scene(t)
  const original=globalThis.fetch
  const a=new PrivateLink({direct:false})
  t.after(()=>{globalThis.fetch=original;a.stop()})
  let ready,release
  const sent=new Promise(r=>ready=r)
  const held=new Promise(r=>release=r)
  globalThis.fetch=async (path,options)=>{
    if(JSON.parse(options.body).op==='create'){ready();await held}
    return exchange(new Request('https://ghat.example'+path,options),env)
  }
  const attempt=a.begin('create',{host,setup})
  await sent
  const close=a.leave()
  release()
  await Promise.all([attempt,close])
  assert.equal(a.linked,false)
  assert.equal(db.prepare('SELECT count(*) AS n FROM private_drive').get().n,0)
})
