// CPU geometry proof for the rear chase view. No renderer is used.
import {readFile,writeFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {Ray,Vector3 as V} from 'three'
import {vehicleData} from '../src/motor.js'
import {chasePrism as eye,coachHash} from '../src/coach-lod.js'

// Sloping prism in shell coordinates. v = y - k*z.
const margin=.011
const sections=[[36472,39916],[29392,32836],[30784,34228]]
const level=z=>z+.000013
const {abs,min,max}=Math

// Extract the two continuous opaque sheets from coachwork.py. The
// folded returns and overlays are deliberately excluded as occluders.
function sheet(g,first,last){
  const P=g.attributes.position,I=g.index.array
  const edges=new Map(),middle=[],triangles=[]
  const points=Array.from({length:P.count},(_,i)=>new V().fromBufferAttribute(P,i))
  function edge(i,j){
    const key=min(i,j)*P.count+max(i,j)
    if(!edges.delete(key))edges.set(key,[points[i],points[j]])
  }
  for(let j=first*3;j<last*3;j+=3){
    const a=I[j],b=I[j+1],c=I[j+2]
    edge(a,b);edge(b,c);edge(c,a)
    const p=points[a],q=points[b],r=points[c]
    triangles.push([p,q,r])
    if(min(p.x,q.x,r.x)<.016&&max(p.x,q.x,r.x)>0)middle.push([p,q,r])
  }
  return {edges:[...edges.values()],middle,triangles}
}

// Retain the perimeter in front of the slice, adding its new cut edges.
function boundary(sheet,z){
  const at=(a,b)=>a.clone().lerp(b,(z-a.z)/(b.z-a.z))
  const segments=[]
  for(const [a,b] of sheet.edges){
    if(max(a.z,b.z)<z)continue
    segments.push([a.z<z?at(a,b):a,b.z<z?at(b,a):b])
  }
  for(const [a,b,c] of sheet.triangles){
    const A=a.z>z,B=b.z>z,C=c.z>z
    if(A===B&&B===C)continue
    if(A===B)segments.push([at(a,c),at(b,c)])
    else if(B===C)segments.push([at(a,b),at(a,c)])
    else segments.push([at(a,b),at(b,c)])
  }
  return segments
}

// Project every perimeter segment back onto z from every point of the
// camera prism. Each extremum of the linear-fractional projection occurs
// at one of the endpoints and one of the eight prism corners.
function bounds(a,b,z,E){
  let lo=Infinity,hi=-Infinity,left=Infinity,right=-Infinity
  for(const p of [a,b])for(const d of [E.near,E.far]){
    const t=(p.z-z)/(d-p.z),v=p.y-E.k*p.z
    lo=min(lo,v+t*(v-E.hi)+E.k*z)
    hi=max(hi,v+t*(v-E.lo)+E.k*z)
    left=min(left,p.x+t*(p.x-E.x))
    right=max(right,p.x+t*(p.x+E.x))
  }
  return {x:max(left,-right)-margin,lo:lo-margin,hi:hi+margin}
}

// When rays to an entire rectangle avoid the perimeter, the number of
// crossings of this triangular sheet has constant parity. Confirm an odd
// count at two interior points to avoid ambiguous shared-edge hits.
function enclosed(sheet,z,y,E){
  for(const sign of [-1,1]){
    const p=new V(.0073+sign*.00391,y,z),q=new V(.0081-sign*.00313,E.k*6.38,6.38)
    const ray=new Ray(p,q.sub(p).normalize()),pt=new V()
    let count=0
    for(const [a,b,c] of sheet.middle)if(ray.intersectTriangle(a,b,c,false,pt))count++
    if(!(count%2))return false
  }
  return true
}

export function portals(data,E=eye){
  const [end,roof]=sections[data.id],out=[]
  for(const [first,last,slices] of [
    [0,end,[-2.08,-1.99,-1.95,-1.88,-1.82,-1.71,-1.62,-1.44,-1.28,-1.06,-.85,-.63,-.42,-.22,.04,.27,.54,.8,1.08,1.31,1.51,1.69,1.82,1.94,2.01]],
    [roof,roof+4704,[-.89,-.64,-.42,-.25,-.06,.08,.23,.39,.61,.8,.93,1.1]]
  ]){
    const part=sheet(data.body,first,last)
    for(const value of slices){
      const z=level(value),cuts=boundary(part,z).map(([a,b])=>bounds(a,b,z,E)).sort((a,b)=>a.lo-b.lo)
      for(const x of [.965,.947,.926,.901,.88,.859,.835,.814,.797,.768,.75,.719,.688,.661,.622,.591,.56,.47,.35,.21]){
        let y=0
        function tryBand(a,b){
          if(b-a>.025&&enclosed(part,z,(a+b)*.5,E)&&
             !out.some(g=>g.z===z&&g.x>=x&&g.lo<=a&&g.hi>=b))
            out.push({x,z,lo:a,hi:b,first,last})
        }
        for(const cut of cuts){
          if(cut.x>x||cut.hi<=y)continue
          tryBand(y,cut.lo)
          y=max(y,cut.hi)
        }
        tryBand(y,1.46)
      }
    }
  }
  return out
}

// Segment bundles from any point of a triangle to any camera inside the
// prism also attain each projected extremum at a pair of vertices.
function gateMask(p,gates,first,end,E){
  const z=gates[first].z
  if(p.z>z-.024)return 0
  const v=p.y-E.k*p.z,x=abs(p.x)
  const lo=(z-p.z)/(E.far-p.z),hi=(z-p.z)/(E.near-p.z)
  const X=x+(E.x-x)*(x>E.x?lo:hi)
  const L=v+(E.lo-v)*(v>E.lo?hi:lo)+E.k*z
  const H=v+(E.hi-v)*(v<E.hi?hi:lo)+E.k*z
  let mask=0
  for(let i=first;i<end;i++){
    const g=gates[i]
    if(X<g.x&&L>g.lo&&H<g.hi)mask|=1<<(i-first)
  }
  return mask
}

export function analyse(data,E=eye){
  const P=data.body.attributes.position,I=data.body.index.array
  const gates=portals(data,E)
  const points=Array.from({length:P.count},(_,i)=>new V().fromBufferAttribute(P,i))
  const removed=new Uint16Array(I.length/3),masks=new Uint32Array(P.count)
  // Front lamp changes move the start of the linkage within the packed
  // shell. Locate its first painted rear foil before screening triangles.
  const wing=data.id===0?points.findIndex((p,i)=>
    p.y>.97 && p.z>1.8 && data.body.attributes.finish.getX(i)===0):Infinity
  if(wing<0)throw Error('Missing Shakti wing')
  let first=0
  while(first<gates.length){
    let end=first+1
    while(end<gates.length&&end-first<32&&gates[end].z===gates[first].z)end++
    for(let i=0;i<points.length;i++){
      // The Shakti linkage moves in the vertex shader.
      masks[i]=i>=wing&&i<wing+7461?0:gateMask(points[i],gates,first,end,E)
    }
    for(let i=0;i<I.length;i+=3){
      const m=masks[I[i]]&masks[I[i+1]]&masks[I[i+2]]
      if(m&&!removed[i/3])removed[i/3]=first+32-Math.clz32(m)
    }
    first=end
  }
  const steps=[]
  let cursor=0,visible=removed.length
  for(let i=0;i<removed.length;i++)if(removed[i]){
    const start=i
    while(removed[i+1])i++
    steps.push(start-cursor,i+1-start)
    cursor=i+1
    visible-=i+1-start
  }
  return {gates,removed,rule:{vertices:P.count,triangles:I.length/3,hash:coachHash(data.body),visible,steps}}
}

export async function fullCar(id){
  const original=globalThis.fetch
  globalThis.fetch=async p=>new Response(await readFile(new URL('../public/'+p,import.meta.url)))
  try{return await vehicleData(id)}finally{globalThis.fetch=original}
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const lines=['// BEGIN generated chase ranges','// Each pair gives triangles to keep, then triangles to skip.','const ranges=[']
  for(let id=0;id<3;id++){
    const data=await fullCar(id)
    const {rule}=analyse(data)
    const {vertices,triangles,hash,visible,steps}=rule
    console.log(data.label,triangles-visible,'of',triangles,'hidden;',steps.length/2,'runs')
    lines.push('  {vertices:'+vertices+',triangles:'+triangles+',hash:'+hash+',visible:'+visible+',steps:[')
    for(let i=0;i<steps.length;i+=34)lines.push('    '+steps.slice(i,i+34).join(',')+',')
    lines.push('  ]},')
  }
  lines.push(']','// END generated chase ranges')
  if(process.argv.includes('--write')){
    const file=new URL('../src/coach-lod.js',import.meta.url)
    const old=await readFile(file,'utf8')
    await writeFile(file,old.replace(/\/\/ BEGIN generated chase ranges[\s\S]*?\/\/ END generated chase ranges/,lines.join('\n')))
  }
}
