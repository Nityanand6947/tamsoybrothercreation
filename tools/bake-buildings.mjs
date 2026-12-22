#!/usr/bin/env node
/**
 * Real buildings along the road, from OpenStreetMap footprints.
 *
 * Upstream's villages are modelled and placed at fixed arc lengths on the
 * road it invented, which is why they are switched off here. These are the
 * buildings that are actually beside the road being driven: footprint, how
 * many floors, and what the place is.
 *
 * Baked offline for the same reason everything else is -- Overpass is run by
 * volunteers and is not reliable enough to sit between a player and the game.
 *
 *   node tools/bake-buildings.mjs [--reach 140] [--limit 2200]
 */
import { writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { makeProjector } from './harvest/PathGeometry.js';
import { ROAD_LENGTH, ROAD_ORIGIN, ROAD_HEADING } from '../src/road-data.js';

const args = process.argv.slice(2);
const flag = (name, fallback) => {
  const i = args.indexOf('--' + name);
  return i < 0 ? fallback : Number(args[i + 1]);
};
const REACH_M = flag('reach', 140);
const LIMIT = flag('limit', 2200);
const PAD = 1600;

const ENDPOINTS = [
  'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
  'https://overpass-api.de/api/interpreter',
  'https://overpass.private.coffee/api/interpreter',
];

async function ask(query) {
  for (const endpoint of ENDPOINTS) {
    try {
      const headers = { 'Content-Type': 'application/x-www-form-urlencoded' };
      if (typeof navigator === 'undefined') headers['User-Agent'] = 'tamsoy/0.1';
      const response = await fetch(endpoint, {
        method: 'POST', headers, body: `data=${encodeURIComponent(query)}`,
        signal: AbortSignal.timeout(120000),
      });
      if (!response.ok) continue;
      const json = JSON.parse(await response.text());
      if (Array.isArray(json?.elements)) return json.elements;
    } catch { /* next mirror */ }
  }
  return null;
}

/** Road centreline in world coordinates, rebuilt the way route.js does. */
function centreline() {
  const x = new Float64Array(ROAD_LENGTH + 1);
  const z = new Float64Array(ROAD_LENGTH + 1);
  for (let d = 1; d <= ROAD_LENGTH; d++) {
    const theta = (ROAD_HEADING[d - 1 + PAD] + ROAD_HEADING[d + PAD]) * 0.5;
    x[d] = x[d - 1] + Math.sin(theta);
    z[d] = z[d - 1] - Math.cos(theta);
  }
  return { x, z };
}

function nearest(x, z, px, pz) {
  let best = -1, bestD2 = Infinity;
  for (let i = 0; i < x.length; i += 25) {
    const d2 = (x[i] - px) ** 2 + (z[i] - pz) ** 2;
    if (d2 < bestD2) { bestD2 = d2; best = i; }
  }
  for (let i = Math.max(0, best - 25); i <= Math.min(x.length - 1, best + 25); i++) {
    const d2 = (x[i] - px) ** 2 + (z[i] - pz) ** 2;
    if (d2 < bestD2) { bestD2 = d2; best = i; }
  }
  return { distance: best, away: Math.sqrt(bestD2) };
}

/** Metres per floor where OSM gives levels but not a height. */
const FLOOR_M = 3.1;

function heightOf(tags) {
  const explicit = parseFloat(tags.height ?? tags['building:height']);
  if (Number.isFinite(explicit) && explicit > 1) return Math.min(explicit, 60);
  const levels = parseFloat(tags['building:levels']);
  if (Number.isFinite(levels) && levels > 0) return Math.min(levels * FLOOR_M, 60);
  // Most Indian roadside building stock is one or two storeys. Guessing high
  // would put towers along a ghat road, which is worse than guessing low.
  return tags.shop || tags.amenity ? 4.2 : 3.6;
}

/** What it is, for colouring and for the sign later. */
function kindOf(tags) {
  if (tags.shop) return 'shop';
  if (tags.amenity === 'restaurant' || tags.amenity === 'cafe'
    || tags.amenity === 'fuel' || tags.amenity === 'hotel') return 'shop';
  if (tags.amenity || tags.tourism) return 'civic';
  if (tags.building === 'house' || tags.building === 'residential'
    || tags.building === 'hut' || tags.building === 'yes') return 'house';
  if (tags.building === 'industrial' || tags.building === 'warehouse') return 'shed';
  return 'house';
}

async function main() {
  const project = makeProjector(ROAD_ORIGIN.lat, ROAD_ORIGIN.lon);
  const { x, z } = centreline();
  console.log(`Road is ${(ROAD_LENGTH / 1000).toFixed(2)} km; searching ${REACH_M} m either side`);

  // Bounding box of the road, in tiles, so no single query is huge.
  let minLat = 90, maxLat = -90, minLon = 180, maxLon = -180;
  for (let d = 0; d <= ROAD_LENGTH; d += 200) {
    const [lat, lon] = project.inverse(x[d], z[d]);
    minLat = Math.min(minLat, lat); maxLat = Math.max(maxLat, lat);
    minLon = Math.min(minLon, lon); maxLon = Math.max(maxLon, lon);
  }
  const margin = 0.004;
  const tiles = [];
  // Eight bands, not four. One band came back at the 4,000 element cap,
  // which means it was truncated and the buildings past it silently lost.
  const rows = 8;
  for (let i = 0; i < rows; i++) {
    tiles.push([
      minLat + ((maxLat - minLat) * i) / rows - margin, minLon - margin,
      minLat + ((maxLat - minLat) * (i + 1)) / rows + margin, maxLon + margin,
    ]);
  }

  const ways = [];
  let answered = false;
  /**
   * Ask for one box, splitting it when the answer comes back at the cap.
   *
   * A truncated answer is worse than a failed one: it looks like success and
   * silently drops every building past the limit. Lonavala filled a whole
   * band on its own.
   */
  const fetchBox = async (box, depth = 0) => {
    const bbox = box.map((v) => v.toFixed(4)).join(',');
    const CAP = 3000;
    let found = null;
    for (let attempt = 1; attempt <= 3 && found === null; attempt++) {
      found = await ask(`[out:json][timeout:90];way["building"](${bbox});out geom ${CAP};`);
      if (found === null && attempt < 3) await new Promise((r) => setTimeout(r, attempt * 8000));
    }
    if (found === null) {
      if (depth < 2) {
        console.log(`  ${bbox} unanswered; splitting`);
        for (const half of split(box)) await fetchBox(half, depth + 1);
      } else {
        console.log(`  ${bbox} UNANSWERED -- buildings here are missing`);
        gaps.push(bbox);
      }
      return;
    }
    answered = true;
    if (found.length >= CAP && depth < 3) {
      console.log(`  ${bbox} came back at the cap; splitting`);
      for (const half of split(box)) await fetchBox(half, depth + 1);
      return;
    }
    ways.push(...found);
    console.log(`  ${String(found.length).padStart(5)} footprints in ${bbox}`);
  };

  const gaps = [];
  for (const tile of tiles) await fetchBox(tile);
  if (gaps.length) console.log(`\n  ${gaps.length} box(es) never answered; those stretches have no buildings`);

  if (!answered) {
    console.error('No endpoint answered. Nothing written.');
    process.exitCode = 1;
    return;
  }

  const kept = [];
  for (const way of ways) {
    if (!way.geometry || way.geometry.length < 4) continue;
    const ring = way.geometry.map((n) => project.forward(n.lat, n.lon));
    // Centroid decides whether it is close enough to be worth drawing.
    let cx = 0, cz = 0;
    for (const [px, pz] of ring) { cx += px; cz += pz; }
    cx /= ring.length; cz /= ring.length;
    const hit = nearest(x, z, cx, cz);
    if (hit.away > REACH_M) continue;

    // OSM closes a way by repeating the first node.
    const closed = ring.slice(0, -1);
    if (closed.length < 3 || closed.length > 64) continue;
    const area = Math.abs(shoelace(closed));
    if (area < 12 || area > 20000) continue;

    kept.push({
      ring: closed,
      height: heightOf(way.tags || {}),
      kind: kindOf(way.tags || {}),
      name: (way.tags?.name || '').slice(0, 40),
      distance: hit.distance,
      away: hit.away,
    });
  }

  kept.sort((a, b) => a.away - b.away);
  const final = kept.slice(0, LIMIT).sort((a, b) => a.distance - b.distance);
  const byKind = {};
  for (const b of final) byKind[b.kind] = (byKind[b.kind] || 0) + 1;
  console.log(`\n${ways.length} footprints fetched, ${kept.length} beside the road, ${final.length} kept`);
  console.log('  ' + Object.entries(byKind).map(([k, n]) => `${k} ${n}`).join(', '));
  console.log('  named: ' + final.filter((b) => b.name).length);

  const out = fileURLToPath(new URL('../src/building-data.js', import.meta.url));
  await writeFile(out, moduleText(final));
  console.log(`\nWrote src/building-data.js`);
}

/** Halve a box along its longer side. */
function split([south, west, north, east]) {
  if (north - south >= east - west) {
    const mid = (north + south) / 2;
    return [[south, west, mid, east], [mid, west, north, east]];
  }
  const mid = (east + west) / 2;
  return [[south, west, north, mid], [south, mid, north, east]];
}

function shoelace(ring) {
  let sum = 0;
  for (let i = 0; i < ring.length; i++) {
    const [ax, az] = ring[i];
    const [bx, bz] = ring[(i + 1) % ring.length];
    sum += ax * bz - bx * az;
  }
  return sum / 2;
}

function moduleText(buildings) {
  const points = [];
  const starts = [];
  const counts = [];
  const heights = [];
  const kinds = [];
  const KIND = { house: 0, shop: 1, civic: 2, shed: 3 };
  for (const b of buildings) {
    starts.push(points.length / 2);
    counts.push(b.ring.length);
    for (const [px, pz] of b.ring) { points.push(px, pz); }
    heights.push(b.height);
    kinds.push(KIND[b.kind] ?? 0);
  }
  const b64 = (TypedArray, values) => {
    const array = TypedArray.from(values);
    return Buffer.from(array.buffer, array.byteOffset, array.byteLength).toString('base64');
  };
  const named = buildings
    .map((b, i) => (b.name ? [i, b.name] : null))
    .filter(Boolean);

  return `// GENERATED by tools/bake-buildings.mjs -- do not edit.
//
// ${buildings.length} building footprints beside the road.
// Building outlines (c) OpenStreetMap contributors, ODbL.
const decode = (text, Type) => {
  const binary = atob(text)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
  return new Type(bytes.buffer)
}
/** Flat [x,z,x,z,...] for every ring, concatenated. */
export const BUILDING_POINTS = decode('${b64(Float32Array, points)}', Float32Array)
/** Index into BUILDING_POINTS (in POINTS, not floats) and how many. */
export const BUILDING_STARTS = decode('${b64(Uint32Array, starts)}', Uint32Array)
export const BUILDING_COUNTS = decode('${b64(Uint16Array, counts)}', Uint16Array)
export const BUILDING_HEIGHTS = decode('${b64(Float32Array, heights)}', Float32Array)
/** 0 house, 1 shop, 2 civic, 3 shed. */
export const BUILDING_KINDS = decode('${b64(Uint8Array, kinds)}', Uint8Array)
export const BUILDING_NAMES = ${JSON.stringify(Object.fromEntries(named))}
`;
}

main().catch((error) => {
  console.error('Building bake failed:', error.message);
  process.exitCode = 1;
});
