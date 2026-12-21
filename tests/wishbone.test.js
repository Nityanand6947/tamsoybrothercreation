import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {Euler,Matrix4,Quaternion,Vector3,Vector4} from 'three'
import {Motor,vehicleData} from '../src/motor.js'
import {PanelDamage} from '../src/damage.js'
import {Drive} from '../src/drive.js'
import {resetRide} from '../src/ride.js'
import {setup} from '../src/chassis.js'

const original=globalThis.fetch,models=[]
try{
  globalThis.fetch=async p=>new Response(await readFile(new URL('../public/'+p,import.meta.url)))
  for(let id=0;id<3;id++)models.push([await vehicleData(id),await vehicleData(id,true)])
}finally{globalThis.fetch=original}

const {abs,min,max,hypot}=Math
const near=(a,b,tol=1e-8)=>assert.ok(abs(a-b)<tol,a+' != '+b)
const create=data=>new Motor(data,{},'',0)
const brakes=car=>car.getObjectByName('Tejas · fixed calipers').geometry.attributes.position

// Project the actual exterior panels onto the y,z plane. Bin triangles
// by height so every measured tyre sample needs only a few candidates.
function makeGauge(data){
  const {position:p,finish:f}=data.body.attributes,idx=data.body.index.array
  const point=i=>new Vector3().fromBufferAttribute(p,i)
  const rows=[],row=y=>Math.floor(y*40)
  for(let i=0;i<idx.length;i+=3){
    const j=idx[i],k=idx[i+1],l=idx[i+2]
    if(f.getX(j)!==0||max(p.getX(j),p.getX(k),p.getX(l))<data.offset+.053)continue
    const a=point(j),b=point(k),c=point(l)
    if(min(a.y,b.y,c.y)>.89||max(abs(a.z),abs(b.z),abs(c.z))<.7)continue
    const y0=row(min(a.y,b.y,c.y)),y1=row(max(a.y,b.y,c.y))
    const z0=min(a.z,b.z,c.z),z1=max(a.z,b.z,c.z)
    const u=b.sub(a),v=c.sub(a),det=u.y*v.z-u.z*v.y
    if(abs(det)<1e-10)continue
    const triangle={a,u,v,z0,z1,d:1/det}
    for(let n=y0;n<=y1;n++)(rows[n]??=[]).push(triangle)
  }
  function panel(y,z){
    let x=0
    for(const {a,u,v,z0,z1,d} of rows[row(y)]??[]){
      if(z<z0||z>z1)continue
      const m=((y-a.y)*v.z-(z-a.z)*v.y)*d,n=(u.y*(z-a.z)-u.z*(y-a.y))*d
      if(m>=0&&n>=0&&m+n<=1)x=max(x,a.x+m*u.x+n*v.x)
    }
    return x
  }
  const tyre=data.wheel.attributes,shoulder=[],q=new Vector3()
  for(let i=0;i<tyre.position.count;i++){
    if(tyre.finish.getX(i)===6&&tyre.position.getX(i)>.1)
      shoulder.push(new Vector3().fromBufferAttribute(tyre.position,i))
  }
  return function measure(transform,r,axle,stats){
    for(const p of shoulder){
      q.copy(p).applyMatrix4(transform)
      if(q.y<r-.05||abs(q.x)<data.offset+.047)continue
      // The folded lip turns back inside the opening at r + 26 mm.
      // Ignore the internal return and points below the visible arch.
      const gap=hypot(max(0,q.y-r),q.z-axle)-r
      if(gap<.026||gap>.153)continue
      const x=panel(q.y,q.z)
      if(!x)continue
      stats.count++
      stats.over=max(stats.over,abs(q.x)-x)
    }
  }
}

test('Tyre shoulders clear the outer fenders under braking and full left or right inputs',t=>{
  for(const [data] of models){
    const car=create(data),measure=makeGauge(data),s=new Drive()
    const corrected={count:0,over:0},rigid={count:0,over:0}
    const relative=new Matrix4(),pivot=new Vector3(),rotation=new Quaternion()
    s.trafficEnabled=false
    s.select(data.id)
    for(const [speed,turn,brake,steps] of [[46,0,1,80],[12,-1,.88,55],[12,1,.88,55]]){
      s.reset(0)
      s.vel=speed
      s.rpm=max(970,s.setRatio(true))
      s.assist='sport'
      s.wetness=.13
      for(let i=0;i<steps;i++){
        s.tick({throttle:0,turn,hand:0,brake})
        car.pose(s.rearWheel,s.steer,s.pitch,s.roll,s.heave,0,0,0,s.frontWheel,s.ride)
        car.updateMatrixWorld()
        const inverse=car.shell.matrix.clone().invert()
        for(const [n,w] of car.rims.entries()){
          const axle=n<2?data.rear:data.front,r=w.userData.radius
          measure(relative.multiplyMatrices(inverse,w.matrix),r,axle,corrected)
          // Compare against a rigid spindle with identical steer, spin,
          // suspension height and sprung body movement.
          pivot.set(n%2?data.offset:-data.offset,w.position.y,axle)
          rotation.setFromEuler(new Euler(w.rotation.x,w.rotation.y,0,'YZX'))
          measure(relative.compose(pivot,rotation,w.scale).premultiply(inverse),r,axle,rigid)
        }
      }
    }
    t.diagnostic(data.label+' | '+corrected.count+' samples | rigid '+(rigid.over*1000).toFixed(2)
      +' mm | linked '+(corrected.over*1000).toFixed(2)+' mm')
    assert.ok(corrected.count>8000&&rigid.count>8000)
    assert.ok(rigid.over>.01&&corrected.over<.001)
    car.material.dispose()
  }
})

