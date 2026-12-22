const DEG = Math.PI / 180;

/**
 * Where the sun is, right now, at this place on Earth. Immutable.
 *
 * Elevation and azimuth are the whole point of the project: they are what make
 * "dusk on the Stelvio" actually dusk on the Stelvio.
 */
export class SolarPosition {
  constructor({ elevationDeg, azimuthDeg, at }) {
    this.elevationDeg = elevationDeg;
    this.azimuthDeg = azimuthDeg;
    this.at = at;
    Object.freeze(this);
  }

  get isDaylight() {
    return this.elevationDeg > -0.833; // refraction-corrected horizon
  }

  /** Civil twilight through to a few degrees up -- the golden/blue window. */
  get isTwilight() {
    return this.elevationDeg > -6 && this.elevationDeg < 6;
  }

  /** 0 at the horizon, 1 overhead. Convenient for lighting blends. */
  get altitude01() {
    return Math.max(0, Math.sin(this.elevationDeg * DEG));
  }

  /**
   * Unit vector pointing from the scene origin toward the sun, in the same
   * frame the route uses: +x east, +y up, -z north.
   */
  toDirection() {
    const el = this.elevationDeg * DEG;
    const az = this.azimuthDeg * DEG;
    const horizontal = Math.cos(el);
    return {
      x: horizontal * Math.sin(az),
      y: Math.sin(el),
      z: -horizontal * Math.cos(az),
    };
  }
}
