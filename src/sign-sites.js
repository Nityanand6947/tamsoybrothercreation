// Bhor Sandhya route survey. Distances are even so each fixture belongs to
// exactly one road strip, including at a streaming boundary.
import {LENGTH,STAGE,roadPoint,curve,heading,bridges,towns,tunnels,altitude,terrainHeight,ranges,clamp} from './route.js'
import {socketHeight} from './verge-ground.js'
import {shortRun,tunnelCell} from './sign-layout.js'

const {abs,floor,atan2,cos,sin}=Math
const stations=new Map()
// Local survey corrections in metres. The two tunnel wing walls extend
// past the nominal exits. Keep the warning beyond the guardrail return
// at the first one and clear both sight lines on the high-pass bend.
const warningSites=new Map([[7374,7384],[16732,16792]])
// Keep the high-pass run evenly spaced. At two bridge entrances the
// chevrons move past the enamel name plate, preserving its sight line.
const markerSites=new Map([
  [16730,16738],[16744,16752],[16758,16766], // high-pass tunnel wing
  [17822,17828],[17836,17840],[17850,17854], // Viadotto delle Aquile
  [18158,18156], // flared coping at the far end of the deck
  [22512,22520],[22526,22532] // Ponte della Torre
])
// Let the low bumper camera see the Vallombrosa distance plate over
// the guardrail and keep the Aquile chevron below the bridge name.
const heightAdjustments=new Map([[7044,.32],[17828,-.082]])
const outskirts=d=>ranges(d,tunnels,11)||ranges(d,bridges,26)||ranges(d,towns,7)
const sectionAt=d=>Math.abs(d-Math.round(d/STAGE)*STAGE)
const reserved=(d,s,pad)=>{
  for(let i=d-pad;i<=d+pad;i+=2){
    const row=stations.get(i)
    if(row&&(!s||s===row.side))return true
  }
  return false
}
function place(d,s,kind,cell,lower=null,mirror=false){
  const wide=kind==='direction'
  const x=s*(wide?6.48:kind==='chevron'?5.057:5.019)
  const a=heading(d),p=roadPoint(d,x)
  // Aim the reflective face at the approach lane, particularly important
  // on reverse bends where the road tangent at the sign points away.
  const approach=roadPoint(d-(kind==='chevron'?22:32),1.53)
  const rel=atan2(p.x-approach.x,approach.z-p.z)-a
  const delta=atan2(sin(rel),cos(rel))
  const yaw=a+clamp(delta*.84,-.424,.424)
  const ground=wide?Math.max(socketHeight(d,x,yaw,-.88),socketHeight(d,x,yaw,.88)):socketHeight(d,x,yaw,0)
  // Lift the whole assembly together on a snow bank or a rising verge.
  const lift=Math.max(0,ground-.236)+(heightAdjustments.get(d)??0)
  const h=lift+(kind==='warning'?(lower===null?1.987:2.35):kind==='tunnel'?2.127:wide?2.151:1.55)
  const boards=[{kind,cell,h,mirror}]
  if(lower!==null){
    const disc=lower===4||lower===5
    boards.push({kind:disc?'speed':'distance',cell:lower,h:lift+(disc?1.454:kind==='tunnel'?1.443:1.662)})
  }
  const site={d,side:s,x,yaw,boards,h,half:wide?1.408:kind==='chevron'?.327:.533}
  stations.set(d,site)
}

