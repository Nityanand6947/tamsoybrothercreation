import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {Matrix3,Vector3 as V,Vector4} from 'three'
import {Motor,lineup,vehicleData} from '../src/motor.js'
import {setup} from '../src/chassis.js'
import {PanelDamage} from '../src/damage.js'
import {resetRide,sampleRide} from '../src/ride.js'
import {roadPoint,heading,grade,bank} from '../src/route.js'
import {attachFlex} from '../src/flex.js'

// Use the original STR1 tyre sections and the actual uniform plumbing.
// All of these checks are pure geometry calculations, without a renderer.
async function load(){
  const saved=globalThis.fetch
  globalThis.fetch=async path=>new Response(await readFile(new URL('../public/'+path,import.meta.url)))
  try{
    const models=[]
    for(let i=0;i<lineup.length;i++)models.push([await vehicleData(i),await vehicleData(i,true)])
    return models
  }finally{globalThis.fetch=saved}
}
const models=await load()
const vehicle=data=>new Motor(data,{},'',0)
const near=(x,y,tol=2e-7)=>assert.ok(Math.abs(x-y)<tol,x+' differs from '+y)
const sat=x=>Math.max(0,Math.min(x,1))
const smooth=t=>sat(t)**2*(3-2*sat(t))

function pose(car,loads,spin=0,heading=.46){
  const wheels=loads.map((load,i)=>({load,travel:[.003,-.007,.010,-.002][i]}))
  car.position.set(-191,392,-22154)
  car.rotation.set(.103,-heading,.064,'YXZ')
  car.pose(spin,.37,-.046,.028,.022,.7,1,0,-1.053*spin,{wheels})
  car.updateMatrixWorld()
}

// Reproduce contact selection, including float matrix translations at
// the far end of the route. No wheel-specific attribute or draw is needed.
function corner(car,mesh){
  const {tyreUp,tyrePatch,tyreProfile,tyreSpindle}=car.params
  const world=mesh.matrixWorld
  const hub=new V().setFromMatrixPosition(world)
  for(const key of ['x','y','z'])hub[key]=Math.fround(hub[key])-Math.fround(car.position[key])
  const heading=-car.rotation.y
  const side=hub.x*Math.cos(heading)+hub.z*Math.sin(heading)
  if(Math.abs(side)<.55)return null
  const front=hub.x*Math.sin(heading)-hub.z*Math.cos(heading)>0
  const i=(front?0:2)+(side>0?1:0)
  const [radius,lip,ratio]=tyreProfile.value,gap=car.params.tyreGround.value[i]
  const scale=front?ratio:1
  const up=new V().fromArray(tyreUp.value)
  const transform=new Matrix3().setFromMatrix4(world)
  const down=up.clone().applyMatrix3(transform.transpose()).multiplyScalar(-scale)
  const rise=Math.abs(down.x)>.0001?Math.max(0,hub.dot(up)-tyreSpindle.value[i])*scale:0
  return {i,radius,lip,scale,gap:gap*scale,down,rise,stroke:tyrePatch.value[i]}
}

// JS reference for the GLSL displacement and inverse transpose. Evaluate
// the smooth minimum as an overlap of the free and ground-limited radii.
function flex(contact,p,finish=6,n=null){
  const {radius,lip,scale,down,rise,stroke,gap}=contact
  const r=Math.hypot(p.y,p.z)
  if(![3,6].includes(finish)||r<=lip||r*r>radius*radius+.0002||Math.abs(p.x)>.17||stroke<=0)
    return {p,n}
  const radial=new V(0,p.y/r,p.z/r)
  const slope=radial.dot(down)
  if(slope<=.54)return {p,n}
  const sectorT=sat((slope-.54)/.4),sector=smooth(sectorT)
  const wall=sat((r-lip)/(radius-.010-lip))
  const a=(r-lip)/.021,b=(radius-.010-r)/.026
  const bellT=sat(Math.min(a,b)),bell=smooth(bellT)
  const sag=radius*(1-slope)-down.x*p.x+rise
  const edge=.4*stroke,overlap=Math.max(0,edge-Math.abs(sag-stroke))
  const drop=gap*smooth(stroke/.0016)+Math.min(sag,stroke)-overlap**2/(4*edge)
  const amp=Math.sign(p.x)*.67*stroke
  const lift=new V(0,down.y,down.z)
  lift.divideScalar(lift.lengthSq())
  const q=p.clone().addScaledVector(lift,drop*wall*sector)
  q.x+=amp*bell*sector**2
  if(!n)return {p:q}

  const ds=6*sectorT*(1-sectorT)/.4
  const db=6*bellT*(1-bellT)*(a<b?1/.021:-1/.026)
  const dw=wall<1?1/(radius-.010-lip):0
  const grad=new V(0,down.y,down.z).addScaledVector(radial,-slope).divideScalar(r)
  const gx=radial.clone().multiplyScalar(amp*sector**2*db)
    .addScaledVector(grad,amp*2*sector*bell*ds)
  const weight=sat(.5+(stroke-sag)/(2*edge))
  const gy=radial.clone().multiplyScalar(drop*sector*dw)
    .addScaledVector(grad,wall*(drop*ds-weight*sector*radius))
  gy.x-=weight*sector*wall*down.x
  const j=gx.dot(lift),k=gy.x,l=1+gy.dot(lift),h=n.dot(lift)
  const m=n.clone().multiplyScalar(l-j*k).addScaledVector(gx,k*h-l*n.x).addScaledVector(gy,j*n.x-h)
  m.x*=1+(1/scale**2-1)*wall*sector
  return {p:q,n:m.setLength(n.length())}
}

