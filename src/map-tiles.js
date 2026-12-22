/**
 * Shared OpenStreetMap raster tiles.
 *
 * Both maps want the same pictures: the full-screen one you open with M, and
 * the circle in the corner, which now shows the actual streets, water and
 * buildings around the car rather than contour lines drawn from the road's
 * own geometry. One cache serves both, so panning the big map warms the small
 * one and neither fetches a tile the other already holds.
 *
 * Tiles are fetched, never redrawn by us, so what the corner shows is what is
 * really there: the lanes off the ghat, the village the road runs through,
 * the reservoir on the left. Nothing here invents a town.
 */
const TILE_URL = (z, x, y) => `https://tile.openstreetmap.org/${z}/${x}/${y}.png`
export const TILE = 256

const images = new Map()
const pending = new Set()
const failed = new Set()

/** Web Mercator, in tile units: whole numbers are tile boundaries. */
export function project(lat, lon, zoom) {
  const n = 2 ** zoom
  const rad = lat * Math.PI / 180
  return {
    x: ((lon + 180) / 360) * n,
    y: ((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2) * n,
  }
}

/** Ground resolution in metres per pixel, which varies with latitude. */
export function metresPerPixel(lat, zoom) {
  return 156543.03392804097 * Math.cos(lat * Math.PI / 180) / 2 ** zoom
}

/**
 * A tile if it is already decoded, otherwise null and a request on its way.
 * `onReady` fires once a newly fetched tile is usable, so an animated map can
 * repaint; a map that redraws every frame can leave it out.
 */
export function tile(z, x, y, onReady) {
  const n = 2 ** z
  if (y < 0 || y >= n) return null
  const wrapped = ((x % n) + n) % n
  const key = `${z}/${wrapped}/${y}`

  // The tests drive the HUD in Node, where there is no Image constructor and
  // no network worth using. A map without tiles still draws its route and its
  // car; a module that throws takes the whole HUD down with it.
  if (typeof Image === 'undefined') return null

  const hit = images.get(key)
  if (hit) return hit.complete && hit.naturalWidth ? hit : null
  if (failed.has(key) || pending.has(key) || pending.size > 10) return null

  pending.add(key)
  const img = new Image()
  img.crossOrigin = 'anonymous'
  img.decoding = 'async'
  img.onload = () => { pending.delete(key); images.set(key, img); onReady?.() }
  img.onerror = () => { pending.delete(key); failed.add(key) }
  img.src = TILE_URL(z, wrapped, y)
  return null
}

/**
 * Paint tiles around a point into a context whose origin is that point and
 * whose units are metres, with north already rotated to wherever the caller
 * wants it. `radius` is how far out, in metres, needs covering.
 *
 * Draws the tiles one zoom level coarser underneath, so a corner that has not
 * loaded yet shows a blurred version of the right place instead of a hole.
 */
export function paintTiles(c, lat, lon, zoom, radius, onReady) {
  const z = Math.max(1, Math.min(19, Math.round(zoom)))
  const mpp = metresPerPixel(lat, z)
  const span = TILE * mpp              // how many metres a tile covers
  const here = project(lat, lon, z)
  const reach = Math.ceil(radius / span) + 1

  const ox = Math.floor(here.x), oy = Math.floor(here.y)
  let drew = 0
  for (let dy = -reach; dy <= reach; dy++) {
    for (let dx = -reach; dx <= reach; dx++) {
      const tx = ox + dx, ty = oy + dy
      const img = tile(z, tx, ty, onReady)
      if (!img) continue
      // The tile's north-west corner, in metres from the centre point.
      const west = (tx - here.x) * span
      const north = (ty - here.y) * span
      // A hair of overlap hides the seams that rounding leaves between tiles.
      c.drawImage(img, west, north, span * 1.004, span * 1.004)
      drew++
    }
  }
  return drew
}
