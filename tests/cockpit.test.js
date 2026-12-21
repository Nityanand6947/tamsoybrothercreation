// Geometry, steering and signal integration only. The test canvas records
// drawing commands without rasterising them, and no WebGL context is created.
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import * as T from 'three'
import {Drive} from '../src/drive.js'
import {LENGTH,sections,finishName} from '../src/route.js'
import {loadCockpit,unpackCockpits} from '../src/cockpit.js'
import {mechanicalReadings,paddleTravel,auxiliarySweep,consoleTravel,clutchTravel,makeInstruments} from '../src/cockpit-dials.js'
import {instrumentGlyphs,label,measureLegend} from '../src/instrument-type.js'
import {makeGrip} from '../src/cockpit-hands.js'
import {advanceWiper} from '../src/cockpit-weather.js'

const preview=process.env.COCKPIT_PREVIEW==='1'
const stage=process.env.COCKPIT_STAGE==='1'
const file=stage?(preview?'../temp/cabin-refit/cockpit-audit.bin':'../temp/cabin-refit/cockpit.bin'):preview?'../temp/cockpit-audit.bin':'../public/models/cockpit.bin'
const packed=readFileSync(new URL(file,import.meta.url))
const body=gunzipSync(packed)
const decoded=unpackCockpits(body.buffer.slice(body.byteOffset,body.byteOffset+body.byteLength))
const {PI,sin,cos,hypot,abs,max,min}=Math
const epsilon=(a,b,tol=.000001)=>assert(abs(a-b)<tol,'Expected '+b+', received '+a)
const names=['Shakti 6S','Garud R','Baan 82']

for(const [id,model] of decoded.entries()){
  test(names[id]+' uses finite indexed cabin geometry, complete control tags and a bounded triangle count',()=>{
    const mats=new Set(),controls=new Set()
    let triangles=0,lowestAO=1,collapsed=0,badNormals=0
    for(const key of ['cabin','wheel','glass','gloves']){
      const g=model[key],indices=g.index.array
      assert(g.isBufferGeometry&&indices instanceof Uint16Array)
      const {position:p,normal:n,uv,finish:f}=g.attributes
      assert(p.count<65536&&p.count>0&&n.count===p.count&&uv.count===p.count&&f.count===p.count)
      assert.equal(indices.length%3,0)
      for(let i=0;i<p.count;i++){
        const len=hypot(n.getX(i),n.getY(i),n.getZ(i))
        if(!Number.isFinite(len)||abs(1-len)>.015)badNormals++
        assert(hypot(p.getX(i),p.getY(i),p.getZ(i))<3.6)
        assert(Number.isFinite(uv.getX(i))&&Number.isFinite(uv.getY(i)))
        const mat=f.getX(i),control=f.getZ(i)
        assert(mat>=0&&mat<=80&&control>=0&&control<=14)
        if(control)controls.add(control)
        if(control===1||control===2)assert.equal(key,'cabin')
        if(control===7||control===8)assert.equal(key,'gloves')
        if(control>=9)assert.equal(key,'cabin')
        if(mat===25)assert.equal(control,p.getX(i)<0?9:10)
        const articulated=(mat>=45&&mat<=53)||mat===57||mat===69
        assert.equal(articulated,key==='gloves','Steering animation must only reach driver geometry')
        if(mat===23)assert.equal(key,'wheel','No duplicated rev lights on the instrument panel')
        if(control>=3&&control<=6)assert(mat===61||mat===62)
        lowestAO=min(lowestAO,f.getY(i))
        mats.add(mat)
      }
      const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3()
      for(let k=0;k<indices.length;k+=3){
        const i=indices[k],j=indices[k+1],l=indices[k+2]
        assert(i<p.count&&j<p.count&&l<p.count)
        assert(f.getX(i)===f.getX(j)&&f.getX(i)===f.getX(l))
        assert(f.getZ(i)===f.getZ(j)&&f.getZ(i)===f.getZ(l))
        a.fromBufferAttribute(p,i);b.fromBufferAttribute(p,j);c.fromBufferAttribute(p,l)
        if(b.sub(a).cross(c.sub(a)).lengthSq()<1e-22)collapsed++
      }
      triangles+=indices.length/3
    }
    assert.equal(badNormals,0,'unit-length normals after quantisation')
    assert.equal(collapsed,0,'triangle collapse during 1/12000 m quantisation')
    assert(triangles<110000,'triangles = '+triangles)
    if(!preview)assert(lowestAO<.7,'baked contact occlusion')
    for(const m of [1,10,11,12,39,48,49,51,53,57])
      assert(!mats.has(m),'Unexpected accent stripe, sleeve imprint, demo lamp or stitched outline '+m)
    for(const m of [18,20,21,24,25,26,27,42,43,45,47,60,63,64,69,id===0?66:16])
      assert(mats.has(m),'Missing finish '+m)
    if(id===1)assert([9,23,67,70,71,72,73].every(m=>mats.has(m)),'Track carbon, lights and microfibre')
    else assert(mats.has(58)&&mats.has(id===2?13:65),'Champagne trim and wood fascia')
    assert.deepEqual([...controls].sort((a,b)=>a-b),[
      [1,2,3,4,5,7,8,9,10,11,12,14],[1,2,7,8,9,10,11,12,14],[3,4,5,6,9,10,11,12,13,14]
    ][id])
  })
}

// Local Blender X right, Y forward, Z up. Apply the panel rake and yaw
// before projecting into the game's right-handed coordinate system.
function trimPoint(x,y,z,pitch,yaw,u,depth,h){
  const t=depth*cos(pitch)-h*sin(pitch)
  return [x+u*cos(yaw)-t*sin(yaw),z+depth*sin(pitch)+h*cos(pitch),-(y+u*sin(yaw)+t*cos(yaw))]
}

test('Main upholstery, twill and veneer panels retain their material scale across the dashboard',()=>{
  const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3()
  const u=new T.Vector2(),v=new T.Vector2(),w=new T.Vector2()
  for(const [id,{cabin}] of decoded.entries()){
    const {position,uv,finish}=cabin.attributes
    const indices=cabin.index.array
    for(const material of [[35,59,65,80],[9,67],[13,14,35]][id]){
      let total=0,mapped=0,stretched=0
      for(let j=0;j<indices.length;j+=3){
        const i=indices[j],k=indices[j+1],l=indices[j+2]
        if(finish.getX(i)!==material)continue
        a.fromBufferAttribute(position,i)
        b.fromBufferAttribute(position,k).sub(a)
        c.fromBufferAttribute(position,l).sub(a)
        const area=b.cross(c).length()
        if(area<5e-8)continue
        u.fromBufferAttribute(uv,i)
        v.fromBufferAttribute(uv,k).sub(u)
        w.fromBufferAttribute(uv,l).sub(u)
        const cut=abs(v.cross(w))
        total+=area
        mapped+=cut
        if(cut/area<.48||cut/area>2.07)stretched+=area
      }
      assert(total>0&&mapped/total>.84&&mapped/total<1.17,names[id]+' material scale '+material)
      assert(stretched/total<.025,names[id]+' stretched trim '+material)
    }
  }
})

test('The Baan fascia is a continuous veneered return across the passenger side',()=>{
  const {passenger}=lowerView(decoded[2])
  // A backwards winding here used to expose the underlying knee roll
  // even though the same geometry looked watertight in Blender.
  for(const [x,depth] of [[.167,0],[.197,.002],[.285,.016],[.417,.043],[.486,.056],[.546,.066]]){
    const target=trimPoint(.084,.48,.752,-.245,-.188,x,depth-.002,0)
    const hit=passenger.look(...target)
    assert.equal(hit.mat,13,'Missing veneer at station '+x)
    assert(hit.point.distanceTo(new T.Vector3(...target))<.002,'Wrong fascia depth at '+x)
  }
})

test('Garud vents retain clear outer lips and the tilt control beside the door shoulder',()=>{
  const {driver}=lowerView(decoded[1])
  for(const [x,y,z,yaw] of [[-.633,.462,.777,.345],[-.036,.546,.789,-.213]]){
    const spot=(u,h,d)=>trimPoint(x,y,z,-.272,yaw,u,d,h)
    const centre=driver.look(...spot(0,0,-.006))
    assert.equal(centre.mat,8,'Air direction lever hidden at '+x)
    // The inward quarter is covered by the wheel. Inspect the other side,
    // where the raised door cap previously cut across the vent register.
    for(const a of [-.65,-.26,0,.26,.65]){
      const target=spot((x<-.345?-1:1)*.0495*cos(a),.0495*sin(a),-.0038)
      const lip=driver.look(...target)
      assert([8,64,76].includes(lip.mat),'Vent intersects the trim at '+x)
      assert(lip.point.distanceTo(new T.Vector3(...target))<.0019)
    }
  }
})

