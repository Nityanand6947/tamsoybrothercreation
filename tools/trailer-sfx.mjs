// Bhor Sandhya trailer. Run node tools/trailer-sfx.mjs input.json output.wav.
// A 40-second, 60 fps edit drives the same worklet and contact surfaces as
// the game. This offline path never opens a browser or an output device.
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {dirname,resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {engineBank,motorWorklet} from '../src/engine.js'
import {AcousticCues} from '../src/sonic-cues.js'
import {SonicState,railAt} from '../src/sonic-state.js'
import {contactFrame} from '../src/damage-core.js'
import {setup} from '../src/chassis.js'
import {clamp,curve,mix,random,smooth} from '../src/route.js'

const {abs,min,max,sqrt,exp,round,floor,PI,sin}=Math
const rate=48000,fps=60,frame=rate/fps,count=40*fps,size=count*frame
const pole=hz=>1-exp(-2*PI*hz/rate)
const db=x=>+(20*Math.log10(max(1e-10,x))).toFixed(2)
const channel=()=>new Float32Array(size)
const unit=v=>clamp(v,0,1)

// Each output frame supplies shot, model (or id), d, l, signed velocity,
// RPM, gear, throttle, brake, wet, interior, distance, pan, rate and start.
// impact accepts a Drive impact event or true. An absolute impactFrame
// can also be attached to a whole shot. Prefer a real event over a marker
// if both describe the same frame. Keep the input untouched for the mixer.
export function prepareFrames(source){
  if(!Array.isArray(source)||source.length!==count)throw Error('Expected exactly 2400 frames at 60 fps.')
  const fail=(i,k)=>{throw Error('Invalid '+k+' in frame '+i)}
  const frames=[],events=new Map()
  for(const [i,f] of source.entries()){
    if(!f||typeof f.shot!=='string')fail(i,'shot')
    const id=f.model??f.id
    if(![0,1,2].includes(id))fail(i,'model')
    if(!Number.isInteger(f.gear)||f.gear< -1||f.gear>7)fail(i,'gear')
    if(typeof f.interior!=='boolean')fail(i,'interior')
    for(const k of ['start','wrecked','fire'])if(f[k]!=null&&typeof f[k]!=='boolean')fail(i,k)
    for(const k of ['l','d','rpm','vel','distance','brake','wet','throttle','rate','pan']){
      if(!Number.isFinite(f[k]))fail(i,k)
    }
    for(const k of ['rpm','distance'])if(f[k]<0)fail(i,k)
    for(const k of ['brake','wet','throttle','rate'])if(f[k]<0||f[k]>1)fail(i,k)
    if(abs(f.pan)>1)fail(i,'pan')
    for(const k of ['slip','scrape','grinding','yaw','sideVel','driveLoad','bodyWear','engineDamage']){
      if(f[k]!=null&&!Number.isFinite(f[k]))fail(i,k)
    }
    const cut=f.impactFrame!=null&&f.impactFrame!==-1
    if(cut&&(!Number.isInteger(f.impactFrame)||f.impactFrame<0||f.impactFrame>=count))fail(i,'impactFrame')
    const event=f.impact
    if(event!=null&&(Array.isArray(event)||typeof event!=='object'&&typeof event!=='boolean'))fail(i,'impact')
    const at=cut?f.impactFrame:i
    const previous=source[i-1]?.impact
    // A scrape immediately followed by a severe strike needs both
    // onsets. Repeated copies of the same event still fire only once.
    const onset=event&&(!previous||event.critical&&!previous.critical)
    if(cut||onset){
      if(!events.has(at)||typeof event==='object'&&event)events.set(at,event||true)
    }
    frames.push({...f,id,impact:null})
  }
  for(const [i,f] of frames.entries()){
    if(!f.wrecked||frames[i-1]?.wrecked&&frames[i-1].id===f.id)continue
    // State flags sometimes arrive a few substeps after the collision
    // callback. A sustained wreck must not replay the same strike.
    let known=events.has(i)||events.has(i+1)&&frames[i+1].id===f.id
    for(let j=i-1;!known&&j>=max(0,i-36);j--){
      if(frames[j].id!==f.id||abs(frames[j].d-frames[j+1].d)>22)break
      known=events.has(j)&&events.get(j).critical!==false
    }
    if(!known)events.set(i,true)
  }
  for(const [i,value] of events){
    const f=frames[i],raw=value===true?{}:value
    for(const k of ['speed','deltaV','normalImpulse','tangentImpulse','energyJ','slipSpeed','closing','force']){
      if(raw[k]!=null&&!Number.isFinite(raw[k]))fail(i,'impact.'+k)
    }
    for(const k of ['critical','fire'])if(raw[k]!=null&&typeof raw[k]!=='boolean')fail(i,'impact.'+k)
    for(const k of ['point','normal']){
      const a=raw[k]
      if(a!=null&&![a[0],a[1],a[2]].every(Number.isFinite))fail(i,'impact.'+k)
    }
    const speed=raw.speed??frames[max(0,i-1)].vel
    const deltaV=raw.deltaV??(raw.force!=null?13.41*raw.force:clamp(abs(speed)*.48,16,30))
    const side=Math.sign(raw.side||raw.point?.[0]||f.l||1)
    const critical=raw.critical??f.wrecked??(deltaV>=15)
    f.impact={...raw,speed,deltaV,side,critical,fire:raw.fire??f.fire??critical}
  }
  return frames
}

// The exact game worklet runs on this thread. The code string is built
// solely by src/engine.js, independently of the film's JSON data.
function processorClass(){
  let Processor
  class OfflineProcessor{constructor(){this.port={}}}
  const register=(_,ctor)=>{Processor=ctor}
  new Function('registerProcessor','AudioWorkletProcessor','sampleRate',motorWorklet)(register,OfflineProcessor,rate)
  return Processor
}

// Route the game's contact kernels into stereo buffers. Keep the impact
// voices separate until after the engine pass, so a collapsing panel can
// briefly mask the road hiss without pumping the entire master.
class TrailerCues extends AcousticCues{
  constructor(){
    super({sampleRate:rate,currentTime:0,createBuffer(ch,n,sr){
      const samples=new Float32Array(n)
      return {duration:n/sr,sampleRate:sr,getChannelData:()=>samples}
    }})
    this.left=channel()
    this.right=channel()
    this.hits=[]
    this.shifts=[]
    this.queue=[]
    this.strike=null
  }
  contact(key,gain,delay=0,pan=0,pitch=1,endPan=pan,cutoff=0,tail=false){
    if(gain<.0004||key==='flare'&&!this.strike?.fire||tail&&key==='chips')return
    const at=this.ac.currentTime
    this.queue.push({key,gain,delay,pan,pitch,endPan,cutoff,tail,at,p:this.pose,hit:this.strike})
  }
  shift(delta,p){
    this.shifts.push(round(this.ac.currentTime*fps))
    super.shift(delta,p)
  }
  crash(data,state,frames,i){
    const hit=contactFrame(data)
    const weight=smooth(.3,16,hit.load)*(.76+.24*min(1,sqrt(hit.plastic/177000)))
    const slow=1-frames[i].rate
    const stop=min(count,i+round((3.86+1.6*slow)*fps))
    let off=i+1
    while(off<stop&&frames[off].id===frames[i].id&&
          abs(frames[off].d-frames[off-1].d)<22&&!(frames[off-1].wrecked&&frames[off].wrecked===false))off++
    const event=this.strike={...hit,frame:i,slow,weight,fire:data.fire,off:off*frame,pose:this.pose}
    super.impact(data,state)
    if(this.lastHit!==this.ac.currentTime){this.strike=null;return}
    this.hits.push(event)
    if(weight>.09){
      // A loaded sill folds back along the contact tangent. A second,
      // lower knock is transmitted through the opposite suspension.
      const side=clamp(.55*hit.px+.143*hit.nx,-.76,.76)
      const twist=clamp(side+.343*hit.drag*hit.nz,-.87,.87)
      const after=.039+.054*min(1,hit.crush/.437)
      this.contact('joint',.238*weight,after,-side*.37,.664)
      this.contact('fold',.192*weight,after+.017,side,.624,twist)
      if(hit.shear>.19)this.contact('scuff',.149*weight,after+.079,twist,.673,side*.57)
      if(!data.traffic&&railAt(state.d,data.side)){
        this.contact('post',.186*weight,after+.105,twist,.74)
      }
      this.contact('chips',.116*weight,after+.201,twist,.848,-side)
      const release=weight*smooth(8,21,hit.load)*(1-.69*hit.shear)
      if(release>.13){
        const spring=after+.248+.149*hit.crush
        this.contact('skin',.192*release,spring,-twist*.42,.552,-side*.54)
        this.contact('fold',.155*release,spring+.032,side*.54,.683,twist*.49)
      }
    }
    this.strike=null
  }
  voice(q,plan){
    const {p,key,hit,tail}=q
    const b=this.contacts[key],y=b.getChannelData(0)
    const firstContact=hit&&q.delay<.006
    const slow=hit?.slow||0
    const light=key==='chips'||key==='glazing'
    // Keep the primary strike locked to picture. Elastic and loose parts
    // settle more slowly as screen time stretches.
    const stretch=firstContact?1:1+slow*(tail?.833:light?.67:.51)
    const first=round((q.at+q.delay*stretch)*rate)
    const step=q.pitch*p.pitch*b.sampleRate/rate*(1-slow*(firstContact?.053:tail?.253:.182))
    const scale=hit?(key==='flare'?.397:light?1.12:.881)*(.655+.374*p.level)
                   :p.level*(p.inside?1.129:.972)
    const l=hit?this.crushL:this.left,r=hit?this.crushR:this.right
    const rolloff=hit?max(.57,p.air):p.air
    const air=p.inside?pole(hit?4536:3270):q.cutoff?pole(q.cutoff):rolloff
    const drift=pole(9.61)
    const end=hit?min(size,hit.off+7440):size
    let low=0,gL=0,gR=0,toL=0,toR=0
    for(let i=first,d=0;i<end&&d<y.length-1;i++,d+=step){
      const k=floor(d)
      low+=air*(mix(y[k],y[k+1],d-k)-low)
      if(((i-first)&63)===0){
        const follow=hit&&i<hit.off?plan[floor(i/frame)]:p
        const local=mix(q.pan,q.endPan,d/y.length)
        const pan=clamp(follow.pan+local*(p.inside?.879:hit?.715:.64),-.95,.95)
        const gain=q.gain*scale*(hit?(.83+.17*follow.level)*smooth(end,end-7416,i):1)
        toL=sqrt(.5-.5*pan)*gain;toR=sqrt(.5+.5*pan)*gain
        if(i===first){gL=toL;gR=toR}
      }
      gL+=drift*(toL-gL);gR+=drift*(toR-gR)
      l[i]+=gL*low;r[i]+=gR*low
    }
  }
  // Body modes below the game's sheet-metal attacks. Feed the first
  // compression, the yielding joints and finally a weaker rebound into
  // two coupled damped masses. No long, fixed-pitch bass note.
  collapse(h){
    const t0=h.frame*frame,rand=random(0xd91b+h.frame)
    const strength=h.weight*(1-.287*h.shear)
    const span=.314+.223*h.slow+.178*h.crush
    const hz=2*PI/rate
    const base=hz*([64,71,57][h.pose.id]-10*h.crush)*(1-.183*h.slow)
    const brace=hz*(151-43*h.crush)*(1-.138*h.slow)
    const pan=clamp(h.pose.pan*.59+.161*h.nx,-.63,.63)
    let a=0,b=.828,c=0,d=.616,next=0,g=1,burst=0
    const grit=pole(1673)
    for(let j=0;j<span*rate&&t0+j<min(size,h.off+7440);j++){
      const u=j/(span*rate)
      if(j>=next){
        next+=round(rate*(.005+.017*rand()+u*.031)*(1+.38*h.slow))
        g=(.31+.8*rand())*(1-u)**2
        b+=g*.316*(rand()-.429)
        d+=g*.527*(rand()-.574)
      }
      burst+=grit*(rand()*2-1-burst)
      const f=base*(1+.168*g)
      a+=f*b
      b+=f*(g*burst*.79-a-.216*b+.104*c)
      c+=brace*d
      d+=brace*(g*burst-c-.346*d+.19*b)
      const x=(a*.273+c*.131+g*burst*.236)*strength*(1-u)*smooth(h.off+7440,h.off,t0+j)
      this.crushL[t0+j]+=x*(1-pan)
      this.crushR[t0+j]+=x*(1+pan)
    }
  }
  // Fragments leave at different heights, scatter across the stereo field
  // and lose energy at each bounce. Blend screen and simulation clocks for
  // the flight times so a speed ramp stretches the gaps more than the pitch.
  shower(h,plan){
    const energy=h.weight*smooth(4,18,h.load)*(1-.66*h.shear)
    if(energy<.06)return
    const rand=random(0x5da021+h.frame)
    const clock=[0],last=h.off/frame-h.frame
    for(let i=0;i<last;i++)clock.push(clock[i]+(.32+.68*plan[h.frame+i].rate)/fps)
    const pieces=round(11+84*energy)
    for(let j=0;j<pieces;j++){
      const heavy=j%8===0,vitreous=!heavy&&j%3!==0&&h.load>9
      const lift=(rand()-.34)*(heavy?2.54:4.19)
      const height=h.py*(.49+.87*rand())
      const speed=sqrt(lift*lift+19.62*height)
      let flight=(lift+speed)/9.81,wait=.029+.197*rand()**1.7+flight
      let level=energy*(.0068+.016*rand()**2)*(heavy?1.77:vitreous?.817:1)
      const rebound=.27+.286*rand(),travel=rand()*1.97-.985-.29*h.nx
      const note=heavy?161+rand()*239:vitreous?2320+rand()*2765:647+rand()*655
      const life=(heavy?.011:vitreous?.0073:.003)*(.68+.74*rand())
      let k=0
      for(let hit=0;hit<4&&level>.0015;hit++){
        while(k<last&&clock[k+1]<wait)k++
        if(k>=last)break
        const part=(wait-clock[k])/(clock[k+1]-clock[k])
        const begin=round(frame*(h.frame+k+part))
        const p=plan[h.frame+k]
        const pan=clamp(p.pan+.373*h.px+travel*wait,-.951,.951)
        const gain=level*(.392+.74*p.level)*(p.inside?.517:1)
        const gl=gain*sqrt(1-pan),gr=gain*sqrt(1+pan)
        const pitch=(.78+.22*p.rate)*(.937+.119*rand())
        // An edge and a face mode. The contact pulse itself is shorter,
        // with more high frequencies lost on each return to the tarmac.
        const f=2*PI*note*pitch/rate,g=f*(heavy?2.663:vitreous?1.739:2.22)
        const time=life*(1.56-.34*hit)/pitch
        const roll=exp(-1/(time*rate)),high=roll**1.79
        const u=2*roll*Math.cos(f),v=2*high*Math.cos(g)
        const uf=sin(f),ug=sin(g)
        let a=0,b=uf,c=0,d=ug*.81,noise=0,edge=0,attack=1
        const dull=pole((heavy?3542:9843)*(1-.183*hit)*pitch)
        const loss=exp(-1/((heavy?.0091:.0039)*rate*pitch))
        const body=pole(note*.41),ring=vitreous?.321:heavy?.269:.137
        const end=min(size,begin+round(max(time,.006)*rate*6.66),h.off+5280)
        for(let i=begin;i<end;i++){
          noise+=dull*(rand()*2-1-noise)
          edge+=body*(noise-edge)
          const x=((b-d)*ring+attack*(noise-edge)*2.51)*min(1,(end-i)/128)
          attack*=loss
          const x1=u*b-roll*roll*a+attack*noise*uf*.17,x2=v*d-high*high*c+attack*noise*ug*.15
          a=b;b=x1;c=d;d=x2
          this.crushL[i]+=x*gl;this.crushR[i]+=x*gr
        }
        flight=(hit?flight:2*speed/9.81)*rebound
        level*=rebound*(.92+.19*rand())
        wait+=flight
      }
    }
  }
  // Twisted panels keep slipping and gripping as the body unloads.
  strain(h,plan){
    const t0=h.frame*frame,rand=random(0xe4fd33+h.frame)
    const duration=.48+.67*h.slow+.94*h.crush
    const force=h.weight*smooth(1.7,14,h.load)*(.48+.52*smooth(3,26,abs(h.slip)))
    if(force<.09)return
    const edge=pole(3622),air=pole(596),scrub=pole(157),slew=pole(9.03)
    let left=0,right=0,targetL=0,targetR=0
    const span=duration*rate,limit=min(size-t0,h.off+4800-t0,round(span))
    let l=0,m=0,n=0,stuck=0,slip=0,next=0,a=0,b=0,c=0,d=0
    for(let i=0;i<limit;i++){
      const u=i/span
      if((i&127)===0){
        const p=plan[min(h.off/frame-1,h.frame+floor(i/frame))]
        const pan=clamp(.53*h.nx+.43*p.pan,-.76,.76)
        const gain=force*(.34+.63*p.level)*(p.inside?.784:1)
        targetL=gain*sqrt(1-pan)
        targetR=gain*sqrt(1+pan)
      }
      left+=slew*(targetL-left)
      right+=slew*(targetR-right)
      if(i>=next){
        next+=rate*(.006+rand()**1.25*.067)
        slip=.07+.984*rand()**1.53
      }
      stuck+=slew*(slip-stuck)
      const noise=rand()*2-1
      l+=edge*(noise-l)
      m+=air*(noise-m)
      n+=scrub*(noise-n)
      const motion=stuck*(1-u)*noise
      // Modes of bent sheet metal under decreasing pressure.
      const f=.087*(.982-.22*u+.19*stuck)
      const g=f*2.43
      a+=f*b
      b+=f*(motion-.034*b-a)
      c+=g*d
      d+=g*(motion-.043*d-c)
      const swell=smooth(.021,.254,u)*(1-smooth(.493,.981,u))*min(1,(limit-i)/768)
      const x=(.038*a+.024*d+.078*stuck*(l-m)+.367*n+.133*(m-n))*swell
      this.crushL[i+t0]+=left*x;this.crushR[i+t0]+=right*x
    }
  }
  mix(plan){
    if(this.hits.length){
      this.crushL=channel()
      this.crushR=channel()
      for(const h of this.hits){
        this.collapse(h)
        this.shower(h,plan)
        this.strain(h,plan)
      }
    }
    for(const entry of this.queue)this.voice(entry,plan)
    if(!this.hits.length)return
    const envelope=channel()
    for(const h of this.hits){
      const t0=h.frame*frame
      const end=min(size,h.off+round(.155*rate))
      const recovery=rate*(.328+.413*h.slow)
      for(let i=max(0,t0-4320);i<end;i++){
        const age=i-t0
        const remain=smooth(end,end-8256,i)
        const mask=smooth(-4320,48,age)*smooth(recovery,6814,age)
        envelope[i]=max(envelope[i],mask*remain*h.weight)
      }
    }
    const damp=pole(1184)
    let a=0,b=0
    for(let i=0;i<size;i++){
      const l=this.left[i],r=this.right[i],wet=envelope[i]
      a+=damp*(l-a);b+=damp*(r-b)
      const x=this.crushL[i],y=this.crushR[i]
      const peak=max(abs(x),abs(y))
      const pad=peak>.387?(.387+(peak-.387)/(1+3.31*(peak-.387)))/peak:1
      this.left[i]=(l+wet*.59*(a-l))*(1-.591*wet)+pad*x
      this.right[i]=(r+wet*.59*(b-r))*(1-.591*wet)+pad*y
    }
  }
  // Solenoid, reduction gear and uneven compression loads before the
  // engine catches. The firing order and rising note come from the motor.
  ignition(catchTime){
    this.contact('lever',.104,0,-.21,1.08)
    this.contact('actuator',.113,.022,.15,1.19)
    this.contact('engage',.124,.049,.043,.86)
    this.contact('thud',.242,catchTime-.017,0,.849)
    this.contact('lever',.087,catchTime+.059,.17,.723)
    const p=this.pose,rand=random(0xd50ab),begin=round(this.ac.currentTime*rate)
    const body=pole(1100),metal=pole(3090)
    let rotor=0,rattle=0,hum=0,drive=0
    for(let i=0;i<rate*(catchTime+.089)&&begin+i<size;i++){
      const t=i/rate,v=smooth(.038,catchTime,t),tail=smooth(catchTime,catchTime+.084,t)
      const g=smooth(.031,.088,t)*(1-tail)
      const load=.5+.5*sin(2*PI*(7*t+6*t*v))
      const noise=rand()*2-1
      hum+=body*(noise-hum)
      rattle+=metal*(noise-rattle)
      rotor+=2*PI*(133+204*v-37*load-93*tail+43*hum)/rate
      drive+=body*(.086*sin(rotor)+.061*sin(2.07*rotor)+.275*rattle-drive)
      const x=g*(.314+.379*load)*(drive+.083*(rattle-hum))*p.level
      this.left[begin+i]+=x*.859
      this.right[begin+i]+=x
    }
  }
}

// Estimate relative radial velocity only inside a camera take. Slow
// motion changes pitch much less than duration, preserving engine colour.
function lens(frames,i,first,last){
  const f=frames[i],inside=f.interior
  const a=max(first,i-2),b=min(last-1,i+2),dt=fps/max(1,b-a)
  const radial=inside?0:clamp((frames[b].distance-frames[a].distance)*dt,-76,76)
  const angle=inside?0:abs(frames[b].pan-frames[a].pan)*dt
  const d=inside?0:max(.3,f.distance)
  const speed=.914+.086*f.rate
  const pitch=speed*343/(343+.732*radial)
  const pan=inside?0:.862*f.pan
  const passing=min(1,abs(radial)/34+angle*.29)
  const wash=passing*smooth(36,2,d)*smooth(5,37,abs(f.vel))
  const level=inside?1.091:.181+.952/(1+(d/14.8)**1.421)
  const air=pole(inside?8744:13434/(1+d*.032))
  const width=inside?.924:.329+.558/(1+d*.033)
  return {id:f.id,inside,pitch,pan,wash,level,air,width,radial}
}

function groups(frames){
  const cuts=[0],out=[]
  for(let i=1;i<count;i++){
    const a=frames[i-1],b=frames[i]
    if(a.shot!==b.shot||a.id!==b.id||a.interior!==b.interior||abs(a.d-b.d)>22)cuts.push(i)
  }
  cuts.push(count)
  // Match adjoining handles. A hit on an edit can have a short release
  // from the old angle but no pre-echo from the damaged car.
  const handles=cuts.map((boundary,k)=>{
    if(!k||boundary===count)return {before:0,after:0}
    const a=frames[boundary-1],b=frames[boundary]
    const distance=abs(Math.log((2+a.distance)/(2+b.distance)))
    const blend=min(8,3+1.4*distance+(a.interior!==b.interior?1.12:0))
    const span=round(frame*min(blend,.4*(boundary-cuts[k-1]),.4*(cuts[k+1]-boundary)))
    return b.impact?{before:0,after:min(span,1044)}:{before:span,after:span}
  })
  for(let k=0;k<cuts.length-1;k++){
    const head=handles[k],tail=handles[k+1]
    out.push({first:cuts[k],last:cuts[k+1],pre:head.before,post:tail.after,
      fadeIn:head.after,fadeOut:tail.before})
  }
  return out
}

function score(frames,shots,cues){
  const firstKey=frames.findIndex(f=>f.start)
  let ignition=-1000,catchTime=0
  const plan=[]
  const state=new SonicState()
  const s={nearby:[],lat:0,normalG:1,heaveRate:0,pitchRate:0,rollRate:0}
  let old=frames[0],change=-20,duration=.15,down=false,prior=0,load=0
  let damage=null,wreckTime=0
  for(const {first,last} of shots){
    const model=setup[frames[first].id]
    state.reset()
    for(let i=first;i<last;i++){
      const f=frames[i],pose=lens(frames,i,first,last),t=i/fps
      if(f.start&&!frames[i-1]?.start){
        ignition=i
        catchTime=abs(f.vel)>4?.163:.349
      }
      const sameCar=i>0&&old.id===f.id&&abs(old.d-f.d)<22
      if(!sameCar||old.wrecked&&f.wrecked===false||i===ignition){
        damage=null;wreckTime=0
      }
      if(f.impact){
        damage=f.impact
        wreckTime=0
      }else if(damage)wreckTime+=f.rate/fps
      const wrecked=!!(f.wrecked||damage?.critical)
      const linked=sameCar&&abs(old.d-f.d)<5&&abs(old.vel-f.vel)<5&&!wrecked&&!f.impact
      const delta=linked?f.gear-old.gear:0
      if(!linked){change=-20;load=f.throttle}
      const shifts=abs(delta)===1&&t-change>.092&&f.vel>2
      if(shifts){
        change=t
        prior=old.rpm
        down=delta<0
        duration=(down?.126:[.151,.092,.243][f.id])*(1.15-.15*f.rate)
      }
      const elapsed=t-change
      let rpm=max(815,f.rpm),gas=wrecked?0:f.throttle,live=i<firstKey?0:1
      if(elapsed<duration)rpm=mix(prior,rpm,smooth(.025,.75,elapsed/duration))
      const fired=(i-ignition)/fps-catchTime
      if(fired<.91&&!wrecked){
        const cranking=smooth(-catchTime,-.015,fired)
        const catchUp=smooth(-.049,.16,fired)
        const release=1-smooth(.16,.874,fired)
        const surge=release*catchUp
        rpm=mix(273+187*cranking,max(rpm,915+1291*release),catchUp)
        gas=gas*catchUp+.576*surge*(1-gas)
        live=.241*cranking+.759*smooth(-.012,.076,fired)
      }
      load+=(gas-load)*(1-exp(-1/(fps*model.delivery)))
      const ay=clamp(curve(f.d)*f.vel*f.vel,-11,11)
      const launch=smooth(2,10,f.vel)*smooth(23,13,f.vel)*smooth(.66,.985,gas)
      const brake=f.brake*smooth(1,12,abs(f.vel))
      Object.assign(s,{time:t,d:f.d,l:f.l,vel:f.vel,carId:f.id,gear:f.gear,
        shiftLength:duration,shift:max(0,duration-elapsed),downshift:down,
        rpm,throttle:gas,driveLoad:wrecked?0:unit(f.driveLoad??load),brake,wetness:f.wet,ay,
        slip:unit(f.slip??(.116*launch+.149*brake+.101*smooth(6,11,abs(ay)))),
        tcs:unit(f.tcs??((f.id===2?.162:.308)*launch)),abs:unit(f.abs??(.29*smooth(.774,1,brake))),
        yaw:f.yaw??0,sideVel:f.sideVel??0,rain:unit(f.rain??0),hand:unit(f.hand??0),
        frontSlip:f.frontSlip??0,rearSlip:f.rearSlip??0,
        bodyWear:unit(f.bodyWear??0),curb:unit(f.curb??0),engineDamage:unit(f.engineDamage??0),
        tyreDamage:f.tyreDamage,scrape:unit(f.scrape??0),grinding:unit(f.grinding??0),
        wrecked,wreckTime,contact:damage})
      const p=state.sample(s,f.interior?4:0).slice()
      p[0]=clamp(rpm,256,model.redline)
      p[10]*=live
      if(damage?.fire===false||f.fire===false)p[17]=0
      // An approaching car exposes the induction before the exhaust takes
      // over at the pass. Let the tyre wash peak under the microphone.
      p[34]=.477*smooth(-4,-38,pose.radial)
      p[20]=min(1.13,p[20]+.216*pose.wash)
      if(!p.every(Number.isFinite))throw Error('Non-finite sound controls on frame '+i)
      const wall=(1-state.bridge)*(1-.59*state.forest)
      const dry=1-.63*p[14]
      const space=(.013+.103*state.tunnel+.067*state.village+.018*state.forest)*dry
      Object.assign(pose,{p,rate:f.rate,wet:p[5],left:space+.071*wall*dry*state.cutL,
        right:space+.071*wall*dry*state.cutR,hall:state.tunnel*dry,impact:!!f.impact})
      if(wrecked)pose.pitch*=.802+.198*f.rate
      cues.ac.currentTime=t
      cues.pose=pose
      if(i===ignition)cues.ignition(catchTime)
      if(shifts)cues.shift(delta,p)
      if(f.impact)cues.crash(f.impact,state,frames,i)
      if(linked&&state.bridge)cues.joints(s,old.d)
      if(sameCar&&s.scrape>.39)cues.rail(s,old.d)
      plan.push(pose)
      old=f
    }
  }
  return plan
}

// Run full 128-sample worklet quanta with fractional-speed readout.
// Resampling after combustion preserves the redline, turbine inertia
// and transmission cuts when the listener is moving towards the car.
function renderShot(Processor,bank,plan,shot,outL,outR){
  const {first,last,pre,post,fadeIn,fadeOut}=shot,start=first*frame,stop=last*frame
  const warm=min(8743+(first%13)*127,stop-start)
  const engine=new Processor({processorOptions:{bank}})
  const a=new Float32Array(129),b=a.slice(),audio=[[a.subarray(1),b.subarray(1)]]
  const controls=plan[first].p.slice(),event={data:controls}
  const rand=random(0xe4c3b9+first)
  const shadowL=new Float32Array(64),shadowR=new Float32Array(64)
  const shade=pole(2100),trail=pole(4.5)
  let bodyFarL=0,bodyFarR=0,spray=0
  const bass=pole(184),tone=pole(1280),treble=pole(5320),slow=pole(18)
  let rotor=128,bodyL=0,bodyR=0,airL=0,airR=0
  let rumble=0,hiss=0,motion=0
  let pan=plan[first].pan,wash=0,level=plan[first].level
  let freq=plan[first].air,width=plan[first].width
  for(let i=start-pre-warm;i<stop+post;i++){
    const index=clamp(i/frame,first,last-1)
    const k=floor(index),f=index-k,p=plan[k],next=plan[min(k+1,last-1)]
    if(rotor>=128){
      a[0]=a[128];b[0]=b[128]
      const advance=next.impact?0:f
      for(let j=0;j<controls.length;j++)controls[j]=mix(p.p[j],next.p[j],advance)
      engine.port.onmessage(event)
      engine.process([],audio)
      rotor-=128
    }
    const j=floor(rotor),u=rotor-j
    const l=mix(a[j],a[j+1],u),r=mix(b[j],b[j+1],u)
    rotor+=mix(p.pitch,next.pitch,f)
    if(i<start-pre)continue
    level+=slow*(p.level-level);pan+=slow*(p.pan-pan)
    freq+=slow*(p.air-freq);width+=slow*(p.width-width)
    wash+=slow*(p.wash-wash)

    // The short wake near a roadside microphone has a slow buffeting
    // component and a brighter, later spray from the contact patches.
    const n=2*rand()-1
    rumble+=bass*(n-rumble)
    motion+=tone*(n-motion)
    hiss+=treble*(n-hiss)
    spray+=trail*(wash-spray)
    const gust=.671*wash*rumble+(.041*wash+.154*spray*p.wet)*(hiss-motion)
    airL+=freq*(l-airL);airR+=freq*(r-airR)
    bodyL+=bass*(airL-bodyL);bodyR+=bass*(airR-bodyR)
    const mid=.5*(airL+airR)+gust
    const side=.5*(airL-airR)*width
    const body=p.inside?.302:p.id===1?.222:.172
    // A centred image stays wide. At the edges the far ear receives a
    // slightly later and more shaded version of the direct sound.
    let x=mid+side+body*bodyL,y=mid-side+body*bodyR
    const here=i&63,across=abs(pan),lag=across*22.3
    const ear=i-floor(lag),fraction=lag-floor(lag)
    bodyFarL+=shade*(x-bodyFarL);bodyFarR+=shade*(y-bodyFarR)
    shadowL[here]=bodyFarL;shadowR[here]=bodyFarR
    if(pan>0)x=mix(x,mix(shadowL[ear&63],shadowL[(ear-1)&63],fraction),.716*across)
    else y=mix(y,mix(shadowR[ear&63],shadowR[(ear-1)&63],fraction),.716*across)
    let gain=level
    if(fadeIn&&i<start+fadeIn)gain*=sin(PI*.5*smooth(start-pre,start+fadeIn,i))
    if(post&&i>stop-fadeOut)gain*=sin(PI*.5*smooth(stop+post,stop-fadeOut,i))
    outL[i]+=x*gain*sqrt(1-pan)
    outR[i]+=y*gain*sqrt(1+pan)
  }
}

// Light stereo returns from the game road's rock cuts, bridge decks
// and tunnels. The delay lines continue ringing through camera edits.
function space(left,right,plan){
  const ring=()=>new Float32Array(16384)
  const l=ring(),r=ring(),ll=ring(),rr=ring(),mask=l.length-1
  const wall=pole(3712),damp=pole(2051),slew=pole(5.1),dc=pole(22)
  let a=0,b=0,c=0,d=0,hall=0,gL=0,gR=0,biasL=0,biasR=0,sum=0
  for(let i=0;i<size;i++){
    const p=plan[floor(i/frame)]
    hall+=slew*(p.hall-hall)
    gL+=slew*(p.left-gL);gR+=slew*(p.right-gR)
    const j=i&mask
    a+=wall*(.73*left[i]+.27*right[i]-a)
    b+=wall*(.73*right[i]+.27*left[i]-b)
    l[j]=a*gL;r[j]=b*gR
    const earlyL=l[(j-802)&mask]+.433*l[(j-279)&mask]
    const earlyR=r[(j-1411)&mask]+.358*r[(j-438)&mask]
    const feedback=.206+.298*hall
    c+=damp*(earlyL+feedback*rr[(j-6117)&mask]-c)
    d+=damp*(earlyR+feedback*ll[(j-4942)&mask]-d)
    ll[j]=c;rr[j]=d
    const gain=.269+.56*hall
    const x=left[i]+earlyL+gain*ll[(j-4955)&mask]
    const y=right[i]+earlyR+gain*rr[(j-6111)&mask]
    biasL+=dc*(x-biasL);biasR+=dc*(y-biasR)
    const taper=smooth(0,193,i)*smooth(size-1,size-11041,i)
    left[i]=(x-biasL)*taper
    right[i]=(y-biasR)*taper
    sum+=left[i]**2+right[i]**2
  }
  return sqrt(sum/(2*size))
}

// Linked look-ahead gain protects short gear attacks without shifting the
// stereo image. Leave a -4.5 dBFS peak margin for the separate score.
function master(left,right,rms){
  if(!(rms>0&&Number.isFinite(rms)))throw Error('Effects stem is silent or invalid.')
  const gain=clamp(.104/rms,.52,1.59)
  const ceiling=.593,gains=channel(),release=1-exp(-1/(.071*rate))
  let future=1,control=1,peak=0,power=0,worst=1
  for(let i=size-1;i>=0;i--){
    const top=gain*max(abs(left[i]),abs(right[i]))
    gains[i]=future=min(1,future+.00291,ceiling/max(.001,top))
  }
  for(let i=0;i<size;i++){
    control=min(gains[i],control+(1-control)*release)
    worst=min(worst,control)
    left[i]*=gain*control;right[i]*=gain*control
    power+=left[i]**2+right[i]**2
    peak=max(peak,abs(left[i]),abs(right[i]))
  }
  return {rmsDBFS:db(sqrt(power/(2*size))),peakDBFS:db(peak),limiterDB:db(worst)}
}

export function renderStem(source){
  const frames=prepareFrames(source)
  const shots=groups(frames),cues=new TrailerCues()
  const plan=score(frames,shots,cues)
  const Processor=processorClass(),bank=engineBank(rate)
  const {left,right}=cues
  for(const shot of shots)renderShot(Processor,bank,plan,shot,left,right)
  cues.mix(plan)
  const rms=space(left,right,plan)
  const stats={shots:shots.length,seconds:size/rate,rate,frames:size,models:[...new Set(frames.map(f=>f.id))],
    impacts:cues.hits.map(h=>h.frame),shifts:cues.shifts,...master(left,right,rms)}
  return {left,right,stats}
}

export function wave24({left,right}){
  const b=Buffer.alloc(44+size*6),rand=random(0x3945de)
  b.write('RIFF',0);b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8)
  b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(2,22)
  b.writeUInt32LE(rate,24);b.writeUInt32LE(6*rate,28)
  b.writeUInt16LE(6,32);b.writeUInt16LE(24,34)
  b.write('data',36);b.writeUInt32LE(6*size,40)
  const pcm=x=>x===0?0:round(x*8388607+rand()-rand())
  for(let i=0;i<size;i++){
    b.writeIntLE(pcm(left[i]),44+i*6,3)
    b.writeIntLE(pcm(right[i]),47+i*6,3)
  }
  return b
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [input,output]=process.argv.slice(2)
  if(!input||!output||!output.toLowerCase().endsWith('.wav')||resolve(input)===resolve(output)){
    throw Error('Run node tools/trailer-sfx.mjs input.json output.wav')
  }
  const frames=JSON.parse(readFileSync(input,'utf8').replace(/^\uFEFF/,''))
  const stem=renderStem(frames)
  mkdirSync(dirname(resolve(output)),{recursive:true})
  writeFileSync(output,wave24(stem))
  console.log(JSON.stringify(stem.stats))
}
