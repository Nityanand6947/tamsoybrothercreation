// Korlai Dipstambh finish survey and repeatable browser views.
// node tools/check-stella.mjs survey   emits the 2 m survey used by art/stella.py
// node tools/check-stella.mjs audit    checks the exported geometry and sight lines (default, no renderer)
// node tools/check-stella.mjs framing  projects the silhouette and low sun into each finish shot
// node tools/check-stella.mjs 23970,s 24000,s,f 24000,a,f,3.3,1.8
// Each shot is distance,sunset|afternoon,camera|f (finish)|m (menu)|t (tower),lane,seconds,weather.
import * as T from 'three'
import {bank,clamp,grade,heading,roadPoint,smooth,terrainHeight} from '../src/route.js'
const origin=24000,p=roadPoint(origin),a=heading(origin),c=Math.cos(a),s=Math.sin(a)
const survey=(d,l=0,h=0)=>{
  const v=roadPoint(d,l,h).sub(p)
  return [v.x*c+v.z*s,v.x*s-v.z*c,v.y,heading(d)-a,bank(d)].map(x=>+x.toFixed(7))
}
const local=(x,y,z)=>new T.Vector3(x*c+y*s,z,x*s-y*c).add(p)
const finish={azimuth:-.412,pitch:.176,radius:5.72,height:1.04,fov:46,shift:.186,finish:true}
const mode=process.argv[2]||'audit'
if(mode==='survey'){
  console.log('['+Array.from({length:93},(_,i)=>JSON.stringify(survey(23920+2*i))).join(',\n')+']')
}else if(mode==='profile'){
  for(let d=23920;d<=24104;d+=4){
    console.log(d,...survey(d).map(n=>n.toFixed(3)),...[-12,-7,-4.8,5.1,5.6,6.6,7.6,8.6].map(l=>(terrainHeight(d,l)-p.y).toFixed(2)))
  }
}else if(mode==='audit'){
  const {readFile}=await import('node:fs/promises')
  const {default:assert}=await import('node:assert/strict')
  const source=await readFile(new URL('../art/stella.py',import.meta.url),'utf8')
  const profileData=JSON.parse(source.match(/PROFILE=(\[\[[^\]]+\][\s\S]*?\]\])/)[1])
  assert.equal(profileData.length,93)
  for(const [i,row] of profileData.entries()){
    const actual=survey(23920+2*i)
    assert.ok(row.every((v,k)=>Math.abs(v-actual[k])<.000021),'Road survey out of date at '+(23920+2*i))
  }
  const buf=await readFile(new URL('../public/models/stella.bin',import.meta.url))
  assert.equal(buf.toString('ascii',0,4),'STL1')
  const pivot=new T.Vector3(buf.readFloatLE(8),buf.readFloatLE(12),buf.readFloatLE(16))
  const batches=buf.readUInt32LE(4),totals={},blocks=[]
  const profile=Array.from({length:185},(_,i)=>survey(23920+i))
  let o=20,minEdge=1e3
  for(let i=0;i<batches;i++){
    const name=buf.toString('ascii',o,o+8).split('\0')[0]
    const nv=buf.readUInt32LE(o+8),ni=buf.readUInt32LE(o+12)
    totals[name]=(totals[name]||0)+ni/3
    assert.ok(nv<65536&&ni%3===0)
    o+=16
    const xyz=new Float32Array(3*nv)
    for(let j=0;j<nv;j++,o+=18){
      const x=xyz[j*3]=buf.readInt16LE(o)/256
      const y=xyz[j*3+1]=buf.readInt16LE(o+2)/256
      const z=xyz[j*3+2]=buf.readInt16LE(o+4)/256
      assert.ok(Math.hypot(buf.readInt8(o+10),buf.readInt8(o+11),buf.readInt8(o+12))>109,'Missing normal')
      if(name==='Rotor')continue
      // Find the tangent-plane projection twice. This corrects the residual
      // error in the first estimate along the curved approach to the bend.
      let k=clamp(Math.round(y+80),0,184)
      for(let j=0;j<2;j++){
        const [cx,cy,,theta]=profile[k]
        k=clamp(k+Math.round((x-cx)*Math.sin(theta)+(y-cy)*Math.cos(theta)),0,184)
      }
      const [cx,cy,cz,theta,crossfall]=profile[k]
      const lat=(x-cx)*Math.cos(theta)-(y-cy)*Math.sin(theta)
      const height=z-cz-crossfall*lat
      if(height>-.5&&height<5)minEdge=Math.min(minEdge,Math.abs(lat))
    }
    const idx=new Uint16Array(ni)
    for(let j=0;j<ni;j++,o+=2){
      idx[j]=buf.readUInt16LE(o)
      assert.ok(idx[j]<nv)
    }
    if(name==='Near'){
      const geo=new T.BufferGeometry()
      geo.setAttribute('position',new T.BufferAttribute(xyz,3))
      geo.setIndex(new T.BufferAttribute(idx,1))
      blocks.push(new T.Mesh(geo,new T.MeshBasicMaterial({side:T.DoubleSide})))
    }
  }
  assert.equal(o+128*1024*2,buf.byteLength)
  assert.ok(buf.subarray(o).some(v=>v>128),'Missing paving contacts')
  assert.ok(minEdge>=4.335,'Paving encroaches on the driving lane')
  assert.ok(totals.Near&&totals.Far&&totals.Rotor&&totals.Green)
  assert.ok(totals.Near+totals.Green+totals.Rotor<37500,'Near triangle budget exceeded')
  assert.ok(totals.Far<5500,'Approach triangle budget exceeded')
  for(const l of [-3.45,0,1.42,3.45]){
    const x=l-Math.sin(finish.azimuth)*finish.radius*Math.cos(finish.pitch)
    const y=-Math.cos(finish.azimuth)*finish.radius*Math.cos(finish.pitch)
    const eye=new T.Vector3(x,y,.61+Math.sin(finish.pitch)*finish.radius)
    const toTower=pivot.clone().sub(eye)
    const tower=new T.Raycaster(eye,toTower.clone().normalize(),0,toTower.length()-4.3)
    const sun=new T.Raycaster(eye,new T.Vector3(Math.sin(-.536-a),Math.cos(-.536-a),Math.tan(.062)).normalize())
    assert.equal(tower.intersectObjects(blocks).length,0,'Lantern occluded in finish view at lane '+l)
    assert.equal(sun.intersectObjects(blocks).length,0,'Low sun occluded in finish view at lane '+l)
  }
  for(const d of [23945,23951,23958,23962,23971,23975,23996]){
    const [x,y,z,theta]=survey(d,1.42,2.067-grade(d)*5.39)
    const eye=new T.Vector3(x-5.39*Math.sin(theta),y-5.39*Math.cos(theta),z)
    const v=pivot.clone().sub(eye)
    const tower=new T.Raycaster(eye,v.clone().normalize(),0,v.length()-4.3)
    assert.equal(tower.intersectObjects(blocks).length,0,'Lantern masked at '+d)
  }
  for(const d of [23932,23944,23950,23956,23962,23966]){
    const [x,y,z,theta]=survey(d,1.42,2.067-grade(d)*5.39)
    const eye=new T.Vector3(x-5.39*Math.sin(theta),y-5.39*Math.cos(theta),z)
    const v=new T.Vector3(6.414,-26.259,3.319).sub(eye)
    const sign=new T.Raycaster(eye,v.clone().normalize(),0,v.length()-.08)
    assert.equal(sign.intersectObjects(blocks).length,0,'Arrival sign masked at '+d)
  }
  // Exercise the runtime decoder, level of detail and bearing without opening
  // a page, decoding a bitmap or creating a renderer. This path is CPU-only.
  const {loadStella}=await import('../src/stella.js')
  const originalTexture=T.TextureLoader.prototype.loadAsync,originalFetch=globalThis.fetch
  let site
  try{
    T.TextureLoader.prototype.loadAsync=async path=>{
      assert.equal(path,'./surface/stella.webp')
      return new T.Texture()
    }
    globalThis.fetch=async path=>{
      assert.equal(path,'./models/stella.bin')
      return new Response(buf)
    }
    site=await loadStella({})
  }finally{
    T.TextureLoader.prototype.loadAsync=originalTexture
    globalThis.fetch=originalFetch
  }
  const visible=(d,t)=>{
    site.update(d,t)
    site.root.updateMatrixWorld(true)
    const meshes=[]
    site.root.traverseVisible(obj=>{if(obj.isMesh)meshes.push(obj)})
    return meshes
  }
  assert.equal(visible(23226,0).length,0)
  assert.equal(visible(23420,0).length,1)
  const meshes=visible(24000,0)
  assert.equal(meshes.length,4)
  const rotor=meshes.find(mesh=>mesh.name==='Stella / Rotor')
  const originWorld=rotor.getWorldPosition(new T.Vector3())
  assert.ok(originWorld.distanceTo(local(...pivot.toArray()))<.001,'Lantern not aligned with site')
  const angle=rotor.parent.rotation.y
  visible(24000,2.7)
  assert.ok(Math.abs(rotor.parent.rotation.y-angle-Math.PI/2)<1e-6,'Incorrect beam rotation')
  visible(24000,10.8)
  assert.ok(Math.abs(rotor.parent.rotation.y-angle)<1e-6,'Beam revolution mismatch')
  assert.equal(visible(23300,0).length,1)
  const atlas=await readFile(new URL('../public/surface/stella.webp',import.meta.url))
  assert.equal(atlas.toString('ascii',8,16),'WEBPVP8X')
  assert.equal(atlas.readUIntLE(24,3)+1,2048)
  assert.equal(atlas.readUIntLE(27,3)+1,2048)
  console.log({batches,triangles:totals,minEdge,lantern:pivot.toArray(),bytes:buf.byteLength})
}else if(mode==='framing'){
  const az=-.536,h=.062
  const sun=new T.Vector3(Math.sin(az)*Math.cos(h),Math.sin(h),-Math.cos(az)*Math.cos(h))
  const top=local(-41.6,67.2,20.75),foot=local(-41.6,67.2,-2.75)
  const points=[top,foot]
  for(const [x,y,z] of [[-7.44,-11,9.82],[-8,69,10.43],[-7.34,82,12.16],[5.774,-8,3],[-5.726,-8,3]])points.push(local(x,y,z))
  for(const d of [23950,23972,23998,24000])for(const l of (d===24000?[-3.4,1.42,3.4]:[1.42]))for(const orbit of (d===24000?[null,finish]:[null]))for(const aspect of (orbit?[1.7778,1.333,.5625]:[1.7778])){
    const cam=new T.PerspectiveCamera(49.4,aspect,.222,6600)
    const car=roadPoint(d,l,-.00117*l*l+.009),g=grade(d)
    if(orbit){
      const theta=heading(d)+orbit.azimuth,cross=Math.sin(orbit.azimuth)
      const reach=orbit.radius*Math.cos(orbit.pitch)
      const length=Math.min(reach,(7.2+l*Math.sign(cross))/Math.max(.001,Math.abs(cross)))
      const lift=orbit.radius*Math.sin(orbit.pitch),above=Math.sqrt(Math.max(0,3.8*3.8-length*length))
      cam.position.copy(car)
      cam.position.y+=.61+Math.max(lift,above)-g*length*Math.cos(orbit.azimuth)-bank(d)*cross*length
      cam.position.x-=Math.sin(theta)*length;cam.position.z+=Math.cos(theta)*length
      const center=car.clone();center.y+=orbit.height;cam.lookAt(center)
      const scale=orbit.radius/Math.max(cam.position.distanceTo(center),2.71)
      const vertical=clamp(1.73/aspect,1,1.98)
      cam.fov=clamp(2*Math.atan(Math.tan(orbit.fov*Math.PI/360)*scale*vertical)*180/Math.PI,17,94)
      cam.setViewOffset(aspect,1,-orbit.shift*aspect*smooth(.65,1.24,aspect),0,aspect,1)
    }else{
      const rot=heading(d),da=rot+.196*(heading(d+12)-rot)
      cam.position.copy(car);cam.position.x-=Math.sin(rot)*5.39;cam.position.z+=Math.cos(rot)*5.39
      cam.position.y+=2.067-g*5.39
      cam.rotation.set(Math.atan(g)-.147,-da,bank(d)*.48,'YXZ')
    }
    cam.updateProjectionMatrix();cam.updateMatrixWorld()
    const frame=[...points,cam.position.clone().addScaledVector(sun,2e3)]
    const xy=frame.map(pt=>{const q=pt.clone().project(cam);return [((q.x+1)*.5).toFixed(3),((1-q.y)*.5).toFixed(3)]})
    console.log(d,l,!!orbit,aspect,'tower',xy[0].join(','),xy[1].join(','),'sun',xy.at(-1).join(','),'trees and gate x',xy.slice(2,-1).map(pair=>pair[0]).join(','))
  }
}else{
  const {chromium}=await import('playwright')
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=d3d11']})
  try{
    const viewport={width:Number(process.env.W||1580),height:Number(process.env.H||890)}
    const page=await browser.newPage({viewport})
    let bad=false
    page.on('console',m=>{if(m.type()==='error'){console.error(m.text().slice(-1900));bad=true}})
    page.on('pageerror',m=>{console.error(m);bad=true})
    await page.goto((process.env.HOST||'http://127.0.0.1:5183')+'/?test=1')
    await page.waitForFunction(()=>window.ready,{},{timeout:80000})
    await page.addStyleTag({content:'#load,html:not(.stella-finish) #overlay,#hud{display:none!important}'})
    const need=process.argv.slice(2)
    for(const shot of (need.length?need:['23955,s','24000,s,f'])){
      const [d,style,v,l,t,weather]=shot.split(',')
      const info=await page.evaluate(({d,style,v,l,t,weather,finish})=>{
        document.documentElement.classList.toggle('stella-finish',v==='m')
        const app=window.app,g=window.game
        g.rig.weather=+weather||0
        const orbit=v==='f'||v==='m'?finish:v==='t'?{azimuth:-.528,pitch:.103,radius:7.7,height:2.38,fov:25.5}:null
        window.show(+d,style==='s'?'sunset':'afternoon',+v||0,orbit,l?+l:1.38)
        if(v==='m'){
          app.state.entry=0
          app.menu.show('finish')
          g.draw(app.state,+t||0,app.menu.orbit)
        }else if(t!==undefined)g.draw(app.state,+t,orbit)
        const stats=g.r.info
        return [stats.render.calls,stats.render.triangles,stats.memory]
      },{d,style,v,l,t,weather,finish})
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(resolve)))
      if(v==='m')await page.waitForTimeout(341)
      console.log(shot,info)
      await page.screenshot({path:'temp/stella-'+shot.replace(/[^0-9a-z,.\-]/gi,'')+'.png',timeout:15000})
    }
    if(bad)process.exitCode=1
  }finally{await browser.close()}
}
