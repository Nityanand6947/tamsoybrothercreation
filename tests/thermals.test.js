import test from 'node:test'
import assert from 'node:assert/strict'
import {Drive,TICK} from '../src/drive.js'
import {setup,stepChassis,suspension} from '../src/chassis.js'
import {sampleRide} from '../src/ride.js'
import {brakeSets,resetWing,stepAero,stepBrakes} from '../src/thermals.js'
import {LENGTH} from '../src/route.js'

const {abs,exp,max}=Math

function near(a,b,tolerance=1e-8){
  assert.ok(abs(a-b)<=tolerance,a+' differs from '+b+' by more than '+tolerance)
}
function rig(car=0,wetness=0){
  const s=new Drive()
  s.trafficEnabled=false
  s.assist='sport'
  s.wetness=wetness
  s.select(car)
  s.reset(98)
  contact(s)
  return s
}
function contact(s){
  const cfg=setup[s.carId]
  return sampleRide(s,cfg,TICK,abs(s.vel),1,0,cfg.front,9.81)
}
function energy(s){
  return s.ride.wheels.reduce((total,w)=>total+w.brakeJ,0)
}
function stored(s){
  const pack=brakeSets[s.carId],air=s.ride.ambientC
  return s.ride.wheels.reduce((total,w,i)=>{
    const capacity=i<2?pack.front:pack.rear
    return total+capacity*(pack.skin*(w.rotorC-air)+(1-pack.skin)*(w.coreC-air))
  },0)
}
// A brake dynamometer run. Hold the alignment and grade fixed while the
// normal powertrain, traction limits and hydraulic pressures slow the car.
function stop(s,start,end=0){
  const before=energy(s)
  const u=start/3.6
  s.vel=u
  s.brake=s.abs=s.ax=0
  s.rpm=max(955,s.setRatio(true))
  let heat=0,fade=0,glow=0,distance=0,time=0
  while(s.vel>end/3.6+.01&&time<12){
    s.l=1.38
    s.d=98
    s.rot=s.sideVel=s.yaw=s.ay=s.angle=s.steer=0
    distance+=s.vel*TICK
    stepChassis(s,{brake:1},TICK)
    time+=TICK
    for(const w of s.ride.wheels){
      heat=max(heat,w.rotorC)
      fade=max(fade,w.fade)
      glow=max(glow,w.rotorGlow)
    }
  }
  assert.ok(time<12)
  const available=.5*s.car.weight*(u*u-s.vel*s.vel)
  return {heat,fade,glow,distance,fraction:(energy(s)-before)/available}
}
function ventilate(s,seconds,speed){
  s.vel=speed
  s.brake=s.abs=s.ax=0
  for(let i=0;i<Math.round(seconds/TICK);i++){
    stepAero(s,TICK)
    stepBrakes(s,TICK,0,0,speed,speed,0,1,0,0)
  }
}

test('Brake work splits between discs and is conserved through the friction track and core',()=>{
  for(let car=0;car<3;car++){
    const s=rig(car)
    for(let i=0;i<120;i++)stepBrakes(s,TICK,5,3,40,40,0,1,1,1)
    const [fl,fr,rl,rr]=s.ride.wheels
    const input=s.car.weight*8*40*.9
    near(energy(s),input,1e-6)
    near(fl.brakeJ,input*5/16,1e-6)
    near(fl.brakeJ,fr.brakeJ)
    near(rl.brakeJ,rr.brakeJ)
    const retained=stored(s)
    assert.ok(retained<input&&retained>input*.97)
    assert.ok(fl.rotorC>fl.coreC&&fl.coreC>s.ride.ambientC)
    const face=fl.rotorC,bulk=fl.coreC
    ventilate(s,1.3,0)
    assert.ok(fl.rotorC<face&&fl.coreC>bulk)
    assert.ok(stored(s)<retained)
    near(energy(s),input,1e-6)
  }
})

test('Stationary pressure, coast, locked tyres and collision impulses produce no spurious heat',()=>{
  const s=rig()
  s.reset()
  for(let i=0;i<260;i++)s.tick({brake:1,turn:1})
  near(energy(s),0)
  s.reset(98)
  s.vel=27
  for(let i=0;i<90;i++)s.tick()
  near(energy(s),0)
  s.hand=1
  for(let i=0;i<50;i++)stepBrakes(s,TICK,0,4,27,27,0,1,0,1)
  near(energy(s),0)
  s.impact(22,1)
  assert.ok(s.wrecked)
  near(energy(s),0)
  s.recover()
  s.vel=-8
  s.setRatio(true)
  for(let i=0;i<31;i++)s.tick({throttle:1})
  assert.ok(energy(s)>0&&s.vel> -8)
})

