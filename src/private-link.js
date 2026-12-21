// An invitation lives in the URL fragment. It is never a query parameter,
// an analytics event or part of the solo game's preferences.
const alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
const random=n=>crypto.getRandomValues(new Uint8Array(n))
const base64=data=>btoa(String.fromCharCode(...new Uint8Array(data)))
const bytes=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0))
const utf=new TextEncoder()
const digest=text=>crypto.subtle.digest('SHA-256',utf.encode(text))
const hex=raw=>Array.from(new Uint8Array(raw),v=>v.toString(16).padStart(2,'0')).join('')
export const newTicket=()=>base64(random(32)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=/g,'')
export const newRoom=()=>Array.from(random(12),v=>alphabet[v&31]).join('')
export const validTicket=s=>typeof s==='string'&&/^[A-Za-z0-9_-]{43}$/.test(s)
export const roomText=code=>code.match(/.{1,4}/g)?.join(' ')||''
export function normalizeCode(s){
  const value=String(s).trim().split(/#join=/i).at(-1).toUpperCase().replace(/[\s-]/g,'')
  return /^[A-HJ-NP-Z2-9]{12}$/.test(value)?value:''
}
export function arrival(hash){
  const p=new URLSearchParams(hash.replace(/^#/,''))
  const host=p.get('host')
  return {host:validTicket(host)?host:'',code:normalizeCode(p.get('join')||'')}
}
async function signalCipher(code){
  const key=await crypto.subtle.importKey('raw',await digest('signal/1/'+code),'AES-GCM',false,['encrypt','decrypt'])
  return {
    async seal(msg){
      const iv=random(12)
      const data=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,utf.encode(JSON.stringify(msg)))
      const packet=new Uint8Array(data.byteLength+12)
      packet.set(iv);packet.set(new Uint8Array(data),12)
      return base64(packet)
    },
    async read(s){
      const data=bytes(s)
      const value=await crypto.subtle.decrypt({name:'AES-GCM',iv:data.subarray(0,12)},key,data.subarray(12))
      return JSON.parse(new TextDecoder().decode(value))
    }
  }
}
function gathered(pc){
  return new Promise(resolve=>{
    let timer=setTimeout(done,2100)
    function done(){
      clearTimeout(timer)
      pc.onicegatheringstatechange=null
      resolve()
    }
    pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==='complete')done()}
    pc.onicegatheringstatechange()
  })
}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))

// One unreliable, unordered data channel for fresh positions. Snapshots carry
// unacknowledged contact impulses until the other car has applied them once.
// No microphone, camera, contact list, chat or third-party signalling service.
class Direct {
  constructor(link){
    this.link=link
    this.pc=null
    this.last=0
    this.ready=false
    this.clock=performance.now()
    this.stale=''
    this.cipher=signalCipher(link.code)
  }
  open(){
    this.close()
    const pc=this.pc=new RTCPeerConnection({iceServers:[{urls:'stun:stun.cloudflare.com:3478'}]})
    pc.onconnectionstatechange=()=>{
      if(pc===this.pc&&['failed','closed'].includes(pc.connectionState))this.close()
    }
    return pc
  }
  attach(pc,dc){
    if(pc!==this.pc||dc.label!=='ghat1'||this.dc){dc.close();return}
    this.dc=dc
    dc.onopen=()=>{
      if(pc!==this.pc)return
      this.last=performance.now()
      this.ready=true
      this.link.signal=null
      this.link.wake()
    }
    dc.onmessage=({data})=>{
      if(pc!==this.pc||typeof data!=='string'||data.length>1800)return
      if(data==='bye'){this.link.stop('closed');return}
      if(data==='.'||this.link.receive(data))this.last=performance.now()
    }
    dc.onclose=dc.onerror=()=>{if(pc===this.pc)this.close()}
  }
  send(data){
    if(!this.ready||this.dc?.readyState!=='open'||this.dc.bufferedAmount>4096)return
    try{this.dc.send(data)}catch{this.close()}
  }
  close(){
    const pc=this.pc
    this.pc=null
    this.dc=null
    this.ready=false
    if(pc){
      pc.close()
      this.link.wake()
    }
  }
  async publish(pc,id){
    await gathered(pc)
    if(pc!==this.pc)return
    const sdp=pc.localDescription?.sdp
    if(!sdp?.includes('a=candidate:')){this.close();return}
    const packet=await (await this.cipher).seal({id,sdp})
    if(pc===this.pc&&packet.length<=9728&&!this.ready){
      this.link.signal=packet
      this.link.wake()
    }
  }
  async offer(){
    if(!this.link.host||!this.link.running)return
    this.clock=performance.now()
    const pc=this.open()
    const id=this.id=newRoom()
    this.attach(pc,pc.createDataChannel('ghat1',{ordered:false,maxRetransmits:0}))
    await pc.setLocalDescription(await pc.createOffer())
    await this.publish(pc,id)
  }
  async accept(signal){
    if(!signal||signal===this.stale||!this.link.running)return
    this.stale=signal
    const {id,sdp}=await (await this.cipher).read(signal)
    if(!normalizeCode(id)||typeof sdp!=='string'||!this.link.running)return
    if(this.link.host){
      if(this.id!==id||this.pc?.signalingState!=='have-local-offer')return
      await this.pc.setRemoteDescription({sdp,type:'answer'})
    }else{
      const pc=this.open()
      this.id=id
      pc.ondatachannel=e=>this.attach(pc,e.channel)
      await pc.setRemoteDescription({sdp,type:'offer'})
      if(pc!==this.pc)return
      await pc.setLocalDescription(await pc.createAnswer())
      await this.publish(pc,id)
    }
  }
}