function lowerView(model){
  const skin=new T.MeshBasicMaterial({side:T.DoubleSide})
  const solids=[],ray=new T.Raycaster()
  // Keep the source order and indices. Local bounds reject distant batches
  // before the exact ray test so this also runs quickly on a single core.
  for(const g of [model.cabin,model.wheel]){
    const indices=g.index.array,point=new T.Vector3(),batch=256*3
    for(let i=0;i<indices.length;i+=batch){
      const shape=new T.BufferGeometry(),box=new T.Box3()
      for(const [key,value] of Object.entries(g.attributes))shape.setAttribute(key,value)
      const slice=indices.subarray(i,i+batch)
      shape.setIndex(new T.BufferAttribute(slice,1))
      for(const j of slice)box.expandByPoint(point.fromBufferAttribute(g.attributes.position,j))
      shape.boundingBox=box.expandByScalar(.00001)
      shape.boundingSphere=box.getBoundingSphere(new T.Sphere())
      const piece=new T.Mesh(shape,skin)
      if(g===model.wheel){
        piece.position.set(model.x,model.y,model.z)
        piece.rotation.x=model.phi
        piece.updateMatrixWorld()
      }
      solids.push(piece)
    }
  }
  const lens=(x,y,z,pitch,yaw,fov=70)=>{
    const cam=new T.PerspectiveCamera(fov,16/9,.038,5)
    cam.position.set(x,y,z);cam.rotation.set(-pitch,-yaw,0,'YXZ')
    cam.updateMatrixWorld()
    const hit=()=>{
      const h=ray.intersectObjects(solids,false)[0]
      if(!h)return {}
      const f=h.object.geometry.attributes.finish
      return {role:f.getZ(h.face.a),mat:f.getX(h.face.a),point:h.point}
    }
    const look=(x,y,z)=>{
      const point=new T.Vector3(x,y,z),ndc=point.clone().project(cam)
      ray.set(cam.position,point.sub(cam.position).normalize())
      return {ndc,...hit()}
    }
    const cast=(x,y)=>{
      ray.setFromCamera({x,y},cam)
      return hit()
    }
    return {look,cast}
  }
  return {driver:lens(-.336,1.105,.219,.52,.558,65),
    forward:lens(-.345,1.105,.18,.065,0,64),
    glanceLeft:lens(-.336,1.105,.219,.146,-.855,57.4),
    glanceRight:lens(-.336,1.105,.219,.146,1.168,57.4),
    passenger:lens(.292,1.099,.267,.429,-.613,63),
    footwell:lens(-.336,1.105,.219,.535,0),
    left:lens(-.336,1.105,.219,.53,-.849),
    right:lens(.292,1.099,.267,.53,.857)}
}

test('Shakti mirror sockets leave the full tweeter grille clear from the driver',()=>{
  const {forward,glanceLeft,glanceRight}=lowerView(decoded[0])
  const t=.13,x=.815-.197*t-.056
  const y=.611-.601*t+.029*sin(PI*t)-.092,z=.831+.439*t+.009*sin(PI*t)-.031
  for(const s of [-1,1])for(const lens of [forward,s<0?glanceLeft:glanceRight]){
    for(let i=0;i<16;i++){
      const a=i*PI/8
      const target=trimPoint(x*s,y,z,-.233,-s*.54,.03*cos(a),-.00321,.03*sin(a))
      assert.equal(lens.look(...target).mat,66,'Mirror foot cuts into '+s+' grille at '+i)
    }
  }
})

test('Both wing mirrors face the driver and clear the pillar and arm across the glass',()=>{
  for(const [id,m] of decoded.entries()){
    const {forward,glanceLeft,glanceRight}=lowerView(m)
    const eye=new T.Vector3(-.345,1.105,.18)
    for(const [role,glance] of [[9,glanceLeft],[10,glanceRight]]){
      const at=(u,v)=>panelPoint(m.cabin,25,u,v,role)
      const c=at(.5,.5),dx=at(.9,.5).sub(c),dy=at(.5,.9).sub(c)
      const dot=dx.cross(dy).normalize().dot(eye.clone().sub(c).normalize())
      assert(dot>(role===9?.89:.78),names[id]+' mirror '+role+' faces away from the driver')
      // The left centre is covered by the mounted camera test. For a side
      // glance the entire useful field should clear the support and A-pillar.
      for(const u of [.055,.28,.5,.72,.945])for(const v of [.085,.5,.915]){
        const target=at(u,v)
        for(const view of [forward,glance]){
          const h=view.look(...target.toArray())
          const label=names[id]+' mirror '+role+' at '+u+','+v
          assert.equal(h.mat,25,label+' blocked by material '+h.mat)
          assert.equal(h.role,role,label+' misses its glass')
          if(view===glance)assert(max(abs(h.ndc.x),abs(h.ndc.y))<1,label+' outside glance')
        }
      }
    }
  }
})

test('Both seats have interior coverage, door pulls and a visible selector, and pedals clear the wheel',()=>{
  for(const [id,m] of decoded.entries()){
    const {driver,passenger,footwell,left,right}=lowerView(m)
    const knobHeight=[.57,.571,.612][id]
    for(const lens of [driver,passenger]){
      const knob=lens.look(0,knobHeight,-.236)
      assert.equal(knob.role,14,names[id]+' gear knob hidden behind the instrument stack')
      assert(max(abs(knob.ndc.x),abs(knob.ndc.y))<.78)
    }
    if(id===1){
      // Check the strokes at both ends of each letter. The shifter's
      // side guard should clear all three.
      for(const z of [-.26,-.236,-.212]){
        for(const x of [-.036,-.03]){
          const h=driver.look(x,.45123,z)
          assert(h.point&&abs(h.point.y-.45123)<.0025,'Garud guard obscures a selector legend')
        }
      }
    }
    const glass=m.glass.attributes
    let seals=0
    for(let i=0;i<glass.finish.count;i++){
      if(glass.finish.getX(i)!==27||glass.uv.getY(i)>.001)continue
      seals++
      assert(glass.position.getY(i)<.796,'Side glass frit protrudes above the weatherstrip')
    }
    assert.equal(seals,8)
    const cushion=passenger.look(-.218,.376,-.085)
    assert.equal(cushion.mat,[59,67,80][id])
    assert(cushion.point.y>.294&&cushion.point.y<.406)
    for(const [side,lens] of [[-1,left],[1,right]]){
      const grip=lens.look(side*.615,.599,-.135)
      assert(grip.point&&abs(grip.point.x)>.58&&abs(grip.point.x)<.64)
      assert(grip.point.y>.578&&grip.point.y<.653)
      // The sill return previously cut through the upper half of the cone.
      const across=side<0?passenger:driver
      for(const height of [.365,.422,.481]){
        assert.equal(across.look(.674*side,height,-.316).mat,16,names[id]+' door speaker obscured')
      }
    }
    const {position,finish,uv}=m.cabin.attributes
    let ignition=0
    for(let i=0;i<finish.count;i++){
      if(finish.getX(i)!==22)continue
      assert(position.getY(i)<1.17,'Dimming mirror must have no illuminated controls')
      if(abs(uv.getX(i)-7.5/8)+abs(uv.getY(i)-2.5/8)<.0001)ignition++
    }
    assert.equal(ignition,id===2?0:1,names[id]+' ignition count')
    const pedals=[[11,-.222,.267,-.569],[12,-.336,.281,-.548]]
    if(id===2)pedals.push([13,-.452,.281,-.548])
    for(const [tag,x,y,z] of pedals){
      const face=footwell.look(x,y,z)
      assert.equal(face.role,tag,names[id]+' pedal '+tag+' hidden behind the steering wheel or knee shield')
      assert(max(abs(face.ndc.x),abs(face.ndc.y))<.67)
      assert(abs(face.point.z-z)<.013)
    }
    // Downward rays at the wide extremes must terminate on a cushion,
    // the swept door trim, the tunnel or the floor instead of bare road.
    for(const eye of [driver,passenger,footwell,left,right]){
      for(const x of [-.95,-.65,-.35,-.05,.25,.55,.95]){
        for(const y of [-.58,-.94]){
          const h=eye.cast(x,y)
          assert(h.point&&h.point.y>.127,names[id]+' hole in the lower cabin at '+x+', '+y)
        }
      }
    }
  }
})

