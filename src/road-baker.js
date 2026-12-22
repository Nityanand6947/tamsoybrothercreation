import {makeProjector,resample} from './path-geometry.js'
import {surveyBuildings,saveBuildings,clearBuildings} from './buildings-live.js'
import {saveRoad} from './road-source.js'

/**
 * Build a drivable road in the browser, from real data.
 *
 * The same pipeline tools/bake-real-road.mjs runs offline: OSRM for the
 * geometry, a terrain tile service for the heights, one-metre resampling,
 * and an UNWRAPPED heading series -- route.js averages adjacent headings to
 * integrate position and differences them for curvature, and both are
 * nonsense across a +/-PI seam that a real road crosses constantly.
 *
 * Elevation comes from Open-Meteo rather than the AWS terrain tiles the
 * offline baker uses. The tiles are better -- no rate limit, 30 m data --
 * but the bucket sends no CORS header, so from a browser they need a proxy.
 * Open-Meteo sends CORS and answers in bulk, at the cost of being throttled
 * on very long routes, which is why the sampling is coarse and interpolated.
 */
const OSRM = 'https://router.project-osrm.org/route/v1/driving/'
const ELEVATION = 'https://api.open-meteo.com/v1/elevation'
const PAD = 1600
const ELEVATION_SPACING_M = 120
/** Open-Meteo takes at most 100 coordinates per request. */
const ELEVATION_BATCH = 100

/** Road options between two points, most direct first. */
export async function findRoutes(from,to){
  const coords=`${from.lon},${from.lat};${to.lon},${to.lat}`
  const url=`${OSRM}${coords}?overview=full&geometries=geojson&alternatives=3&steps=true`
  const response=await fetch(url,{signal:AbortSignal.timeout(20000)})
  const json=await response.json()
  if(json.code!=='Ok'||!json.routes?.length)throw Error('No road found between those places.')
  return json.routes.map((route,index)=>({
    index,
    distanceM:route.distance,
    durationS:route.duration,
    // The named roads it uses, in order, which is what makes one option
    // distinguishable from another at a glance.
    via:namesAlong(route),
    points:route.geometry.coordinates.map(([lon,lat])=>[lat,lon]),
  }))
}

function namesAlong(route){
  const seen=[]
  for(const leg of route.legs||[]){
    for(const step of leg.steps||[]){
      const name=step.ref||step.name
      if(name&&!seen.includes(name))seen.push(name)
    }
  }
  return seen.slice(0,3)
}

/** A loop that starts where you are and comes back, for free driving. */
export async function findLoopFrom(origin,radiusM=9000){
  // Three points roughly around the start, so OSRM returns a circuit on real
  // roads rather than an out-and-back on the same carriageway.
  const d=radiusM/111320
  const ring=[
    [origin.lat+d,origin.lon],
    [origin.lat,origin.lon+d*1.1],
    [origin.lat-d*0.8,origin.lon],
  ]
  const coords=[origin,...ring.map(([lat,lon])=>({lat,lon})),origin]
    .map((p)=>`${p.lon},${p.lat}`).join(';')
  const response=await fetch(`${OSRM}${coords}?overview=full&geometries=geojson`,
    {signal:AbortSignal.timeout(25000)})
  const json=await response.json()
  if(json.code!=='Ok'||!json.routes?.length)throw Error('No roads around here to drive.')
  const route=json.routes[0]
  return [{index:0,distanceM:route.distance,durationS:route.duration,via:namesAlong(route),
    points:route.geometry.coordinates.map(([lon,lat])=>[lat,lon])}]
}

/**
 * Turn a chosen option into the two tables route.js needs, and store it.
 * @param onProgress (label, fraction)
 */
