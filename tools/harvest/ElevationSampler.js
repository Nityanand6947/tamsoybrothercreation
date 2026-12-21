import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { PNG } from 'pngjs';

const TILE = 256;
const DEG = Math.PI / 180;

/**
 * Elevation from AWS Terrain Tiles (the "terrarium" PNG encoding).
 *
 * Public S3, no account, no key, no rate limit -- which is why this is the
 * sampler rather than a hosted elevation API that would throttle a bake.
 * Underlying data is SRTM/NED, so roughly 30 m horizontal and a few metres
 * vertical. That accuracy is the single biggest quality constraint in the
 * whole pipeline, and ElevationCorrector exists to cope with it.
 */
export class ElevationSampler {
  #zoom;
  #cacheDir;
  #tiles = new Map();
  #baseUrl;
  stats = { fetched: 0, cached: 0, missing: 0 };

  constructor({ zoom = 13, cacheDir = '.cache/terrain', baseUrl = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium' } = {}) {
    this.#zoom = zoom;
    this.#cacheDir = cacheDir;
    this.#baseUrl = baseUrl;
  }

  get metresPerPixel() {
    return 156543.03392 / 2 ** this.#zoom;
  }

  /** Pre-fetch every tile the coordinates touch, in parallel. */
  async warm(coordinates) {
    const needed = new Set();
    for (const [lat, lon] of coordinates) {
      const { tx, ty } = this.#tileOf(lat, lon);
      // Include neighbours so bilinear sampling never falls off an edge.
      for (let dx = -1; dx <= 1; dx++) {
        for (let dy = -1; dy <= 1; dy++) needed.add(`${tx + dx}/${ty + dy}`);
      }
    }

    await mkdir(this.#cacheDir, { recursive: true });
    const keys = [...needed];
    const CONCURRENCY = 8;

    for (let i = 0; i < keys.length; i += CONCURRENCY) {
      await Promise.all(keys.slice(i, i + CONCURRENCY).map((k) => this.#loadTile(k)));
    }
    return keys.length;
  }

  /** Bilinearly interpolated elevation in metres, or null outside coverage. */
  sample(lat, lon) {
    const n = 2 ** this.#zoom;
    const px = ((lon + 180) / 360) * n * TILE;
    const latRad = lat * DEG;
    const py =
      ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n * TILE;

    const x0 = Math.floor(px - 0.5);
    const y0 = Math.floor(py - 0.5);
    const fx = px - 0.5 - x0;
    const fy = py - 0.5 - y0;

    const h00 = this.#pixel(x0, y0);
    const h10 = this.#pixel(x0 + 1, y0);
    const h01 = this.#pixel(x0, y0 + 1);
    const h11 = this.#pixel(x0 + 1, y0 + 1);
    if (h00 === null || h10 === null || h01 === null || h11 === null) {
      this.stats.missing++;
      return h00 ?? h10 ?? h01 ?? h11;
    }

    return (
      h00 * (1 - fx) * (1 - fy) +
      h10 * fx * (1 - fy) +
      h01 * (1 - fx) * fy +
      h11 * fx * fy
    );
  }

  /** Decode one global pixel coordinate. */
  #pixel(gx, gy) {
    const tx = Math.floor(gx / TILE);
    const ty = Math.floor(gy / TILE);
    const tile = this.#tiles.get(`${tx}/${ty}`);
    if (!tile) return null;

    const lx = ((gx % TILE) + TILE) % TILE;
    const ly = ((gy % TILE) + TILE) % TILE;
    const i = (ly * TILE + lx) * 4;
    const r = tile[i];
    const g = tile[i + 1];
    const b = tile[i + 2];
    return r * 256 + g + b / 256 - 32768;
  }

  #tileOf(lat, lon) {
    const n = 2 ** this.#zoom;
    const latRad = lat * DEG;
    return {
      tx: Math.floor(((lon + 180) / 360) * n),
      ty: Math.floor(
        ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n,
      ),
    };
  }

  async #loadTile(key) {
    if (this.#tiles.has(key)) return;

    const file = join(this.#cacheDir, `${this.#zoom}-${key.replace('/', '-')}.png`);
    let buffer;

    if (existsSync(file)) {
      buffer = await readFile(file);
      this.stats.cached++;
    } else {
      const response = await fetch(`${this.#baseUrl}/${this.#zoom}/${key}.png`);
      if (!response.ok) {
        this.#tiles.set(key, null);
        return;
      }
      buffer = Buffer.from(await response.arrayBuffer());
      await writeFile(file, buffer);
      this.stats.fetched++;
    }

    try {
      this.#tiles.set(key, PNG.sync.read(buffer).data);
    } catch {
      this.#tiles.set(key, null);
    }
  }
}