test('All pedals pivot through their full travel without passing through the heel mat or kick panel',()=>{
  for(const [id,m] of decoded.entries()){
    const {position:p,finish:f}=m.cabin.attributes
    for(const role of id===2?[11,12,13]:[11,12]){
      const x=[-.222,-.336,-.452][role-11]
      let count=0,pivotDelta=Infinity,stroke=0
      for(let i=0;i<f.count;i++){
        if(f.getZ(i)!==role)continue
        count++
        assert(abs(p.getX(i)-x)<.056)
        const y=p.getY(i)-.475,z=p.getZ(i)+.611
        pivotDelta=min(pivotDelta,hypot(y,z))
        for(const t of [0,.25,.5,.75,1]){
          const angle=[.225,.172,.316][role-11]*t
          const height=.475+y*cos(angle)-z*sin(angle)
          const depth=.611-y*sin(angle)-z*cos(angle)
          const floor=max(.156,.158+1.077*(depth-.592),.202+1.541*(depth-.636))
          assert(height>floor+.003,names[id]+' pedal '+role+' floor clearance in mm = '+((height-floor)*1000))
          if(p.getY(i)<.295)stroke=max(stroke,depth+p.getZ(i))
        }
      }
      assert(count>120&&pivotDelta<.011)
      assert(stroke>[.051,.032,.058][role-11]&&stroke<.091)
    }
    const controls=consoleTravel({throttle:.52,brake:.17,gear:2},id,new T.Vector4())
    epsilon(controls.x,.52)
    epsilon(controls.y,.17)
    assert.equal(clutchTravel({vel:15,gear:2,shift:.5,shiftLength:1},id),id===2?1:0)
  }
})

test('The Baan shift rod passes through the physical H gate throughout upshifts and downshifts',()=>{
  const {position:p,finish:f}=decoded[2].cabin.attributes
  let cap=0,base=1,radius=0,rodHeight=0
  for(let i=0;i<p.count;i++){
    const x=abs(p.getX(i)),y=p.getY(i),z=abs(p.getZ(i)+.236)
    if(f.getZ(i)===14){
      if(y<.556)radius=max(radius,hypot(x,z))
      rodHeight=max(rodHeight,y)
    }else if(f.getX(i)===76&&x>.007&&x<.018&&y>.454&&y<.463&&z<.041){
      cap=max(cap,y)
      base=min(base,y)
    }
  }
  assert(radius>.005&&radius<.0058)
  assert(rodHeight>.621&&cap>.4605&&base<.4554)
  const input={gear:1,shiftFrom:0,shiftLength:1,shift:0}
  const out=new T.Vector4()
  for(const [from,to] of [[0,1],[1,2],[2,3],[3,4],[4,5],[5,4],[4,3],[3,2],[2,1],[1,-1]]){
    input.gear=to
    input.shiftFrom=from
    for(let i=0;i<=100;i++){
      input.shift=1-i*.01
      consoleTravel(input,2,out)
      for(const height of [base,cap]){
        const extension=(height-.347)*4
        const x=abs(out.z*extension),z=abs(out.w*extension)
        // The channel is 16 mm wide. Three longitudinal slots share a
        // horizontal centre pass. The side teeth are 9.8 mm across.
        const central=x+radius<.00765,outer=x-radius>.01745&&x+radius<.0335
        assert(central||outer||z+radius<.008,'Selector touched a tooth on '+from+' to '+to)
        assert(z+radius<.0379)
      }
    }
  }
})

test('Mechanical needles follow rotor temperatures, engine speed and speed units',()=>{
  const state=new Drive(),a=new T.Vector4()
  state.select(2)
  state.vel=-100/3.6
  state.rpm=4000
  state.ride.wheels.forEach((w,i)=>w.rotorC=[125,450,300,290][i])
  mechanicalReadings(state,false,a)
  epsilon(a.x,PI*1.5)
  epsilon(a.y,PI*(.716+1.568/3))
  epsilon(a.z,PI*1.5)
  epsilon(a.w,PI*(1.122+.756/3))
  mechanicalReadings(state,true,a)
  epsilon(a.y,PI*(.716+1.568*62.1371192/180))
  epsilon(a.z,PI*(1.122+.756*842/1800))
  epsilon(a.w,PI*(1.122+.756*572/1800))
})
test('Each gauge hand is centred on its barrel, with the Shakti numerals clear of the swept tips',()=>{
  const geometry=[
    [[180,108,4],[480,158,3],[780,108,5]],
    [],
    [[94,71,5],[329,137,4],[631,137,3],[866,71,6]]]
  const p=new T.Vector3(),up=new T.Vector3(0,cos(.348),-sin(.348))
  const towardEye=new T.Vector3(0,sin(.348),cos(.348))
  for(const [id,m] of decoded.entries()){
    const {position,finish}=m.cabin.attributes
    for(const [cx,pixels,role] of geometry[id]){
      const origin=panelPoint(m.cabin,20,cx/960,.5)
      let inner=Infinity,outer=0
      for(let i=0;i<position.count;i++){
        if(finish.getZ(i)!==role)continue
        p.fromBufferAttribute(position,i).sub(origin)
        const height=p.dot(up)*2400/pixels
        const reach=p.x*2400/pixels
        const clearance=p.dot(towardEye)
        assert(abs(height)<.052,names[id]+' needle '+role+' off its pivot')
        assert(clearance>.0016&&clearance<.0036,names[id]+' hand touching scale')
        inner=min(inner,reach);outer=max(outer,reach)
      }
      assert(outer>.939&&outer<.989,names[id]+' arm '+role+' outside its rim')
      if(id===0&&role===3)assert(inner>.65&&inner<.68,'The central tach tip sweeps over the digits')
      else assert(inner<-.14&&inner>-.17,names[id]+' missing counterweight')
    }
  }
})

test('Manual upshifts and downshifts move opposite paddle levers and return to rest',()=>{
  const state=new Drive(),v=new T.Vector2()
  state.trafficEnabled=false;state.manual=true;state.started=true;state.vel=15
  assert(state.paddle(1))
  state.tick({throttle:.18},.064)
  paddleTravel(state,v)
  assert(v.x===0&&v.y>.7)
  state.tick({},.2)
  assert(paddleTravel(state,v).length()===0)
  assert(state.paddle(-1))
  state.tick({},.052)
  paddleTravel(state,v)
  assert(v.y===0&&v.x>.7)
  state.manual=false
  assert.equal(paddleTravel(state,v).length(),0)
})
test('Both hands meet the shaped wheel across its full range without a lock transition pop',()=>{
  const grip=makeGrip(),axis=new T.Vector3(0,0,1)
  const prev=[new T.Vector3(),new T.Vector3()],pt=new T.Vector3()
  for(let id=0;id<3;id++)for(let j=-443;j<=443;j++){
    const wheel=j*.01
    grip.pose(id,wheel)
    const theta=abs(wheel)<.8?wheel:Math.sign(wheel)*(.8+.286*(1-Math.exp((.8-abs(wheel))/.286)))
    const angle=theta-wheel
    for(let i=0;i<2;i++){
      const side=i*2-1
      const palm=grip.uniforms.palms.value[i]
      epsilon(palm.length(),1)
      const wrist=grip.uniforms.wrists.value[i],sleeve=grip.uniforms.sleeves.value[i]
      const shade=grip.uniforms.gripShade.value
      epsilon(sleeve.length(),1)
      if(j>-443)assert(prev[i].distanceTo(wrist)<.004,'Discontinuity at '+wheel)
      prev[i].copy(wrist)
      pt.set(side*(.171-.214),.054,-.074).applyQuaternion(palm).add(wrist)
      pt.applyAxisAngle(axis,-wheel)
      epsilon(shade.getComponent(i*2),pt.x)
      epsilon(shade.getComponent(i*2+1),pt.y)
      const u=side*cos(angle),v=side*sin(angle)
      if(id===1){
        const z=pt.y-(v<0?.008:.015)*v*v
        epsilon(abs(pt.x/.166)**3.52+abs(z/(v<0?.135:.149))**3.52,1)
      }else{
        epsilon(pt.x,u*(id===0?.171:.178))
        epsilon(pt.y,id===0&&.178*v<-.126?-.126-.018*(1-Math.exp((.178*v+.126)/.018)):.178*v)
      }
    }
  }
  grip.release()
  assert(grip.uniforms.gripShade.value.toArray().every(n=>n===1))
})

function neutralGlove(id,model){
  // Apply the steering shader's rest pose. Each car has its own rim width.
  const grip=makeGrip()
  grip.pose(id,0)
  const g=model.gloves.clone(),p=g.attributes.position
  for(let i=0;i<p.count;i++){
    const side=p.getX(i)<0?-1:1
    const wrist=grip.uniforms.wrists.value[side===1?1:0]
    p.setX(i,p.getX(i)-side*.214+wrist.x)
  }
  return g
}

