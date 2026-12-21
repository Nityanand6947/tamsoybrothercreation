import {test} from 'node:test'
import assert from 'node:assert/strict'
import {BufferAttribute,OrthographicCamera,PerspectiveCamera,Vector3,Vector4} from 'three'
import {beginCoachView,chasePrism as eye,prepareCoachView} from '../src/coach-lod.js'
import {Motor} from '../src/motor.js'
import {PanelDamage} from '../src/damage.js'
import {analyse,fullCar} from '../tools/coach-lod.mjs'

// CPU geometry only. The test reconstructs the opaque sheet boundaries
// from the actual STR1 files, independent of the stored run table.
const cars=[]
for(let i=0;i<3;i++)cars.push(await fullCar(i))
const vehicle=data=>new Motor(data,{},'',0)
const expected=[34189,28668,36785]
// Avoid formatting several megabytes of geometry in identity failures.
const same=(a,b)=>assert.ok(a===b,'Expected the same object')
const distinct=(a,b)=>assert.ok(a!==b,'Expected different objects')

function camera(car,x=0,y=2.067,z=5.39){
  const c=new PerspectiveCamera(49.4,1.77,.222,6600)
  c.position.set(x,y,z).applyMatrix4(car.shell.matrixWorld)
  c.lookAt(new Vector3().setFromMatrixPosition(car.shell.matrixWorld))
  c.updateMatrixWorld()
  return c
}

// Recheck the inequalities independently by intersecting the 24
// individual corner segments of each omitted triangle with its slice.
const corners=[]
for(const z of [eye.near,eye.far])for(const x of [-eye.x,eye.x])for(const v of [eye.lo,eye.hi])
  corners.push(new Vector3(x,v+eye.k*z,z))
function checkCorner(p,i,gate){
  const x=p.getX(i),y=p.getY(i),z=p.getZ(i)
  if(!(z<=gate.z-.024))return false
  for(const q of corners){
    const t=(gate.z-z)/(q.z-z)
    const u=x+t*(q.x-x),v=y+t*(q.y-y)
    if(Math.abs(u)>=gate.x||v<=gate.lo||v>=gate.hi)return false
  }
  return true
}

for(const data of cars)test(data.label+' omits only triangles screened for the entire chase volume',()=>{
  const {gates,removed}=analyse(data)
  const compact=prepareCoachView(data)
  const source=data.body,raw=source.index.array,idx=compact.index.array
  const p=source.attributes.position
  for(const key of Object.keys(source.attributes))same(compact.attributes[key],source.attributes[key])
  same(compact.boundingSphere,source.boundingSphere)
  assert.equal((raw.length-idx.length)/3,expected[data.id])
  let kept=0,skipped=0,referenced=0
  const used=new Uint8Array(p.count)
  for(let j=0;j<raw.length;j+=3){
    const witness=removed[j/3]
    if(witness){
      const gate=gates[witness-1]
      for(let i=j;i<j+3;i++){
        const k=raw[i]
        if(data.id===0&&k>=67055&&k<74516)assert.fail('Omitted movable aero')
        if(!checkCorner(p,k,gate))assert.fail('Unscreened triangle '+j/3)
      }
      skipped++
    }else{
      for(let i=j;i<j+3;i++){
        const k=raw[i]
        if(idx[kept++]!==k)assert.fail('Changed triangle order or vertex ID')
        if(!used[k]){used[k]=1;referenced++}
      }
    }
  }
  assert.equal(kept,idx.length)
  assert.equal(skipped,expected[data.id])
  assert.ok(referenced<p.count*.9)
  const total=(raw.length+4*data.wheel.index.count+data.calipers.index.length)/3
  assert.ok(skipped/total>.175)
})

test('Compact indices are scoped to one main draw and preserve wheel, brake and wing identities',()=>{
  for(const data of cars){
    const car=vehicle(data),other=vehicle(data)
    const body=car.shell.geometry,mat=car.material,full=body.index
    const brake=car.getObjectByName('Tejas · fixed calipers').geometry
    const compact=prepareCoachView(data)
    const ride={wheels:[.11,.39,.33,.17].map(load=>({travel:.005,load}))}
    car.position.set(-313,170,-22479)
    car.rotation.set(.103,-.58,.061,'YXZ')
    car.pose(3.21,.34,.06,.02,-.023,.8,1,0,9.87,ride)
    car.updateAero?.({time:1,vel:56,brake:1})
    car.updateMatrixWorld()
    let previous
    for(const [x,y,z] of [[0,2.067,5.39],[.45,3.34,7.8],[-.54,4.07,9.67]]){
      const restore=beginCoachView(car,camera(car,x,y,z),true)
      assert.equal(typeof restore,'function')
      if(previous)assert.equal(restore,previous)
      previous=restore
      try{
        same(other.shell.geometry,body)
        same(body.index,full)
        same(car.shell.geometry,compact)
        same(car.shell.material,mat)
        same(car.getObjectByName('Tejas · fixed calipers').geometry,brake)
        assert.ok(car.rims.every(w=>w.geometry===data.wheel&&w.material===mat))
        assert.equal(beginCoachView(car,camera(car),true),undefined)
      }finally{restore()}
      same(car.shell.geometry,body)
    }
    car.material.dispose()
    other.material.dispose()
  }
})