test('Tyre flex uses the shared full material and cannot select the shell, calipers or traffic',()=>{
  for(const [data,low] of models){
    const car=vehicle(data),lite=vehicle(low)
    const source=car.material.vertexShader
    assert.equal(car.children.length,6)
    assert.equal(car.children.every(m=>m.material===car.material),true)
    assert.equal(lite.updateFlex,undefined)
    assert.equal(lite.params.tyrePatch,undefined)
    assert.ok(!lite.material.vertexShader.includes('flexCasing'))
    assert.equal(typeof car.updateFlex,'function')
    assert.equal(attachFlex(car),car.updateFlex)
    assert.equal(car.material.vertexShader,source)
    assert.match(source,/vLocal=position;/)
    assert.match(source,/vFace=normal;/)
    assert.match(source,/flexCasing\(tyrePoint,tyreNormal\);/)
    if(data.id===0)assert.match(source,/aeroPoint=tyrePoint,aeroNormal=tyreNormal;/)
    else assert.match(source,/gl_Position=.*tyrePoint/)
    assert.deepEqual(Object.keys(data.wheel.attributes).sort(),['finish','normal','position'])
    for(const angle of [-1.4,0,.81]){
      pose(car,[.10,.32,.44,.14],1.928,angle)
      assert.equal(corner(car,car.shell),null)
      assert.equal(corner(car,car.getObjectByName('Tejas · fixed calipers')),null)
      for(const [i,w] of car.rims.entries()){
        assert.equal(corner(car,w).i,(i+2)%4)
        assert.equal(w.geometry,data.wheel)
        assert.equal(w.position.y,w.userData.radius+w.userData.rideOffset)
      }
    }
    car.material.dispose()
    lite.material.dispose()
  }
})

test('Load transfers continuously across both axles and parked pressures survive reset and car changes',()=>{
  for(const [data] of models){
    const car=vehicle(data),other=vehicle(data)
    const patch=car.params.tyrePatch.value,parked=patch.slice()
    const front=setup[data.id].front
    pose(car,[front/2,front/2,(1-front)/2,(1-front)/2])
    assert.deepEqual(patch,parked)
    pose(car,[.07,.38,.42,.13])
    assert.ok(patch[2]>patch[1]&&patch[1]>patch[3]&&patch[3]>patch[0])
    assert.ok(patch.every(x=>x>.001&&x<.016))
    assert.equal(car.params.tyrePatch.value,patch)
    assert.deepEqual(other.params.tyrePatch.value,parked)
    pose(car,[0,.36,.33,.31])
    assert.equal(patch[0],0)
    const free=new V(.11,-data.radius,0)
    assert.equal(flex(corner(car,car.rims[2]),free).p,free)
    pose(car,[0,0,0,0])
    assert.deepEqual(patch,parked)
    car.pose(1,.17,0,0,0,0,0)
    assert.deepEqual(patch,parked)
    car.material.dispose()
    other.material.dispose()
  }
})

