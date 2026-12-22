import {PrivateLink,arrival,normalizeCode,roomText,validTicket} from './private-link.js'
import {RoadPair,readFrame} from './road-pair.js'
import {scanCode} from './invite-qr.js'
import {sections,stageAt,STAGE,LENGTH,clamp} from './route.js'
import {lineup} from './motor.js'
import {icon} from './icons.js'

const hostStore='ghat-host-v1',roomStore='ghat-drive-v1'
const $=id=>document.getElementById(id)
const errors={
  request:'Check the invitation code and try again.',
  network:'Could not reach the lobby. Check your connection and try again.',
  offline:'The private server is unavailable on this version.',
  busy:'A drive is already open. Replacing it disconnects both drivers.',
  away:'The second driver went offline. Wait for them or make a new invite.',
  closed:'This invitation is closed, full or expired. Ask the host for a new one.'
}
function remember(area,name,value){
  try{
    if(value===undefined)return window[area].getItem(name)
    if(value==null)window[area].removeItem(name)
    else window[area].setItem(name,value)
  }catch{}
}
const row=(action,label,art,primary=false)=>'<button data-action="duo-'+action+'" class="row duplex'+(primary?' entry':'')+'">'+
  icon(art)+'<span>'+label+'</span></button>'
function pairCode(code){return '<strong class="pairCode">'+code.slice(0,2)+' '+code.slice(2)+'</strong>'}
const offline='Open the online version of Ghat to join a private drive.'
export class Duo{
  constructor(app,staging=false){
    this.app=app
    this.online=!staging&&/^https?:$/.test(location.protocol)
    this.sector=0
    this.notice=''
    this.code=''
    this.host=''
    this.link=null
    this.busy=false
    this.locked=false
    this.phase=''
    if(!this.online)return
    const entry=arrival(location.hash||'')
    if(entry.host||entry.code){
      try{history.replaceState(null,'',location.pathname+location.search)}catch{}
      this.inbound=true
    }
    const saved=remember('sessionStorage',hostStore)||remember('localStorage',hostStore)
    this.host=entry.host||(validTicket(saved)?saved:'')
    if(entry.host)remember('sessionStorage',hostStore,this.host)
    this.code=entry.code
    this.joinForm=!!entry.code||!this.host
    this.saved=!!this.host&&this.host===remember('localStorage',hostStore)
    try{
      const data=JSON.parse(remember('sessionStorage',roomStore))
      if(data&&validTicket(data.key)&&normalizeCode(data.code)&&[0,1].includes(data.seat))this.resume=data
    }catch{}
  }
  ready(){
    if(!this.online)return
    if(this.inbound||this.resume){
      this.app.menu.show('lobby')
      if(this.resume&&(!this.code||this.code===this.resume.code))this.connect('resume')
    }
  }
  get active(){return !!this.app.state.pair}
  get setup(){return this.link?.setup}
  get invitation(){return location.origin+location.pathname+'#join='+this.link.code}
  get waiting(){return !!this.link&&!this.link.start}
  get startDelay(){return this.link?.start?this.link.start-this.link.clock:0}
  updateExpiry(){
    const label=$('expiry')
    if(!label||!this.link?.expires)return
    const seconds=Math.max(0,Math.ceil((this.link.expires-this.link.clock)/1000))
    const value=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
    if(label.textContent!==value)label.textContent=value
  }
  refresh(force=false){
    this.updateExpiry()
    const l=this.link
    const key=[this.busy,this.notice,!!l,!!l?.linked,l?.pin,!!l?.failures,this.joinForm,this.saved,this.replace].join('/')
    if(force||key!==this.phase){
      this.phase=key
      if(this.app.menu.page==='lobby'){
        this.app.menu.index=0
        this.app.menu.build()
      }
    }
  }
  async connect(op,replace=false){
    if(this.busy||this.link)return
    if(!this.online){this.notice=offline;this.refresh();return}
    const join=op==='join'
    if(join){
      this.code=normalizeCode($('driveCode')?.value||'')
      if(!this.code){this.notice='Enter the 12 characters from the host.';this.refresh(true);$('driveCode')?.focus();return}
    }
    this.busy=true
    this.showUrl=false
    this.notice=''
    const app=this.app,p=app.prefs
    const identity=op==='resume'?this.resume:join?{code:this.code,seat:1}:{}
    const l=this.link=new PrivateLink(identity,{
      frame:clock=>app.state.pair?.frame(app.state,p,clock,!!app.menu.page||document.hidden),
      receive:(data,clock)=>app.state.pair?.receive(data,clock),
      changed:()=>this.refresh(),
      start:row=>this.enter(row),
      end:error=>this.ended(error)
    })
    this.refresh()
    try{
      await l.begin(op,op==='create'?{host:this.host,replace,setup:{sector:this.sector,weather:p.weather,sky:p.sky,car:p.car}}:{})
      if(this.link!==l)return
      this.replace=false
      this.resume=l.identity
      remember('sessionStorage',roomStore,JSON.stringify(this.resume))
    }catch(e){
      if(this.link!==l)return
      l.stop()
      this.link=null
      this.replace=e.message==='busy'
      if(op==='resume'&&e.message==='closed')this.forgetDrive()
      this.notice=op==='create'&&e.message==='closed'?'This device needs a valid host pass.':errors[e.message]||errors.network
    }finally{
      if(!this.link||this.link===l){this.busy=false;this.refresh(true)}
    }
  }
  checkpoint(){
    const {state,prefs}=this.app,l=this.link
    if(!state.pair||!l?.running||!l.start)return
    // On the direct route the server copy can lag a few seconds. This is
    // only a position hint for this tab, never an alternative to admission.
    const parked=state.pair.frame(state,prefs,l.clock,true)
    if(readFrame(parked))remember('sessionStorage',roomStore,JSON.stringify({...l.identity,parked}))
  }
  enter(row){
    const a=this.app,s=a.state,l=this.link
    const prev=restorePosition(row.mine,this.resume,l)
    const station=prev?clamp(prev.d,0,LENGTH-10):row.setup.sector*STAGE
    s.pair=new RoadPair(l.seat,row.setup.motion)
    if(prev)s.pair.resume(prev)
    if(!a.menu.page)a.clearInput()
    a.restart(station,'pair')
    s.l=l.host?-1.68:1.68
    if(prev&&prev.d<LENGTH-8)s.l=clamp(prev.l,-2.85,2.85)
    this.locked=true
    this.code=''
    this.notice=''
    this.tickGate()
    a.audio.cue('confirm')
  }
  tickGate(){
    const a=this.app,s=a.state
    if(!s.pair||!this.link)return
    s.pair.suspended=!!a.menu.page||document.hidden
    const delay=this.startDelay
    const awaiting=!s.pair.target&&delay> -1700
    const value=delay>0?delay>3030?'Ready':String(Math.ceil(delay/1000)):awaiting?'Connecting':delay> -850?'Go':''
    const flag=$('duoCount')
    if(flag){
      if(flag.textContent!==value){
        flag.textContent=value
        if(value&&value!=='Connecting')a.audio.cue(value==='Go'?'confirm':'tap')
      }
      flag.hidden=!value
    }
    if(this.locked&&delay<=0&&!awaiting){
      this.locked=false
      a.step=0
      a.last=0
      a.invalidate()
    }
    if(!a.menu.page&&this.wasPaused)s.pair.safe=Math.max(s.pair.safe,.68)
    this.wasPaused=!!a.menu.page
  }
  status(){
    const a=this.app,s=a.state,l=this.link
    if(!s.pair||!l)return ''
    const t=s.pair.peer
    const d=Math.round((t.d-s.d)*(a.prefs.imperial?3.28084:1))
    const gap=Math.abs(d)
    const distance=gap>(a.prefs.imperial?1100:900)?
      (gap/(a.prefs.imperial?5280:1000)).toFixed(1)+(a.prefs.imperial?' mi':' km'):gap+(a.prefs.imperial?' ft':' m')
    const stale=performance.now()-l.lastFrame>2600
    const msg=stale||!t.active?(this.locked?'Joining':'Reconnecting'):
      t.finished?'At the finish':t.paused?'Paused':t.wrecked?'Recovering':
      gap<3?'Alongside':distance+(d>0?' ahead':' behind')
    return (l.host?'P2':'P1')+'  ·  '+msg
  }
  forgetDrive(){
    remember('sessionStorage',roomStore,null)
    this.resume=null
  }
  ended(reason){
    const a=this.app,s=a.state
    const location=s.d
    this.link=null
    this.busy=false
    this.locked=false
    this.replace=false
    this.code=''
    this.joinForm=!this.host
    this.forgetDrive()
    if(s.pair){
      a.restart(Math.min(location,LENGTH-7),'drive')
      a.hud.toast(reason==='network'?'Connection lost. Back in solo.':'Private drive ended',3.2)
    }else if(reason){
      this.notice=errors[reason]||errors.closed
      this.refresh(true)
    }
  }
  disconnect(){
    const l=this.link
    if(l)void l.leave()
    this.ended()
    this.notice=''
    this.refresh(true)
  }
  closeWaiting(){
    this.confirmForget=false
    if(this.waiting)this.disconnect()
    this.notice=''
    this.replace=false
    this.joinForm=!this.host
  }
  regroup(){
    const a=this.app,s=a.state,t=s.pair?.peer
    if(!t?.active)return
    const l=this.link,station=clamp(t.d-11,0,LENGTH-5)
    const peer=s.pair,life=peer.life
    a.restart(station,'pair')
    s.pair=peer
    s.l=t.l>=0?-1.73:1.73
    if(peer.life===life)peer.resetCar()
    this.locked=false
    a.hud.toast('Back together',1.8)
    l.wake()
  }
  async act(name,step){
    const a=this.app,l=this.link
    if(name==='leave'){this.disconnect();return}
    if(name==='cancel'){this.disconnect();a.menu.back();return}
    if(this.busy)return
    if(name==='regroup'){this.regroup();return}
    if(name!=='forget')this.confirmForget=false
    if(name==='create'||name==='replace'){await this.connect('create',name==='replace');return}
    if(name==='join'){await this.connect('join');return}
    if(name==='admit'&&l?.pin&&l.host){
      this.busy=true;this.notice=''
      try{await l.admit()}catch(e){this.notice=errors[e.message]||errors.network}
      this.busy=false;this.refresh(true);return
    }
    if(name==='copy'&&this.waiting){
      const url=this.invitation
      try{
        await navigator.clipboard.writeText(url)
        this.notice='Invite link copied'
      }catch{
        this.showUrl=true
        this.notice='Select the invitation link to copy it.'
      }
      this.refresh(true);$('inviteUrl')?.select();return
    }
    if(name==='share'&&this.waiting){
      try{await navigator.share({title:'Tamsoy · Private drive',url:this.invitation})}
      catch(e){if(e.name!=='AbortError')return this.act('copy')}
      return
    }
    if(l)return
    if(name==='sector')this.sector=(this.sector+step+sections.length)%sections.length
    if(name==='car'){
      this.busy=true
      if($('driveCode'))this.code=normalizeCode($('driveCode').value)
      this.refresh(true)
      try{await a.select((a.state.carId+step+3)%3)}catch{this.notice='Car unavailable. Try again.'}
      finally{this.busy=false}
    }
    if(name==='remember'){
      remember('localStorage',hostStore,this.saved?null:this.host)
      this.saved=remember('localStorage',hostStore)===this.host
    }
    if(name==='forget'&&!this.confirmForget){this.confirmForget=true;this.notice='You’ll need the original host pass to create another invitation.';this.refresh(true);return}
    this.confirmForget=false
    if(name==='forget'){
      remember('localStorage',hostStore,null);remember('sessionStorage',hostStore,null)
      this.host='';this.saved=false;this.joinForm=true
    }
    if(name==='switch'){
      this.joinForm=!this.joinForm
      this.replace=false;this.notice='';this.code=''
    }
    this.refresh(true)
  }
  markup(adjust){
    const l=this.link
    let body=''
    const car=adjust('duo-car','My car',lineup[this.app.state.carId].name,'car')
    if(!this.online)return '<div class="stack"><p class="driveNote">'+offline+'</p></div>'
    if(this.busy){
      body='<p class="driveNote" role="status">Preparing the drive…</p>'
    }else if(l?.linked){
      const pin=l.pin
      const location=sections[l.setup.sector].name
      if(pin){
        body='<p class="driveLead">'+(l.host?'Check both screens':'Waiting for the host')+'</p>'+
          '<div class="verifyDrive">'+pairCode(pin)+'<p class="driveNote">'+(l.host?'Start only if the other driver sees these digits.':'Show these digits to the host to confirm your place.')+'</p></div>'+
          (l.host?row('admit','Start together','resume',true):'')+
          '<p class="driveNote">'+location+' · Two drivers</p>'
      }else if(l.host){
        body='<div class="inviteBlock">'+scanCode(this.invitation)+'<div><span class="driveTag">Invitation code</span>'+
          '<strong class="roomCode">'+roomText(l.code)+'</strong><p class="driveNote">'+location+' · <span id="expiry"></span> left</p></div></div>'+
          row('copy','Copy invite link','duoCopy',true)+(navigator.share?row('share','Share invitation','duoShare'):'')+
          (this.showUrl?'<input id="inviteUrl" readonly aria-label="Invitation link">':'')
      }
      if(l.failures)body+='<p class="driveNote">Reconnecting…</p>'
      body+=row('cancel',l.host?'Cancel invitation':'Leave lobby','close')
    }else if(this.joinForm){
      body='<label for="driveCode" class="driveTag">Invitation code</label>'+
        '<input id="driveCode" placeholder="XXXX XXXX XXXX" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="160" enterkeyhint="go" value="'+normalizeCode(this.code)+'">'+
        row('join','Request to join','duo',true)+car+
        (this.host?row('switch','Host instead','duoKey'):'')+
        '<p class="driveNote">Enter a code or open an invite link. You’ll see four matching digits before either car joins the road.</p>'
    }else{
      body=(this.replace?row('replace','Replace open drive','restart',true):row('create','Create invitation','duo',true))+
        adjust('duo-sector','Start',sections[this.sector].name,'pin')+car+
        row('remember',this.saved?'Saved on this device':'Remember this device',this.saved?'check':'duoKey')+
        '<div class="extraDuo">'+row('switch','Join with code','duoCopy')+row('forget',this.confirmForget?'Forget now':'Forget host pass','close')+'</div>'+
        '<p class="driveNote">Two cars on a private road. Both see your weather and lighting.</p>'
    }
    if(this.notice)body='<p class="driveMessage" role="status">'+this.notice+'</p>'+body
    return '<div class="stack lobbyBody">'+body+'</div>'
  }
  bind(){
    this.updateExpiry()
    const input=$('driveCode')
    if(input){
      input.addEventListener('keydown',e=>{
        if(e.key==='Escape'){e.preventDefault();input.blur()}
        if(e.key==='Enter'){e.preventDefault();this.act('join')}
      })
      input.addEventListener('input',()=>{
        const value=normalizeCode(input.value)
        if(value)input.value=roomText(value)
      })
    }
    const out=$('inviteUrl')
    if(out&&this.link)out.value=this.invitation
  }
}

export function restorePosition(mine,saved,link){
  const server=readFrame(mine)
  if(!saved||saved.key!==link.key||saved.code!==link.code||saved.seat!==link.seat)return server
  const tab=readFrame(saved.parked)
  if(!tab?.paused||tab.stamp<link.start-5000||tab.stamp>link.clock+1500)return server
  if(server&&(server.stamp>=tab.stamp||server.life>tab.life))return server
  return tab
}