// Halfway between opposite vertices on each swept profile is the centre
// of the physical rim to within the small thumb cutouts. Derive this curve
// from Blender geometry independently of the animation's analytic formula.
function hoopSegments(wheel,id){
  const {position,uv,finish}=wheel.attributes
  // U records distance around the wheel in metres. The split between
  // the first and last UV station must leave one sealed geometric seam.
  // The shorter spoke wraps also use metre UVs. Only the hoop has a
  // course longer than 30 cm, and it repeats the same section at each U.
  const stations=new Map(),cuts=new Set()
  for(let i=0;i<position.count;i++)if(uv.getX(i)>.3&&[0,67,75,80].includes(finish.getX(i)))cuts.add(uv.getY(i))
  for(let i=0;i<position.count;i++){
    if(![0,67,75,80].includes(finish.getX(i)))continue
    const u=uv.getX(i),v=uv.getY(i)
    const p=new T.Vector3().fromBufferAttribute(position,i)
    if(u<0||!cuts.has(v)||hypot(p.x,p.y)<.095)continue
    if(!stations.has(u))stations.set(u,new Map())
    stations.get(u).set(v,p)
  }
  const rows=[...stations].filter(([,row])=>row.size>=15).sort(([a],[b])=>a-b)
  assert.equal(rows.length,153,'Complete steering hoop')
  assert.equal(rows[0][0],0)
  assert(rows.at(-1)[0]>1&&rows.at(-1)[0]<1.16,'Steering perimeter in metres')
  const across=[...rows[0][1]].sort(([,a],[,b])=>a.x-b.x)
  const inner=across[0][0],outer=across.at(-1)[0]
  const path=rows.map(([,row])=>{
    const a=row.get(inner),b=row.get(outer)
    assert(a&&b,'Missing opposite side of the grip')
    const reach=a.distanceTo(b)
    assert(reach>(id===2?.029:.034)&&reach<.051,'Rim section width')
    return a.clone().lerp(b,.5)
  })
  assert(path[0].distanceTo(path.at(-1))<.0001,'Split in the rim at the UV seam')
  return path.slice(1).map((p,i)=>{
    const segment=new T.Line3(path[i],p)
    assert(abs(segment.distance()-(rows[i+1][0]-rows[i][0]))<.0019,'Distorted steering wheel grain')
    return segment
  })
}

test('Index and little finger grips follow the packed rim through flat sections and corners',()=>{
  const axis=new T.Vector3(0,0,1),point=new T.Vector3(),near=new T.Vector3()
  for(const [id,m] of decoded.entries()){
    const lines=hoopSegments(m.wheel,id),grip=makeGrip(),u=grip.uniforms
    for(const side of [-1,1]){
      const i=side===1?1:0
      const joint=new T.Vector3(side*.214,-.054,.074)
      function station(y){
        const line=lines.find(({start:a,end:b})=>a.x*side>0&&(a.y-y)*(b.y-y)<=0)
        return line.at((y-line.start.y)/(line.end.y-line.start.y),new T.Vector3())
      }
      const neutral=station(0)
      // These grip stations are at full flex in the vertex shader.
      for(const reference of [station(-.028),station(.044)]){
        for(let j=-88;j<=88;j++){
          const angle=j*.05
          grip.pose(id,angle)
          point.copy(reference)
          point.x+=side*.171-neutral.x+u.gripCurve.value.getComponent(i)
          point.sub(joint).applyQuaternion(u.palms.value[i]).add(u.wrists.value[i])
          point.applyAxisAngle(axis,-angle)
          let d=Infinity
          for(const line of lines)d=min(d,line.closestPointToPoint(point,true,near).distanceToSquared(point))
          assert(d<(id===0?.00195:id===1?.0035:.0015)**2,names[id]+' lost grip at wheel angle '+angle)
        }
      }
    }
  }
})

test('Each thumb and palm share one sealed surface after position quantisation',()=>{
  for(const [id,m] of decoded.entries()){
    const {position:p,finish:f}=m.gloves.attributes,tri=m.gloves.index.array
    // Materials can split a vertex in the render buffer. Recreate topology
    // from exact packed positions, excluding the decorative seams and strap.
    const keys=new Map(),vertices=[],neighbors=[],faces=[]
    function insert(i){
      const point=new T.Vector3().fromBufferAttribute(p,i),key=point.toArray().join()
      if(!keys.has(key)){
        keys.set(key,vertices.length)
        vertices.push(point)
        neighbors.push([])
      }
      return keys.get(key)
    }
    for(let i=0;i<tri.length;i+=3){
      const mat=f.getX(tri[i])
      if(mat!==45&&mat!==46)continue
      const a=insert(tri[i]),b=insert(tri[i+1]),c=insert(tri[i+2])
      neighbors[a].push(b,c)
      neighbors[b].push(c,a)
      neighbors[c].push(a,b)
      faces.push([a,b,c])
    }
    const visited=new Set()
    let palms=0
    for(let i=0;i<vertices.length;i++){
      if(visited.has(i))continue
      const component=new Set([i]),bounds=new T.Box3()
      for(const v of component){
        visited.add(v)
        bounds.expandByPoint(vertices[v])
        for(const n of neighbors[v])component.add(n)
      }
      if(bounds.max.y-bounds.min.y<.127)continue
      palms++
      const inner=min(abs(bounds.min.x),abs(bounds.max.x))
      assert(inner<.135,'Separate thumb in '+names[id])
      const edges=new Set()
      let total=0
      for(const face of faces){
        if(!component.has(face[0]))continue
        total++
        for(let j=0;j<3;j++){
          const a=face[j],b=face[(j+1)%3]
          assert(!edges.has(a*vertices.length+b),'Reversed or duplicate edge in '+names[id])
          edges.add(a*vertices.length+b)
        }
      }
      for(const key of edges){
        const a=Math.floor(key/vertices.length),b=key%vertices.length
        assert(edges.has(b*vertices.length+a),'Open glove seam in '+names[id])
      }
      assert.equal(component.size-edges.size/2+total,2,'Unexpected opening in '+names[id])
    }
    assert.equal(palms,2,'Missing palm in '+names[id])
  }
})

test('Both wrist closures wrap under the palms without crossing the knuckle material seam',()=>{
  for(const [id,m] of decoded.entries()){
    const {position,uv,finish}=m.gloves.attributes,tri=m.gloves.index.array
    for(const side of [-1,1]){
      // The folded end of the coloured tab is 48 to 50 mm around the
      // gauntlet. Its negative U must stay separate from the dorsal patch.
      const bands=[new T.Box3(),new T.Box3()]
      for(let j=0;j<tri.length;j+=3){
        const a=tri[j]
        if(finish.getX(a)!==47||position.getX(a)*side<0)continue
        const wrist=uv.getX(a)<0,box=bands[+wrist]
        for(let k=j;k<j+3;k++){
          const i=tri[k],u=uv.getX(i)
          assert.equal(u<0,wrist,'The closure and knuckle shield share a face in '+names[id])
          box.expandByPoint(new T.Vector3(abs(u),uv.getY(i),position.getY(i)))
        }
      }
      const [shield,strap]=bands
      assert(strap.max.z<shield.min.z,'The strap projects onto the hand in '+names[id])
      assert(strap.min.x<.005&&strap.max.x>.062&&strap.max.y>.023,'Incomplete wrist closure')
      assert(shield.max.x>.026&&shield.max.y>.08&&shield.max.z>.027,'Incomplete knuckle shield')
    }
  }
})

test('Rounded thumb pads meet the rim on both sides of each steering wheel',()=>{
  const mat=new T.MeshBasicMaterial({side:T.DoubleSide})
  const cast=new T.Raycaster()
  for(const [id,m] of decoded.entries()){
    const glove=new T.Mesh(neutralGlove(id,m),mat)
    const wheel=new T.Mesh(m.wheel,mat)
    for(const side of [-1,1]){
      for(const depth of [.012,.009]){
        cast.set(new T.Vector3(side*.08,.045,depth),new T.Vector3(side,0,0))
        // Measure the pad from hide to hide. A blind stitch or raised welt
        // crossing the ray isn't a separate layer of the underlying finger.
        const [inside,pad]=cast.intersectObject(glove,false).filter(h=>{
          const skin=glove.geometry.attributes.finish.getX(h.face.a)
          return skin===45||skin===46
        })
        const [rim]=cast.intersectObject(wheel,false)
        const thickness=pad.distance-inside.distance
        assert(thickness>.0185&&thickness<.029,'Thumb width '+thickness+' in '+names[id])
        assert(abs(pad.distance-rim.distance)<.0032,'Thumb contact in '+names[id])
      }
    }
    glove.geometry.dispose()
  }
  mat.dispose()
})

