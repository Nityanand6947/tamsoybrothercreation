import { SolarPosition } from './solar-position.js';
const DEG = Math.PI / 180;
const RAD = 180 / Math.PI;

const sin = (deg) => Math.sin(deg * DEG);
const cos = (deg) => Math.cos(deg * DEG);

/**
 * NOAA solar position algorithm.
 *
 * No API, no key, no rate limit -- the sun's position is a pure function of
 * UTC instant and coordinate, so there is nothing to fetch. Accurate to well
 * under a degree, which is far beyond what the lighting needs.
 */
export class SolarCalculator {
  /**
   * @param {Date} date  Any instant; only its UTC value is used.
   * @param {number} lat Degrees north.
   * @param {number} lon Degrees east.
   */
  positionAt(date, lat, lon) {
    const jd = SolarCalculator.#julianDay(date);
    const t = (jd - 2451545) / 36525; // Julian centuries since J2000.0

    // Geometric mean longitude and anomaly of the Sun.
    const l0 = mod360(280.46646 + t * (36000.76983 + t * 0.0003032));
    const m = 357.52911 + t * (35999.05029 - 0.0001537 * t);
    const e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);

    // Equation of centre -> true longitude.
    const c =
      sin(m) * (1.914602 - t * (0.004817 + 0.000014 * t)) +
      sin(2 * m) * (0.019993 - 0.000101 * t) +
      sin(3 * m) * 0.000289;
    const trueLong = l0 + c;

    // Apparent longitude, corrected for nutation and aberration.
    const omega = 125.04 - 1934.136 * t;
    const lambda = trueLong - 0.00569 - 0.00478 * sin(omega);

    // Obliquity of the ecliptic.
    const seconds = 21.448 - t * (46.815 + t * (0.00059 - t * 0.001813));
    const eps0 = 23 + (26 + seconds / 60) / 60;
    const eps = eps0 + 0.00256 * cos(omega);

    const declination = Math.asin(sin(eps) * sin(lambda)) * RAD;

    // Equation of time, in minutes.
    const y = Math.tan((eps / 2) * DEG) ** 2;
    const eqTime =
      4 *
      RAD *
      (y * Math.sin(2 * l0 * DEG) -
        2 * e * Math.sin(m * DEG) +
        4 * e * y * Math.sin(m * DEG) * Math.cos(2 * l0 * DEG) -
        0.5 * y * y * Math.sin(4 * l0 * DEG) -
        1.25 * e * e * Math.sin(2 * m * DEG));

    const minutesUtc =
      date.getUTCHours() * 60 +
      date.getUTCMinutes() +
      date.getUTCSeconds() / 60 +
      date.getUTCMilliseconds() / 60000;

    // True solar time, then hour angle (0 at local solar noon).
    const trueSolarMinutes = mod(minutesUtc + eqTime + 4 * lon, 1440);
    const hourAngle = trueSolarMinutes / 4 - 180;

    const zenith =
      Math.acos(
        clampCos(
          sin(lat) * sin(declination) + cos(lat) * cos(declination) * cos(hourAngle),
        ),
      ) * RAD;

    const elevation = 90 - zenith + SolarCalculator.#refraction(90 - zenith);
    const azimuth = SolarCalculator.#azimuth(lat, declination, hourAngle, zenith);

    return new SolarPosition({ elevationDeg: elevation, azimuthDeg: azimuth, at: date });
  }

  /** Azimuth measured clockwise from true north. */
  static #azimuth(lat, declination, hourAngle, zenith) {
    const denom = cos(lat) * Math.sin(zenith * DEG);
    if (Math.abs(denom) < 1e-9) return declination > lat ? 0 : 180;

    const raw =
      Math.acos(clampCos((sin(lat) * Math.cos(zenith * DEG) - sin(declination)) / denom)) *
      RAD;

    return hourAngle > 0 ? mod360(raw + 180) : mod360(540 - raw);
  }

  /**
   * Atmospheric refraction, in degrees. Matters near the horizon -- it is why
   * the sun is still visible when geometrically it has already set.
   */
  static #refraction(elevation) {
    if (elevation > 85) return 0;
    const te = Math.tan(elevation * DEG);
    let r;
    if (elevation > 5) r = 58.1 / te - 0.07 / te ** 3 + 0.000086 / te ** 5;
    else if (elevation > -0.575)
      r = 1735 + elevation * (-518.2 + elevation * (103.4 + elevation * (-12.79 + elevation * 0.711)));
    else r = -20.772 / te;
    return r / 3600;
  }

  static #julianDay(date) {
    return date.getTime() / 86400000 + 2440587.5;
  }
}

const mod = (v, n) => ((v % n) + n) % n;
const mod360 = (v) => mod(v, 360);
const clampCos = (v) => (v < -1 ? -1 : v > 1 ? 1 : v);
