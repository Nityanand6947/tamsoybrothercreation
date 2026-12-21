import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import * as T from 'three'
import {prepareCalipers} from '../src/calipers.js'
import {PanelDamage} from '../src/damage.js'
import {Motor,lineup,vehicleData} from '../src/motor.js'

// Exercise the actual Blender packer and decoder contract offline.
async function readCars(){
  const original=globalThis.fetch
  globalThis.fetch=async path=>new Response(await readFile(new URL('../public/'+path,import.meta.url)))
  try{
    const cars=[]
    for(let id=0;id<lineup.length;id++){
      cars.push({hero:await vehicleData(id),traffic:await vehicleData(id,true)})
    }
    return cars
  }finally{globalThis.fetch=original}
}
const cars=await readCars()
const brakes=car=>car.getObjectByName('Tejas · fixed calipers')
const vehicle=data=>new Motor(data,{},'',0)

test('Each player mesh separates four brake assemblies while traffic keeps a single body',()=>{
  for(const {hero,traffic} of cars){
    const src=hero.calipers
    assert.ok(src)
    assert.equal(prepareCalipers(hero),hero)
    assert.equal(src.position.length,src.normal.length)
    assert.equal(src.finish.length,src.position.length/3*2)
    assert.equal(src.cuts.length,5)
    assert.equal(src.cuts[0],0)
    assert.equal(src.cuts[4],src.position.length)
    for(let i=0;i<4;i++){
      assert.ok(src.cuts[i]<src.cuts[i+1])
      assert.equal(src.cuts[i+1]%3,0)
    }
    assert.ok(src.index.every(i=>i<src.position.length/3))
    assert.ok(hero.body.index.array.every(i=>i<hero.body.attributes.position.count))
    // Earlier packs without the trailing caliper meshes are also safe.
    const shellOnly={...hero,calipers:undefined}
    assert.equal(prepareCalipers(shellOnly),shellOnly)
    assert.equal(prepareCalipers(traffic),traffic)
    const car=vehicle(traffic)
    assert.equal(brakes(car),undefined)
    assert.equal(car.updateCalipers,undefined)
    car.material.dispose()
  }
})

function checkPose(car,origin){
  const src=car.data.calipers
  const {position,normal}=brakes(car).geometry.attributes
  const actual=new T.Vector3(),expected=new T.Vector3()
  for(let i=0;i<4;i++){
    const wheel=car.rims[i]
    // Steer and impact camber around the upright. Ignore the spinning disc.
    const rotation=new T.Euler(0,wheel.rotation.y,wheel.rotation.z,'YZX')
    for(let j=src.cuts[i];j<src.cuts[i+1];j+=3){
      expected.fromArray(src.position,j).sub(origin[i]).applyEuler(rotation).add(wheel.position)
      assert.ok(expected.distanceTo(actual.fromArray(position.array,j))<2e-7)
      expected.fromArray(src.normal,j).applyEuler(rotation)
      // Quantization to signed shorts truncates each component by up to one.
      assert.ok(expected.distanceTo(actual.fromArray(normal.array,j))<1.8)
    }
  }
}

test('Brake positions follow steering and impact camber without spinning or contaminating the cache',()=>{
  const wear=new T.DataTexture(new Uint8Array(4),1,1)
  for(const {hero} of cars){
    const car=vehicle(hero),other=vehicle(hero)
    const origin=car.rims.map(w=>w.position.clone())
    const rest=hero.calipers.position.slice(),restNormals=hero.calipers.normal.slice()
    const {geometry}=brakes(car)
    const {position,normal}=geometry.attributes
    assert.notEqual(geometry,brakes(other).geometry)
    assert.deepEqual(position.array,rest)
    car.pose(.1,.4,.03,-.05,-.02,0,0,false,.11)
    checkPose(car,origin)
    const version=position.version
    car.pose(2.4,.4,-.01,.04,.03,1,1,false,2.52)
    assert.equal(position.version,version)
    checkPose(car,origin)
    const damage=new PanelDamage(car,wear,new T.Vector4())
    damage.strike({point:[-.79,.38,-1.96],normal:[-.24,0,-.96],speed:36,deltaV:31,traffic:true})
    car.pose(42,-.438,0,0,0,0,0)
    assert.ok(!car.rims[2].position.equals(origin[2]))
    checkPose(car,origin)
    assert.deepEqual(brakes(other).geometry.attributes.position.array,rest)
    assert.deepEqual(hero.calipers.position,rest)
    assert.deepEqual(hero.calipers.normal,restNormals)
    damage.repair()
    car.pose(0,0,0,0,0,0,0)
    assert.deepEqual(position.array,rest)
    assert.deepEqual(normal.array,restNormals)
    damage.dispose()
    let released=0
    geometry.addEventListener('dispose',()=>released++)
    car.material.dispose()
    assert.equal(released,1)
    const returned=vehicle(hero)
    assert.deepEqual(brakes(returned).geometry.attributes.position.array,rest)
    assert.equal(returned.shell.geometry,hero.body)
    returned.material.dispose()
    other.material.dispose()
  }
  wear.dispose()
})

test('Wheel travel, steering geometry and a bent upright remain independent through a repair',()=>{
  for(const {hero} of cars){
    const car=vehicle(hero)
    const origin=car.rims.map(w=>w.position.clone())
    const ride={wheels:[.003,.009,-.007,.001].map(travel=>({travel}))}
    const set=()=>car.pose(1,.217,.015,-.036,-.006,.6,0,false,1,ride)
    set()
    for(let i=0;i<4;i++)assert.equal(car.rims[i].position.y,origin[i].y+ride.wheels[(i+2)%4].travel)
    assert(car.rims[3].rotation.y<car.rims[2].rotation.y)
    const wb=hero.rear-hero.front
    const radius=wb/Math.tan(.217)
    for(const i of [2,3]){
      const r=wb/Math.tan(-car.rims[i].rotation.y)+origin[i].x
      assert(Math.abs(radius-r)<1e-7)
    }
    checkPose(car,origin)
    const panel=new PanelDamage(car,null,new T.Vector4())
    panel.strike({point:[-.79,.38,-1.96],normal:[-.24,0,-.96],speed:36,deltaV:31,traffic:true})
    const link=car.rims[2].userData.hubShift
    assert(link>0)
    ride.wheels[0].travel=-.008
    set()
    assert.equal(car.rims[2].position.y,origin[2].y-.008+link)
    checkPose(car,origin)
    panel.repair()
    set()
    assert.equal(car.rims[2].position.y,origin[2].y-.008)
    assert.equal(car.rims[2].userData.hubShift,0)
    checkPose(car,origin)
    car.pose(0,0,0,0,0,0,0)
    for(let i=0;i<4;i++)assert.ok(car.rims[i].position.equals(origin[i]))
    panel.dispose()
    car.material.dispose()
  }
})