test('Both finger pads follow the column levers at rest, half stroke and full shift',()=>{
  const mat=new T.MeshBasicMaterial({side:T.DoubleSide}),ray=new T.Raycaster()
  const s=T.MathUtils.smoothstep
  for(const [id,m] of decoded.slice(0,2).entries()){
    const rest=neutralGlove(id,m)
    const glove=new T.Mesh(rest.clone(),mat),body=new T.Mesh(m.cabin.clone(),mat)
    // The switches live on the column. Bring them into wheel-local space.
    body.position.set(m.x,m.y,m.z)
    body.rotation.x=m.phi
    body.updateMatrixWorld()
    body.matrixWorld.invert()
    const p=m.cabin.attributes.position,h=m.gloves.attributes.position,g=rest.attributes.position
    for(const pull of [0,.5,1]){
      for(let i=0;i<p.count;i++){
        const role=m.cabin.attributes.finish.getZ(i)
        if(role!==1&&role!==2)continue
        const w=pull*s(abs(p.getX(i)+.345),.081,.134)
        body.geometry.attributes.position.setXYZ(i,p.getX(i),p.getY(i)+.0024*w,p.getZ(i)+.0095*w)
      }
      function turn(angle){
        const c=cos(angle),sn=sin(angle)
        const positions=glove.geometry.attributes.position
        for(let i=0;i<h.count;i++){
          const xx=c*g.getX(i)-sn*g.getY(i),x=abs(xx),y=sn*g.getX(i)+c*g.getY(i),z=g.getZ(i)
          positions.setXYZ(i,xx,y,z)
          if(x>=.161||h.getZ(i)>=.002||y<=-.062||y>=.094)continue
          const reach=s(y,-.062,-.048)*(1-s(y,.079,.094))
          const contact=reach*s(x,.094,.106)*(1-s(x,.143,.161))
          const active=rest.attributes.finish.getZ(i)>=7
          const curl=active?(1-s(abs(h.getX(i)),.143,.17))*(1-s(h.getZ(i),-.032,.002)):0
          const travel=pull*s(x,.081,.134)
          const inset=y-(id===0?.003:.008)
          const cap=s(inset,.022,.034)*(1-s(inset,.060,.071))*(1-s(x,.132,.14))
          const depth=-.03822+.00144*cap+.00979*travel*(1-curl)-z
          const compression=.5*(depth+Math.sqrt(depth*depth+5.33e-7))
          positions.setXYZ(i,xx,y+(id===0?-.00024:.00014)*contact*travel*curl,
            z+contact*(.00979*travel*curl+compression))
        }
        glove.geometry.computeBoundingSphere()
      }
      turn(0)
      for(const side of [-1,1])for(const [x,y] of [[.133,.038],[.135,.017]]){
        ray.set(new T.Vector3(side*x,y,-.049),new T.Vector3(0,0,1))
        const finger=ray.intersectObject(glove,false)[0]
        const lever=ray.intersectObject(body,false).filter(h=>
          m.cabin.attributes.finish.getZ(h.face.a)===(side<0?1:2)).at(-1)
        assert(finger&&lever,'Shift switch reach in '+names[id])
        assert.equal(rest.attributes.finish.getZ(finger.face.a),side<0?7:8,'Wrong digit at lever')
        assert(abs(finger.distance-lever.distance)<.003,
          'Finger at '+y+' in '+names[id]+' at pull '+pull+' differs by '+(finger.distance-lever.distance))
      }
      if(pull===1)for(const side of [-1,1]){
        // At this angle the lever sweeps the ring finger as well. A finger
        // left at rest can show through the entire metal blade during a shift.
        turn(side*.42)
        ray.set(new T.Vector3(side*.134,.053,-.049),new T.Vector3(0,0,1))
        const finger=ray.intersectObject(glove,false)[0]
        const lever=ray.intersectObject(body,false).filter(h=>
          m.cabin.attributes.finish.getZ(h.face.a)===(side<0?1:2)).at(-1)
        assert(finger&&lever,'Missing rotated finger or paddle in '+names[id])
        assert.equal(rest.attributes.finish.getZ(finger.face.a),0,'Expected a resting digit')
        assert(abs(finger.distance-lever.distance)<.003,
          'Rotated paddle clearance in '+names[id]+' differs by '+(finger.distance-lever.distance))
      }
    }
    rest.dispose()
    glove.geometry.dispose()
    body.geometry.dispose()
  }
  mat.dispose()
})

// Locate a specific part of an actual packed panel without reconstructing
// its dimensions in the test. The centre of a label alone can be visible
// while the face of a pedestal still cuts through the lower half of its text.
function panelPoint(g,material,u,v,role){
  const {position,uv,finish}=g.attributes,indices=g.index.array
  const point=new T.Vector3()
  for(let i=0;i<indices.length;i+=3){
    const a=indices[i],b=indices[i+1],c=indices[i+2]
    if(finish.getX(a)!==material||role!==undefined&&finish.getZ(a)!==role)continue
    const x=uv.getX(a),y=uv.getY(a)
    const bx=uv.getX(b)-x,by=uv.getY(b)-y,cx=uv.getX(c)-x,cy=uv.getY(c)-y
    const det=bx*cy-cx*by
    if(abs(det)<1e-10)continue
    const s=((u-x)*cy-(v-y)*cx)/det,t=(bx*(v-y)-by*(u-x))/det
    if(s<-.00001||t<-.00001||s+t>1.00001)continue
    return new T.Vector3().fromBufferAttribute(position,a).multiplyScalar(1-s-t)
      .addScaledVector(point.fromBufferAttribute(position,b),s)
      .addScaledVector(point.fromBufferAttribute(position,c),t)
  }
  assert.fail('Missing panel '+material+' at '+[u,v])
}

test('The rolled horn pad, enamel badge and key caps remain legible on a close seated view',()=>{
  const poses=[[-.339,1.076,.177,-.331,-.017,36.8],[-.339,1.053,.195,-.352,-.018,36],[-.342,1.051,.15,-.332,-.018,34]]
  const mat=new T.MeshBasicMaterial({side:T.DoubleSide})
  const ray=new T.Raycaster()
  for(const [id,m] of decoded.entries()){
    const [x,y,z,rx,ry,fov]=poses[id]
    const lens=new T.PerspectiveCamera(fov,16/9,.077,10)
    lens.position.set(x,y,z)
    lens.rotation.set(rx,ry,0,'YXZ')
    lens.updateMatrixWorld()
    const cabin=new T.Mesh(m.cabin,mat),wheel=new T.Mesh(m.wheel,mat)
    wheel.position.set(m.x,m.y,m.z)
    wheel.rotation.x=m.phi
    wheel.updateMatrixWorld()
    function inspect(part,local,finish,label){
      const world=part.localToWorld(local)
      const pixel=world.clone().project(lens)
      const msg=names[id]+' '+label
      assert(abs(pixel.x)<1&&abs(pixel.y)<1,msg+' outside close seated view')
      ray.set(lens.position,world.clone().sub(lens.position).normalize())
      const hit=ray.intersectObjects([wheel,cabin],false)[0]
      assert(hit,msg+' missing')
      const first=hit.object.geometry.attributes.finish.getX(hit.face.a)
      assert.equal(first,finish,msg+' occluded')
      assert(hit.point.distanceTo(world)<.00033,msg+' masked by another part of the assembly')
    }
    const [cy,depth,r]=[[.001,.04792,.0141],[.0014,.04441,.0134],[0,.031,.0137]][id]
    for(const side of [-1,1]){
      inspect(wheel,new T.Vector3(side*r*.654,cy+r*.456,depth+.00091),side<0?74:77,'side enamel')
      inspect(wheel,new T.Vector3(side*r*.297,cy+r*.35,depth+.00118),63,'V monogram')
    }
    inspect(wheel,new T.Vector3(0,cy+r*.461,depth+.00073),id===1?64:76,'brushed inset')
    for(const tile of id===0?[17,15,20,21,23,24,28,29]:id===1?[21,19,18,13,24,15,28,29]:[]){
      const key=panelPoint(m.wheel,22,(tile%8+.5)/8,(7.5-Math.floor(tile/8))/8)
      inspect(wheel,key,22,'spoke key '+tile)
    }
    for(const [u,v] of id===0?[[480,182],[480,103]]:id===1?[[451,208],[612,224]]:[[329,260],[631,260]]){
      inspect(cabin,panelPoint(m.cabin,20,u/960,1-v/360),20,'speed and gear '+u)
    }
  }
  mat.dispose()
})

