// GHAT · Bhor Sandhya   /   Tre motori
// The same Drive controller, suspension, collisions and road as the game.
// No camera paths or controller inputs are installed in the playable build.
import {Drive,TICK} from '../src/drive.js'
import {curve,roadPoint,clamp,smooth,mix} from '../src/route.js'
import {paint} from '../src/motor.js'
import {local,lens,world,vec,ease} from './film-plan.mjs'
import {mkdir,writeFile} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'

export const FPS=60,frames=40*FPS,scoreIn=152.325
const {round,min,max,sin,cos,abs,exp}=Math
const clock=s=>round((s-scoreIn)*FPS)
const cars=[
  {model:0,paint:2,design:[0,2,3]},
  {model:1,paint:1,design:[3,2,3]},
  {model:2,paint:3,design:[0,0,1]}
]
function cut(name,accent,model,d,vel,rate,power,props={}){
  return {name,frame:clock(accent),...cars[model],d,vel,rate,power,lane:1.41,sky:1,weather:1,shutter:.51,...props}
}
export const contactFrame=clock(173.326)
export const actionCuts=[clock(172.401),clock(174.246),clock(175.401)]
// The record's repeating 15/8 figure has unequal subdivisions. Each cut
// goes on a particular attack, including the brass accent after the crash.
export const shots=[
  cut('fari',scoreIn,2,8705,0,1,0,{ignition:true,shutter:.38}),
  cut('verde',153.706,2,8705,0,1,1),
  cut('radica',156.246,2,8730,19.5,.87,.94,{interior:true}),
  cut('porto',157.861,2,8945,29,.976,.77,{lane:1.22}),
  cut('via',160.631,0,0,0,1,1,{race:true,rollIn:.12}),
  cut('fuga',162.476,0,0,0,.724,1,{race:true,rollIn:1.967}),
  cut('curva',164.096,0,340,38,.68,.67,{lane:1.29}),
  cut('orologio',165.711,0,3997,27,.865,.844,{lane:1.61,interior:true}),
  cut('cascata',167.556,0,4081,31.25,.931,.526,{lane:1.33}),
  cut('fondo',169.171,0,12158,39.56,.503,.64,{lane:1.26,sky:1,weather:1}),
  cut('acqua',170.441,0,14038,56.5,.721,.93,{lane:1.53,sky:0,weather:0}),
  cut('sbandata',171.476,0,14080,58,1,.16,{lane:1.55,sky:0,weather:0,crash:true,shutter:.48}),
  cut('falco',176.096,1,15794,19,.49,.944,{lane:1.22,shutter:.55}),
  cut('dieci',177.476,1,16230,24,.515,.981,{shutter:.585}),
  cut('uscita',179.096,1,16671,36.4,.983,.67,{lane:1.61}),
  cut('innesto',180.941,1,16849,42.816,.886,.988,{interior:true,weather:3}),
  cut('neve',183.476,1,17143,32,.83,.504,{weather:3}),
  cut('sfreccia',185.111,1,17924,37,.92,.78,{weather:3}),
  cut('rossa',186.016,1,20167,39,.63,-.87,{sky:2,brakeHit:true}),
  cut('punta',187.171,1,23599,29.4,.852,.8,{sky:2}),
  cut('stella',189.481,1,23805,28.28,.839,.63,{sky:2})
]
shots.forEach((s,i)=>{
  s.last=(shots[i+1]?.frame??frames)-1
  s.length=s.last-s.frame+1
  s.index=i
})
function inside(eye,angles,fov,focus,stop=8.75){
  return {interior:true,eye,angles,fov,roll:0,stop,distance:.79,focus,pan:0}
}
function camera(cue,s,t,frame){
  const e=ease(t),u=1-e
  switch(cue.name){
    case 'fari':return lens(s,vec(e,[-1.093,.912,-2.666],[-.398,.728,-3.16]),
      vec(t,[-.627,.747,-1.855],[-.534,.616,-2.035]),22.47+e*5.86,3.54,.031*u)
    case 'verde':return lens(s,vec(e,[-1.18,.335,-6.186],[-3.362,.748,-4.76]),
      vec(t,[0,.634,-.541],[.065,.597,-.153]),22.465+1.3*t,3.15,-.015*e)
    case 'radica':return inside(vec(e,[.019,1.022,.259],[-.29,1.051,.18]),
      vec(e,[-.241,.285,.003],[-.164,.036,-.018]),45+6*t,.591+t*.088,8.48)
    case 'porto':{
      const R=15.371+e*33.8,a=1.177+e*1.164
      return world(s,roadPoint(s.d-R*cos(a),s.l+R*sin(a),5.755+e*14.25),
        roadPoint(s.d+1.31-e*11.37,s.l-2.66-e*4.85,.961+e*3.1),29.61+e*2.15,6.31,-.042*u)
    }
    case 'via':return lens(s,vec(e,[-.391,8.246,12.86],[-1.203,2.053,6.719]),
      vec(t,[-1.758,.313,-4.66],[-.288,1.13,-.11]),38.885-3.85*e,6.3,.018*u)
    case 'fuga':return lens(s,vec(e,[-3.578,.353,4.311],[-.18,.693,5.6]),
      vec(e,[.358,.67,.58],[-.347,.76,-1.16]),28.2+e*4.4,4.51,-.027*u)
    case 'curva':{
      const d=363.21,xd=abs(s.d-d)
      return world(s,roadPoint(d,-4.012,.612),local(s,[0,.64+.015*xd,0]),mix(33,11.1,smooth(1.7,21,xd)),3.105,0)
    }
    case 'orologio':return inside(vec(e,[-.448,1.077,.219],[-.208,1.071,.168]),
      vec(e,[-.245,-.048,-.018],[-.22,-.317,.014]),51.4-8*t,1.09-e*.46)
    case 'cascata':return world(s,roadPoint(s.d-9.48-e*4.77,-2.759,2.939+e*4.13),
      roadPoint(s.d+.46,2.486,1.231),30.75+7.128*e,7.44,-.031*u)
    case 'fondo':return lens(s,vec(e,[-2.612,.563,2.209],[-2.109,.385,1.073]),[-.91,.37,1.314],36.402-1.42*e,3.35,.043*u)
    case 'acqua':return lens(s,vec(e,[-1.537,.467,4.34],[.498,1.514,6.374]),
      vec(t,[.085,.678,1.651],[-.091,.783,-.712]),28.02+11.088*e,4.09,.025*u)
    case 'sbandata':return impactCamera(cue,s,frame)
    case 'falco':return lens(s,vec(e,[-1.792,.842,-2.985],[-2.794,.505,-5.793]),
      vec(e,[-.693,.703,-1.977],[-.021,.649,-.76]),22.975+5.23*e,3.8,.022*u)
    case 'dieci':return lens(s,vec(t,[.723,2.366,1.632],[-.544,2.235,2.26]),[.015,.989,1.458],35.74,4.357,-.12+e*.154)
    case 'uscita':return lens(s,vec(e,[-2.287,.539,5.341],[-.222,1.729,6.494]),
      vec(t,[0,.73,.218],[.089,.63,-.585]),29.451+8.967*e,3.37,.016*u)
    case 'innesto':return inside(vec(e,[-.348,1.092,.235],[-.373,1.11,.195]),
      vec(e,[-.36,.017,-.008],[-.099,-.059,.004]),38.5+18.06*e,.527+1.38*smooth(.28,.92,t),10.37)
    case 'neve':return lens(s,vec(e,[-1.645,.747,5.938],[.062,2.089,8.094]),
      vec(e,[0,.914,.211],[.043,1.701,-1.513]),37.3+11.438*e,5.516,-.014*u)
    case 'sfreccia':return world(s,roadPoint(s.d+8.802-e*15.512,14.127,5.746-e*2.613),
      roadPoint(s.d+.585,.993,1.004),18.517+5.475*t,4.121,.039-.078*e)
    case 'rossa':return lens(s,vec(t,[.713,.684,4.1],[-.145,.906,3.752]),[.067,.781,2.112],17.89,3.816,-.019)
    case 'punta':return lens(s,vec(e,[1.923,.487,-5.999],[3.273,1.413,-4.457]),
      vec(t,[0,.667,-.51],[0,.803,-.195]),24.915+1.982*e,3.45,.014*u)
    case 'stella':return world(s,roadPoint(s.d-6.957-13.844*e,2.662-e*1.1,1.485+e*4.29),
      roadPoint(s.d+2.444*e,.788-1.713*e,.772+e*1.67),29.273+e*7.7,5.795,-.016*u)
    default:throw Error('Missing camera')
  }
}
function impactCamera(cue,s,f){
  const [cut1,cut2,cut3]=actionCuts
  if(f<cut1){
    const t=(f-cue.frame)/(cut1-cue.frame)
    return world(s,roadPoint(s.d-7.5,s.l+1.48+1.57*t,1.513+.74*t),
      roadPoint(s.d,s.l,.792),32.532+3.88*t,3.345,-.035*t)
  }
  if(f<cut2){
    const t=(f-cut1)/(cut2-cut1)
    return world(s,roadPoint(14129.793,-6.257,2.94+.344*t),
      local(s,[-.139,.69,-.38]),23.78+1.648*t,4.33,.012-.028*t)
  }
  if(f<cut3){
    const t=(f-cut2)/(cut3-cut2)
    return world(s,roadPoint(s.d+2.107-t*3.43,-7.316,2.567+.266*t),
      local(s,[-.527,.681,-1.798]),25.25+3.589*t,4.812,.015)
  }
  const t=(f-cut3)/(cue.last-cut3+1)
  return world(s,roadPoint(s.d+7.149,-4.981-1.21*t,1.592+.736*t),
    local(s,[-.038,.693,-.371]),22.35+5.88*t,3.435,.027*t)
}

