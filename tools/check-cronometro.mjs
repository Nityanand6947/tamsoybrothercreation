// CPU-only validation of the six timing stations. No app, canvases or renderer.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {gunzipSync} from 'node:zlib'
import {Vector3 as V,Triangle,Box3,Matrix4} from 'three'
import {bank,heading,roadPoint,LENGTH,STAGE,CHUNK,towns} from '../src/route.js'
import {scatter,STRIDE} from '../src/scatter.js'
import {roadData} from '../src/road.js'
import {loadTiming} from '../src/cronometro.js'

const data=await readFile('public/models/cronometro.bin')
const bytes=gunzipSync(data)
assert.equal(bytes.subarray(0,4).toString(),'CRN1')
const old=globalThis.fetch
let timing
try{
  globalThis.fetch=async p=>{
    assert.equal(p,'./models/cronometro.bin')
    return new Response(data)
  }
  timing=await loadTiming({})
}finally{globalThis.fetch=old}

const {root,update}=timing
assert.equal(root.children.length,1)
const mesh=root.children[0]
const uniforms=mesh.material.uniforms
const digits=uniforms.digits.value
assert.equal(mesh.layers.mask,1)
assert(mesh.material.depthTest&&mesh.material.depthWrite)
const numbers=[63,6,91,79,102,109,125,7,127,111]
const s={d:0,started:true,racing:true,time:37.2,timing:84.349,sector:0}
function move(d,racing=true){
  s.d=d;s.racing=racing
  update(s)
  root.updateMatrixWorld(true)
  return root.visible
}
assert(!move(0))
for(let d=0;d<=LENGTH;d+=50)assert(!move(d,false))

function validateGeometry(g){
  const pos=g.attributes.position
  const {normal,enamel}=g.attributes
  const events=new Map()
  assert.equal(pos.count,normal.count)
  const point=new V()
  for(let i=0;i<pos.count;i++){
    point.fromBufferAttribute(pos,i)
    assert(g.boundingSphere.containsPoint(point))
    point.fromBufferAttribute(normal,i)
    assert(Math.abs(point.length()-1)<.01)
    const k=enamel.getW(i)
    assert(k<=9||k>=32&&k<88)
    events.set(k,(events.get(k)||0)+1)
  }
  const ids=g.index.array
  const a=new V(),b=new V(),c=new V()
  for(let i=0;i<ids.length;i+=3){
    assert.equal(enamel.getW(ids[i]),enamel.getW(ids[i+2]))
    assert.equal(enamel.getW(ids[i]),enamel.getW(ids[i+1]))
    a.fromBufferAttribute(pos,ids[i])
    b.fromBufferAttribute(pos,ids[i+1])
    c.fromBufferAttribute(pos,ids[i+2])
    assert(b.sub(a).cross(c.sub(a)).lengthSq()>1e-16,'Degenerate triangle '+i/3)
  }
  for(let j=0;j<(s.d===LENGTH?56:14);j++)assert(events.get(j+32)>=6,'Missing segment '+j)
}

// Broad phase in local station coordinates. Cross each overlapping pair
// of triangles with both sets of edges to reject empty bounding box hits.
const dir=new V(),probe=new V(),hit=new V()
function faces(points,ids){
  const grid=new Map()
  function cells(box,fn){
    const l=box.min,h=box.max
    for(let i=Math.floor(l.x*3);i<=h.x*3;i++){
      for(let j=Math.floor(l.y*3);j<=h.y*3;j++)fn(i*128+j)
    }
  }
  for(let i=0;i<ids.length;i+=3){
    const p=[points[ids[i]],points[ids[i+1]],points[ids[i+2]]]
    const q={tri:new Triangle(...p),bounds:new Box3().setFromPoints(p),seen:-1}
    cells(q.bounds,key=>{
      if(!grid.has(key))grid.set(key,[])
      grid.get(key).push(q)
    })
  }
  let counter=0
  const box=new Box3(),test=new Triangle()
  const n=new V()
  const edge=(a,b,t)=>{
    dir.subVectors(b,a)
    const div=dir.dot(n)
    if(Math.abs(div)<1e-10)return false
    const f=probe.subVectors(t.a,a).dot(n)/div
    return f>1e-6&&f<.999999&&t.containsPoint(hit.copy(a).addScaledVector(dir,f))
  }
  function collides(a,b){
    b.getNormal(n)
    return edge(a.a,a.b,b)||edge(a.b,a.c,b)||edge(a.c,a.a,b)
  }
  return function crossing(a,b,c){
    box.makeEmpty().expandByPoint(a).expandByPoint(b).expandByPoint(c)
    if(box.min.z>1||box.max.z< -1.6||box.min.y>6||box.max.y< -.32||
       box.min.x>6.1||box.max.x< -6.1)return false
    if(box.min.x>0&&box.max.x<4.4||box.max.x<0&&box.min.x> -4.6){
      if(box.max.y<4)return false
    }
    test.set(a,b,c)
    counter++
    let found=false
    cells(box,key=>{
      if(found)return
      const group=grid.get(key)
      if(!group)return
      for(const q of group){
        if(counter===q.seen)continue
        q.seen=counter
        if(!box.intersectsBox(q.bounds))continue
        if(collides(test,q.tri)||collides(q.tri,test)){
          found=true
          break
        }
      }
    })
    return found
  }
}

