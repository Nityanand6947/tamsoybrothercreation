import {makeProjector} from './path-geometry.js'
import {ROAD_ORIGIN,ROAD_NAME} from './road-source.js'
import {roadPoint,LENGTH,sections,finishName} from './route.js'

/**
 * The real map, over the game.
 *
 * The minimap beside the speedometer is drawn from the road's own geometry --
 * useful for the next corner, useless for "where am I". This shows the actual
 * place: OpenStreetMap raster tiles, with the route and the car drawn on top.
 *
 * Tiles come straight from tile.openstreetmap.org, which is a volunteer
 * service. One person panning a map is ordinary use, but it is not free to
 * them, so: tiles are cached for the session, only what is on screen is
 * requested, and the attribution they require is always on screen.
 *
 * Drawn to a canvas rather than assembled from <img> tiles in the DOM. The
 * route is a 60,000-point polyline and the car moves every frame; a canvas
 * redraws both in one pass without touching layout.
 */
const TILE_URL = (z,x,y)=>`https://tile.openstreetmap.org/${z}/${x}/${y}.png`
const TILE = 256
const MIN_ZOOM = 5
const MAX_ZOOM = 17

/** Web Mercator, in tile units: whole numbers are tile boundaries. */
function project(lat,lon,zoom){
  const n=2**zoom
  const rad=lat*Math.PI/180
  return {
    x:((lon+180)/360)*n,
    y:((1-Math.log(Math.tan(rad)+1/Math.cos(rad))/Math.PI)/2)*n,
  }
}

export class LiveMap{
  constructor(){
    this.open=false
    this.zoom=13
    this.centre=null          // {lat,lon}, null means follow the car
    this.tiles=new Map()
    this.pending=new Set()
    this.projector=makeProjector(ROAD_ORIGIN.lat,ROAD_ORIGIN.lon)
    this.route=null
    this.root=null
    this.dragging=null
  }

