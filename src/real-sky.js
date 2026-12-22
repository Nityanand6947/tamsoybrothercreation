import {SolarCalculator} from './solar.js'
// The ACTIVE road's origin, not road-data.js, which is the shipped road's
// hardcoded Lonavala coordinate. Reading that one meant every surveyed road
// got Lonavala's sun, Lonavala's weather and Lonavala's clock: a drive in
// California reported 21:05 and a sun 48 degrees below the horizon.
import {ROAD_ORIGIN} from './road-source.js'

/**
 * Real sun, real weather, real local time, for the road this game is on.
 *
 * Upstream has none of this. Its time of day is a single number: three sky
 * presets collapse to a `dusk` factor, the azimuth is a constant -0.536 rad,
 * and the elevation only ever moves between 11.8 and 3.6 degrees. It is
 * always evening, which is what the game was named for.
 *
 * Here the sun's elevation and azimuth are COMPUTED -- NOAA's algorithm makes
 * them a pure function of the UTC instant and the coordinate, so there is no
 * API to call, no key, and nothing to rate limit. The coordinate comes from
 * the baked road. Drive at nine in the morning and it is morning on the road.
 *
 * Weather is fetched once and refreshed slowly: Open-Meteo for the same
 * coordinate, which also hands back the road's IANA timezone so the clock on
 * screen is the clock at the road rather than the player's.
 *
 * Nothing here is allowed to fail the game. Before the fetch returns, and
 * forever if it never does, the sun is still real and the weather is simply
 * dry.
 */
const REFRESH_MS = 10 * 60 * 1000

class RealSky{
  constructor(){
    this.calculator=new SolarCalculator()
    this.lat=ROAD_ORIGIN.lat
    this.lon=ROAD_ORIGIN.lon
    this.timezone=null
    this.weatherReady=false
    // Dry until told otherwise. Inventing rain while waiting for a network
    // would make the first seconds of a drive a lie.
    this.wetness=0
    this.rain=0
    this.cover=0
    this.temperatureC=null
    this.windMs=0
    this.fetchedAt=0
    this.failures=0
  }

  /** Solar position for right now, recomputed on demand. */
  position(now=Date.now()){
    return this.calculator.positionAt(new Date(now),this.lat,this.lon)
  }

  /**
   * The wall clock at the road, not at the player.
   *
   * Open-Meteo hands back the road's IANA zone, but not for several seconds,
   * and until it does Intl quietly uses the machine's own zone -- so a drive
   * in Colorado opened reading half past nine, Kolkata. Until the real zone
   * arrives the clock is kept on the sun instead: longitude gives the offset
   * to within half an hour, and it is the road's own longitude.
   */
  localTime(now=Date.now()){
    try{
      if(this.timezone){
        return new Intl.DateTimeFormat('en-GB',{
          hour:'2-digit',minute:'2-digit',hour12:false,timeZone:this.timezone,
        }).format(new Date(now))
      }
      const shifted=new Date(now+Math.round(this.lon/15)*3600000)
      const pad=(n)=>String(n).padStart(2,'0')
      return pad(shifted.getUTCHours())+':'+pad(shifted.getUTCMinutes())
    }catch{return ''}
  }

  /** What to call the clock: the zone's city once known, else the longitude. */
  zoneLabel(){
    if(this.timezone)return this.timezone.split('/').pop().split('_').join(' ')
    const h=Math.round(this.lon/15)
    return 'UTC'+(h<0?'':'+')+h
  }

  async refresh(now=Date.now()){
    if(now-this.fetchedAt<REFRESH_MS)return
    // Back off after repeated failures rather than hammering a free endpoint.
    if(this.failures&&now-this.fetchedAt<REFRESH_MS*Math.min(this.failures,6))return
    this.fetchedAt=now
    try{
      const url='https://api.open-meteo.com/v1/forecast'
        +'?latitude='+this.lat.toFixed(4)+'&longitude='+this.lon.toFixed(4)
        +'&current=temperature_2m,precipitation,weather_code,cloud_cover,wind_speed_10m'
        +'&timezone=auto'
      const res=await fetch(url,{signal:AbortSignal.timeout(8000)})
      if(!res.ok)throw Error('status '+res.status)
      const json=await res.json()
      const c=json.current||{}
      this.timezone=json.timezone||this.timezone
      this.temperatureC=c.temperature_2m??null
      this.windMs=c.wind_speed_10m!=null?c.wind_speed_10m/3.6:0
      this.cover=clamp01((c.cloud_cover??0)/100)
      applyPrecipitation(this,c.weather_code??0,c.precipitation??0)
      this.weatherReady=true
      this.failures=0
    }catch{
      this.failures++
    }
  }
}

/**
 * WMO code and rate to the three numbers the renderer wants.
 *
 * `wetness` here is upstream's convention and it is INVERTED from the usual
 * one: their climate() returns damp=1 for a dry road and lowers it as the
 * surface dries out after rain. Getting that backwards makes a sunny road
 * look permanently soaked, so it is converted once, here.
 */
function applyPrecipitation(sky,code,mm){
  const drizzle=code>=51&&code<=57
  const rain=(code>=61&&code<=67)||(code>=80&&code<=82)
  const snow=(code>=71&&code<=77)||code===85||code===86
  const thunder=code>=95
  const fog=code===45||code===48

  let wet=0
  if(drizzle)wet=Math.max(.25,clamp01(mm/2.5))
  else if(rain||thunder)wet=Math.max(.45,clamp01(mm/2.5))
  else if(snow)wet=Math.max(.5,clamp01(mm/2.5))
  else if(fog)wet=.15

  sky.wetness=wet
  sky.rain=(rain||thunder||drizzle)?Math.min(1,Math.max(.18,mm/4)):0
  if(fog)sky.cover=Math.max(sky.cover,.85)
}

const clamp01=v=>Math.min(Math.max(v||0,0),1)

export const realSky=new RealSky()