test('Camber follows suspension travel independently of spin and the brakes stay on the carriers',()=>{
  for(const [data,lite] of models){
    const car=create(data),other=create(lite),state={carId:data.id}
    resetRide(state)
    const {ride}=state,rest=car.rims.map(w=>w.position.clone())
    const pose=(c,spin,steer=setup[data.id].lock)=>c.pose(spin,steer,-.055,0,-.015,0,0,0,spin*1.12,ride)
    pose(car,0)
    pose(other,0)
    assert.ok(other.rims.every((w,i)=>!w.userData.arm&&w.position.equals(rest[i])&&w.rotation.z===0))
    const src=data.calipers,hardware=brakes(car),version=hardware.version
    const axis=new Vector3(1,0,0),spindles=car.rims.map(w=>axis.clone().applyQuaternion(w.quaternion))
    pose(car,76.32)
    assert.equal(hardware.version,version)
    for(const [i,w] of car.rims.entries()){
      near(axis.clone().applyQuaternion(w.quaternion).distanceTo(spindles[i]),0)
      const side=i%2?1:-1
      near(w.rotation.z,i>1?.052*side:0)
      near(w.position.y,rest[i].y)
      assert.ok(abs(w.position.x-rest[i].x)<.021&&abs(w.position.z-rest[i].z)<=.025+1e-10)
      if(i<2)assert.ok(w.position.equals(rest[i]))
      else assert.ok(side*(w.position.z-rest[i].z)>.02)
      const rot=new Euler(0,w.rotation.y,w.rotation.z,'YZX')
      const actual=new Vector3(),expected=new Vector3()
      for(let j=src.cuts[i];j<src.cuts[i+1];j+=3){
        expected.fromArray(src.position,j).sub(rest[i]).applyEuler(rot).add(w.position)
        near(expected.distanceTo(actual.fromArray(hardware.array,j)),0,2e-7)
      }
    }
    car.pose(0,0,0,.048,0,0,0,0,0,ride)
    for(const [i,w] of car.rims.entries()){
      if(i%2)assert.ok(w.position.equals(rest[i])&&w.rotation.z===0)
      else assert.ok(w.position.x>rest[i].x&&w.rotation.z<0)
    }
    car.material.dispose()
    other.material.dispose()
  }
})

test('A strike during compression preserves the bend and repair never stores temporary offsets',()=>{
  for(const [data] of models){
    const car=create(data),panel=new PanelDamage(car,null,new Vector4()),state={carId:data.id}
    resetRide(state)
    const load=()=>car.pose(1.7,-.24,-.042,-.01,-.003,1,0,0,1.52,state.ride)
    const rest=()=>car.pose(0,0,0,0,0,0,0)
    const wheel=car.rims[3],base=wheel.position.clone()
    load()
    const travel=wheel.position.clone().sub(base),tilt=wheel.rotation.z
    assert.ok(travel.x<-.008&&travel.z<-.01&&tilt>.04)
    panel.strike({point:[.83,.56,-2.12],normal:[.56,0,-.83],speed:36,deltaV:27,traffic:true})
    const bent=wheel.position.clone(),angle=wheel.rotation.z
    assert.ok(angle>tilt+.07&&wheel.userData.hubShift>0)
    for(let i=0;i<6;i++){
      rest()
      near(wheel.position.clone().add(travel).distanceTo(bent),0)
      near(wheel.rotation.z,angle-tilt)
      load()
      near(wheel.position.distanceTo(bent),0)
      near(wheel.rotation.z,angle)
    }
    panel.repair()
    near(wheel.position.distanceTo(base.clone().add(travel)),0)
    near(wheel.rotation.z,tilt)
    rest()
    assert.ok(wheel.position.equals(base)&&wheel.rotation.z===0)
    assert.deepEqual(brakes(car).array,data.calipers.position)
    panel.dispose()
    car.material.dispose()
  }
})
