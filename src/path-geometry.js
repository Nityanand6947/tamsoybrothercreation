// Pure geometry. No I/O, no OSM vocabulary -- just turning a noisy polyline
// into something a car can be driven along at speed.

const R_EARTH = 6378137;
const DEG = Math.PI / 180;

/**
 * Local tangent-plane projection, accurate to centimetres over a route of this
 * size and far easier to reason about than UTM. World convention matches
 * three.js: +x east, +y up, -z north.
 */
export function makeProjector(lat0, lon0) {
  const mPerLat = R_EARTH * DEG;
  const mPerLon = R_EARTH * DEG * Math.cos(lat0 * DEG);
  return {
    lat0,
    lon0,
    forward: (lat, lon) => [(lon - lon0) * mPerLon, -(lat - lat0) * mPerLat],
    inverse: (x, z) => [lat0 - z / mPerLat, lon0 + x / mPerLon],
  };
}

export function haversine(aLat, aLon, bLat, bLon) {
  const dLat = (bLat - aLat) * DEG;
  const dLon = (bLon - aLon) * DEG;
  const s =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(aLat * DEG) * Math.cos(bLat * DEG) * Math.sin(dLon / 2) ** 2;
  return 2 * R_EARTH * Math.asin(Math.sqrt(s));
}

/**
 * Centripetal Catmull-Rom, chosen over the uniform form because OSM node
 * spacing is wildly irregular -- 200 m on a straight, 4 m inside a hairpin --
 * and uniform parameterisation produces cusps and self-intersections exactly
 * at the hairpins we care most about.
 */
function catmullRom(p0, p1, p2, p3, t, alpha = 0.5) {
  const next = (pa, pb, ti) => ti + Math.hypot(pb[0] - pa[0], pb[1] - pa[1]) ** alpha;
  const t0 = 0;
  const t1 = next(p0, p1, t0);
  const t2 = next(p1, p2, t1);
  const t3 = next(p2, p3, t2);
  if (t1 === t0 || t2 === t1 || t3 === t2) return [p1[0], p1[1]];

  const tt = t1 + (t2 - t1) * t;
  const lerp = (a, b, ta, tb) => {
    const w = (tb - tt) / (tb - ta);
    return [a[0] * w + b[0] * (1 - w), a[1] * w + b[1] * (1 - w)];
  };
  const a1 = lerp(p0, p1, t0, t1);
  const a2 = lerp(p1, p2, t1, t2);
  const a3 = lerp(p2, p3, t2, t3);
  const b1 = lerp(a1, a2, t0, t2);
  const b2 = lerp(a2, a3, t1, t3);
  return lerp(b1, b2, t1, t2);
}

/** Spline-interpolate between the original nodes at roughly 1 m spacing. */
function densify(points, target = 1) {
  const pad = [points[0], ...points, points[points.length - 1]];
  const dense = [];
  for (let i = 0; i < pad.length - 3; i++) {
    const a = pad[i + 1];
    const b = pad[i + 2];
    const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / target));
    for (let j = 0; j < n; j++) {
      dense.push(catmullRom(pad[i], pad[i + 1], pad[i + 2], pad[i + 3], j / n));
    }
  }
  dense.push(points[points.length - 1]);
  return dense;
}

/**
 * Resample to exactly uniform arc length. Uniform spacing is what lets the
 * runtime turn "where am I" into an index division instead of a search.
 *
 * Order matters: smoothing MOVES points, so it has to happen on the dense path
 * BEFORE the arc-length walk. Smoothing afterwards would leave samples that are
 * no longer `step` apart, quietly breaking every positional query downstream.
 *
 * @returns {{points: Array<[number,number]>, sourceIndex: number[]}}
 *          sourceIndex maps each output sample back to the nearest input node,
 *          so per-way tags (bridge, tunnel) can follow the geometry through.
 */
export function resample(points, step = 4, smoothSigmaM = 0, minRadiusM = 0) {
  if (points.length < 2) return { points: points.slice(), sourceIndex: [0] };

  let dense = densify(points);
  if (smoothSigmaM > 0) dense = smoothPath(dense, smoothSigmaM, 1);

  let walked = walkUniform(dense, step, nearestSourceMap(dense, points));

  if (minRadiusM > 0) {
    // Relax tight apexes at the SAMPLING scale, not the dense scale: a cusp
    // that is invisible at 1 m spacing can still be un-drivable once the car
    // is stepping along it 4 m at a time. Relaxing moves points, so walk the
    // result again to restore exactly uniform spacing.
    const relaxed = enforceMinRadius(walked.points, minRadiusM, step);
    walked = walkUniform(relaxed, step, walked.sourceIndex);
  }

  return walked;
}