function basis(d){
  const c=Math.cos(heading(d)),s=Math.sin(heading(d)),p=roadPoint(d)
  return point=>{
    point.sub(p)
    const {x,z}=point
    return point.set(c*x+s*z,point.y,c*z-s*x)
  }
}

async function rockData(){
  const file=await readFile('public/models/pass.bin')
  let start=0
  return Array.from({length:11},()=>{
    const n=file.readUInt32LE(start),m=file.readUInt32LE(start+4)
    start+=8
    const xyz=new Float32Array(file.buffer,file.byteOffset+start,12*n)
    start+=n*48
    const ids=new Uint32Array(file.buffer,file.byteOffset+start,m)
    start+=4*m
    return {xyz,ids,n}
  })
}
const rocks=await rockData()

function terrainAndRoad(d,test){
  const local=basis(d)
  for(const k of [d-CHUNK,d]){
    for(const {name,packet:p} of roadData(k)){
      if(name!=='hard'&&name!=='sign')continue
      const vec=Array.from({length:p.position.length/3},(_,i)=>local(new V().fromArray(p.position,3*i)))
      test(name,vec,p.index)
    }
    const items=scatter(k/CHUNK)
    const m=new Matrix4()
    for(let i=0;i<items.length;i+=STRIDE){
      const type=items[i+19]
      if(type>10)continue
      const site=local(new V().fromArray(items,i+12))
      if(Math.abs(site.z)>10||Math.abs(site.x)>16||site.y>7)continue
      const rock=rocks[type]
      m.fromArray(items,i)
      m.elements[3]=m.elements[7]=m.elements[11]=0
      const points=Array.from({length:rock.n},(_,k)=>local(new V().fromArray(rock.xyz,k*12).applyMatrix4(m)))
      test((type<5?'tree ':'stone ')+type,points,rock.ids)
    }
  }
}

async function stella(test){
  // Read only vertices and indices. The lighting stream is left untouched.
  const file=await readFile('public/models/stella.bin')
  let offset=20
  for(let k=0;k<file.readUInt32LE(4);k++){
    const name=file.toString('utf8',offset,offset+8).split('\0')[0]
    const n=file.readUInt32LE(offset+8),m=file.readUInt32LE(offset+12)
    offset+=16
    if(name!=='Far'&&name!=='Rotor'){
      const points=Array.from({length:n},(_,i)=>{
        const j=offset+i*18
        return new V(file.readInt16LE(j),file.readInt16LE(j+4),-file.readInt16LE(j+2)).multiplyScalar(1/256)
      })
      const ids=new Uint16Array(file.buffer,file.byteOffset+offset+n*18,m)
      test('Stella / '+name,points,ids,.218)
    }
    offset+=n*18+m*2
  }
}

async function town(test){
  // Access the deterministic, private layout function without changing
  // villages.js or invoking its atlas loader or its rendering pipeline.
  const url=new URL('../src/villages.js',import.meta.url)
  const source=(await readFile(url,'utf8')).replace(/from '(.*?)'/g,
    (_,p)=>"from '"+(p==='three'?import.meta.resolve('three'):new URL(p,url).href)+"'")
  const code=Buffer.from(source+'\nexport {roadside}').toString('base64')
  const {roadside}=await import('data:text/javascript;base64,'+code)
  const plots=roadside(...towns[2],2)
  const file=await readFile('public/models/villages.bin')
  let offset=8
  const kit=new Map(),local=basis(8000)
  for(let i=0;i<file.readUInt32LE(4);i++){
    const name=file.toString('utf8',offset,offset+32).split('\0')[0]
    const n=file.readUInt32LE(offset+32),m=file.readUInt32LE(offset+36)
    offset+=40
    const ids=new Uint16Array(file.buffer,file.byteOffset+offset+n*18,m)
    kit.set(name,{offset,n,ids})
    offset+=n*18+m*2
  }
  for(const q of plots){
    for(const obj of q.items){
      if(Math.abs(obj.d-8000)>17)continue
      const {id,p,si,co,sx,sy,sz,tx,ty}=obj
      const {offset,n,ids}=kit.get(id)
      const points=Array.from({length:n},(_,i)=>{
        const j=offset+18*i
        const x=file.readInt16LE(j)*sx/512,y=file.readInt16LE(j+2)*sy/512,z=file.readInt16LE(j+4)*sz/512
        return local(new V(co*x+si*y,z+x*tx+y*ty,si*x-co*y).add(p).add(q.center))
      })
      test('Khopoli / '+id,points,ids)
    }
    for(const face of q.faces)test('Khopoli wire',face.points.map(p=>local(p.clone())),[0,1,2,2,3,0])
  }
}