// Only ever one outstanding relay request. The server sees a salted digest
// of the room code, the latest car state, and two short-lived, encrypted offers.
// The direct route uses the service only as a heartbeat after setup.
export class PrivateLink{
  constructor({code=newRoom(),seat=0,key=newTicket(),direct=true},hooks={}){
    this.code=normalizeCode(code)
    this.seat=seat
    this.host=seat===0
    this.key=key
    this.hooks=hooks
    this.allowRTC=direct
    this.running=true
    this.start=0
    this.offset=0
    this.samples=[]
    this.lastFrame=-Infinity
    this.pin=null
    this.signal=undefined
    this.failures=0
    this.linked=false
    this.nextOffer=0
    this.lastContact=0
    this.reconnect=()=>{if(!globalThis.document?.hidden)this.wake()}
  }
  get clock(){return performance.now()+this.offset}
  get fast(){return !!this.peer?.ready&&performance.now()-this.peer.last<1020}
  get identity(){return {code:this.code,seat:this.seat,key:this.key}}
  async call(op,payload={},options={}){
    const controller=new AbortController()
    const timeout=setTimeout(()=>controller.abort(),5500)
    const t=performance.now()
    let response,result
    try{
      response=await fetch('/api/drive',{
        method:'POST',credentials:'omit',cache:'no-store',redirect:'error',
        signal:controller.signal,headers:{'Content-Type':'application/json'},
        body:JSON.stringify({op,room:this.room,key:this.key,seat:this.seat,motion:2,...payload}),...options
      })
      result=await response.json()
    }catch{throw Error('network')}finally{clearTimeout(timeout)}
    if(!response.ok)throw Error(response.status>=500&&result.error!=='offline'?'network':result.error||'network')
    if(op==='close'||!this.running)return result
    const now=performance.now(),lag=now-t
    if(!Number.isFinite(result.now)||!Number.isFinite(result.start)||!result.setup)throw Error('network')
    this.samples.push([lag,result.now-(now+t)*.5])
    if(this.samples.length>12)this.samples.shift()
    const best=this.samples.reduce((a,b)=>a[0]<b[0]?a:b)
    this.offset=best[1]
    this.rtt=best[0]
    return result
  }
  async claim(op,options){
    // A mobile data switch can lose the response after the server has
    // reserved a seat. Keep the same room, key and check digits on retry.
    try{return await this.call(op,options)}
    catch(e){
      if(e.message!=='network'||!this.running)throw e
      await wait(350)
      if(!this.running)return
      return this.call(op,options)
    }
  }
  async begin(op,options={}){
    if(!this.code||!validTicket(this.key)||![0,1].includes(this.seat))throw Error('request')
    this.room=hex(await digest('room/1/'+this.code))
    if(!this.running)return
    if(op==='join')options={pin:Array.from(random(4),v=>v%10).join('')}
    this.entering=this.claim(op,options)
    let result
    try{result=await this.entering}finally{this.entering=null}
    if(!this.running)return
    this.linked=true
    globalThis.addEventListener?.('online',this.reconnect)
    globalThis.document?.addEventListener('visibilitychange',this.reconnect)
    this.process(result)
    this.wake()
  }
  async admit(){
    if(!this.host||this.start||!this.pin||this.accepting||!this.running)return
    this.accepting=true
    try{
      const result=await this.call('admit',{pin:this.pin})
      if(this.running)this.process(result)
    }finally{this.accepting=false}
    this.wake()
  }
  receive(frame){
    if(!this.running||!this.start||typeof frame!=='string'||frame.length>1800)return false
    if(this.hooks.receive?.(frame,this.clock)){
      this.lastFrame=performance.now()
      return true
    }
    return false
  }
  process(row){
    if(!this.running)return
    this.failures=0
    this.lastContact=performance.now()
    this.expires=row.expires
    this.seen=row.seen
    this.setup=row.setup
    this.pin=row.pin
    if(!this.start&&row.start){
      this.start=row.start
      this.hooks.start?.(row)
      if(this.allowRTC&&typeof RTCPeerConnection==='function'&&crypto?.subtle){
        this.peer=new Direct(this)
        if(this.host)this.peer.offer().catch(()=>this.peer?.close())
        this.nextOffer=performance.now()+14500
      }
      this.tx=setInterval(()=>{
        if(!this.peer?.ready)return
        this.peer.send(this.hooks.frame?.(this.clock)||'.')
      },45)
    }
    if(this.start){
      if(row.signal&&this.peer)this.peer.accept(row.signal).catch(()=>this.peer?.close())
      if(!this.fast&&row.frame)this.receive(row.frame)
      if(this.peer&&this.host&&!this.fast&&performance.now()>this.nextOffer){
        this.nextOffer=performance.now()+30000
        this.peer.offer().catch(()=>this.peer?.close())
      }
    }
    this.hooks.changed?.()
  }
  wake(ms=0){
    if(!this.running||!this.linked)return
    if(this.busy){this.again=true;return}
    clearTimeout(this.timer)
    this.timer=setTimeout(()=>this.sync(),ms)
  }
  async sync(){
    if(!this.running||this.busy)return
    this.busy=true
    const direct=this.fast,t=performance.now()
    const signal=this.signal
    try{
      const frame=this.start?this.hooks.frame?.(this.clock):undefined
      const result=await this.call('sync',{signal,frame})
      if(!this.running)return
      if(signal===this.signal)this.signal=undefined
      this.process(result)
    }catch(e){
      if(!this.running)return
      if(e.message==='closed'||e.message==='request'){this.stop('closed');return}
      this.failures++
      this.hooks.changed?.()
      if(performance.now()-this.lastContact>=120000){this.stop('network');return}
    }finally{this.busy=false}
    // Avoid charging a round-trip twice on high-latency cellular connections.
    // The fallback writes at most six snapshots per second per car.
    const ms=this.again?0:this.failures?Math.min(4100,this.failures*720):
      !this.start?Math.max(300,870-(performance.now()-t)):
      direct&&this.fast?3200:Math.max(12,172-(performance.now()-t))
    this.again=false
    this.wake(ms)
  }
  async leave(){
    if(!this.running)return
    this.peer?.send('bye')
    this.stop()
    // Cancel can race a slow acknowledgement. Clean up after that request,
    // so the host can create a fresh invitation without replacing a ghost.
    if(this.entering)await this.entering.catch(()=>{})
    if(this.room){
      try{await this.call('close',{}, {keepalive:true})}
      catch{await wait(150);try{await this.call('close',{}, {keepalive:true})}catch{}}
    }
  }
  stop(reason){
    if(!this.running)return
    this.running=false
    globalThis.removeEventListener?.('online',this.reconnect)
    globalThis.document?.removeEventListener('visibilitychange',this.reconnect)
    clearTimeout(this.timer)
    clearInterval(this.tx)
    this.peer?.close()
    this.peer=null
    if(reason)this.hooks.end?.(reason)
  }
}