function controls(s,cue,t){
  if(cue.crash)return {throttle:.16,turn:-1,hand:1,brake:0}
  const target=cue.race?1.67:cue.lane
  const steer=clamp((target-s.l)*.457-s.lat*.136+curve(s.d+.08*s.vel)*s.vel*s.vel*.0076,-.841,.841)
  const pedal=cue.brakeHit?mix(.09,cue.power,smooth(.103,.178,t)):cue.power
  return {turn:steer,throttle:max(0,pedal),brake:max(0,-pedal),hand:0}
}

const snapFields=new Set(['carId','gear','request','shiftFrom','sector','tyreDamage','ride','timeTravel','wheelSlip','grid','variant','tint','id','sign'])
function pose(s){
  const dst={}
  for(const [key,value] of Object.entries(s)){
    if(typeof value==='number'||typeof value==='boolean')dst[key]=value
  }
  dst.ride=structuredClone(s.ride)
  dst.tyreDamage=s.tyreDamage.slice()
  return dst
}
function snapshot(s,cue){
  const out=pose(s)
  if(cue.race){
    out.gridCars=s.nearby.map(t=>({...pose(t),speed:t.speed}))
    out.gridCars.sort((a,b)=>a.grid-b.grid)
  }
  if(cue.crash){
    out.railRecord=structuredClone({revision:s.rails.revision,nodes:[...s.rails.nodes],revised:[...s.rails.revised]})
    out.contact=s.contact&&{...s.contact,other:null}
  }
  return out
}
function between(a,b,u){
  const out={...a}
  for(const k in a)if(typeof a[k]==='number'&&Number.isFinite(a[k])&&Number.isFinite(b[k])&&!snapFields.has(k))out[k]=mix(a[k],b[k],u)
  if(a.gridCars)out.gridCars=a.gridCars.map((v,k)=>between(v,b.gridCars[k],u))
  return out
}
// Motion retiming is applied to an already-solved sequence. The physics
// never sees a change in dt and a different shutter cannot move the crash.
function retime(cue,editTime,firstHit){
  if(!cue.crash)return [editTime*cue.rate,cue.rate]
  const lead=(contactFrame-cue.frame)/FPS
  const tail=editTime-lead
  const atContact=.076
  if(tail<0){
    const ramp=(firstHit/lead-atContact)/lead
    return [firstHit+tail*(atContact-ramp*tail),atContact-2*ramp*tail]
  }
  const ramp=max(tail-.62,0)
  return [firstHit+atContact*tail+.066*ramp*ramp,atContact+.132*ramp]
}

