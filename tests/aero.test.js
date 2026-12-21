import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {Vector3,Vector4,Triangle,Box3} from 'three'
import {Motor,lineup,vehicleData} from '../src/motor.js'
import {PanelDamage} from '../src/damage.js'

// CPU checks against the actual Blender export. No graphics context needed.
async function load(){
  const original=globalThis.fetch
  globalThis.fetch=async path=>new Response(await readFile(new URL('../public/'+path,import.meta.url)))
  try{
    const cars=[]
    for(let i=0;i<lineup.length;i++)cars.push([await vehicleData(i),await vehicleData(i,true)])
    return cars
  }finally{globalThis.fetch=original}
}
const cars=await load(),corsa=cars[0][0]
const vehicle=(data=corsa)=>new Motor(data,{},'',0)
const uniforms=car=>car.shell.material.uniforms
const pose=car=>Array.from(uniforms(car).wingPose.value)
const pins=car=>Array.from(uniforms(car).wingPins.value)
const near=(x,y,tol=2e-6)=>assert.ok(Math.abs(x-y)<tol,x+' deviates from '+y)
const parked=[1,0,0,0],still=[0,0,0,0]
const high={time:1,vel:51,brake:0}

test('All garage choices reuse both linked programs and retain independent wing controls',()=>{
  const player=cars.map(([body])=>new Motor(body,{},'',0,corsa))
  const original=player[0].material
  const panels=player.map(car=>new PanelDamage(car,null,new Vector4()))
  player[0].updateAero(high)
  assert.ok(pose(player[0])[1]>0)
  for(const car of player.slice(1)){
    assert.equal(car.material.vertexShader,original.vertexShader)
    assert.equal(car.material.fragmentShader,original.fragmentShader)
    assert.equal(car.shell.material.vertexShader,player[0].shell.material.vertexShader)
    assert.equal(car.shell.material.fragmentShader,player[0].shell.material.fragmentShader)
    assert.equal(car.updateAero,undefined)
    assert.match(car.material.vertexShader,/if\(wingPose.y==0.\)return;/)
    assert.deepEqual(pose(car),parked)
    assert.deepEqual(pins(car),still)
    assert.notEqual(uniforms(car).tyreProfile,uniforms(player[0]).tyreProfile)
  }
  for(const p of panels)p.dispose()
  for(const car of player)car.material.dispose()
})

test('Only the Shakti player shell receives active aero, without any extra meshes or attributes',()=>{
  for(const data of cars.flat()){
    const car=vehicle(data),source=car.material.vertexShader
    assert.equal(car.shell.geometry,data.body)
    assert.deepEqual(Object.keys(data.body.attributes).sort(),['finish','normal','position'])
    if(data===corsa){
      assert.equal(typeof car.updateAero,'function')
      assert.equal(car.children.length,6) // shell, four wheels and calipers
      assert.match(source,/vLocal\s*=\s*position;/)
      assert.match(source,/vFace\s*=\s*normal;/)
      assert.match(source,/vNormal=.*aeroNormal/)
      assert.match(source,/vWorld=.*aeroPoint/)
      assert.match(source,/gl_Position=.*aeroPoint/)
      assert.ok(data.wheel.attributes.position.count<first)
      assert.ok(data.calipers.position.length/3<first)
    }else{
      assert.equal(car.updateAero,undefined)
      assert.equal(uniforms(car).wingPose,undefined)
      assert.ok(!source.includes('liftWing'))
    }
    car.material.dispose()
  }
  const old=vehicle({...cars[1][0],id:0})
  assert.equal(old.updateAero,undefined)
  old.material.dispose()
})

test('Forward speed extends the stays, heavy braking tips the blade, and simulation time governs both',()=>{
  const car=vehicle(),other=vehicle()
  assert.deepEqual(pose(car),parked)
  assert.deepEqual(pins(car),still)
  for(const [time,vel] of [[0,0],[1,-28],[2,16]]){
    car.updateAero({time,vel,brake:1})
    assert.deepEqual(pose(car),parked)
  }
  car.updateAero({...high,time:2.1})
  assert.ok(pose(car)[1]>0&&pose(car)[1]<Math.sin(.058))
  car.updateAero({...high,time:6,brake:.52})
  const cruise=pose(car)
  near(cruise[1],Math.sin(.058))
  // Check travel at the hinge axis, independent of the foil's rotation.
  const hinge=([c,s,dy,dz],rise)=>{
    near((c-1)*1.028+s*2.00783+dy,rise)
    near((c-1)*2.00783-s*1.028+dz,.013)
  }
  hinge(cruise,.044)
  car.updateAero({...high,time:6,brake:1})
  assert.deepEqual(pose(car),cruise) // repeated photo or menu pass
  car.updateAero({...high,time:6.1,brake:1})
  assert.ok(pose(car)[1]>cruise[1]&&pose(car)[1]<Math.sin(.235))
  car.updateAero({...high,time:8,brake:1})
  near(pose(car)[1],Math.sin(.235))
  hinge(pose(car),.05)
  assert.deepEqual(pose(other),parked)
  car.updateAero({time:15,vel:0,brake:1})
  assert.deepEqual(pose(car),parked)
  car.updateAero({...high,time:30})
  car.updateAero({time:0,vel:0,brake:0})
  assert.deepEqual(pose(car),parked)
  car.material.dispose();other.material.dispose()
})

