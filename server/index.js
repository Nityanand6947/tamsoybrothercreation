// Same-origin two-seat rendezvous. No room list, names or cumulative driving log.
// Access to the host action and each of the two seats is independent.
const invitation=15*60*1000, gap=120*1000, duration=2*60*60*1000
const hashPattern=/^[0-9a-f]{64}$/
const tokenPattern=/^[A-Za-z0-9_-]{43}$/
const validHash=s=>typeof s==='string'&&hashPattern.test(s)
const validToken=s=>typeof s==='string'&&tokenPattern.test(s)
const json=(obj,status=200)=>new Response(JSON.stringify(obj),{
  status,headers:{'Content-Type':'application/json;charset=utf-8','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'}
})
const deny=()=>json({error:'closed'},403)
const bad=()=>json({error:'request'},400)
const utf=new TextEncoder()
async function digest(key){
  const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',utf.encode(key)))
  let t=''
  for(const n of hash)t+=n.toString(16).padStart(2,'0')
  return t
}
const allowed=(s,n)=>Number.isInteger(s)&&s>=0&&s<n
function validSetup(s){
  return !!s&&allowed(s.sector,6)&&allowed(s.sky,3)&&allowed(s.weather,4)&&allowed(s.car,3)
}
async function body(req){
  if(!/^application\/json(?:\s*;|$)/i.test(req.headers.get('Content-Type')||''))return
  const max=12288
  if(+req.headers.get('Content-Length')>max||!req.body)return
  const reader=req.body.getReader(),bytes=new Uint8Array(max)
  let n=0
  for(;;){
    const {value,done}=await reader.read()
    if(done)break
    if(value.length>max-n){await reader.cancel();return}
    bytes.set(value,n);n+=value.length
  }
  return JSON.parse(new TextDecoder().decode(bytes.subarray(0,n)))
}
const columns='setup, opened, start_at, host_seen, guest_seen, pin, guest_key IS NOT NULL AS waiting'
function reply(row,host,now){
  if(!row)return deny()
  return json({now,start:row.start_at,setup:JSON.parse(row.setup),expires:row.opened+(row.start_at?duration:invitation),
    pin:row.waiting&&(!host||row.start_at||row.guest_seen>now-45000)?row.pin:null,seen:host?row.guest_seen:row.host_seen,
    frame:row.peer??null,mine:row.mine??null,signal:row.sig??null})
}
async function route(req,env,now){
  if(req.method!=='POST')return json({error:'method'},405)
  // Browser clients must be same-origin. A cookie never grants a seat.
  const origin=req.headers.get('Origin')
  if((origin&&origin!==new URL(req.url).origin)||req.headers.get('Sec-Fetch-Site')==='cross-site')return deny()
  if(!env.DB||!validHash(env.GHAT_HOST_SHA256))return json({error:'offline'},503)
  let msg
  try{msg=await body(req)}catch{return bad()}
  if(!msg||!validHash(msg.room)||!validToken(msg.key)||!allowed(msg.seat,2))return bad()
  const {room,op}=msg,host=msg.seat===0
  const key=await digest('seat/'+msg.key)
  const db=env.DB
  const get=(sql,...params)=>db.prepare(sql).bind(...params).first()
  if(op==='create'){
    if(!host||!validToken(msg.host)||await digest('host/'+msg.host)!==env.GHAT_HOST_SHA256)return deny()
    if(!validSetup(msg.setup))return bad()
    const {sector,weather,sky,car}=msg.setup
    const setup=JSON.stringify({sector,weather,sky,car,motion:msg.motion===2?2:undefined})
    // Replaying the same create request after a dropped response is harmless.
    const row=await get(`INSERT INTO private_drive(slot,room,host_key,opened,setup,host_seen)
      VALUES (1,?,?,?,?,?) ON CONFLICT(slot) DO UPDATE SET room=excluded.room, host_key=excluded.host_key,
      opened=excluded.opened, setup=excluded.setup, host_seen=excluded.host_seen, start_at=0,
      guest_key=NULL, guest_seen=0, pin=NULL, offer=NULL, answer=NULL, host_frame=NULL, guest_frame=NULL
      WHERE room<>excluded.room AND (?=1 OR host_seen<? OR opened<? OR (start_at=0 AND opened<?))
      RETURNING `+columns,room,key,now,setup,now,msg.replace===true?1:0,now-gap,now-duration,now-invitation)
    const result=row||await get('SELECT '+columns+' FROM private_drive WHERE slot=1 AND room=? AND host_key=?',room,key)
    return result?reply(result,host,now):json({error:'busy'},409)
  }
  if(op==='join'){
    if(host||typeof msg.pin!=='string'||!/^\d{4}$/.test(msg.pin))return bad()
    // A single atomic claim closes the second place to every other device.
    // Both endpoints must understand the wheel/engine telemetry. Guests
    // running a cached first release keep the original message layout.
    const row=await get(`UPDATE private_drive SET guest_seen=?, guest_key=?, pin=?,
      setup=CASE WHEN ?=2 THEN setup ELSE json_remove(setup,'$.motion') END
      WHERE slot=1 AND room=? AND opened>? AND host_seen>? AND start_at=0
      AND (guest_key IS NULL OR guest_key=? OR guest_seen<?) RETURNING `+columns,
      now,key,msg.pin,msg.motion===2?2:1,room,now-invitation,now-gap,key,now-45000)
    return reply(row,false,now)
  }
  const who=host?'host':'guest',other=host?'guest':'host'
  const owned='slot=1 AND room=? AND '+who+'_key=?'
  if(op==='close'){
    const row=await get('DELETE FROM private_drive WHERE '+owned+' RETURNING slot',room,key)
    return row?json({closed:true}):deny()
  }
  if(op==='admit'){
    if(!host||typeof msg.pin!=='string'||!/^\d{4}$/.test(msg.pin))return bad()
    const row=await get(`UPDATE private_drive SET start_at=CASE WHEN start_at=0 THEN ? ELSE start_at END,
      host_seen=? WHERE `+owned+` AND pin=? AND guest_key IS NOT NULL AND guest_seen>?
      AND opened>? AND (start_at>0 OR opened>?) RETURNING `+columns,
      now+4700,now,room,key,msg.pin,now-45000,now-duration,now-invitation)
    if(!row)return json({error:'away'},409)
    return reply(row,true,now)
  }
  if(op!=='sync'&&op!=='resume')return bad()
  const fields=[who+'_seen=?'],args=[now]
  if(msg.frame!=null){
    if(typeof msg.frame!=='string'||msg.frame.length>1800||!/^[\x20-\x7e]+$/.test(msg.frame))return bad()
    fields.push(who+'_frame=?');args.push(msg.frame)
  }
  if(msg.signal!==undefined){
    if(msg.signal!==null&&(typeof msg.signal!=='string'||msg.signal.length>9728||!/^[A-Za-z0-9+/=]+$/.test(msg.signal)))return bad()
    fields.push((host?'offer':'answer')+'=?');args.push(msg.signal)
  }
  // The relay is a single overwrite-only frame per car. No signalling,
  // position data or network addresses are exchanged before approval.
  const returning=columns+', '+other+'_frame AS peer, '+(host?'answer':'offer')+' AS sig'+
    (op==='resume'?', '+who+'_frame AS mine':'')
  const row=await get('UPDATE private_drive SET '+fields.join(', ')+' WHERE '+owned+
    (fields.length>1?' AND start_at>0':'')+
    ' AND opened>? AND host_seen>? AND ((start_at=0 AND opened>?) OR (start_at>0 AND guest_seen>?)) RETURNING '+returning,
    ...args,room,key,now-duration,now-gap,now-invitation,now-gap)
  return reply(row,host,now)
}
export async function exchange(request,env,now=Date.now()){
  try{return await route(request,env,now)}
  catch{return json({error:'unavailable'},503)}
}
// The site build supplies the HTML shell. Static assets remain CDN files.
const rootPage=null
export default {
  async fetch(request,env){
    const path=new URL(request.url).pathname
    if(path==='/api/drive')return exchange(request,env)
    if(rootPage&&(path==='/'||path==='/index.html')&&['GET','HEAD'].includes(request.method)){
      return new Response(request.method==='HEAD'?null:rootPage,{headers:{
        'Content-Type':'text/html;charset=utf-8','Cache-Control':'no-cache','Referrer-Policy':'no-referrer',
        'Permissions-Policy':'camera=(), microphone=(), geolocation=()'
      }})
    }
    if(env.ASSETS)return env.ASSETS.fetch(request)
    return new Response('Not found',{status:404})
  }
}
