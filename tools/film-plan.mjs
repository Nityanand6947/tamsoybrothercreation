// Bhor Sandhya • a shot list and deterministically driven picture cars.
// Authored only for the film. There is no prerecorded animation in the game.
import {Vector3,Quaternion,Euler} from 'three'
import {Drive,TICK} from '../src/drive.js'
import {heading,grade,bank,roadPoint,curve,smooth,clamp,mix} from '../src/route.js'
import {writeFile,mkdir} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'

export const FPS=60,frames=FPS*30,scoreIn=238.30
export const model=1
const {abs,atan,sin,cos,exp,min,max}=Math
const vec=(t,a,b)=>a.map((v,i)=>mix(v,b[i],t))
const ease=t=>.31*t+.69*t*t*(3-2*t)
const shot=(name,frame,d,vel,rate,power,extras={})=>({
  name,frame,d,vel,rate,power,sky:1,weather:1,lane:1.28,shutter:.51,...extras
})
// Shot heads are the orchestral accents, not a row of equal-length holds.
// Velocity is in m/s, rate controls how much simulation passes in a second.
export const shots=[
  shot('prima',0,1657,0,1,0,{lane:1.1,ignition:true,shutter:.41}),
  shot('scatto',146,1657,0,1,1,{lane:1.1}),
  shot('centro',293,1678,21,.42,.945,{shutter:.62}),
  shot('lago',381,16,24.5,.893,.815,{lane:1.70}),
  shot('cambio',527,201.5,27.75,.784,.91,{lane:1.64,interior:true}),
  shot('torrente',702,4055,36,.892,.408,{shutter:.46}),
  shot('volo',849,8982,32,.858,.589,{lane:.94}),
  shot('dieci',995,10575,27,.56,.982,{lane:1.62,shutter:.644}),
  shot('galleria',1083,16658,34.4,1,.544,{lane:1.28}),
  shot('valico',1229,17228,20,.783,.741,{weather:3,lane:1.45}),
  shot('freno',1404,20130,33,.61,-.87,{sky:2,brakeHit:true}),
  shot('costa',1463,20641,28,.755,.943,{lane:1.61,sky:2}),
  shot('sera',1551,23633,30.5,.83,.684,{lane:1.46,sky:2})
]
shots.forEach((s,i)=>{
  s.last=(shots[i+1]?.frame??frames)-1
  s.length=s.last-s.frame+1
  s.index=i
})
function local(s,point){
  const pos=roadPoint(s.d,s.l,-.00117*s.l*s.l+.009)
  const q=new Quaternion().setFromEuler(new Euler(atan(grade(s.d)),-heading(s.d)-s.yaw,atan(bank(s.d)),'YXZ'))
  return new Vector3().fromArray(point).applyQuaternion(q).add(pos)
}
function lens(s,eye,aim,fov,stop=4,roll=0,localSpace=true){
  if(localSpace){eye=local(s,eye);aim=local(s,aim)}
  const distance=eye.distanceTo(local(s,[0,.64,0]))
  const focus=aim.distanceTo(eye)
  const right=aim.clone().sub(eye).normalize().cross(new Vector3(0,1,0)).normalize()
  const pan=clamp(right.dot(local(s,[0,.64,0]).sub(eye))/(distance*.72),-.9,.9)
  return {eye:eye.toArray(),aim:aim.toArray(),fov,roll,stop,distance,focus,pan}
}
const world=(s,eye,aim,...args)=>lens(s,eye,aim,...args,false)
function camera(shot,s,t){
  const e=ease(t),u=1-e
  switch(shot.name){
    case 'prima':{
      const a=vec(e,[-1.614,.887,-2.36],[-.772,.645,-3.427])
      const target=vec(t,[-.725,.66,-1.92],[-.574,.586,-1.959])
      return lens(s,a,target,19.5+e*5.2,3.8,.028*u)
    }
    case 'scatto':{
      const a=vec(e,[-3.264,.673,-4.923],[-1.493,.335,-6.183])
      const face=vec(t,[0,.694,-.665],[0,.647,-.425])
      return lens(s,a,face,24.1-1.6*t,3.24,.012*u)
    }
    case 'centro':{
      const a=vec(t,[-2.399,.366,2.046],[-2.442,.411,1.171])
      const target=vec(e,[-.937,.368,1.47],[-.899,.385,1.199])
      return lens(s,a,target,36+3*e,3.15,-.026)
    }
    case 'lago':{
      const a=vec(e,[-2.756,.881,4.959],[-.18,2.278,6.375])
      const aim=vec(e,[0,.669,1.155],[.1,.755,-.541])
      return lens(s,a,aim,30+13.46*e,4.78,.008*u)
    }
    case 'cambio':{
      const glide=smooth(.08,.98,t)
      return {interior:true,eye:vec(e,[-.313,1.065,.222],[-.349,1.102,.157]),
        angles:vec(glide,[-.333,-.041,-.016],[-.097,-.02,0]),fov:36+22*glide,
        roll:0,stop:9.6,distance:.88,focus:.537+glide*1.6,pan:0}
    }
    case 'torrente':{
      const eye=roadPoint(4095,-3.98,.824)
      const aim=local(s,[0,.677+1.073*Math.abs(t-.52),-.141])
      const gap=abs(s.d-4095)
      const fov=mix(46.765,12.41,smooth(.65,31,gap))
      return world(s,eye,aim,fov,3.7,0)
    }
    case 'volo':{
      const theta=.775-.632*e
      const r=19.17+12.65*e
      const eye=roadPoint(s.d-r*sin(theta),s.l+r*cos(theta),11.66+11.46*e)
      const aim=roadPoint(s.d+2.374,s.l-.746,.714)
      return world(s,eye,aim,23.662+8.5*e,6.42,.043*u)
    }
    case 'dieci':{
      const a=vec(t,[.672,2.36,1.622],[-.427,2.252,2.141])
      return lens(s,a,[.015,.989,1.458],35.74,4.357,-.12+e*.137)
    }
    case 'galleria':{
      const a=vec(e,[-1.856,.447,5.785],[-.293,1.521,5.796])
      const aim=vec(e,[0,.73,.2],[0,.553,-.574])
      return lens(s,a,aim,27.56+8.692*e,3.24,.012*u)
    }
    case 'valico':{
      const a=vec(e,[.18,2.953,7.166],[-2.965,1.238,5.463])
      const aim=vec(e,[0,.781,-.843],[0,.841,-.183])
      return lens(s,a,aim,42.1-9.16*e,6.1,-.016*e)
    }
    case 'freno':{
      const a=vec(t,[.391,.677,3.846],[.084,.72,3.577])
      return lens(s,a,[.011,.776,2.244],15.54,3.741,-.021)
    }
    case 'costa':{
      const a=vec(t,[2.034,.499,-5.736],[2.956,.871,-4.756])
      return lens(s,a,[0,.622,-.453],25.14+2.06*e,3.357,.013)
    }
    case 'sera':{
      const g=1-(1-t)**1.92
      const a=vec(g,[2.399,1.058,4.995],[3.537,3.198,8.15])
      const aim=vec(g,[0,.614,1.094],[-.806,1.519,-1.04])
      return lens(s,a,aim,28.131+9.094*g,4.56,-.01*u)
    }
    default:throw Error('Missing camera')
  }
}
function controls(s,cue,t){
  const desired=cue.lane
  const steer=clamp((desired-s.l)*.457-s.lat*.136+curve(s.d+.08*s.vel)*s.vel*s.vel*.0076,-.841,.841)
  const pedal=cue.brakeHit?mix(.09,cue.power,smooth(.103,.178,t)):cue.power
  return {turn:steer,throttle:max(0,pedal),brake:max(0,-pedal),hand:0}
}
// Deterministic sub-ticks drive the same chassis, springs, gearbox, brakes,
// wing hydraulics and spray contacts that run in the interactive version.
export function simulation(cue){
  const s=new Drive()
  s.trafficEnabled=false
  s.weather=cue.weather
  s.select(model)
  s.assist='tour'
  const preroll=cue.vel>.05?.45:0
  s.reset(cue.d-preroll*cue.vel)
  s.l=cue.lane
  if(cue.vel)s.throttle=max(0,cue.power)
  s.vel=cue.vel
  s.rpm=max(955,s.setRatio(true))
  s.time=37.344+cue.index*13.861
  let pos=-preroll
  function advance(t){
    if(t<pos-1e-8)throw Error('Camera running backwards')
    while(pos<t-1e-8){
      const dt=min(TICK,t-pos)
      s.tick(controls(s,cue,pos),dt)
      pos+=dt
    }
    assert(!s.wrecked&&s.bodyWear===0&&abs(s.l)<3.54,cue.name+' off line at '+s.d)
  }
  advance(0)
  return (frame,exposure=0)=>{
    const t=(frame-cue.frame+.5+exposure)/cue.length
    const age=t*cue.length/FPS
    advance(age*cue.rate)
    const cam=camera(cue,s,t)
    if(cue.ignition){
      const live=smooth(.414,.503,age)
      s.brakeLight=smooth(.332,.364,age)*(1-smooth(1.678,2.051,age))
      s.lamps=live
      s.rpm=922+839*exp(-(((age-.579)/.214)**2))+353*exp(-(((age-1.756)/.29)**2))
    }
    return {s,cam}
  }
}
export function audioFrame(cue,s,cam,i){
  return {shot:cue.name,id:model,d:s.d,l:s.l,vel:s.vel,rpm:s.rpm,gear:s.gear,throttle:s.throttle,brake:s.brake,
    wet:s.wetness,interior:!!cue.interior,distance:cam.distance,pan:cam.pan,rate:cue.rate,start:i===4}
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const metadata=[]
  for(const cue of shots){
    const sample=simulation(cue)
    const state=[]
    for(let i=cue.frame;i<=cue.last;i++){
      const {s,cam}=sample(i)
      const snd=audioFrame(cue,s,cam,i)
      assert([snd.vel,snd.d,snd.distance,cam.fov,cam.focus,...cam.eye].every(Number.isFinite))
      metadata.push(snd);state.push(snd)
    }
    const a=state[0],b=state.at(-1)
    console.log(cue.name,cue.frame,cue.last,Math.round(a.d),Math.round(b.d),'km/h',Math.round(3.6*a.vel),Math.round(3.6*b.vel),'gear',a.gear,b.gear,'rpm',Math.round(a.rpm),Math.round(b.rpm),'min range',min(...state.map(f=>f.distance)).toFixed(2))
  }
  assert.equal(metadata.length,frames)
  const folder='temp/film'
  await mkdir(folder,{recursive:true})
  await writeFile(folder+'/plan.json',JSON.stringify(metadata))
}

// Shared physical lens and body-coordinate helpers for the ensemble cut.
export {local,lens,world,vec,ease}
