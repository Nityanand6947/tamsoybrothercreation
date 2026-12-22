import * as T from 'three'
import {common} from './light.js'
import {ROAD_RUNTIME} from './road-source.js'
import {terrainHeight,LENGTH,roadPoint,altitude} from './route.js'
import {BUILDING_POINTS,BUILDING_STARTS,BUILDING_COUNTS,BUILDING_HEIGHTS,BUILDING_KINDS}
  from './building-data.js'
import {loadBuildings} from './buildings-live.js'

// The shipped road's buildings are baked; every other road's were surveyed
// when it was chosen. Same shape either way, so nothing below cares which.
const live=ROAD_RUNTIME?loadBuildings():null
const POINTS=live?live.points:BUILDING_POINTS
const STARTS=live?live.starts:BUILDING_STARTS
const COUNTS=live?live.counts:BUILDING_COUNTS
const HEIGHTS=live?live.heights:BUILDING_HEIGHTS
const KINDS=live?live.kinds:BUILDING_KINDS

/**
 * The buildings that are actually there.
 *
 * Upstream's villages are modelled and placed at fixed arc lengths on the
 * road it invented, so they are switched off here. These come from
 * OpenStreetMap footprints beside the road being driven: the real outline,
 * the real number of floors where OSM records it.
 *
 * Everything is merged into one geometry. 287 buildings is 287 draw calls if
 * each is its own mesh, and they are static -- there is nothing to gain by
 * keeping them separable.
 *
 * Deliberately plain. A flat-shaded block with a roof is honest about what
 * the data says; inventing balconies and shutters would be inventing a place
 * rather than showing one.
 */

/** house, shop, civic, shed. Indian roadside stock, roughly. */
const TINTS=[
  [0.78,0.74,0.67],  // lime-washed render
  [0.82,0.78,0.69],  // shopfronts, a little brighter
  [0.86,0.84,0.80],  // civic
  [0.60,0.58,0.55],  // sheds and workshops
]
const ROOF=[0.42,0.34,0.30]

/**
 * Ground under a footprint.
 *
 * terrainHeight is addressed by distance along the road and lateral offset,
 * not by world position, so each building has to be put back onto the road
 * first. Coarse scan then local refine: a few hundred buildings against a
 * 62 km centreline is nothing, and it only happens once.
 */
function groundAt(px,pz,samples){
  let best=0,bestD2=Infinity
  for(let i=0;i<samples.length;i+=3){
    const d2=(samples[i]-px)**2+(samples[i+1]-pz)**2
    if(d2<bestD2){bestD2=d2;best=i}
  }
  for(let i=Math.max(0,best-3*8);i<=Math.min(samples.length-3,best+3*8);i+=3){
    const d2=(samples[i]-px)**2+(samples[i+1]-pz)**2
    if(d2<bestD2){bestD2=d2;best=i}
  }
  const d=samples[best+2]
  // Signed side, so a building uphill sits on the cutting and one downhill
  // on the fill, rather than every building sitting at road level.
  const ahead=Math.min(samples.length-3,best+3)
  const dx=samples[ahead]-samples[best],dz=samples[ahead+1]-samples[best+1]
  const len=Math.hypot(dx,dz)||1
  const lateral=((px-samples[best])*-dz+(pz-samples[best+1])*dx)/len
  // The SHIPPED road runs along a lake, so terrainHeight can put the ground
  // at water level a hundred metres out and sink a building to -7 m. Floor it
  // near the road there: OSM says there is a building, the road says where the
  // ground is, and between the two the fiction loses.
  //
  // A surveyed road has no such lake, and the floor does harm instead -- a
  // house on a hillside a hundred metres below the carriageway was hauled up
  // to road level and left hanging in the air over the valley.
  const ground=terrainHeight(d,lateral)
  return ROAD_RUNTIME?ground:Math.max(ground,altitude(d)-12)
}

/**
 * Whatever is known at startup.
 *
 * The 971 baked footprints were surveyed along the SHIPPED road, through
 * Lonavala and down the Bhor Ghat. They are real buildings in a real place,
 * which is exactly why they must not be scattered along a road in Jharkhand:
 * on the Patratu Valley drive they appeared as slabs hanging over the valley,
 * Lonavala's houses transplanted 1,500 km east.
 *
 * A surveyed road shows nothing until its own survey arrives, which it now
 * does after the drive has started rather than before.
 */
