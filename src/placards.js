// Compact panels prepared by Blender. The front and the galvanized back
// have opposite winding, so even near a distant sun we draw only one face.
import {Vector3} from 'three'
import {roadPoint} from './route.js'
import {mountingHeight} from './sign-sites.js'
import {kits} from './sign-kits.js'
import {atlasSize,faces} from './sign-layout.js'

const point=new Vector3()
const compiled=new Map()
function read(name){
  if(compiled.has(name))return compiled.get(name)
  const {v,i,w,h,far}=kits[name]
  const vertices=[]
  for(let n=0;n<v.length;n+=4){
    const x=v[n]*.0001,y=v[n+1]*.0001,z=v[n+2]*.0001,k=v[n+3]
    vertices.push({x,y,z,u:.5+x/w,t:.5+y/h,tone:[x,y,k]})
  }
  const geo={vertices,main:i.slice(0,far),detail:i.slice(far)}
  compiled.set(name,geo)
  return geo
}
export function erect(batch,site){
  const {d,x,yaw,boards,h}=site
  const p=roadPoint(d,x)
  const co=Math.cos(yaw),si=Math.sin(yaw)
  const fine=batch.detail??=[]
  const add=(name,dx,dy,board=null,length=1)=>{
    const {vertices,main,detail}=read(name)
    const start=batch.pos.length/3
    let u=0,v=0,du=0,dv=0
    if(board){
      const {x,y,width,height,pad}=faces[board.cell]
      u=(x+pad)/atlasSize
      v=1-(y+height-pad)/atlasSize
      du=(width-2*pad)/atlasSize
      dv=(height-2*pad)/atlasSize
      if(board.mirror){u+=du;du=-du}
      const planes=batch.planes??=[]
      planes.push(batch.idx.length,main.length,si,co)
    }
    for(const a of vertices){
      const vx=dx+a.x
      // Only stretch the buried end of the tube, keeping its cap round.
      const y=name==='post'&&a.y<-.95?-length:a.y
      point.set(p.x+co*vx+si*a.z,p.y+dy+y,p.z+si*vx-co*a.z)
      batch.vertex(point,u+a.u*du,v+a.t*dv,a.tone)
    }
    for(let i=0;i<main.length;i++)batch.idx.push(main[i]+start)
    for(let i=0;i<detail.length;i++)fine.push(detail[i]+start)
  }
  for(const item of boards)add(item.kind,0,item.h,item)
  const top=h+(boards[0].kind==='warning'?.185:.257)
  for(const dx of boards[0].kind==='direction'?[-.88,.88]:[0]){
    const base=mountingHeight(site,dx)
    add('post',dx,top,null,top-base+.178)
    add('base',dx,base)
  }
}
// Far signs keep the foil, stamped back and support. Toggle drawRange
// rather than swapping meshes, so the traffic and shadow passes share data.
export function finishKit(batch){
  const nearStart=batch.idx.length
  if(batch.detail)for(const v of batch.detail)batch.idx.push(v)
  const packet=batch.packet()
  if(packet){
    packet.far=nearStart
    // Float32 world coordinates are millimetres apart at Korlai Dipstambh.
    // Preserve the exact plane normal instead of magnifying that error
    // into moving facets on shiny ink or the zinc back of a disc.
    const planes=batch.planes,normal=packet.normal
    for(let i=0;i<planes.length;i+=4){
      const first=planes[i],count=planes[i+1],si=planes[i+2],co=planes[i+3]
      for(let k=first;k<first+count;k++){
        const j=packet.index[k]
        const sign=packet.tone[3*j+2]===0?1:-1
        normal[j*3]=-sign*si;normal[j*3+1]=0;normal[j*3+2]=sign*co
      }
    }
  }
  return packet
}