/** Nearest original node for each dense sample, walked monotonically. */
function nearestSourceMap(dense, original) {
  const map = [];
  let cursor = 0;
  for (const p of dense) {
    while (
      cursor < original.length - 2 &&
      Math.hypot(p[0] - original[cursor + 1][0], p[1] - original[cursor + 1][1]) <
        Math.hypot(p[0] - original[cursor][0], p[1] - original[cursor][1])
    ) {
      cursor++;
    }
    map.push(cursor);
  }
  return map;
}

/** Walk a polyline, emitting a point every `step` metres of arc length. */
function walkUniform(path, step, sourceMap) {
  const out = [path[0]];
  const sourceIndex = [sourceMap?.[0] ?? 0];
  let travelled = 0;
  let target = step;

  for (let i = 1; i < path.length; i++) {
    const a = path[i - 1];
    const b = path[i];
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (d < 1e-12) continue;

    while (travelled + d >= target) {
      const t = (target - travelled) / d;
      out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]);
      sourceIndex.push(sourceMap?.[i] ?? sourceIndex[sourceIndex.length - 1]);
      target += step;
    }
    travelled += d;
  }

  return { points: out, sourceIndex };
}

/**
 * Gaussian smoothing along arc length. Sigma is in metres and kept deliberately
 * tight: a Stelvio hairpin has a ~12 m radius, so a wide kernel would quietly
 * delete the corners that are the entire reason for driving this road.
 */
export function smoothPath(points, sigmaM, stepM) {
  const sigma = sigmaM / stepM;
  if (sigma < 0.3) return points.slice();

  const half = Math.max(1, Math.ceil(sigma * 2.5));
  const weights = [];
  for (let i = -half; i <= half; i++) weights.push(Math.exp(-(i * i) / (2 * sigma * sigma)));
  const total = weights.reduce((a, b) => a + b, 0);

  return points.map((_, i) => {
    let x = 0;
    let z = 0;
    for (let k = -half; k <= half; k++) {
      const j = Math.min(points.length - 1, Math.max(0, i + k));
      const w = weights[k + half];
      x += points[j][0] * w;
      z += points[j][1] * w;
    }
    return [x / total, z / total];
  });
}

/**
 * 1-D Gaussian for the elevation profile.
 * `frozen[i]` marks samples that must pass through untouched and must not
 * contribute to their neighbours -- bridges and tunnels, whose heights are
 * engineered rather than terrain-derived.
 */
export function smoothSeries(values, sigmaM, stepM, frozen = null) {
  const sigma = sigmaM / stepM;
  if (sigma < 0.3) return values.slice();

  const half = Math.max(1, Math.ceil(sigma * 2.5));
  const weights = [];
  for (let i = -half; i <= half; i++) weights.push(Math.exp(-(i * i) / (2 * sigma * sigma)));

  return values.map((v, i) => {
    if (frozen?.[i]) return v;
    let acc = 0;
    let sum = 0;
    for (let k = -half; k <= half; k++) {
      const j = i + k;
      if (j < 0 || j >= values.length) continue;
      if (frozen?.[j]) continue;
      acc += values[j] * weights[k + half];
      sum += weights[k + half];
    }
    return sum > 1e-9 ? acc / sum : v;
  });
}

/**
 * Relax any apex tighter than a car can physically steer.
 *
 * A Stelvio hairpin genuinely turns ~176 degrees in 20 m, so a global smooth
 * would destroy the road. Instead this touches ONLY the samples that violate
 * the floor, nudging each toward the midpoint of its neighbours until the
 * corner is drivable. Everything else passes through untouched.
 *
 * @param {number} minRadiusM Should sit just above the car's turning circle
 *                            (wheelbase / tan(maxSteer)).
 */