test('The whole Garud shift guide clears the suede from driver and close instrument positions',()=>{
  const mat=new T.MeshBasicMaterial({side:T.DoubleSide})
  const ray=new T.Raycaster(),model=decoded[1]
  const wheel=new T.Mesh(model.wheel,mat)
  wheel.position.set(model.x,model.y,model.z)
  wheel.rotation.x=model.phi
  wheel.updateMatrixWorld()
  const eyes=[[-.339,1.053,.195],[-.345,1.105,.18],[-.353,1.115,.153],[-.337,1.095,.211]]
  for(let i=0;i<8;i++){
    const u=(i+.5)/8
    for(const v of [.258,.5,.742]){
      const target=wheel.localToWorld(panelPoint(model.wheel,23,u,v))
      for(const xyz of eyes){
        const origin=new T.Vector3(...xyz)
        ray.set(origin,target.clone().sub(origin).normalize())
        const hit=ray.intersectObject(wheel,false)[0]
        const finish=hit&&model.wheel.attributes.finish.getX(hit.face.a)
        assert.equal(finish,23,'Crown lamp '+(i+1)+' obstructed')
        assert(hit.point.distanceTo(target)<.00015,'Crown lamp struck a different face')
      }
    }
  }
  mat.dispose()
})

test('Swept wiper hardware follows the curved glass and the leading edge matches the wet mask',()=>{
  const mix=(a,b,t)=>a+(b-a)*t
  for(const [id,m] of decoded.entries()){
    const {position:p,finish:f,uv}=m.cabin.attributes
    for(let side=0;side<2;side++){
      const lo=side?.012:.037,ox=side?-.042:-.652,oy=side?.002:.012
      let minR=Infinity,maxR=0,bridges=0
      for(let j=0;j<p.count;j++){
        const k=f.getX(j)
        if(k!==40+side&&k!==42+side)continue
        const x=uv.getX(j),y=uv.getY(j)
        const u=(ox+x*cos(lo)-y*sin(lo))/.815,t=(oy+y*cos(lo)+x*sin(lo))/.974
        const width=.815-(id===2?.178:.197)*t
        const glassHeight=mix(.773+.058*u*u,1.331-.061*u*u,t)+.009*sin(t*PI)
        const glassDepth=mix(1.02-.409*u*u,.19-.18*u*u,t)+.029*sin(t*PI)
        const h=(p.getY(j)-glassHeight)/.85
        assert(abs(p.getX(j)-u*width)<.00017)
        assert(abs(-p.getZ(j)-glassDepth-h*.527)<.00022)
        assert(h<.025&&h>-.0023)
        if(h>.017)bridges++
        // The spindle's rubber gasket also touches the glass, within
        // 15 mm of the axis. Only the long blade sweeps across the pane.
        if(k===42+side&&x>.02&&h<.001&&abs(y)<.002){
          minR=min(minR,x)
          maxR=max(maxR,x)
        }
      }
      epsilon(minR,side?.091:.102,.00014)
      epsilon(maxR,side?.806:.892,.00014)
      assert(bridges>10,'No sprung wiper carrier')
    }
  }
})

test('Auxiliary gauges, all four Garud labels and navigation clear their mounts as the driver moves',()=>{
  const mat=new T.MeshBasicMaterial({side:T.DoubleSide})
  const ray=new T.Raycaster()
  const eyes=[new T.Vector3(-.337,1.08,.166),new T.Vector3(-.353,1.13,.194)]
  for(const [id,m] of decoded.entries()){
    const cabin=new T.Mesh(m.cabin,mat),wheel=new T.Mesh(m.wheel,mat),hands=new T.Mesh(neutralGlove(id,m),mat)
    for(const mesh of [wheel,hands]){
      mesh.position.set(m.x,m.y,m.z)
      mesh.rotation.x=m.phi
      mesh.updateMatrixWorld()
    }
    const opaque=[cabin,wheel,hands]
    function check(material,u,v){
      const target=panelPoint(m.cabin,material,u,v)
      for(const eye of eyes){
        ray.set(eye,target.clone().sub(eye).normalize())
        const hit=ray.intersectObjects(opaque,false)[0]
        assert(hit,names[id]+' missing sight line to '+material)
        const first=hit.object.geometry.attributes.finish.getX(hit.face.a)
        assert.equal(first,material,names[id]+' panel '+material+' blocked at '+[u,v])
        assert(hit.point.distanceTo(target)<.00015,'Different part at the same finish')
      }
    }
    for(const [u,v] of [[.04,.22],[.07,.8],[.9,.05],[.031,.935],[.63,.968],[.969,.906]])check(21,u,v)
    for(const face of id===0?[54]:id===2?[55,56]:[]){
      for(const [u,v] of [[.5,.1],[.5,.22],[.24,.15],[.76,.15],[.5,.85]])check(face,u,v)
    }
    if(id===1){
      for(const [u,v] of [[.91,.032],[.965,.031],[.66,.968]])check(21,u,v)
      // The former upper return of the left rail was visible as a sharp
      // triangular fin immediately behind the driver's right knuckles.
      const eye=new T.Vector3(-.345,1.105,.18)
      for(const point of [[.05,.868,-.768],[.048,.856,-.687]]){
        const target=new T.Vector3(...point)
        ray.set(eye,target.clone().sub(eye).normalize())
        const hit=ray.intersectObject(cabin,false)[0]
        assert(!hit||hit.distance>eye.distanceTo(target)+.035,'Garud rail cuts the dash skyline')
      }
      // Check the lowest vanes immediately over the navigation bezel.
      // Each blade now has a rolled nose. Probe the leading edge and
      // distinguish an actual visible blade from the duct behind the gaps.
      const pitch=-.224,yaw=-.204,z=-.012
      const dy=-.00472*cos(pitch)-z*sin(pitch),dz=-.00472*sin(pitch)+z*cos(pitch)
      for(const n of [4,9,13,16]){
        const x=(n-8.5)*(.279-.012)/18-.00063
        const target=new T.Vector3(.181+x*cos(yaw)-dy*sin(yaw),.814+dz,-(.571+x*sin(yaw)+dy*cos(yaw)))
        for(const eye of eyes){
          ray.set(eye,target.clone().sub(eye).normalize())
          const hit=ray.intersectObjects(opaque,false)[0]
          assert(hit&&hit.point.distanceTo(target)<.001,'Blocked lower Garud vent at '+x)
        }
      }
    }
    if(id===1)for(let i=0;i<4;i++){
      check(70+i,.5,.5)
      const slot=39+i
      for(const [u,v] of [[.17,.23],[.5,.1],[.83,.23],[.5,.9]])
        check(22,(slot%8+u)/8,(7-Math.floor(slot/8)+v)/8)
    }
    hands.geometry.dispose()
  }
  mat.dispose()
  // A centred lateral needle must point at zero, opposite the label.
  const [lo,hi]=auxiliarySweep
  assert(cos(-lo)<-.87&&cos(-hi)>.87&&sin(-(lo+hi)*.5)>.999)
})

test('All three instrument faces use tabular figures and preserve the route lettering',()=>{
  const faces=instrumentGlyphs()
  for(let i=0;i<10;i++){
    const outlines=new Set()
    for(const [name,face] of Object.entries(faces)){
      assert.equal(measureLegend(String(i),0,name),measureLegend('0',0,name))
      assert.match(face[i][1],/^M/)
      outlines.add(face[i][1])
    }
    assert.equal(outlines.size,3,'A separate drawing for each model')
  }
  const places=[...sections.map(s=>s.name),finishName].join(' ').replace(/’/g,"'")
  for(const key of new Set(places+'km/h mph %°C°F×0123456789')){
    if(key!==' ')assert(faces.standard[key]?.[1],key)
  }
  assert.equal(measureLegend('Konkan Tat'),measureLegend("Konkan Tat"))
  assert.notEqual(faces.standard.a[1],faces.standard.A[1])
})

test('Editable dial lettering has the same metrics as the live outline renderer',()=>{
  const previous=globalThis.Path2D
  const cases=[
    ['Bhor Ghat',28,205,'left',''],
    ['200',77,155,'center','race'],
    ['198',45,76,'center','classic'],
    ['1275°F',26,77,'right','']
  ]
  try{
    const calls=[]
    globalThis.Path2D=class{ constructor(drawing){this.drawing=drawing} }
    for(const [text,px,limit,align,style] of cases){
      const state={fillText(){}}
      const live={
        save(){},restore(){},translate(...v){calls.push(v)},transform(...v){calls.push(v)},
        stroke(shape){calls.push(shape.drawing)}
      }
      calls.length=0
      for(const context of [state,live])label(context,text,12,43,px,'#fff',574,align,style,limit)
      const {width,height,origin,shear,stroke,tracking,family}=state.lettering
      assert.equal(live.lineWidth,stroke)
      assert.deepEqual(calls[0],[12,43])
      epsilon(calls[1][0],px*width)
      epsilon(calls[1][2],-px*width*shear)
      epsilon(calls[1][3],px*height)
      assert.deepEqual(calls[2],[origin,-50])
      assert.equal(calls.filter(v=>typeof v==='string').length,text.replaceAll(' ','').length)
      const w=measureLegend(text,tracking,family)+stroke+shear*100
      assert(w*width*px<=limit+.001,'Ink must fit the cutout')
    }
  }finally{
    if(previous===undefined)delete globalThis.Path2D
    else globalThis.Path2D=previous
  }
})