  /** The route as lat/lon, sampled once. */
  #routeLine(){
    if(this.route)return this.route
    const step=Math.max(25,Math.round(LENGTH/1400))
    const line=[]
    for(let d=0;d<=LENGTH;d+=step){
      const p=roadPoint(d)
      const [lat,lon]=this.projector.inverse(p.x,p.z)
      line.push([lat,lon,d])
    }
    this.route=line
    return line
  }

  toggle(state){
    if(this.open)this.close()
    else this.show(state)
  }

  show(state){
    if(this.open)return
    this.open=true
    const root=this.root=document.createElement('div')
    root.className='liveMap'
    root.innerHTML=`
      <canvas class="liveMapCanvas"></canvas>
      <div class="liveMapBar">
        <strong>${ROAD_NAME}</strong>
        <span class="liveMapWhere"></span>
        <button class="liveMapBtn" data-map="recentre" title="Follow the car">Follow</button>
        <button class="liveMapBtn" data-map="out" title="Zoom out">&minus;</button>
        <button class="liveMapBtn" data-map="in" title="Zoom in">+</button>
        <button class="liveMapBtn" data-map="close" title="Close">Close</button>
      </div>
      <p class="liveMapCredit">© OpenStreetMap contributors</p>`
    document.body.appendChild(root)

    this.canvas=root.querySelector('.liveMapCanvas')
    this.ctx=this.canvas.getContext('2d')
    this.where=root.querySelector('.liveMapWhere')

    root.addEventListener('click',(e)=>{
      const act=e.target.closest('[data-map]')?.dataset.map
      if(act==='close')this.close()
      if(act==='in')this.zoom=Math.min(MAX_ZOOM,this.zoom+1)
      if(act==='out')this.zoom=Math.max(MIN_ZOOM,this.zoom-1)
      if(act==='recentre')this.centre=null
    })
    this.canvas.addEventListener('pointerdown',(e)=>{
      this.canvas.setPointerCapture(e.pointerId)
      this.dragging={x:e.clientX,y:e.clientY,centre:this.centre||this.carLatLon}
    })
    this.canvas.addEventListener('pointermove',(e)=>{
      if(!this.dragging)return
      const scale=TILE*2**this.zoom
      const from=this.dragging.centre
      if(!from)return
      const p=project(from.lat,from.lon,this.zoom)
      const nx=p.x-(e.clientX-this.dragging.x)/TILE
      const ny=p.y-(e.clientY-this.dragging.y)/TILE
      this.centre=this.#unproject(nx,ny)
    })
    const drop=()=>{this.dragging=null}
    this.canvas.addEventListener('pointerup',drop)
    this.canvas.addEventListener('pointercancel',drop)
    this.canvas.addEventListener('wheel',(e)=>{
      e.preventDefault()
      this.zoom=Math.max(MIN_ZOOM,Math.min(MAX_ZOOM,this.zoom+(e.deltaY<0?1:-1)))
    },{passive:false})

    this.#resize()
    this.onResize=()=>this.#resize()
    addEventListener('resize',this.onResize)
    if(state)this.update(state)
  }

  close(){
    if(!this.open)return
    this.open=false
    removeEventListener('resize',this.onResize)
    this.root?.remove()
    this.root=null
  }

  #unproject(x,y){
    const n=2**this.zoom
    const lon=(x/n)*360-180
    const lat=Math.atan(Math.sinh(Math.PI*(1-2*y/n)))*180/Math.PI
    return {lat,lon}
  }

  #resize(){
    if(!this.canvas)return
    const dpr=Math.min(devicePixelRatio||1,2)
    this.canvas.width=Math.round(this.canvas.clientWidth*dpr)
    this.canvas.height=Math.round(this.canvas.clientHeight*dpr)
    this.dpr=dpr
  }

  /** @param state the live drive state; s.d is distance along the route. */
  update(state){
    if(!this.open||!this.ctx)return
    const p=roadPoint(state.d||0)
    const [lat,lon]=this.projector.inverse(p.x,p.z)
    this.carLatLon={lat,lon}
    this.carHeading=state.heading??0
    this.#draw()
    const stage=sections.findIndex((s,i)=>
      (state.d||0)>=s.start&&(!sections[i+1]||(state.d||0)<sections[i+1].start))
    this.where.textContent=`${(stage>=0?sections[stage].name:finishName)} · `+
      `${((state.d||0)/1000).toFixed(1)} of ${(LENGTH/1000).toFixed(1)} km`
  }

  #draw(){
    const {ctx,canvas}=this
    const centre=this.centre||this.carLatLon
    if(!centre)return
    const dpr=this.dpr||1
    const w=canvas.width,h=canvas.height
    ctx.setTransform(1,0,0,1,0,0)
    ctx.fillStyle='#0b0d11'
    ctx.fillRect(0,0,w,h)

    const z=Math.round(this.zoom)
    const c=project(centre.lat,centre.lon,z)
    const size=TILE*dpr
    // Pixel position of a lat/lon within the canvas.
    const toScreen=(lat,lon)=>{
      const q=project(lat,lon,z)
      return [w/2+(q.x-c.x)*size, h/2+(q.y-c.y)*size]
    }

    const cols=Math.ceil(w/size)+2, rows=Math.ceil(h/size)+2
    const x0=Math.floor(c.x-cols/2), y0=Math.floor(c.y-rows/2)
    const n=2**z
    for(let ty=y0;ty<y0+rows;ty++){
      if(ty<0||ty>=n)continue
      for(let tx=x0;tx<x0+cols;tx++){
        const wrapped=((tx%n)+n)%n
        const img=this.#tile(z,wrapped,ty)
        const sx=w/2+(tx-c.x)*size, sy=h/2+(ty-c.y)*size
        if(img)ctx.drawImage(img,sx,sy,size,size)
        else{ctx.fillStyle='#14171d';ctx.fillRect(sx,sy,size,size)}
      }
    }

    // The route.
    const line=this.#routeLine()
    ctx.lineJoin=ctx.lineCap='round'
    ctx.strokeStyle='rgba(16,18,22,.75)'
    ctx.lineWidth=7*dpr
    this.#path(ctx,line,toScreen)
    ctx.strokeStyle='#f0b429'
    ctx.lineWidth=3.4*dpr
    this.#path(ctx,line,toScreen)

    // Stage markers.
    ctx.font=`${12*dpr}px system-ui,sans-serif`
    for(const section of sections){
      const q=roadPoint(section.start)
      const [lat,lon]=this.projector.inverse(q.x,q.z)
      const [sx,sy]=toScreen(lat,lon)
      if(sx<-40||sy<-40||sx>w+40||sy>h+40)continue
      ctx.fillStyle='#0b0d11'
      ctx.beginPath();ctx.arc(sx,sy,5*dpr,0,Math.PI*2);ctx.fill()
      ctx.fillStyle='#f4f4ed'
      ctx.beginPath();ctx.arc(sx,sy,3*dpr,0,Math.PI*2);ctx.fill()
      ctx.fillText(section.name,sx+9*dpr,sy+4*dpr)
    }

    // The car, pointing where it is pointing.
    if(this.carLatLon){
      const [sx,sy]=toScreen(this.carLatLon.lat,this.carLatLon.lon)
      ctx.save()
      ctx.translate(sx,sy)
      ctx.rotate(this.carHeading)
      ctx.fillStyle='#f4f4ed'
      ctx.strokeStyle='#0b0d11'
      ctx.lineWidth=2*dpr
      ctx.beginPath()
      ctx.moveTo(0,-10*dpr);ctx.lineTo(6.5*dpr,8*dpr);ctx.lineTo(0,4.5*dpr);ctx.lineTo(-6.5*dpr,8*dpr)
      ctx.closePath();ctx.fill();ctx.stroke()
      ctx.restore()
    }
  }

  #path(ctx,line,toScreen){
    ctx.beginPath()
    let started=false
    for(const [lat,lon] of line){
      const [sx,sy]=toScreen(lat,lon)
      if(started)ctx.lineTo(sx,sy)
      else{ctx.moveTo(sx,sy);started=true}
    }
    ctx.stroke()
  }

  #tile(z,x,y){
    const key=`${z}/${x}/${y}`
    const hit=this.tiles.get(key)
    if(hit)return hit.complete?hit:null
    if(this.pending.has(key)||this.pending.size>12)return null
    this.pending.add(key)
    const img=new Image()
    img.crossOrigin='anonymous'
    img.decoding='async'
    img.onload=()=>{this.pending.delete(key);this.tiles.set(key,img);this.#draw()}
    img.onerror=()=>{this.pending.delete(key)}
    img.src=TILE_URL(z,x,y)
    return null
  }
}