export function enforceMinRadius(points, minRadiusM, stepM = 4, iterations = 600) {
  const n = points.length;
  if (n < 3 || minRadiusM <= 0) return points.map((p) => [p[0], p[1]]);

  const maxCurvature = 1 / minRadiusM;
  const strength = 0.18;

  // Double-buffered Jacobi iteration: every sample reads the previous
  // generation and writes the next. This matches native/src/PathGeometry.cpp
  // line for line, which is what makes the two kernels substitutable -- an
  // in-place Gauss-Seidel sweep gives a subtly different answer because a
  // sample's result depends on whether its neighbour moved first, and that
  // order is exactly what differs once the C++ version splits across threads.
  let current = points.map((p) => [p[0], p[1]]);
  let next = points.map((p) => [p[0], p[1]]);

  for (let pass = 0; pass < iterations; pass++) {
    let moved = 0;

    for (let i = 0; i < n; i++) {
      next[i][0] = current[i][0];
      next[i][1] = current[i][1];
      if (i === 0 || i + 1 >= n) continue;

      // A sample moves if it, or either neighbour, is too tight -- relaxing
      // only the apex just migrates the cusp one sample along.
      let weight = 0;
      for (let offset = -1; offset <= 1; offset++) {
        const j = i + offset;
        if (j <= 0 || j + 1 >= n) continue;
        const k = curvatureAt(current[j - 1], current[j], current[j + 1]);
        if (Math.abs(k) > maxCurvature) {
          weight = Math.max(weight, offset === 0 ? 1 : 0.4);
        }
      }
      if (weight === 0) continue;

      const midX = (current[i - 1][0] + current[i + 1][0]) / 2;
      const midZ = (current[i - 1][1] + current[i + 1][1]) / 2;
      const dx = (midX - current[i][0]) * strength * weight;
      const dz = (midZ - current[i][1]) * strength * weight;

      next[i][0] += dx;
      next[i][1] += dz;
      moved = Math.max(moved, Math.hypot(dx, dz));
    }

    const swap = current;
    current = next;
    next = swap;

    if (moved < 1e-4) break;
  }
  return current;
}

/** Signed curvature of one triple. Shared by the curvature pass and relaxer. */
function curvatureAt(a, b, c) {
  const cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
  const denom =
    Math.hypot(b[0] - a[0], b[1] - a[1]) *
    Math.hypot(c[0] - b[0], c[1] - b[1]) *
    Math.hypot(c[0] - a[0], c[1] - a[1]);
  return denom < 1e-9 ? 0 : (4 * cross) / denom;
}

/** Signed curvature (1/m) from the circumcircle of three consecutive samples. */
export function curvature(points) {
  return points.map((_, i) => {
    if (i === 0 || i === points.length - 1) return 0;
    const [ax, az] = points[i - 1];
    const [bx, bz] = points[i];
    const [cx, cz] = points[i + 1];
    const cross = (bx - ax) * (cz - bz) - (bz - az) * (cx - bx);
    const denom =
      Math.hypot(bx - ax, bz - az) *
      Math.hypot(cx - bx, cz - bz) *
      Math.hypot(cx - ax, cz - az);
    return denom < 1e-9 ? 0 : (4 * cross) / denom;
  });
}

/**
 * Clamp |dy/ds|. A 30 m DEM sampled along a road that cuts across a contour
 * will happily produce a 40% wall; real mountain passes are engineered to stay
 * under about 12%. Run both directions repeatedly so one spike cannot drag a
 * whole span with it.
 */
export function clampGradient(elevation, stepM, maxGrade = 0.13) {
  const out = elevation.slice();
  const limit = maxGrade * stepM;

  for (let pass = 0; pass < 6; pass++) {
    for (let i = 1; i < out.length; i++) {
      const d = out[i] - out[i - 1];
      if (d > limit) out[i] = out[i - 1] + limit;
      else if (d < -limit) out[i] = out[i - 1] - limit;
    }
    for (let i = out.length - 2; i >= 0; i--) {
      const d = out[i] - out[i + 1];
      if (d > limit) out[i] = out[i + 1] + limit;
      else if (d < -limit) out[i] = out[i + 1] - limit;
    }
  }
  return out;
}

/** Signed area of a closed ring of [x, z] points. */
export function shoelace(ring) {
  let sum = 0;
  for (let i = 0; i < ring.length; i++) {
    const [ax, az] = ring[i];
    const [bx, bz] = ring[(i + 1) % ring.length];
    sum += ax * bz - bx * az;
  }
  return sum / 2;
}

/**
 * Nearest point on a polyline of [x, z], for deciding whether a building is
 * close enough to the road to be worth drawing and where along it it sits.
 *
 * A coarse pass every 25 points then a fine sweep around the winner: a
 * 100 km road is 100,000 points and a town is thousands of buildings, so the
 * straightforward search is tens of billions of comparisons.
 */
export function nearestOnPath(path, px, pz) {
  const STRIDE = 25;
  let best = 0, bestSq = Infinity;
  for (let i = 0; i < path.length; i += STRIDE) {
    const dx = path[i][0] - px, dz = path[i][1] - pz;
    const sq = dx * dx + dz * dz;
    if (sq < bestSq) { bestSq = sq; best = i; }
  }
  const lo = Math.max(0, best - STRIDE), hi = Math.min(path.length - 1, best + STRIDE);
  for (let i = lo; i <= hi; i++) {
    const dx = path[i][0] - px, dz = path[i][1] - pz;
    const sq = dx * dx + dz * dz;
    if (sq < bestSq) { bestSq = sq; best = i; }
  }
  return { index: best, distance: best, away: Math.sqrt(bestSq) };
}
