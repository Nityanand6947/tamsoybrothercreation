import test from 'node:test'
import assert from 'node:assert/strict'
import {gunzipSync} from 'node:zlib'
import {readFile} from 'node:fs/promises'
import {Group,PerspectiveCamera,Vector3,Vector4} from 'three'
import {photoView,seatCamera,interiorFirst,photoCount} from '../src/photo-views.js'
import {PhotoLens,stillSamples} from '../src/lens.js'
import {Glance} from '../src/glance.js'
import {Renderer} from '../src/renderer.js'
import {OrbitGesture} from '../src/orbit.js'
import {unpackCockpits} from '../src/cockpit.js'
import {consoleTravel,clutchTravel} from '../src/cockpit-dials.js'
import {setRatio} from '../src/chassis.js'
import {roadPoint} from '../src/route.js'

test('Cabin photo positions preserve the focus plane of all three steering columns on a banked road',async()=>{
  const data=gunzipSync(await readFile(new URL('../public/models/cockpit.bin',import.meta.url)))
  const cars=unpackCockpits(data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength))
  let max=0,columns=0
  for(const [model,{x,y,z}] of cars.entries()){
    const root=new Group()
    const pivot=new Vector3(x,y,z),cabin={root,pivot,selector:new Vector3(.055,.599,-.237)},lens=new PhotoLens()
    for(const aspect of [.52,1.58,2.1])for(const d of [23.61,23556]){
      roadPoint(d,-1.27,0,root.position)
      root.rotation.set(.037,-.537,.061,'YXZ')
      const camera=new PerspectiveCamera(38,aspect,.34,6250)
      for(let pos=interiorFirst;pos<photoCount;pos++)for(const focus of [0,1,2,3]){
        const view=photoView(pos,model,{focus,aperture:2})
        seatCamera(camera,root,view)
        lens.set(camera,root,view,cabin)
        assert(camera.fov<=77&&camera.near<.04)
        assert(focus===1?lens.focus===52:lens.focus>=.236&&lens.focus<1.6)
        assert(lens.radius<=.013&&lens.radius>0)
        let target=new Vector3(.031,-.018,-lens.focus).applyMatrix4(camera.matrixWorld)
        if(view.focus!==1&&pos<=interiorFirst+2){
          target.copy(pivot)
          if(view.focus===2)target.z-=.352
          if(view.focus===3)target.copy(cabin.selector)
          target.applyQuaternion(root.quaternion).add(root.position)
          columns++
        }
        const projected=target.clone().project(camera)
        for(let i=0;i<stillSamples(view,true);i++){
          lens.sample(camera,i)
          max=Math.max(max,projected.distanceTo(target.clone().project(camera)))
        }
      }
    }
  }
  assert(columns>=108)
  assert(max<1e-8,'Projected wheel drift '+max)
})

test('Pan limits apply only inside the car and gestures cannot move the eye through glass',()=>{
  const g=new OrbitGesture()
  for(let id=0;id<photoCount;id++){
    const pose=photoView(id,2),start={...pose}
    g.start(7,300,120)
    g.move(pose,7,3323,5435)
    assert(pose.seat?pose.azimuth<=1.17&&pose.pitch<=(pose.seat===4?.797:.535):pose.azimuth>2)
    g.move(pose,7,-4000,-4000)
    assert(pose.seat?pose.azimuth>=-1.14&&pose.pitch>=-.079:pose.pitch>=.014)
    assert.deepEqual([pose.x,pose.y,pose.z],[start.x,start.y,start.z])
    assert(g.end(7))
    const next=photoView((id+1)%photoCount,2,pose)
    assert(next.seat?!('radius' in next):!('x' in next))
  }
})

test('Looking left and right from the driver seat stays inside, glancing back clears the body and returns',()=>{
  const car=new Group(),camera=new PerspectiveCamera(34,1.71,.077,7600)
  const look=new Glance(),calls=[]
  const game={car,camera,look,camIndex:4,cockpit:{root:new Group(),
    update:(state,cam,car,view,angle)=>calls.push([view,angle])},u:{eyePos:{value:new Vector3()}}}
  const s={d:23902,l:-1.73,vel:27,camYaw:.034,camRoll:-.037}
  roadPoint(s.d,s.l,0,car.position)
  for(const input of [{},{look:-1},{look:1},{back:true},{},{look:.52}]){
    look.update(input,.016,false,true)
    Renderer.prototype.positionCamera.call(game,s,null)
    assert.equal(game.cockpit.root.visible,!input.back)
    assert.equal(game.car.visible,!!input.back)
    if(input.back)assert(camera.near>.21)
    else{
      assert(camera.near<.08)
      assert.deepEqual(calls.at(-1),[null,(input.look??0)*1.235])
    }
  }
  assert.equal(calls.length,5)
  game.camIndex=0
  const shot=photoView(interiorFirst+1,1)
  Renderer.prototype.positionCamera.call(game,s,shot)
  assert.deepEqual(calls.at(-1),[shot,0])
  Renderer.prototype.positionCamera.call(game,s,photoView(1,1,shot))
  assert(!game.cockpit.root.visible&&car.visible)
  assert.equal(calls.length,6)
})