function commandRecorder(){
  const canvas={width:0,height:0,labels:[],clips:[]}
  const args=(...values)=>{for(const n of values)if(typeof n==='number')assert(Number.isFinite(n))}
  const gradient=()=>({addColorStop:args})
  const context={canvas,createLinearGradient:gradient,createRadialGradient:gradient,
    fillText(text,x,y,size){args(x,y,size);canvas.labels.push([String(text),x,y])},
    drawImage(){canvas.labels.length=0}}
  for(const name of ('arc beginPath bezierCurveTo clip closePath fill fillRect clearRect lineTo moveTo rect '+
       'restore rotate roundRect save scale setLineDash stroke translate').split(' '))context[name]=args
  context.rect=(...r)=>{args(...r);canvas.clips.push(r)}
  context.clearRect=(...r)=>{args(...r);canvas.clips.length=0}
  canvas.getContext=type=>{assert.equal(type,'2d');return context}
  return canvas
}

test('Three-digit speeds and the selected gear clear the adjacent graduations in both unit systems',()=>{
  const previous=globalThis.document,labels=[]
  try{
    globalThis.document={createElement(){
      const sheet=commandRecorder()
      sheet.getContext('2d').fillText=function(text,x,y){
        if(sheet.width!==960||this.textAlign!=='center')return
        const {height,width,shear,stroke,tracking,family}=this.lettering
        const size=+this.font.match(/([\d.]+)px/)[1]
        const w=(measureLegend(text,tracking,family)+stroke+100*shear)*width*size
        const h=(100+stroke)*height*size
        labels.push({text,x,y,left:x-w/2,right:x+w/2,top:y-h/2,bottom:y+h/2})
      }
      return sheet
    }}
    const gauges=makeInstruments(),s=new Drive()
    for(const id of [0,1,2])for(const imperial of [false,true]){
      s.select(id);s.reset()
      s.vel=183/3.6;s.gear=4
      labels.length=0
      gauges.update(s,id,imperial)
      const speed=labels.find(t=>t.text===(imperial?'114':'183'))
      assert(speed&&speed.bottom-speed.top>34,'The three-digit readout is too small on '+names[id])
      if(id===0){
        const [rpm,gear]=labels.filter(t=>t.text==='4'&&abs(t.x-480)<.1).sort((a,b)=>a.y-b.y)
        assert(gear.top-rpm.bottom>7,'Shakti gear and rev scale are too close')
      }else if(id===1){
        const gear=labels.find(t=>t.text==='4'&&t.x===451)
        assert(speed.left-gear.right>21,'Garud gear encroaches on the speed')
      }else{
        const stop=labels.find(t=>t.text===(imperial?'180':'300'))
        assert(stop.left-speed.right>7,'Baan drum encroaches on full scale')
      }
    }
  }finally{
    if(previous===undefined)delete globalThis.document
    else globalThis.document=previous
  }
})

test('Live navigation switches distance units near each section and displays the route finish',()=>{
  const previous=globalThis.document
  try{
    globalThis.document={createElement:commandRecorder}
    const instruments=makeInstruments({})
    const s=new Drive()
    for(const car of [0,1])for(const imperial of [false,true]){
      s.select(car);s.reset()
      s.ride.wheels.forEach((v,i)=>v.rotorC=[314,369,297,246][i])
      for(const next of [...sections.slice(1),{name:finishName,start:LENGTH}]){
        for(const distance of [2000,53]){
          s.d=next.start-distance
          s.time+=.2
          instruments.update(s,car,imperial)
          const nav=instruments.radio.image.labels.map(t=>t[0])
          assert(nav.includes(next.name))
          assert(nav.includes(distance===2000?(imperial?'1.2 mi':'2.0 km'):(imperial?'174 ft':'53 m')))
          if(car===1){
            const dial=instruments.dials.image.labels.map(t=>t[0])
            assert(dial.includes(imperial?'696°F':'369°C'))
            assert(dial.includes(imperial?'567°F':'297°C'))
          }
        }
      }
      s.d=LENGTH;s.time+=.2
      instruments.update(s,car,imperial)
      assert(instruments.radio.image.labels.some(([text])=>text===(imperial?'0 ft':'0 m')))
    }
  }finally{
    if(previous===undefined)delete globalThis.document
    else globalThis.document=previous
  }
})

async function useCockpit(callback){
  const previousFetch=globalThis.fetch,previousDocument=globalThis.document
  try{
    globalThis.fetch=async()=>new Response(packed)
    globalThis.document={createElement(type){assert.equal(type,'canvas');return commandRecorder()}}
    const env={eyePos:{value:new T.Vector3()},clock:{value:0},rain:{value:0},lampsOn:{value:0}}
    const cockpit=await loadCockpit(env)
    const cam=new T.PerspectiveCamera(64,16/9,.077,1000)
    const car=new T.Group()
    car.shell=new T.Group()
    car.params={paintRGB:{value:new T.Color(.75,.51,.28)}}
    car.data={id:0}
    const state=new Drive()
    const step=()=>{
      car.data.id=state.carId
      cockpit.update(state,cam,car)
      cockpit.root.updateMatrixWorld(true)
    }
    const controls=cockpit.root.children[0].material.uniforms
    return await callback({env,cockpit,cam,car,state,step,controls})
  }finally{
    globalThis.fetch=previousFetch
    if(previousDocument===undefined)delete globalThis.document
    else globalThis.document=previousDocument
  }
}

test('Real casing hinges, detached mirrors and distinct glass impacts follow exterior panel damage',async()=>{
  await useCockpit(({cockpit,car,step,controls})=>{
    const V=T.Vector3,angle=[.63,-.44],up=new V(0,1,0)
    const trim={
      detached:0,
      folds:angle.map(a=>new T.Vector4(1,38,cos(a),sin(a))),
      pivots:[new V(-.871,.853,-.574),new V(.841,.836,-.593)],
      shifts:[new V(.021,-.039,.061),new V(-.036,-.007,.035)]
    }
    const glass={active:true,scars:Array.from({length:8},()=>new T.Vector4(0,0,0,0))}
    car.panelDamage={trim,glass}
    glass.scars[1].set(.16,1.012,1.4,.861)
    step()
    assert.equal(controls.cracks.value,0,'rear impact stays on the rear pane')
    for(let i=0;i<2;i++){
      const source=new V(i?.976:-.957,.864,-.611)
      const expected=source.clone().sub(trim.pivots[i]).applyAxisAngle(up,angle[i])
        .add(trim.pivots[i]).add(trim.shifts[i])
      const {x:c,y:s,z:tx,w:tz}=controls.wingRig.value[i]
      const actual=new V(c*source.x+s*source.z+tx,source.y+controls.wingRise.value.getComponent(i),
        c*source.z-s*source.x+tz)
      assert(actual.distanceTo(expected)<1e-8,'casing pivot and shift for mirror '+i)
    }
    glass.scars[0].set(-.29,.99,-.61,.91)
    glass.scars[2].set(-.766,.938,-.143,.65)
    glass.scars[7].set(.755,.984,.28,.76)
    trim.detached=1
    step()
    const map=controls.fissures.value
    assert.equal(controls.cracks.value,1)
    assert.deepEqual(map.image.clips,[[0,0,1152,768],[1152,0,384,768],[1536,0,384,768]])
    assert.equal(controls.wingRise.value.x,-2)
    epsilon(controls.wingRise.value.y,trim.shifts[1].y)
    const v=map.version
    trim.detached=2
    step()
    epsilon(controls.wingRise.value.x,trim.shifts[0].y)
    assert.equal(controls.wingRise.value.y,-2)
    assert.equal(map.version,v,'scars are not reuploaded on unchanged frames')
    glass.scars[0].w=.98
    step()
    assert.equal(map.version,v+1)
    glass.active=false
    trim.detached=0
    for(const f of trim.folds)f.set(0,0,1,0)
    step()
    assert.equal(controls.cracks.value,0)
    assert.equal(controls.wingRise.value.length(),0)
    for(const rig of controls.wingRig.value)assert.deepEqual(rig.toArray(),[1,0,0,0])
    cockpit.repair()
  })
})