const impacts=[]
const fitted=[]
function fmt(n){return +n.toFixed(4)}
for(let i=1;i<=LENGTH/STAGE;i++){
  const d=i*STAGE
  s.sector=i-1
  assert(!move(d-780))
  assert(move(d-156))
  const g=mesh.geometry
  const far=g.drawRange.count
  assert(move(d))
  assert(g.drawRange.count>far&&g.drawRange.count===g.index.count)
  validateGeometry(g)
  fitted.push(g.attributes.position.array.slice())
  const {position:xyz,enamel}=g.attributes
  const points=Array.from({length:xyz.count},(_,j)=>new V().fromBufferAttribute(xyz,j))
  const lenses=[[],[]]
  let west=10,east=10,head=10
  for(const [j,p] of points.entries()){
    if(p.y<3){
      if(p.x<0)west=Math.min(west,-p.x)
      else east=Math.min(east,p.x)
    }
    if(Math.abs(p.x)<4.35)head=Math.min(head,p.y)
    assert(p.y> -.43)
    if(enamel.getW(j)===3&&Math.abs(p.z)<.074&&Math.abs(p.y-1.073)<.253)
      lenses[Number(p.x>0)].push(p)
  }
  assert(west>4.67&&east>4.41&&head>4)
  for(const lens of lenses){
    assert(lens.length>=12)
    for(const p of lens)assert(Math.abs(p.y-bank(d)*p.x-1.073)<.044)
  }
  const crossing=faces(points,g.index.array)
  const errors=new Map()
  function test(label,vec,indices,lowest=-4){
    for(let j=0;j<indices.length;j+=3){
      const a=vec[indices[j]],b=vec[indices[j+1]],c=vec[indices[j+2]]
      if(a.y<lowest&&b.y<lowest&&c.y<lowest)continue
      if(crossing(a,b,c)&&hit.y>lowest){
        if(!errors.has(label))errors.set(label,[])
        errors.get(label).push(hit.toArray().map(fmt))
      }
    }
  }
  terrainAndRoad(d,test)
  if(d===8000)await town(test)
  if(d===LENGTH)await stella(test)
  for(const [name,pts] of errors)impacts.push([d,name,pts.length,pts.slice(0,4)])
  console.log(d,'triangles',g.drawRange.count/3,'far',far/3,'inside edges',fmt(west),fmt(east),
    'overhead',head===10?'clear':fmt(head),'contacts',errors.size)
  assert(uniforms.gateSignal.value.x>uniforms.gateSignal.value.y)
  s.sector=i
  assert(move(d))
  assert(uniforms.gateSignal.value.y>uniforms.gateSignal.value.x)
  if(d<LENGTH){
    assert.deepEqual([...digits].slice(0,2),[numbers[0],numbers[i]])
    assert(!move(d+312))
  }
}
for(const [time,text] of [[0,' 0000000'],[59.999,' 0059999'],[60,' 0100000'],[459.103,' 0739103'],
                         [1072.873,' 1752873'],[6000.035,'10000035'],[8652.749,'14412749']]){
  s.timing=time
  assert(move(LENGTH))
  assert.deepEqual([...digits],[...text].map(t=>t===' '?0:numbers[+t]))
}
s.started=false
move(LENGTH)
assert.deepEqual([...digits],[0,...Array(7).fill(63)])
assert(!move(LENGTH,false))
// Re-enter in reverse order. Survey offsets must always be absolute.
for(let id=fitted.length-1;id>=0;id--){
  assert(move((id+1)*STAGE))
  assert.deepEqual(mesh.geometry.attributes.position.array,fitted[id])
}
if(impacts.length)console.log(JSON.stringify(impacts))
assert.equal(impacts.length,0)
console.log('Pass. All six stations, status lamps, finish clock, mode and LOD changes, archive bytes',data.length)