function townBoard(n){
  const end=n*STAGE
  let best,score=Infinity
  // Keep the entire swept panel clear of the hillside and provide room
  // for both posts. Prefer a fairly level shoulder with usable sight lines.
  for(let d=end-46;d>=end-456;d-=2){
    if(d>23845||outskirts(d)||reserved(d,0,20))continue
    for(const s of [-1,1]){
      const x=s*6.48
      const top=roadPoint(d,x).y
      const z=terrainHeight(d,s*7.92)-top
      if(z>1.41)continue
      const t=terrainHeight(d,s*7.36)-top
      const b=terrainHeight(d,s*5.6)-top
      const cost=.25*abs(end-110-d)/80+abs(t-b)*.19+abs(t)*.18+
        Math.max(0,z-.9)*1.7+abs(curve(d-34))*23+(s<0?.117:0)
      if(cost<score){score=cost;best=[d,s]}
    }
  }
  if(best)place(...best,'direction',n+8)
}
// Skip advance-warning locations where a driver would have to see
// through the hillside to read the lower plaque on the approach.
function blindBend(d){
  const eye=roadPoint(d-46,1.48,1.154),edge=roadPoint(d,5.32,1.16)
  const dx=edge.x-eye.x,dz=edge.z-eye.z
  for(let i=d-44;i<d;i+=2){
    const c=roadPoint(i),a=heading(i),u=cos(a),v=sin(a)
    const x=eye.x-c.x,z=eye.z-c.z
    const t=clamp((z*u-x*v)/(dx*v-dz*u),0,1)
    const l=(x+t*dx)*u+(z+t*dz)*v
    if(l>4.6&&terrainHeight(i,l+.12)>eye.y+(edge.y-eye.y)*t-.181)return true
  }
  return false
}
function survey(){
  for(const [i,[a]] of tunnels.entries()){
    for(let d=a-68;d>a-216;d-=2){
      if(outskirts(d)||sectionAt(d)<13)continue
      place(d,1,'tunnel',7,tunnelCell(i))
      break
    }
  }
  for(let i=1;i<=6;i++)townBoard(i)
  // Advance warnings identify a real sequence of bends. The inset at the
  // lakeside start is deliberately on the approach to the first S curve.
  place(12,1,'warning',2,6)
  let last=12,lastRock=-Infinity,limit=0,posted=-Infinity
  for(let sample=104;sample<LENGTH-176;sample+=2){
    if(sample-last<275)continue
    const d=warningSites.get(sample)??sample
    if(outskirts(d)||reserved(d,0,50)||sectionAt(d)<18||d%44===0)continue
    const k=curve(d+54),pass=d>15770&&d<18680
    if(abs(k)<.00565&&(!pass||d-last<440))continue
    if(blindBend(d))continue
    const steep=pass||terrainHeight(d,11)-altitude(d)>5.5
    // Measure both sweeps of the road. An isolated bend and a reversal
    // have different silhouettes, mirrored to match the first turn.
    const first=heading(d+84)-heading(d+24)
    const second=heading(d+157)-heading(d+96)
    const multiple=first*second<-.052
    const rock=steep&&!multiple&&d-lastRock>870
    const cell=rock?3:multiple?2:8
    const speed=rock||Math.max(abs(k),abs(curve(d+81)),abs(curve(d+113)))>.0093?4:5
    const repeat=speed===limit&&d-posted<890
    const lower=repeat?(multiple?shortRun:null):speed
    const entrance=ranges(d,tunnels,24)
    if(entrance&&d<entrance[0]){
      // The blue warning is already in place. Leave the portal clear of
      // a bend symbol for a turn the driver would only meet underground.
      place(d,1,'speed',4)
      limit=4;posted=d
    }else{
      place(d,1,'warning',cell,lower,!rock&&first<0)
      if(!repeat){limit=speed;posted=d}
      if(rock)lastRock=d
    }
    last=sample
  }
  for(let d=0;d<LENGTH-87;d+=14){
    const k=curve(d+3)
    const start=d===28||d===42||d===56
    if(!start&&(d<=56||abs(k)<.00671||abs(curve(d-11))<.0044&&abs(curve(d+17))<.0044))continue
    if(ranges(d,tunnels,9)||ranges(d,towns,3)||sectionAt(d)<8||stations.has(d))continue
    // Keep a foot out of the narrowing wedge between the cut bank and
    // the outer lip of an abutment. Respect the remaining board spacing.
    const deck=ranges(d,bridges,24)
    let at=markerSites.get(d)??d
    if(deck&&!ranges(d,bridges,18)){
      at=d<deck[0]?deck[0]-18:deck[1]+18
    }
    const s=start||curve(at+3)>0?-1:1
    const clearance=deck?6:12
    if(stations.has(at)||reserved(at,s,clearance))continue
    // The amber point always directs the driver toward the inside.
    place(at,s,'chevron',s<0?1:0,null,s>0)
  }
}
survey()
export const signAt=d=>stations.get(d)
export const roadSigns=Array.from(stations.values()).sort((a,b)=>a.d-b.d)
// Sweep the clear sight line from the approach lane out to the furthest
// edge of the foil. The road can curl into the chord on the inside of a bend.
// Sampling each vertical road section once keeps this out of the scatter loop.
const offset=128
const pockets=[new Float32Array(LENGTH+offset*2),new Float32Array(LENGTH+offset*2)]
for(const site of roadSigns){
  const row=pockets[site.side>0?1:0],side=site.side
  const p=roadPoint(site.d,site.x)
  p.x+=side*site.half*cos(site.yaw)
  p.z+=side*site.half*sin(site.yaw)
  for(const span of [18,30,46]){
    const eye=roadPoint(site.d-span,1.48)
    const vx=p.x-eye.x,vz=p.z-eye.z
    for(let d=site.d-span;d<=site.d+1;d++){
      const a=heading(d),cx=cos(a),cz=sin(a)
      const r=roadPoint(d)
      const x=eye.x-r.x,z=eye.z-r.z
      const t=clamp((z*cx-x*cz)/(vx*cz-vz*cx),0,1)
      const gap=(cx*(x+vx*t)+cz*(z+vz*t))*side
      if(gap>3.64)row[offset+d]=Math.max(row[offset+d],gap+.28)
    }
  }
  // The bank below the coastal apex drops a full storey. A tree rooted
  // there can reach across the marker with its first low fork.
  const clearance=site.d===20062?1.731:site.half+.204
  for(let d=site.d-1;d<=site.d+1;d++)row[offset+d]=Math.max(row[offset+d],abs(site.x)+clearance)
}
// Called after sampling each candidate, so moving a rock never re-seeds
// the town or the rest of the hillside.
export function signPocket(d,l,forward=.64,radius=.32){
  const row=pockets[l>0?1:0]
  let best=0
  for(let i=Math.max(0,offset+floor(d-forward)),end=Math.min(row.length-1,offset+Math.ceil(d+forward));i<=end;i++){
    if(row[i]>best)best=row[i]
  }
  return best?Math.max(0,best+radius-abs(l)):0
}

// Height of the soil touching the post in its own local frame. On a
// viaduct the deck carries the foot, independently of the valley floor.
export function mountingHeight(site,dx){
  const {d,x,yaw}=site
  return socketHeight(d,x,yaw,dx)
}