test('One throttled rear view serves all mirrors and restores the main view even on a failed pass',async()=>{
  await useCockpit(({cockpit,car,step,env,state})=>{
    env.passId={value:42}
    car.position.set(132.3,217.4,-13015)
    car.rotation.set(.034,-.256,.051,'YXZ')
    step()
    const saved=env.eyePos.value.clone()
    const original={},scene={}
    let active=original,calls=0,fault=false,expectedWidth=336
    // A pure JS test double checks state changes without creating a graphics context.
    const display={
      getRenderTarget(){return active},
      setRenderTarget(t){active=t},
      render(world,cam){
        calls++
        assert.equal(scene,world)
        assert.equal(active.width,expectedWidth)
        assert.equal(active.height,expectedWidth*2/7)
        assert.equal(env.passId.value,1)
        assert(!cam.layers.isEnabled(2),'driver compartment must stay out of its own reflection')
        assert(cam.position.equals(env.eyePos.value))
        assert(cam.position.distanceTo(new T.Vector3(0,1.117,2.067)
          .applyQuaternion(car.quaternion).add(car.position))<1e-8)
        if(fault)throw Error('interrupted pass')
      }
    }
    const draw=(dt,force)=>{
      env.clock.value+=dt
      cockpit.reflect(display,scene,state,car,force)
    }
    draw(.1)
    draw(.018)
    draw(.018)
    assert.equal(calls,1)
    draw(.023)
    assert.equal(calls,2)
    state.d+=45
    draw(.001)
    assert.equal(calls,3)
    for(const [width,px] of [[1099,336],[1100,504],[1919,504],[1920,672],[960,336]]){
      display.domElement={width}
      expectedWidth=px
      draw(.06)
      assert.equal(active,original)
    }
    assert.equal(calls,8)
    fault=true
    expectedWidth=672
    assert.throws(()=>draw(.004,true),/interrupted pass/)
    assert.equal(calls,9)
    assert.equal(active,original)
    assert.equal(env.passId.value,42)
    assert(saved.equals(env.eyePos.value))
  })
})

test('Driver view keeps the road, gauge centres and live mirrors visible from the actual mounted camera',async()=>{
  await useCockpit(({cockpit,cam,state,step,controls})=>{
    const ray=new T.Raycaster()
    ray.layers.set(2)
    const root=cockpit.root
    cockpit.hands=true
    for(let id=0;id<3;id++){
      state.select(id);state.reset(0)
      step()
      const opaque=[]
      root.traverse(o=>{if(o.isMesh&&o.visible&&!o.material.transparent)opaque.push(o)})
      assert.equal(opaque.length,3)
      assert(opaque.every(m=>m.layers.mask===4))
      const firstFinish=()=>{
        const hit=ray.intersectObjects(opaque,false)[0]
        return hit?hit.object.geometry.attributes.finish.getX(hit.face.a):-1
      }
      for(const [x,y] of [[-.27,.01],[0,.03],[.27,.01],[0,-.076],[0,.248]]){
        ray.setFromCamera({x,y},cam)
        assert.equal(firstFinish(),-1,'Car '+id+' must have clear forward sight')
      }
      const height=id===0?.812:.8
      const body=opaque[0].geometry
      const {position,finish,uv}=body.attributes
      function centre(material){
        let nearest=Infinity,index=-1
        for(let i=0;i<finish.count;i++){
          if(finish.getX(i)!==material||material===25&&position.getX(i)>0)continue
          const d=hypot(uv.getX(i)-.5,uv.getY(i)-.5)
          if(d<nearest){nearest=d;index=i}
        }
        assert(nearest<.008,'UV centre '+material)
        return new T.Vector3().fromBufferAttribute(position,index)
      }
      function visible(pt,material,what){
        const screen=pt.clone().project(cam)
        assert(abs(screen.x)<1&&abs(screen.y)<1,what+' outside frame on car '+id+' at '+screen.toArray())
        ray.set(cam.position,pt.clone().sub(cam.position).normalize())
        assert.equal(firstFinish(),material,what+' occluded on car '+id)
      }
      for(const m of [24,25,21])visible(centre(m),m,'Display '+m)
      // The bottom of the tall centre stack used to fall below the frame
      // at rest and the leftmost Baan pilot was behind the driver's glove.
      if(id===2)for(const m of [70,71,72,73])visible(centre(m),m,'Rocker lamp '+m)
      else for(let slot=33;slot<=37;slot++){
        const key=panelPoint(body,22,(slot%8+.5)/8,(7.5-Math.floor(slot/8))/8)
        visible(key,22,'Console key '+slot)
      }
      const labels=[
        [[480,182],[480,103],[180,221],[780,221],[180,314],[804,314]],
        [[451,208],[612,224],[140,182],[140,257],[820,239],[279,142],[700,142]],
        [[329,260],[631,260],[153,285],[807,285]]][id]
      for(const [x,y] of labels){
        const rise=(180-y)/2400
        visible(new T.Vector3(-.345+(x-480)/2400,height+rise*cos(.348),-.583-rise*sin(.348)),20,'Readout '+x)
      }
      state.steer=.136;step()
      // The steering motion no longer covers the navigation with a duplicate speed.
      assert(Math.abs(opaque[1].rotation.z)>.8)
      assert(!('repeater' in controls))
      cockpit.hands=false;step()
      assert(!opaque[2].visible)
      assert(controls.gripShade.value.toArray().every(n=>n===1))
      cockpit.hands=true
    }
  })
})

test('Cockpit integration follows car pose, actual units, telemetry, rain phase, impact and repair',async()=>{
  await useCockpit(({cockpit,cam,state,car,step,env,controls})=>{
    const nums=controls.instruments.value.image,nav=controls.navigation.value.image
    const unitList=[[false,100],[true,62]]
    for(let id=0;id<3;id++)for(const [imperial,v] of unitList){
      state.select(id);state.reset(4998)
      cockpit.imperial=imperial
      state.vel=100/3.6;state.gear=3;state.time=1.6
      state.driveLoad=.643;state.rpm=4800;state.ay=-4.905
      state.steer=.062;state.tcs=.05;state.abs=.1;state.started=true
      car.position.set(-123.4,18,-21541)
      car.rotation.set(.02,-.26,.014,'YXZ')
      car.shell.rotation.set(.024,0,-.027)
      car.shell.position.y=.018
      step()
      const at=(str,x,y)=>nums.labels.some(([text,u,v])=>text===str&&u===x&&v===y)
      const [vx,vy,gx,gy]=[[480,182,480,103],[612,224,451,208],[329,260,631,260]][id]
      assert(at(String(v),vx,vy)&&at('3',gx,gy),'The primary gauges must show current speed and gear')
      const left=((LENGTH-state.d)*.001*(imperial?.621371192:1)).toFixed(1)
      if(id===0)assert(at('64%',180,221)&&at(left,780,221))
      if(id===1)assert(at(left+(imperial?' mi':' km'),140,257))
      assert(nums.labels.some(t=>t[0]==='ABS')&&nums.labels.some(t=>t[0]==='TCS'))
      assert(nav.labels.some(t=>t[0]===(id===2?'TRIP':'Khopoli')))
      assert.equal(controls.modelID.value,id)
      epsilon(controls.revs.value,state.rpm/state.maxRPM)
      epsilon(controls.driveLoad.value,.643)
      epsilon(controls.lateralG.value,-.5)
      assert(cam.position.equals(env.eyePos.value))
      const seat=cam.position.clone().sub(cockpit.root.position).applyQuaternion(cockpit.root.quaternion.clone().invert())
      assert(seat.distanceTo(controls.cabinEye.value)<1e-8)
      const dialVersion=controls.instruments.value.version
      const navVersion=controls.navigation.value.version
      step()
      assert.equal(controls.instruments.value.version,dialVersion)
      assert.equal(controls.navigation.value.version,navVersion)
      // In photo mode the camera can freeze between a shift and the next
      // 30 Hz display tick. The selector and display must stay in sync.
      state.gear=4
      step()
      assert(at('4',gx,gy))
      assert.equal(controls.instruments.value.version,dialVersion+1)
      step()
      assert.equal(controls.instruments.value.version,dialVersion+1)
      state.time+=.05;state.gear=-1;state.vel=-8
      step()
      assert(nums.labels.some(t=>t[0]==='R'))
      assert.equal(controls.instruments.value.version,dialVersion+2)
      assert.equal(controls.navigation.value.version,navVersion)
      state.d=LENGTH-.25;state.time+=.12;step()
      assert.equal(controls.navigation.value.version,navVersion+1)
    }
    let t=state.time,phase=controls.phase.value
    for(const rain of [.37,.83,1,.51,0,0,0,0,0,0]){
      env.rain.value=rain
      state.time=t+.23
      phase=advanceWiper(phase,t,state.time,rain)
      step()
      epsilon(controls.phase.value,phase)
      t=state.time
    }
    assert.equal(controls.phase.value,0)
    state.bodyWear=.91
    cockpit.impact({point:[-.79,.603,-2.14],side:-1,deltaV:15})
    step()
    assert.equal(controls.cracks.value,1)
    assert(max(controls.foldA.value.y,controls.foldB.value.y)>.9)
    cockpit.repair()
    assert.equal(controls.cracks.value+controls.foldA.value.y+controls.foldB.value.y,0)
  })
})