test('Mirrored and steered casings keep a flat contact patch, open channels and a rigid bead at all phases',()=>{
  for(const [data] of models){
    const car=vehicle(data),{position,finish,normal}=data.wheel.attributes
    const original=position.array.slice(),base=normal.array.slice()
    const p=new V(),temp=new V()
    for(const spin of [0,Math.PI/64,-11.27]){
      pose(car,[.07,.38,.42,.13],spin)
      const widths=[],bulges=[]
      for(const wheel of car.rims){
        const c=corner(car,wheel)
        const height=q=>temp.copy(q).applyMatrix4(wheel.matrix).y+.009-wheel.userData.rideOffset
        let min=Infinity,bulge=0,grooves=0,lands=0
        for(let i=0;i<position.count;i++){
          p.fromBufferAttribute(position,i)
          const tag=finish.getX(i)
          const q=flex(c,p,tag).p
          if(q===p)continue
          const r=Math.hypot(p.y,p.z)
          assert.ok((tag===6||tag===3)&&r>c.lip&&p.dot(c.down)>.53*r)
          const h=height(q)
          min=Math.min(min,h)
          const growth=Math.abs(q.x)-Math.abs(p.x)
          assert.ok(growth>=0)
          bulge=Math.max(growth,bulge)
          // Sample the central lands and the two 6 mm drainage channels.
          if(tag!==6||Math.abs(p.x)>.04||c.down.dot(p)/r<.9987)continue
          if(c.radius-r<.0004){near(h,0,.00026);lands++}
          else{near(h,.006/c.scale,.00026);grooves++}
        }
        near(min,0,.00028)
        assert.ok(lands>=4&&grooves>=4)
        near(bulge,c.stroke*.67,.00005)
        bulges[c.i]=bulge
        // Interpolate the smooth contact limit independently of the 64
        // angular samples. The side carrying more load must flatten farther.
        const tangent=new V(0,-c.down.z,c.down.y)
        let footprint=0
        for(let j=0;j<=70;j++){
          const a=j*.005
          p.copy(c.down).multiplyScalar(Math.cos(a)).addScaledVector(tangent,Math.sin(a))
          p.multiplyScalar(c.radius-.00017).setX(.018)
          const h=height(flex(c,p).p)
          if(Math.abs(h)<.00025)footprint=2*(c.radius-.00017)*Math.sin(a)/c.scale
        }
        assert.ok(footprint>.059&&footprint<.2)
        widths[c.i]=footprint
      }
      for(const x of [widths,bulges])assert.ok(x[1]>x[0]*1.45&&x[2]>x[3]*1.35)
    }
    assert.deepEqual(position.array,original)
    assert.deepEqual(normal.array,base)
    assert.equal(position.version+normal.version,0)
    car.material.dispose()
  }
})

// Independent central differences on two tangent vectors. Check after
// the same non-uniform scale as the shader's final world normal.
function checkNormal(c,wheel,r,x,theta){
  const axis=new V(0,c.down.y,c.down.z).normalize()
  const across=new V(0,-axis.z,axis.y)
  const radial=axis.multiplyScalar(Math.cos(theta)).addScaledVector(across,Math.sin(theta))
  const p=radial.clone().multiplyScalar(r).setX(x)
  const n=radial.clone().setX(r<c.radius-.010 ? .59 : .04).normalize()
  const u=new V(1,0,0).cross(n).normalize(),v=n.clone().cross(u)
  const local=new Matrix3().setFromMatrix4(wheel.matrix)
  const delta=t=>flex(c,p.clone().addScaledVector(t,.000001)).p
    .sub(flex(c,p.clone().addScaledVector(t,-.000001)).p).applyMatrix3(local)
  const expected=delta(u).cross(delta(v)).normalize()
  const normal=flex(c,p,6,n).n
  near(normal.length(),1)
  assert.ok(expected.distanceTo(normal.applyMatrix3(local).normalize())<.00001)
}

test('Sidewall, shoulder and contact normals follow local surface tangents',()=>{
  for(const [data] of models){
    const car=vehicle(data)
    pose(car,[.1,.24,.31,.35],1.302)
    for(const wheel of car.rims){
      const c=corner(car,wheel)
      for(const theta of [-.24,-.154,.02,.182,.264]){
        checkNormal(c,wheel,c.radius-.00017,-.021,theta)
        if(c.scale===1){
          checkNormal(c,wheel,c.radius-.021,.129,theta)
          checkNormal(c,wheel,c.lip+.014,.119,theta+.52)
          checkNormal(c,wheel,c.lip+.033,-.126,theta-.47)
        }
      }
    }
    car.material.dispose()
  }
})