export function simulation(cue){
  const hits=[]
  const s=new Drive((kind,hit)=>{
    if(kind==='impact')hits.push({time:pos+TICK,hit:{...hit,other:null}})
  })
  s.trafficEnabled=false
  s.weather=cue.weather
  s.select(cue.model)
  s.assist=cue.crash?'sport':'tour'
  const preroll=round((cue.rollIn??(cue.vel>.05&&!cue.crash?.45:0))/TICK)
  s.reset(cue.d-preroll*TICK*cue.vel,cue.race?'race':'drive')
  s.railPaint=paint(cue.paint).toArray()
  if(!cue.race)s.l=cue.lane
  if(cue.vel)s.throttle=max(0,cue.power)
  s.vel=cue.vel
  s.rpm=max(955,s.setRatio(true))
  if(!cue.race)s.time=37.344+cue.index*13.861
  if(cue.name==='innesto')s.manual=true
  let pos=-preroll*TICK
  const track=[]
  const duration=cue.length/FPS
  for(let i=-preroll;i<=Math.ceil((cue.crash?1.7:duration*cue.rate)/TICK)+1;i++){
    pos=i*TICK
    if(i===109&&cue.name==='innesto')assert(s.paddle(1))
    if(i>=0)track.push(snapshot(s,cue))
    s.tick(controls(s,cue,pos),TICK)
    if(!cue.crash)assert(!hits.length&&!s.wrecked&&s.bodyWear===0&&abs(s.l)<3.54,cue.name+' off line at '+s.d)
  }
  if(cue.crash)assert(hits[0]?.hit.critical&&s.rails.nodes.size,'Missing physical barrier impact')
  let previous=-Infinity
  return (frame,exposure=0)=>{
    const at=frame+.5+exposure
    const age=(at-cue.frame)/FPS,t=age/duration
    const [moment,rate]=retime(cue,age,hits[0]?.time)
    if(moment<previous-1e-8)throw Error('Camera running backwards')
    const step=moment/TICK
    const j=Math.floor(step+1e-9)
    const s=between(track[j],track[j+1],step-j)
    const cam=camera(cue,s,t,at)
    if(cue.ignition){
      const live=smooth(.227,.34,age)
      s.brakeLight=smooth(.232,.267,age)*(1-smooth(.922,1.32,age))
      s.lamps=live
      s.rpm=922+1169*exp(-(((age-.467)/.205)**2))+406*exp(-(((age-1.153)/.241)**2))
    }else s.lamps=1
    const impacts=hits.filter(o=>o.time>previous&&o.time<=moment).map(o=>o.hit)
    previous=moment
    return {s,cam,rate,impacts,hit:frame===contactFrame&&cue.crash?hits[0].hit:null}
  }
}
export function audioFrame(cue,s,cam,i,sample){
  const hit=sample.hit
  return {shot:cue.name,model:cue.model,d:s.d,l:s.l,vel:s.vel,rpm:s.rpm,gear:s.gear,throttle:s.throttle,brake:s.brake,
    wet:s.wetness,interior:!!cue.interior,distance:cam.distance,pan:cam.pan,rate:sample.rate,start:i===3,
    slip:s.slip,sideVel:s.sideVel,yaw:s.yaw,scrape:s.scrape,grinding:s.grinding,bodyWear:s.bodyWear,
    driveLoad:s.driveLoad,engineDamage:s.engineDamage,wrecked:!!s.wrecked,impact:hit||undefined}
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const metadata=[]
  for(const cue of shots){
    const sample=simulation(cue)
    const state=[]
    for(let i=cue.frame;i<=cue.last;i++){
      const m=sample(i),{s,cam}=m
      const snd=audioFrame(cue,s,cam,i,m)
      assert([snd.vel,snd.d,snd.distance,cam.fov,cam.focus,...cam.eye].every(Number.isFinite))
      if(m.impacts.length)console.log('  impact',i,s.d,m.impacts[0].deltaV,'m/s change')
      metadata.push(snd);state.push(snd)
    }
    const a=state[0],b=state.at(-1)
    console.log(cue.name,cue.frame,cue.last,round(a.d),round(b.d),'km/h',round(3.6*a.vel),round(3.6*b.vel),'gear',a.gear,b.gear,
      'rpm',round(a.rpm),round(b.rpm),'min range',min(...state.map(f=>f.distance)).toFixed(2))
  }
  assert.equal(metadata.length,frames)
  const folder='temp/film/ensemble'
  await mkdir(folder,{recursive:true})
  await writeFile(folder+'/plan.json',JSON.stringify(metadata))
}