test('The ABS-limited contribution to a normal stop stays below lost kinetic energy',()=>{
  for(let car=0;car<3;car++)for(const wetness of [0,1]){
    const s=rig(car,wetness)
    const result=stop(s,100)
    assert.ok(result.fraction>.68&&result.fraction<.9)
    assert.ok(result.heat>100&&result.heat<275)
    assert.equal(result.fade,0)
    assert.equal(result.glow,0)
    assert.ok(s.ride.wheels[0].brakeJ>s.ride.wheels[2].brakeJ)
  }
})

test('Turn radius, axle load and one-sided water produce independent temperatures',()=>{
  for(const side of [-1,1]){
    const s=rig()
    s.ay=side*6.2
    contact(s)
    stepBrakes(s,TICK,7,3,31,31,side*.5,1,1,1)
    const w=s.ride.wheels
    const outer=side>0?0:1,inner=1-outer
    assert.ok(w[outer].brakeJ>w[inner].brakeJ*1.35)
    assert.ok(w[outer+2].rotorC>w[inner+2].rotorC)
  }
  for(const speed of [0,33]){
    const s=rig(0,1)
    s.vel=speed
    s.sampleWater=l=>Number(l>1.38)
    for(let i=0;i<100;i++)contact(s)
    for(const w of s.ride.wheels)w.rotorC=w.coreC=600
    ventilate(s,20,speed)
    const [fl,fr,rl,rr]=s.ride.wheels
    if(speed===0){
      near(fl.rotorC,fr.rotorC)
      near(rl.rotorC,rr.rotorC)
    }else{
      assert.ok(fl.rotorC>fr.rotorC+65&&rl.rotorC>rr.rotorC+65)
      assert.ok(fl.fade>fr.fade&&fl.rotorGlow>fr.rotorGlow)
    }
  }
})

test('Fade builds progressively under sustained abuse, extends stopping and clears on cooling',()=>{
  const third=[]
  for(let car=0;car<3;car++){
    const s=rig(car)
    const cold=stop(s,195,55)
    assert.equal(cold.fade,0)
    let last=cold
    for(let i=1;i<10;i++){
      ventilate(s,9,38)
      const next=stop(s,195,55)
      assert.ok(next.fade>=last.fade-1e-5&&next.fade<=brakeSets[car].loss)
      if(i===2)third.push(next.fade)
      last=next
    }
    assert.ok(last.glow>.8&&last.fade>.29)
    assert.ok(last.distance>cold.distance*1.13&&last.distance<cold.distance*1.85)
    s.sampleWater=()=>1
    s.wetness=1
    for(let i=0;i<60;i++)contact(s)
    ventilate(s,180,27)
    for(const w of s.ride.wheels){
      assert.ok(w.rotorC<125)
      near(w.rotorGlow,0)
      near(w.fade,0)
    }
    s.wetness=0
    const cooled=stop(s,195,55)
    near(cooled.distance,cold.distance,cold.distance*.035)
  }
  assert.ok(third[2]>third[0]&&third[0]>=third[1])
})

test('One overheated corner reduces its own brake work and produces a controlled pull',()=>{
  function bias(car,hot){
    const s=rig(car)
    s.vel=31
    const wheels=s.ride.wheels
    wheels[hot].rotorC=wheels[hot].coreC=760
    stepBrakes(s,TICK,0,0,31,31,0,1,1,1)
    for(let i=0;i<42;i++)s.tick({brake:.83})
    assert.ok(wheels[hot].brakeJ<wheels[1-hot].brakeJ*.8)
    assert.ok(abs(s.l-1.38)<.18&&!s.contact)
    return s.yaw
  }
  for(let car=0;car<3;car++){
    const delta=bias(car,0)-bias(car,1)
    assert.ok(delta>.001&&delta<.01)
  }
})

test('A high-speed stop can visibly heat the surface before the pads fade',()=>{
  const s=rig()
  const hard=stop(s,240)
  assert.ok(hard.heat>600&&hard.glow>.48&&hard.glow<1)
  near(hard.fade,0)
  assert.ok(s.ride.wheels[0].rotorC>s.ride.wheels[0].coreC*2)
})

