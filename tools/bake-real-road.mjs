#!/usr/bin/env node
/**
 * Turn a real road into the two tables src/route.js needs.
 *
 * Upstream invents its road: 18 hand-placed heading nodes, 55 elevation
 * control points and a seeded RNG for the rest. The seam is narrower than it
 * looks -- only HEADING and ALTITUDE are authored, sampled once per metre.
 * Position, curvature, grade and bank are all derived from those two inside
 * route.js, so substituting a real road means producing two arrays and
 * nothing else.
 *
 * Runs offline and writes src/road-data.js, for the same reason the rest of
 * the pipeline is offline: OSRM and the elevation bucket must not be in the
 * path of someone starting the game.
 *
 *   node tools/bake-real-road.mjs
 */
import { writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { makeProjector, resample } from './harvest/PathGeometry.js';
import { ElevationSampler } from './harvest/ElevationSampler.js';

/** Lonavala at the top, down the old highway through Bhor Ghat to the plain. */
const WAYPOINTS = [
  [73.4062, 18.7546], // Lonavala
  [73.3660, 18.7620], // Bhor Ghat, old highway
  [73.3434, 18.7857], // Khopoli
  [73.3233, 18.9107], // on toward Karjat and the Konkan
];

/**
 * How much of it to keep.
 *
 * Not a preference -- a hard ceiling from upstream's ridge mesh, which
 * indexes its vertices with a Uint16Array. The survey is one row every 10 m
 * from -1590 to LENGTH+1590, 24 columns wide, so rows * 24 must stay under
 * 65,535. Their 24 km road comes to 65,256: tuned to just fit. 24 km is
 * therefore the longest road this engine can carry without widening that
 * index to 32 bits.
 */
const MAX_LENGTH_M = 23920;

/** Matches route.js. Tables run from -PAD to LENGTH + PAD, one entry a metre. */
const PAD = 1600;
const STEP = 1;
/** Elevation is sampled coarsely and interpolated: the DEM is 30 m anyway. */
const ELEVATION_SPACING_M = 60;

async function osrm(waypoints) {
  const coords = waypoints.map((w) => w.join(',')).join(';');
  const url = `https://router.project-osrm.org/route/v1/driving/${coords}` +
    '?overview=full&geometries=geojson&continue_straight=true';
  const response = await fetch(url);
  const json = await response.json();
  if (json.code !== 'Ok' || !json.routes?.length) throw new Error(`OSRM: ${json.code}`);
  const route = json.routes[0];
  // OSRM gives [lon, lat]; everything downstream wants [lat, lon].
  return {
    points: route.geometry.coordinates.map(([lon, lat]) => [lat, lon]),
    distanceM: route.distance,
  };
}

/** Unwrapped heading, so differencing and averaging survive the +/-PI seam. */
function headingSeries(x, z) {
  const n = x.length;
  const out = new Float64Array(n);
  let previous = 0;
  for (let i = 0; i < n; i++) {
    const a = Math.max(0, i - 1);
    const b = Math.min(n - 1, i + 1);
    // route.js convention: heading measured from -Z toward +X.
    const raw = Math.atan2(x[b] - x[a], -(z[b] - z[a]));
    // Unwrap against the previous sample. route.js averages adjacent headings
    // to integrate position and differences them for curvature; both are
    // nonsense across a wrap, and a real road wraps constantly.
    let value = raw;
    if (i > 0) {
      let delta = raw - previous;
      while (delta > Math.PI) delta -= 2 * Math.PI;
      while (delta < -Math.PI) delta += 2 * Math.PI;
      value = previous + delta;
    }
    out[i] = value;
    previous = value;
  }
  return out;
}

async function main() {
  console.log('Routing ' + WAYPOINTS.length + ' waypoints through OSRM');
  const { points, distanceM } = await osrm(WAYPOINTS);
  console.log(`  ${(distanceM / 1000).toFixed(2)} km, ${points.length} OSM points`);

  const origin = { lat: points[0][0], lon: points[0][1] };
  const project = makeProjector(origin.lat, origin.lon);
  const planar = points.map(([lat, lon]) => project.forward(lat, lon));

  // One metre spacing, smoothed before the arc-length walk and relaxed so no
  // corner is tighter than a car can physically take.
  console.log('Resampling to 1 m');
  // resample returns { points, sourceIndex }, not a bare array.
  const shaped = resample(planar, STEP, 7, 9).points;
  const count = shaped.length;
  // Snap to a whole number of 80 m chunks. Several of their derived tables
  // step along the road at a fixed pitch and assert an exact row count --
  // crinale's ridge survey is every 10 m from -1590 to LENGTH+1590 -- so a
  // length that is not a round multiple produces a fractional table size and
  // the regeneration tools refuse to run. Upstream's 24000 divided cleanly;
  // 41793 does not. The few metres lost are at the far end of the run-out.
  const length = Math.min(
    Math.floor(((count - 1) * STEP) / 80) * 80,
    MAX_LENGTH_M,
  );
  console.log(`  ${count.toLocaleString()} samples, ${(length / 1000).toFixed(2)} km drivable`);

  const x = Float64Array.from(shaped, (p) => p[0]);
  const z = Float64Array.from(shaped, (p) => p[1]);
  const heading = headingSeries(x, z);

  console.log('Sampling elevation');
  const sampler = new ElevationSampler({ zoom: 13, cacheDir: '.cache/terrain' });
  const stride = Math.max(1, Math.round(ELEVATION_SPACING_M / STEP));
  const coarseIndex = [];
  const coarseCoords = [];
  for (let i = 0; i < count; i += stride) {
    coarseIndex.push(i);
    coarseCoords.push(project.inverse(x[i], z[i]));
  }
  if (coarseIndex.at(-1) !== count - 1) {
    coarseIndex.push(count - 1);
    coarseCoords.push(project.inverse(x[count - 1], z[count - 1]));
  }
  await sampler.warm(coarseCoords);
  const coarse = coarseCoords.map(([lat, lon]) => sampler.sample(lat, lon) ?? 0);
  console.log(`  ${coarse.length} DEM points, ${Math.min(...coarse).toFixed(0)}` +
    ` to ${Math.max(...coarse).toFixed(0)} m`);

  const altitude = new Float64Array(count);
  for (let k = 0; k < coarseIndex.length - 1; k++) {
    const from = coarseIndex[k];
    const to = coarseIndex[k + 1];
    for (let i = from; i <= to; i++) {
      const t = to === from ? 0 : (i - from) / (to - from);
      altitude[i] = coarse[k] + (coarse[k + 1] - coarse[k]) * t;
    }
  }
  smooth(altitude, 40);

  // Pad both ends. The run-up and run-out are straight continuations: the
  // road simply does not exist out there, and inventing bends in it would be
  // the one place this baker started making things up.
  const size = length + PAD * 2 + 10;
  const A = new Float32Array(size);
  const Y = new Float32Array(size);
  for (let i = 0; i < size; i++) {
    const d = i - PAD;
    const j = Math.min(Math.max(Math.round(d / STEP), 0), Math.min(length, count - 1));
    A[i] = heading[j];
    const last = Math.min(length, count - 1);
    if (d < 0) Y[i] = altitude[0] + (altitude[0] - altitude[Math.min(60, count - 1)]) * (d / 60);
    else if (d > length) Y[i] = altitude[last];
    else Y[i] = altitude[j];
  }

  const out = fileURLToPath(new URL('../src/road-data.js', import.meta.url));
  await writeFile(out, module_(A, Y, length, origin, distanceM));
  console.log(`\nWrote src/road-data.js  (${(size * 8 / 1024).toFixed(0)} kB of samples)`);
  console.log(`LENGTH is now ${length} m; update route.js sections if the stages moved.`);
}

/** Simple box smoothing, in place. The DEM is noisier than any real road. */
function smooth(series, radius) {
  const copy = Float64Array.from(series);
  for (let i = 0; i < series.length; i++) {
    let sum = 0;
    let n = 0;
    for (let k = -radius; k <= radius; k++) {
      const j = i + k;
      if (j < 0 || j >= copy.length) continue;
      sum += copy[j];
      n++;
    }
    series[i] = sum / n;
  }
}

function module_(A, Y, length, origin, distanceM) {
  const b64 = (array) => Buffer.from(array.buffer, array.byteOffset, array.byteLength).toString('base64');
  return `// GENERATED by tools/bake-real-road.mjs -- do not edit.
//
// A real road, sampled once per metre: Pawna lake down through Lonavala and
// Bhor Ghat to Khopoli. ${(distanceM / 1000).toFixed(2)} km as OSRM returned it,
// ${(length / 1000).toFixed(2)} km after resampling.
//
// Road geometry (c) OpenStreetMap contributors, ODbL. Routing by OSRM.
// Elevation from AWS Terrain Tiles (SRTM/NED).
//
// Base64 rather than a fetched binary because route.js builds its tables at
// module scope, synchronously, and 94 modules import it. A top-level await
// here would make every one of them async.
export const ROAD_LENGTH = ${length}
export const ROAD_ORIGIN = { lat: ${origin.lat}, lon: ${origin.lon} }
const decode = (text, Type) => {
  const binary = atob(text)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
  return new Type(bytes.buffer)
}
/** Unwrapped heading in radians, index = metre + PAD. */
export const ROAD_HEADING = decode('${b64(A)}', Float32Array)
/** Altitude in metres, same indexing. */
export const ROAD_ALTITUDE = decode('${b64(Y)}', Float32Array)
`;
}

main().catch((error) => {
  console.error('Road bake failed:', error.message);
  process.exitCode = 1;
});
