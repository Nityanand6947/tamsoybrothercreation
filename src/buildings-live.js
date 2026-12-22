/**
 * Buildings for whatever road you chose, fetched in the browser.
 *
 * The shipped road has a baked table in building-data.js. Every other road is
 * surveyed when you pick it, and its buildings are surveyed with it, from the
 * same OpenStreetMap data the map in the corner is drawn from. So a drive
 * through a town in Kansas gets that town's buildings, at their real
 * footprints and, where OSM records it, their real heights.
 *
 * Nothing here draws a building that is not in the data. Where a mirror does
 * not answer, that stretch gets none, and the count reported at the end is
 * what was really found -- not what ought to be there.
 */
import { shoelace, nearestOnPath } from './path-geometry.js'

const ENDPOINTS = [
  'https://overpass-api.de/api/interpreter',
  'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
  'https://overpass.private.coffee/api/interpreter',
]
const REACH_M = 140      // how far either side of the road is worth drawing
const LIMIT = 2600       // the most we will hold for one road
const CAP = 3000         // Overpass element cap we ask for, and watch for
const FLOOR_M = 3.1

async function ask(query, signal) {
  for (const endpoint of ENDPOINTS) {
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: `data=${encodeURIComponent(query)}`,
        signal: signal ?? AbortSignal.timeout(90000),
      })
      if (!response.ok) continue
      const json = JSON.parse(await response.text())
      if (Array.isArray(json?.elements)) return json.elements
    } catch { /* next mirror */ }
  }
  return null
}

function heightOf(tags) {
  const explicit = parseFloat(tags.height ?? tags['building:height'])
  if (Number.isFinite(explicit) && explicit > 1) return Math.min(explicit, 60)
  const levels = parseFloat(tags['building:levels'])
  if (Number.isFinite(levels) && levels > 0) return Math.min(levels * FLOOR_M, 60)
  // Guessing low is the safer error: a wrong tower is more obviously wrong
  // than a wrong bungalow.
  return tags.shop || tags.amenity ? 4.2 : 3.6
}

const KINDS = { house: 0, shop: 1, civic: 2, shed: 3 }
function kindOf(tags) {
  if (tags.shop) return 'shop'
  if (['restaurant', 'cafe', 'fuel', 'hotel', 'bar', 'pharmacy'].includes(tags.amenity)) return 'shop'
  if (tags.amenity || tags.tourism) return 'civic'
  if (tags.building === 'industrial' || tags.building === 'warehouse') return 'shed'
  return 'house'
}

/** Halve a box along its longer side. */
function split([south, west, north, east]) {
  if (north - south >= east - west) {
    const mid = (north + south) / 2
    return [[south, west, mid, east], [mid, west, north, east]]
  }
  const mid = (east + west) / 2
  return [[south, west, north, mid], [south, mid, north, east]]
}

/**
 * Survey the buildings along a road.
 *
 * `project` and `centre` are the ones the road itself was built from, so the
 * footprints land in the same coordinates as the carriageway.
 */
export async function surveyBuildings(project, centre, onProgress = () => {}) {
  // The centreline arrives at whatever spacing the caller had to hand, so
  // measure it rather than assume: the bake passed one point per metre, the
  // post-boot survey passes one every twenty.
  let lengthM = 0
  for (let i = 1; i < centre.length; i++) {
    lengthM += Math.hypot(centre[i][0] - centre[i - 1][0], centre[i][1] - centre[i - 1][1])
  }
  const stride = Math.max(1, Math.floor(centre.length / 500))

  let minLat = 90, maxLat = -90, minLon = 180, maxLon = -180
  for (let i = 0; i < centre.length; i += stride) {
    const [lat, lon] = project.inverse(centre[i][0], centre[i][1])
    if (!Number.isFinite(lat)) continue
    minLat = Math.min(minLat, lat); maxLat = Math.max(maxLat, lat)
    minLon = Math.min(minLon, lon); maxLon = Math.max(maxLon, lon)
  }
  if (minLat > maxLat) return null

  // Bands across the route, so no single query is enormous. A long road gets
  // more of them: one band coming back at the cap means silent losses.
  const margin = 0.004
  const rows = Math.max(4, Math.min(16, Math.round(lengthM / 7000) + 3))
  const boxes = []
  for (let i = 0; i < rows; i++) {
    boxes.push([
      minLat + ((maxLat - minLat) * i) / rows - margin, minLon - margin,
      minLat + ((maxLat - minLat) * (i + 1)) / rows + margin, maxLon + margin,
    ])
  }

  const ways = []
  let answered = false, gaps = 0, done = 0

  const fetchBox = async (box, depth = 0) => {
    const bbox = box.map((v) => v.toFixed(4)).join(',')
    let found = null
    for (let attempt = 1; attempt <= 2 && found === null; attempt++) {
      found = await ask(`[out:json][timeout:60];way["building"](${bbox});out geom ${CAP};`)
      if (found === null && attempt < 2) await new Promise((r) => setTimeout(r, 4000))
    }
    if (found === null) {
      // A box that never answers is a gap, and is reported as one. Splitting
      // sometimes gets an answer where the whole band times out.
      if (depth < 2) { for (const half of split(box)) await fetchBox(half, depth + 1) }
      else gaps++
      return
    }
    answered = true
    // A truncated answer is worse than a failure: it looks like success and
    // drops everything past the cap without saying so.
    if (found.length >= CAP && depth < 3) {
      for (const half of split(box)) await fetchBox(half, depth + 1)
      return
    }
    ways.push(...found)
  }

  for (const box of boxes) {
    await fetchBox(box)
    done++
    onProgress(done / boxes.length)
  }
  if (!answered) return null

  const kept = []
  for (const way of ways) {
    if (!way.geometry || way.geometry.length < 4) continue
    const ring = way.geometry.map((n) => project.forward(n.lat, n.lon))
    let cx = 0, cz = 0
    for (const [px, pz] of ring) { cx += px; cz += pz }
    cx /= ring.length; cz /= ring.length
    const hit = nearestOnPath(centre, cx, cz)
    if (hit.away > REACH_M) continue

    const closed = ring.slice(0, -1)          // OSM repeats the first node
    if (closed.length < 3 || closed.length > 64) continue
    const area = Math.abs(shoelace(closed))
    if (area < 12 || area > 20000) continue

    const tags = way.tags || {}
    kept.push({
      ring: closed,
      height: heightOf(tags),
      kind: kindOf(tags),
      name: (tags.name || '').slice(0, 40),
      distance: hit.distance,
      away: hit.away,
    })
  }

  // Nearest the road first when trimming, then back into road order.
  kept.sort((a, b) => a.away - b.away)
  const final = kept.slice(0, LIMIT).sort((a, b) => a.distance - b.distance)
  return pack(final, ways.length, gaps)
}