test('Climate change, elevation, route reset, repair and replacements initialize correctly',()=>{
  const s=rig()
  const seaLevel=s.ride.ambientC
  s.weather=2
  s.reset(17260)
  assert.ok(s.ride.ambientC<seaLevel-5)
  function cool(){
    near(s.ride.frontFade+s.ride.rearFade,0)
    near(s.ride.wingTravel,1)
    near(energy(s),0)
    for(const w of s.ride.wheels){
      near(w.rotorC,s.ride.ambientC)
      near(w.coreC,w.rotorC)
      near(w.fade+w.rotorGlow,0)
    }
  }
  cool()
  for(const reset of [()=>s.recover(),()=>s.select(2),()=>s.reset(1548)]){
    s.ride.wingTravel=0
    for(const w of s.ride.wheels)w.rotorC=w.coreC=760
    stepBrakes(s,TICK,4,2,31,31,0,1,1,1)
    assert.ok(energy(s)>0&&s.ride.frontFade>.2)
    reset()
    cool()
  }
  s.tick()
  cool()
})

test('Thermal response converges across collision substeps',()=>{
  function pulse(car,n){
    const s=rig(car)
    for(let i=0;i<288*n;i++)stepBrakes(s,TICK/n,8,5,61,61,0,1,1,1)
    return s.ride.wheels[0]
  }
  for(let car=0;car<3;car++){
    const a=pulse(car,1),b=pulse(car,8)
    near(a.brakeJ,b.brakeJ,.00001)
    near(a.rotorC,b.rotorC,.001)
    near(a.coreC,b.coreC,.001)
    near(a.rotorGlow,b.rotorGlow,.0001)
  }
})

test('Wing stroke and air brake follow the Shakti hydraulic response and retract separately',()=>{
  const s=rig(),r=s.ride
  s.vel=40
  s.brake=1
  stepAero(s,.1)
  const stroke=1-exp(-.47),attack=1-exp(-1.1)
  near(r.wingStroke,stroke)
  near(r.wingBrake,stroke*attack)
  s.vel=15
  s.brake=0
  stepAero(s,.1)
  near(r.wingStroke,stroke*exp(-.29))
  near(r.wingBrake,stroke*exp(-.29)*attack*exp(-.5))
  s.vel=28
  resetWing(s)
  near(r.wingStroke,.5)
  s.vel=40
  for(let i=0;i<240;i++)stepAero(s,TICK)
  assert.ok(r.wingStroke>.999&&r.wingBrake===0)
})

test('Dynamic pressure, brake tilt and damaged linkage affect additional wing forces',()=>{
  const s=rig(),r=s.ride
  s.vel=40
  resetWing(s)
  stepAero(s,TICK)
  const down=r.wingDownN,drag=r.wingDragN
  assert.ok(down>100&&drag>10)
  s.vel=80
  stepAero(s,TICK)
  near(r.wingDownN,down*4)
  near(r.wingDragN,drag*4)
  s.brake=1
  resetWing(s)
  stepAero(s,TICK)
  const full=r.wingDownN,airBrake=r.wingDragN
  assert.ok(full>down*12&&airBrake>drag*20)
  r.wingTravel=.5
  stepAero(s,TICK)
  near(r.wingDownN,full*.5)
  assert.ok(r.wingDragN<airBrake*.5&&r.wingDragN>airBrake*.3)
  r.wingTravel=0
  stepAero(s,TICK)
  near(r.wingDownN+r.wingDragN,0)
  r.wingTravel=1
  s.vel=-10
  stepAero(s,TICK)
  near(r.wingDownN+r.wingDragN,0)
  for(const car of [1,2]){
    s.select(car)
    s.vel=72
    stepAero(s,1)
    near(s.ride.wingDownN+s.ride.wingDragN+s.ride.wingStroke+s.ride.wingBrake,0)
  }
})

test('Air brake adds actual drag, rear load and suspension compression',()=>{
  function brakeAtSpeed(travel){
    const s=rig()
    s.vel=57
    s.brake=1
    resetWing(s)
    s.ride.wingTravel=travel
    stepChassis(s,{brake:1},TICK)
    for(let i=0;i<220;i++)suspension(s,TICK)
    return s
  }
  const active=brakeAtSpeed(1),jammed=brakeAtSpeed(0)
  assert.ok(active.vel<jammed.vel)
  const rear=s=>s.ride.wheels[2].load+s.ride.wheels[3].load
  assert.ok(rear(active)>rear(jammed)+.01)
  assert.ok(active.heave<jammed.heave)
})

test('A full dry cruise does not overheat the classic brakes',()=>{
  const s=rig(2)
  s.trafficEnabled=true
  s.weather=3
  s.reset()
  s.toggleCruise()
  let heat=0,fade=0
  for(let i=0;i<120*1800&&!s.finished;i++){
    s.tick()
    for(const w of s.ride.wheels){
      heat=max(heat,w.rotorC)
      fade=max(fade,w.fade)
    }
  }
  assert.equal(s.d,LENGTH)
  assert.ok(s.finished&&!s.contact&&s.passes>3)
  assert.ok(heat>180&&heat<560)
  near(fade,0)
})