test('Camera cuts, clipping, front views, active damage and other passes retain the complete shell',()=>{
  for(const data of cars){
    const car=vehicle(data)
    const normal=camera(car),clipped=camera(car)
    clipped.near=3.5
    const outside=[new OrthographicCamera(),clipped,camera(car,0,1.14,-.68),
      camera(car,0,1.72,-5.7),camera(car,.61),camera(car,0,3.4),camera(car,0,1.51),
      camera(car,0,2.01,4.9),camera(car,0,4,10.12)]
    for(const c of outside)assert.equal(beginCoachView(car,c,true),undefined)
    assert.equal(beginCoachView(car,normal,false),undefined)
    for(const [key,value] of [['depthTest',false],['depthWrite',false],['alphaTest',.4],
      ['wireframe',true],['transparent',true],['clippingPlanes',[]]]){
      const previous=car.material[key]
      car.material[key]=value
      assert.equal(beginCoachView(car,normal,true),undefined)
      car.material[key]=previous
    }
    same(car.shell.geometry,data.body)
    const panel=new PanelDamage(car,null,new Vector4())
    same(panel.pristine,data.body)
    same(panel.source.idx,data.body.index.array)
    assert.equal(beginCoachView(car,normal,true),undefined)
    same(car.shell.geometry,panel.geometry)
    panel.dispose()
    const restore=beginCoachView(car,normal,true)
    same(car.shell.geometry,prepareCoachView(data))
    restore()
    car.material.dispose()
  }
})

test('Mismatched exports and lite cars stay full, and source disposal releases one cached index buffer',()=>{
  const data=cars[0]
  assert.equal(prepareCoachView({...data,lite:true}),undefined)
  const body=data.body.clone(),copy={...data,body}
  const compact=prepareCoachView(copy)
  same(prepareCoachView(copy),compact)
  let freed=0
  compact.addEventListener('dispose',()=>freed++)
  body.dispose()
  assert.equal(freed,1)
  body.attributes.position.array[0]+=.001
  assert.equal(prepareCoachView(copy),undefined)
  const fresh=data.body.clone()
  fresh.index.array[1]=fresh.index.array[3]
  assert.equal(prepareCoachView({...data,body:fresh}),undefined)
  fresh.dispose()
})

test('A live PanelDamage keeps all attributes, restores full geometry on impact and resumes after repair',()=>{
  for(const data of cars){
    const car=vehicle(data),cam=camera(car)
    const panel=new PanelDamage(car,null,new Vector4())
    const source=panel.geometry,full=source.index
    const draw=()=>beginCoachView(car,cam,true,panel)
    assert.equal(panel.damaged,false)
    const restore=draw(),compact=car.shell.geometry
    assert.equal(typeof restore,'function')
    distinct(compact,source)
    same(compact.index.array,prepareCoachView(data).index.array)
    distinct(compact.index,prepareCoachView(data).index)
    same(compact.attributes,source.attributes)
    same(car.shell.material,panel.material)
    same(panel.geometry.index,full)
    restore()
    same(car.shell.geometry,source)
    panel.queued.push({})
    assert.equal(draw(),undefined)
    panel.queued.length=0
    panel.strike({point:[-.79,.38,-1.96],normal:[-.24,0,-.96],speed:36,deltaV:31,traffic:true})
    assert.equal(panel.damaged,true)
    assert.equal(draw(),undefined)
    same(car.shell.geometry,source)
    const later=new BufferAttribute(new Uint8Array(source.attributes.position.count),1)
    source.setAttribute('later',later)
    panel.repair()
    assert.equal(panel.damaged,false)
    const restored=draw()
    assert.equal(typeof restored,'function')
    same(car.shell.geometry,compact)
    same(compact.attributes.later,later)
    restored()
    source.deleteAttribute('later')
    assert.equal(compact.attributes.later,undefined)
    const position=source.attributes.position,x=position.getX(0)
    position.setX(0,x+.01);position.needsUpdate=true
    assert.equal(draw(),undefined)
    position.setX(0,x);position.needsUpdate=true
    draw()()
    let freed=0
    compact.addEventListener('dispose',()=>freed++)
    panel.dispose()
    assert.equal(freed,1)
    same(car.shell.geometry,data.body)
    car.material.dispose()
  }
})