/** Flat typed arrays, in the same shape building-data.js ships. */
function pack(list, fetched, gaps) {
  const total = list.reduce((n, b) => n + b.ring.length, 0)
  const points = new Float32Array(total * 2)
  const starts = new Uint32Array(list.length)
  const counts = new Uint16Array(list.length)
  const heights = new Float32Array(list.length)
  const kinds = new Uint8Array(list.length)
  const names = {}
  let p = 0
  list.forEach((b, i) => {
    starts[i] = p
    counts[i] = b.ring.length
    heights[i] = b.height
    kinds[i] = KINDS[b.kind] ?? 0
    if (b.name) names[i] = b.name
    for (const [x, z] of b.ring) { points[p * 2] = x; points[p * 2 + 1] = z; p++ }
  })
  return { points, starts, counts, heights, kinds, names, count: list.length, fetched, gaps }
}

const KEY = 'tamsoy.buildings.v1'

/** Base64 in 32k chunks: spreading a big array as call arguments overflows. */
function encode(view) {
  const bytes = new Uint8Array(view.buffer, view.byteOffset, view.byteLength)
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000))
  }
  return btoa(binary)
}
function decode(text, Type) {
  const binary = atob(text)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
  return new Type(bytes.buffer)
}

export function saveBuildings(data) {
  try {
    globalThis.sessionStorage.setItem(KEY, JSON.stringify({
      count: data.count, gaps: data.gaps, names: data.names,
      points: encode(data.points), starts: encode(data.starts),
      counts: encode(data.counts), heights: encode(data.heights),
      kinds: encode(data.kinds),
    }))
    return true
  } catch (error) {
    // Quota, on a long road through a city. The road still works; it simply
    // has no buildings, which is better than half a town.
    console.warn('Could not store the buildings:', error)
    clearBuildings()
    return false
  }
}

export function clearBuildings() {
  try { globalThis.sessionStorage.removeItem(KEY) } catch { /* nothing to clear */ }
}

export function loadBuildings() {
  try {
    const raw = globalThis.sessionStorage?.getItem(KEY)
    if (!raw) return null
    const saved = JSON.parse(raw)
    const starts = decode(saved.starts, Uint32Array)
    const counts = decode(saved.counts, Uint16Array)
    const heights = decode(saved.heights, Float32Array)
    const kinds = decode(saved.kinds, Uint8Array)
    const points = decode(saved.points, Float32Array)
    if (starts.length !== counts.length || starts.length !== heights.length) return null
    return { points, starts, counts, heights, kinds, names: saved.names || {} }
  } catch {
    return null
  }
}

/**
 * Survey the road that is loaded right now.
 *
 * This used to run inside the bake, which meant several minutes of Overpass
 * queries between choosing a road and driving it. The road does not need the
 * buildings to exist, so it no longer waits for them: the drive starts, the
 * survey runs behind it, and the buildings appear when they arrive. A result
 * is kept for the session, so coming back to the same road is instant.
 */
export async function surveyCurrentRoad(onProgress) {
  const already = loadBuildings()
  if (already) return already

  const [{ makeProjector }, route, source] = await Promise.all([
    import('./path-geometry.js'), import('./route.js'), import('./road-source.js'),
  ])
  const origin = source.ROAD_ORIGIN
  if (!origin) return null
  const project = makeProjector(origin.lat, origin.lon)

  // The centreline as the game draws it, every 20 m. Far enough apart to keep
  // the nearest-point search cheap, close enough that 140 m either side means
  // what it says.
  const centre = []
  for (let d = 0; d <= route.LENGTH; d += 20) {
    const p = route.roadPoint(d)
    centre.push([p.x, p.z])
  }

  const found = await surveyBuildings(project, centre, onProgress)
  if (found && found.count) saveBuildings(found)
  return found
}