// Independent CPU counterpart of liftWing() with the measured STR1 ranges.
const first=67055,end=first+7461
function rig(car){
  const {position,normal}=car.shell.geometry.attributes
  const [c,s,dy,dz]=pose(car),[ay,az,by,bz]=pins(car)
  function apply(i,normalOnly=false){
    const p=new Vector3().fromBufferAttribute(normalOnly?normal:position,i)
    if(i<first||i>=end)return p
    const height=position.getY(i)
    i-=first
    if(i>=3975)i-=3177
    if(i>=798&&i<3954){
      if(i<1404&&height<.99)return p
      if((i>=1404&&i<3420)||(i>=3804&&i<3880))return p
      if(i>=3880){
        if(!normalOnly){
          p.y+=i<3917?ay:by
          p.z+=i<3917?az:bz
        }
        return p
      }
    }
    return p.set(p.x,c*p.y+s*p.z+(normalOnly?0:dy),c*p.z-s*p.y+(normalOnly?0:dz))
  }
  return apply
}
function pinAttachment(before,after,start,triangle){
  const point=(sample,i)=>sample(i).setX(0)
  const center=sample=>{
    const head=Array.from({length:37},(_,j)=>point(sample,start+j))
    return new Box3().setFromPoints(head).getCenter(new Vector3())
  }
  const surface=sample=>new Triangle(...[0,1,2].map(j=>point(sample,triangle+j)))
  const a=surface(before).getBarycoord(center(before),new Vector3())
  assert.ok(Math.min(a.x,a.y,a.z)>0)
  const t=surface(after)
  const target=t.a.multiplyScalar(a.x).addScaledVector(t.b,a.y).addScaledVector(t.c,a.z)
  near(target.distanceTo(center(after)),0,.00006)
}

test('The foil, tip caps, lining and hinges stay connected and both pairs of steel pins stay seated',()=>{
  const car=vehicle()
  const src=car.material.vertexShader
  assert.ok(src.includes('gl_VertexID')&&src.includes(`if(i<${first}||i>=${end})`))
  assert.ok(src.includes(`if(i>=${first+3975})i-=3177;`)&&src.includes(`if(i>=${first+798}&&i<${first+3954})`))
  const before=rig(car)
  const {position}=car.data.body.attributes
  const indices=car.data.body.index.array
  for(const state of [high,{...high,time:5,brake:1}]){
    car.updateAero(state)
    const after=rig(car)
    const shared=new Map()
    let moved=0,triangles=0
    for(let i=first;i<end;i++){
      const p=before(i),q=after(i)
      assert.ok(p.equals(new Vector3().fromBufferAttribute(position,i)))
      if(!p.equals(q)){
        assert.ok(q.y>p.y&&q.y-p.y<.09)
        moved++
      }
      const key=p.toArray().join()
      if(shared.has(key))assert.ok(shared.get(key).equals(q))
      else shared.set(key,q)
      near(before(i,true).length(),after(i,true).length())
    }
    assert.equal(moved,2641)
    for(let i=0;i<indices.length;i+=3){
      const a=indices[i],b=indices[i+1],c=indices[i+2]
      if(a<first||a>=end)continue
      const t=new Triangle(after(a),after(b),after(c))
      const face=t.getNormal(new Vector3())
      const normals=after(a,true).add(after(b,true)).add(after(c,true))
      assert.ok(face.dot(normals.normalize())>.80)
      triangles++
    }
    assert.equal(triangles,5526)
    for(const [lower,tri] of [[first+3880,first+1399],[first+7057,first+4578]]){
      pinAttachment(before,after,lower,tri)
      pinAttachment(before,after,lower+37,tri)
    }
  }
  car.material.dispose()
})

test('Front damage preserves lift, a crushed mount jams it, repair restores travel without touching the cache',()=>{
  const car=vehicle()
  car.updateAero(high)
  const extended=pose(car)
  const original=corsa.body.attributes.position.array.slice()
  const damage=new PanelDamage(car,null,new Vector4())
  assert.equal(uniforms(car).wingPose,car.params.wingPose)
  assert.equal(uniforms(car).wingPins,car.params.wingPins)
  assert.equal(car.shell.material.vertexShader.match(/void main\(/g)?.length,1)
  damage.strike({point:[-.1,.55,-2.208],normal:[0,0,-1],speed:32,deltaV:27,traffic:true})
  car.updateAero(high)
  assert.deepEqual(pose(car),extended)
  damage.strike({point:[.39,.92,2.1],normal:[0,0,1],speed:-18,deltaV:31,traffic:true})
  car.updateAero(high)
  assert.deepEqual(pose(car),parked)
  assert.deepEqual(pins(car),still)
  const {position}=car.shell.geometry.attributes
  const sample=rig(car)
  for(let i=first;i<end;i++)assert.ok(sample(i).equals(new Vector3().fromBufferAttribute(position,i)))
  damage.repair()
  car.updateAero(high)
  assert.deepEqual(pose(car),extended)
  damage.dispose()
  assert.equal(car.shell.geometry,corsa.body)
  assert.deepEqual(corsa.body.attributes.position.array,original)
  car.material.dispose()
})