test('A bent upright changes contact immediately, preserves triangle winding and fully realigns on repair',()=>{
  for(const [data] of models){
    const car=vehicle(data),wheel=car.rims[3]
    const damage=new PanelDamage(car,null,new Vector4())
    pose(car,[.10,.58,.12,.20],-.39)
    const before=corner(car,wheel),pressure=car.params.tyrePatch.value.slice()
    // Impacts are delivered after Motor.pose for this frame.
    damage.strike({point:[.83,.56,-2.12],normal:[.56,0,-.83],speed:36,deltaV:27,traffic:true})
    const c=corner(car,wheel)
    assert.ok(c.rise>.005&&Math.abs(c.down.x)>.07)
    near(c.rise,wheel.userData.hubShift*c.scale,.0003)
    for(const x of [-.095,-.038,.017,.089])checkNormal(c,wheel,c.radius-.00018,x,.19)
    const {position,normal,finish}=data.wheel.attributes
    const from=[],to=[],normals=[]
    let lowest=1,moved=0
    for(let i=0;i<position.count;i++){
      const p=new V().fromBufferAttribute(position,i)
      const n=new V().fromBufferAttribute(normal,i)
      const sample=flex(c,p,finish.getX(i),n)
      from.push(p);to.push(sample.p);normals.push(sample.n)
      if(sample.p===p)continue
      moved++
      const height=sample.p.clone().applyMatrix4(wheel.matrix).y+.009-wheel.userData.rideOffset
      lowest=Math.min(lowest,height)
      near(n.length(),sample.n.length())
    }
    assert.ok(moved>450)
    near(lowest,0,.0013)
    const idx=data.wheel.index.array
    const edge=new V(),a=new V(),b=new V(),n=new V()
    for(let i=0;i<idx.length;i+=3){
      const j=idx[i],k=idx[i+1],l=idx[i+2]
      if(from[j]===to[j]&&from[k]===to[k]&&from[l]===to[l])continue
      a.subVectors(from[k],from[j]).cross(edge.subVectors(from[l],from[j]))
      b.subVectors(to[k],to[j]).cross(edge.subVectors(to[l],to[j]))
      assert.ok(a.dot(b)>0)
      assert.ok(b.dot(n.addVectors(normals[j],normals[k]).add(normals[l]))>0)
    }
    damage.repair()
    car.updateMatrixWorld()
    const repaired=corner(car,wheel)
    near(before.down.distanceTo(repaired.down),0)
    assert.equal(repaired.rise,0)
    assert.deepEqual(car.params.tyrePatch.value,pressure)
    damage.dispose()
    car.material.dispose()
  }
})

// Independently reconstruct the specific two-metre road.js triangle
// under one sampled corner. Avoid loading the rest of the environment.
function deck({d,l}){
  const cuts=[-4.585,-3.96,-2.36,0,2.36,3.96,4.585]
  const j=cuts.findIndex(x=>x>=l),a=cuts[j-1],b=cuts[j]
  const s=Math.floor(d*.5)*2,u=(l-a)/(b-a),v=(d-s)*.5
  const vertex=(z,x)=>roadPoint(z,x,-.00117*x*x)
  const B=vertex(s,b),D=vertex(s+2,a)
  return u+v<=1?vertex(s,a).multiplyScalar(1-u-v).addScaledVector(B,u).addScaledVector(D,v)
    :vertex(s+2,b).multiplyScalar(u+v-1).addScaledVector(B,1-v).addScaledVector(D,1-u)
}

test('Four loaded contacts follow road crown and grade and discard stale samples after a route jump',()=>{
  for(const [data] of models){
    const car=vehicle(data),cfg=setup[data.id]
    let residual=0,unadjusted=0,count=0
    for(let d=5.1;d<24000;d+=713.24){
      const l=d%9<4.5?-1.85:2.22
      const s={carId:data.id,d,l,wetness:1,rain:0,lamps:0,vel:31,sideVel:0,ay:5.8,brake:0}
      resetRide(s)
      const ride=sampleRide(s,cfg,1/120,s.vel,1,0,cfg.front,9.81)
      roadPoint(d,l,-.00117*l*l+.009,car.position)
      car.rotation.set(Math.atan(grade(d)),-heading(d),Math.atan(bank(d)),'YXZ')
      car.pose(1,.126,.024,.021,-.005,0,0,0,1.08,ride)
      car.updateMatrixWorld()
      const up=new V(0,1,0).applyQuaternion(car.quaternion)
      for(const wheel of car.rims){
        const c=corner(car,wheel)
        const p=c.down.clone().multiplyScalar(c.radius-.00017).setX(.018)
        const tread=flex(c,p).p.applyMatrix4(wheel.matrixWorld)
        const h=tread.sub(deck(ride.wheels[c.i])).dot(up)
        residual+=Math.abs(h)
        unadjusted+=Math.abs(h+c.gap/c.scale-.00925)
        count++
      }
      car.position.z+=500
      car.updateFlex(ride)
      for(const x of car.params.tyreGround.value)near(x,.00925)
    }
    assert.ok(residual/unadjusted<.32)
    assert.ok(residual/count<.0012)
    car.material.dispose()
  }
})