export async function bakeRoad(option,name,onProgress=()=>{}){
  onProgress('Shaping the road',0.05)
  const origin={lat:option.points[0][0],lon:option.points[0][1]}
  const project=makeProjector(origin.lat,origin.lon)
  const planar=option.points.map(([lat,lon])=>project.forward(lat,lon))

  const shaped=resample(planar,1,7,9).points
  const count=shaped.length
  // A whole number of 80 m chunks: several derived tables step along the road
  // at a fixed pitch and assert an exact row count.
  const length=Math.max(800,Math.floor((count-1)/80)*80)

  const x=Float64Array.from(shaped,(p)=>p[0])
  const z=Float64Array.from(shaped,(p)=>p[1])
  const heading=unwrappedHeading(x,z)

  onProgress('Reading the terrain',0.25)
  const stride=Math.max(1,Math.round(ELEVATION_SPACING_M))
  const index=[]
  for(let i=0;i<count;i+=stride)index.push(i)
  if(index.at(-1)!==count-1)index.push(count-1)
  const coarse=await elevations(index.map((i)=>project.inverse(x[i],z[i])),
    (f)=>onProgress('Reading the terrain',0.25+f*0.5))

  const altitude=new Float64Array(count)
  for(let k=0;k<index.length-1;k++){
    const from=index[k],to=index[k+1]
    for(let i=from;i<=to;i++){
      const t=to===from?0:(i-from)/(to-from)
      altitude[i]=coarse[k]+(coarse[k+1]-coarse[k])*t
    }
  }
  boxSmooth(altitude,40)

  onProgress('Laying the surface',0.85)
  const size=length+PAD*2+10
  const A=new Float32Array(size)
  const Y=new Float32Array(size)
  const last=Math.min(length,count-1)
  for(let i=0;i<size;i++){
    const d=i-PAD
    const j=Math.min(Math.max(d,0),last)
    A[i]=heading[j]
    Y[i]=d<0?altitude[0]:d>length?altitude[last]:altitude[j]
  }

  const stored=saveRoad({name,length,origin,heading:A,altitude:Y,
    tunnels:[],bridges:[],sections:sectionsFor(name,length)})
  if(!stored)throw Error('That road is too long for this browser to hold.')

  // The buildings along it, from the same OpenStreetMap data. Surveyed on the
  // shaped path, so they land in the carriageway's own coordinates. This is
  // best-effort on purpose: if the mirrors will not answer, the road is still
  // a road, and an empty roadside is honest where someone else's town is not.
  clearBuildings()
  onProgress('Looking for buildings',0.9)
  try{
    const found=await surveyBuildings(project,shaped.slice(0,last+1),
      (f)=>onProgress('Looking for buildings',0.9+f*0.09))
    if(found&&found.count)saveBuildings(found)
  }catch(error){
    console.warn('No buildings for this road:',error)
  }

  onProgress('Ready',1)
  return {length,origin}
}

/** Six evenly spaced stages, since a live road has no authored chapters. */
function sectionsFor(name,length){
  const labels=['Start','','','Halfway','','Final stretch']
  return labels.map((label,i)=>({
    name:i===0?name:`${Math.round((length*i)/6/1000)} km`,
    label:label||`${Math.round((length*i)/6/1000)} km`,
    start:Math.round((length*i)/6),
  }))
}

function unwrappedHeading(x,z){
  const n=x.length
  const out=new Float64Array(n)
  let previous=0
  for(let i=0;i<n;i++){
    const a=Math.max(0,i-1),b=Math.min(n-1,i+1)
    const raw=Math.atan2(x[b]-x[a],-(z[b]-z[a]))
    let value=raw
    if(i>0){
      let delta=raw-previous
      while(delta>Math.PI)delta-=2*Math.PI
      while(delta<-Math.PI)delta+=2*Math.PI
      value=previous+delta
    }
    out[i]=value
    previous=value
  }
  return out
}

async function elevations(coords,onProgress){
  const out=[]
  for(let i=0;i<coords.length;i+=ELEVATION_BATCH){
    const batch=coords.slice(i,i+ELEVATION_BATCH)
    const lats=batch.map(([lat])=>lat.toFixed(5)).join(',')
    const lons=batch.map(([,lon])=>lon.toFixed(5)).join(',')
    let heights=null
    try{
      const response=await fetch(`${ELEVATION}?latitude=${lats}&longitude=${lons}`,
        {signal:AbortSignal.timeout(15000)})
      if(response.ok)heights=(await response.json()).elevation
    }catch{/* fall through */}
    // A missing batch holds the last known height rather than dropping to
    // sea level, which would drive a cliff into the middle of the road.
    if(!heights||heights.length!==batch.length){
      const fill=out.length?out[out.length-1]:0
      heights=batch.map(()=>fill)
    }
    out.push(...heights)
    onProgress(Math.min(1,(i+ELEVATION_BATCH)/coords.length))
  }
  return out
}

function boxSmooth(series,radius){
  const copy=Float64Array.from(series)
  for(let i=0;i<series.length;i++){
    let sum=0,n=0
    for(let k=-radius;k<=radius;k++){
      const j=i+k
      if(j<0||j>=copy.length)continue
      sum+=copy[j];n++
    }
    series[i]=sum/n
  }
}