test('The Baan lever follows the H plate even for an automatic two-gear downshift',()=>{
  const out=new Vector4()
  const positions=[[0,0],[-.055,-.063],[-.055,.063],[0,-.063],[0,.063],[.055,-.063]]
  for(const [gear,p] of positions.entries())assert.deepEqual(consoleTravel({gear},2,out).toArray().slice(2),p)
  assert.deepEqual(consoleTravel({gear:-1},2,out).toArray().slice(2),[.055,.063])
  for(let gear=1;gear<=5;gear++)for(let shiftFrom=1;shiftFrom<=5;shiftFrom++){
    if(gear===shiftFrom)continue
    let x=positions[shiftFrom][0],z=positions[shiftFrom][1],max=0
    for(let i=0;i<=200;i++){
      const s={vel:25,gear,shiftFrom,shiftLength:.243,shift:.243*(1-i/200)}
      consoleTravel(s,2,out)
      if(i===0)assert.deepEqual([out.z,out.w],[x,z])
      assert(out.w===0||[-.055,0,.055].includes(out.z),'lever fouls gate')
      max=Math.max(max,Math.hypot(out.z-x,out.w-z))
      x=out.z;z=out.w
      assert(clutchTravel(s,2)>=0&&clutchTravel(s,2)<=1)
      if(i===100)assert.equal(clutchTravel(s,2),1)
    }
    assert(max<.004)
    assert.deepEqual([x,z],positions[gear])
  }
  const s={carId:2,vel:22,kmh:79.2,gear:5,throttle:0,shift:0,event:()=>{}}
  setRatio(s,false)
  assert.equal(s.shiftFrom,5)
  assert.equal(s.gear,3)
  assert.equal(consoleTravel(s,2,out).z,.055)
})

test('Pedals follow the actual reverse and brake requests, and the forward selectors remain in Drive',()=>{
  const out=new Vector4()
  for(const id of [0,1,2]){
    assert.deepEqual(consoleTravel({gear:3,brake:.3,throttle:.65},id,out).toArray().slice(0,2),[.65,.3])
    if(id!==2)assert(out.w>0&&out.z===0)
    assert.deepEqual(consoleTravel({gear:-1,reverseHold:.42,brake:.7,throttle:0},id,out).toArray().slice(0,2),[.7,0])
    if(id!==2)assert(out.w<0&&out.z===0)
    assert.deepEqual(consoleTravel({gear:-1,reverseHold:.12,brake:.02,throttle:.63},id,out).toArray().slice(0,2),[0,.63])
    assert.equal(clutchTravel({vel:0},id),Number(id===2))
  }
})

test('The compartment light tracks steering, the pedal box, camera cuts and sun angle in body coordinates',async()=>{
  const {CabinLight,cabinMapSize}=await import('../src/cabin-light.js')
  const {Matrix3,Matrix4,Mesh,BoxGeometry}=await import('three')
  const {cockpitShaders}=await import('../src/cockpit.js')
  const uniform=value=>({value})
  const u={under:uniform(0),sun:uniform(new Vector3(-.44,.207,-.872).normalize()),
    controls:uniform(new Vector4(.2,0,0,.018)),carInverse:uniform(new Matrix3()),cabinVP:uniform(new Matrix4()),
    cabinStep:uniform(0),shadeDepth:uniform({}),cabinShadow:uniform(null)}
  const body=new Mesh(new BoxGeometry()),column=new Group(),wheel=new Mesh(body.geometry),hands=new Mesh(body.geometry)
  column.position.set(-.345,.813,-.306)
  column.rotation.x=.248
  column.add(wheel,hands)
  column.updateMatrixWorld()
  const light=new CabinLight(u,cockpitShaders.light,body,column,wheel,hands)
  const saved={}
  let target=saved,passes=0
  const renderer={
    getRenderTarget:()=>target,
    setRenderTarget:t=>target=t,
    render:(scene,cam)=>{
      assert.equal(target,light.target)
      assert(cam.isOrthographicCamera)
      assert.deepEqual(scene.children.map(o=>o.visible),[true,true,hands.visible])
      assert(scene.children[1].matrixWorld.equals(wheel.matrixWorld))
      assert(scene.children[2].matrixWorld.equals(hands.matrixWorld))
      passes++
    }
  }
  assert.deepEqual([0,1280,1792,2304,3072,3840].map(n=>cabinMapSize(n,false)),[0,0,768,1024,1280,1536])
  light.update(renderer,0)
  assert.equal(passes,0)
  assert.equal(u.cabinShadow.value,u.shadeDepth.value)
  light.update(renderer,2304)
  assert.equal(u.cabinStep.value,1/1024)
  assert.equal(u.cabinShadow.value,light.target.depthTexture)
  assert.equal(target,saved)
  light.update(renderer,2304)
  assert.equal(passes,1)
  wheel.rotation.z=.115
  column.updateMatrixWorld()
  light.update(renderer,2304)
  assert.equal(passes,2)
  u.controls.value.w=-.018
  light.update(renderer,2304)
  assert.equal(passes,3)
  hands.visible=false
  light.update(renderer,2304)
  assert.equal(passes,4)
  u.carInverse.value.setFromMatrix4(new Matrix4().makeRotationY(.013))
  light.update(renderer,2304)
  assert.equal(passes,5)
  light.update(renderer,2304,false,true)
  assert.equal(passes,6)
  light.update(renderer,3840,true)
  assert.equal(passes,7)
  assert.equal(u.cabinStep.value,1/2048)
  for(const p of [column.position,new Vector3(0,.604,-.236),new Vector3(.66,.38,-.6),new Vector3(-.7,1.14,-.27)]){
    const t=p.clone().applyMatrix4(u.cabinVP.value)
    for(const n of t.toArray())assert(n>0&&n<1)
    const closer=p.clone().addScaledVector(light.lastSun,.195).applyMatrix4(u.cabinVP.value)
    assert(Math.abs(closer.x-t.x)<1e-8&&Math.abs(closer.y-t.y)<1e-8)
    assert(closer.z<t.z)
  }
  u.under.value=1
  light.update(renderer,3840,true)
  assert.equal(passes,7)
  assert.equal(u.cabinStep.value,0)
  assert.equal(u.cabinShadow.value,u.shadeDepth.value)
})