export function buildBuildings(u){
  if(ROAD_RUNTIME&&!live)return null
  return buildingsFrom({points:POINTS,starts:STARTS,counts:COUNTS,heights:HEIGHTS,kinds:KINDS},u)
}

/** The same mesh, from a survey handed in rather than loaded at startup. */
export function buildingsFrom(data,u){
  const {points:POINTS,starts:STARTS,counts:COUNTS,heights:HEIGHTS,kinds:KINDS}=data
  const count=STARTS?.length||0
  if(!count)return null

  // The centreline, sampled every 20 m as [x,z,distance].
  const step=20
  const samples=new Float64Array(3*(Math.floor(LENGTH/step)+1))
  for(let i=0,d=0;d<=LENGTH;d+=step,i+=3){
    const p=roadPoint(d)
    samples[i]=p.x;samples[i+1]=p.z;samples[i+2]=d
  }

  const position=[],normal=[],tint=[]
  const pushTri=(a,b,c,n,colour)=>{
    position.push(a[0],a[1],a[2],b[0],b[1],b[2],c[0],c[1],c[2])
    for(let k=0;k<3;k++){normal.push(n[0],n[1],n[2]);tint.push(colour[0],colour[1],colour[2])}
  }

  let raised=0
  for(let b=0;b<count;b++){
    const start=STARTS[b],n=COUNTS[b]
    if(n<3)continue
    const ring=[]
    let cx=0,cz=0
    for(let i=0;i<n;i++){
      const x=POINTS[2*(start+i)],z=POINTS[2*(start+i)+1]
      ring.push([x,z]);cx+=x;cz+=z
    }
    cx/=n;cz/=n

    const base=groundAt(cx,cz,samples)
    if(!Number.isFinite(base))continue
    const top=base+HEIGHTS[b]
    const wall=TINTS[KINDS[b]]||TINTS[0]

    for(let i=0;i<n;i++){
      const [ax,az]=ring[i]
      const [bx,bz]=ring[(i+1)%n]
      const ex=bx-ax,ez=bz-az
      const len=Math.hypot(ex,ez)||1
      // Outward normal of a ring wound counter-clockwise in x/z.
      const nx=ez/len,nz=-ex/len
      const nrm=[nx,0,nz]
      // Walls are sunk 0.6 m so an imperfect ground sample never leaves a
      // building hovering with daylight under its sills.
      const y0=base-0.6
      pushTri([ax,y0,az],[bx,y0,bz],[bx,top,bz],nrm,wall)
      pushTri([ax,y0,az],[bx,top,bz],[ax,top,az],nrm,wall)
    }

    // Flat roof, fanned from the centroid so concave outlines still close.
    for(let i=0;i<n;i++){
      const [ax,az]=ring[i]
      const [bx,bz]=ring[(i+1)%n]
      pushTri([cx,top,cz],[ax,top,az],[bx,top,bz],[0,1,0],ROOF)
    }
    raised++
  }

  if(!raised)return null
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.BufferAttribute(new Float32Array(position),3))
  geometry.setAttribute('normal',new T.BufferAttribute(new Float32Array(normal),3))
  geometry.setAttribute('tint',new T.BufferAttribute(new Float32Array(tint),3))
  geometry.computeBoundingSphere()

  const material=new T.ShaderMaterial({
    name:'OSM buildings',
    uniforms:u,
    vertexShader:`
      attribute vec3 tint;
      varying vec3 P,N,Tint;
      void main(){
        P=position;N=normal;Tint=tint;
        gl_Position=projectionMatrix*(modelViewMatrix*vec4(position,1.));
      }`,
    fragmentShader:common+`
      varying vec3 P,N,Tint;
      void main(){
        vec3 n=safeNorm(N);
        float sun=surfaceLight(P,n);
        vec3 lit=Tint*(ambientLight(n,P)+keyLight*sun);
        gl_FragColor=vec4(aerial(lit,P),1.);
      }`,
  })

  const mesh=new T.Mesh(geometry,material)
  mesh.name=`Buildings • ${raised} from OpenStreetMap`
  mesh.castShadow=mesh.receiveShadow=true
  return {root:mesh,count:raised}
}
