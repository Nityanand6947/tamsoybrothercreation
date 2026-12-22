import * as built from './road-data.js'

/**
 * Which road the game is driving.
 *
 * road-data.js is the one baked offline and shipped with the build. This
 * layer lets a road built in the BROWSER take its place, so a player can
 * drive somewhere the author never baked.
 *
 * It has to be synchronous. route.js fills seven arc-length tables at module
 * scope and ninety-odd modules import it, so there is nowhere to await. That
 * rules out IndexedDB and leaves sessionStorage, which is synchronous, scoped
 * to the tab, and survives the reload that swapping roads requires -- the
 * renderer builds the world once at startup, so a new road means a new page,
 * not a live swap.
 */
const KEY = 'tamsoy.road.v2'

function decodeFloats(text){
  const binary=atob(text)
  const bytes=new Uint8Array(binary.length)
  for(let i=0;i<binary.length;i++)bytes[i]=binary.charCodeAt(i)
  return new Float32Array(bytes.buffer)
}

function encodeFloats(array){
  const bytes=new Uint8Array(array.buffer,array.byteOffset,array.byteLength)
  let binary=''
  // In chunks: String.fromCharCode on a 250 kB array overflows the stack.
  for(let i=0;i<bytes.length;i+=0x8000){
    binary+=String.fromCharCode.apply(null,bytes.subarray(i,i+0x8000))
  }
  return btoa(binary)
}

function restore(){
  try{
    const raw=globalThis.sessionStorage?.getItem(KEY)
    if(!raw)return null
    const saved=JSON.parse(raw)
    const heading=decodeFloats(saved.heading)
    const altitude=decodeFloats(saved.altitude)
    // The tables must be exactly as long as route.js expects, or every
    // lookup past the end reads zeros and the road folds flat.
    if(heading.length!==saved.length+3210||altitude.length!==heading.length)return null
    return {
      runtime:true,
      name:saved.name||'Your road',
      length:saved.length,
      origin:saved.origin,
      heading,altitude,
      tunnels:saved.tunnels||[],
      bridges:saved.bridges||[],
      sections:saved.sections||null,
    }
  }catch{
    return null
  }
}

/** Store a browser-baked road and report whether it took. */
export function saveRoad({name,length,origin,heading,altitude,tunnels=[],bridges=[],sections=null}){
  try{
    globalThis.sessionStorage.setItem(KEY,JSON.stringify({
      name,length,origin,tunnels,bridges,sections,
      heading:encodeFloats(heading),altitude:encodeFloats(altitude),
    }))
    return true
  }catch(error){
    // Quota, most likely: a very long road at four bytes a metre twice over.
    console.warn('Could not store the road:',error)
    return false
  }
}

export function clearRoad(){
  try{globalThis.sessionStorage.removeItem(KEY)}catch{}
}

const active=restore()||{
  runtime:false,
  name:'Bhor Sandhya',
  length:built.ROAD_LENGTH,
  origin:built.ROAD_ORIGIN,
  heading:built.ROAD_HEADING,
  altitude:built.ROAD_ALTITUDE,
  tunnels:built.ROAD_TUNNELS,
  bridges:built.ROAD_BRIDGES,
  sections:null,
}

export const ROAD_RUNTIME=active.runtime
export const ROAD_NAME=active.name
export const ROAD_LENGTH=active.length
export const ROAD_ORIGIN=active.origin
export const ROAD_HEADING=active.heading
export const ROAD_ALTITUDE=active.altitude
export const ROAD_TUNNELS=active.tunnels
export const ROAD_BRIDGES=active.bridges
export const ROAD_SECTIONS=active.sections
