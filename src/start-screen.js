import {findRoutes,findLoopFrom,bakeRoad} from './road-baker.js'
import {ROAD_RUNTIME,ROAD_NAME,clearRoad} from './road-source.js'
import {COUNTRIES,statesOf,stateByName} from './regions.js'

/**
 * Choose a road before the game boots.
 *
 * It has to happen BEFORE boot, not from the pause menu, because the
 * renderer builds the whole world once from route.js at startup -- the
 * terrain survey, the planting, the signage, every chunk. Swapping roads
 * means a new page, so the picker stores the baked road and reloads.
 *
 * Shown only when there is nothing stored. Once a road is chosen the tab
 * drives it until the player asks for another, which is what makes a reload
 * land straight back on the road they picked rather than this screen.
 */
const NOMINATIM = 'https://nominatim.openstreetmap.org/search'

export function roadAlreadyChosen(){
  return ROAD_RUNTIME||sessionStorage.getItem('tamsoy.road.choice')==='shipped'
}

export function showStartScreen(){
  return new Promise((resolve)=>{
    const root=document.createElement('div')
    root.className='startScreen'
    root.innerHTML=`
      <div class="startPanel">
        <h1>Where do you want to drive?</h1>
        <p class="startLead">Any real road, under the sun and weather actually there.</p>

        <div class="startRow">
          <button class="startCard" data-act="shipped">
            <strong>Bhor Sandhya</strong>
            <span>The Western Ghats. Pawna lake down through Lonavala and the Bhor Ghat to the Konkan plain. 62.6 km, already built.</span>
          </button>
          <button class="startCard" data-act="here">
            <strong>Drive from where I am</strong>
            <span>Uses your location and finds a loop on the roads around you.</span>
          </button>
        </div>

        <div class="startPlan">
          <strong>Or choose where</strong>
          <div class="startFields">
            <select id="startCountry" aria-label="Country">
              ${COUNTRIES.map((c)=>`<option value="${c.code}">${c.name}</option>`).join('')}
            </select>
            <select id="startState" aria-label="State"></select>
            <button class="startGo" data-act="freeState">Free drive here</button>
          </div>
          <div class="startDrives" id="startDrives"></div>
          <div class="startFields">
            <input id="startFrom" type="text" placeholder="From — e.g. Lonavala" autocomplete="off">
            <input id="startTo" type="text" placeholder="To — e.g. Khopoli" autocomplete="off">
            <button class="startGo" data-act="plan">Find roads</button>
          </div>
        </div>

        <div class="startResults" id="startResults" hidden></div>
        <p class="startNote" id="startNote" role="status"></p>
        <p class="startCredit">Roads © OpenStreetMap contributors (ODbL) · routing OSRM · elevation and weather Open-Meteo</p>
      </div>`
    document.body.appendChild(root)

    const $=(id)=>root.querySelector('#'+id)

    // Country -> state -> the drives worth taking there. Nothing here limits
    // the game: a typed place name still reaches any road on Earth. It is
    // here so the screen opens with somewhere to go.
    const refreshStates=()=>{
      const code=$('startCountry').value
      const states=statesOf(code)
      const select=$('startState')
      select.hidden=!states.length
      select.innerHTML=states.map((s)=>`<option value="${s.name}">${s.name}</option>`).join('')
      refreshDrives()
    }
    const refreshDrives=()=>{
      const code=$('startCountry').value
      const state=stateByName(code,$('startState').value)
      const box=$('startDrives')
      const drives=state?.drives||[]
      box.hidden=!drives.length
      box.innerHTML=drives.map((d,i)=>`
        <button class="startDrive" data-act="drive" data-index="${i}">
          <strong>${d.name}</strong><span>${d.note}</span>
        </button>`).join('')
      root._drives=drives
    }
    root.querySelector('#startCountry').addEventListener('change',refreshStates)
    root.querySelector('#startState').addEventListener('change',refreshDrives)
    refreshStates()
    const note=(text)=>{$('startNote').textContent=text||''}
    const busy=(on)=>root.classList.toggle('is-busy',on)

    const begin=async (option,name)=>{
      busy(true)
      try{
        await bakeRoad(option,name,(label,fraction)=>
          note(`${label}… ${Math.round(fraction*100)}%`))
        // The world is built once at startup, so the new road needs a new page.
        location.reload()
      }catch(error){
        busy(false)
        note(error.message||'That road could not be built.')
      }
    }

    root.addEventListener('click',async (event)=>{
      const act=event.target.closest('[data-act]')?.dataset.act
      if(!act)return

      if(act==='shipped'){
        sessionStorage.setItem('tamsoy.road.choice','shipped')
        clearRoad()
        root.remove()
        resolve()
        return
      }

      if(act==='here'){
        busy(true); note('Asking your browser where you are…')
        try{
          const position=await new Promise((ok,fail)=>
            navigator.geolocation.getCurrentPosition(ok,fail,{timeout:15000,enableHighAccuracy:true}))
          const origin={lat:position.coords.latitude,lon:position.coords.longitude}
          note('Finding roads around you…')
          const options=await findLoopFrom(origin)
          await begin(options[0],'Near you')
        }catch(error){
          busy(false)
          note(error?.code===1?'Location permission was refused, so pick two places instead.'
            :(error.message||'Could not find roads near you.'))
        }
        return
      }

      if(act==='drive'){
        const drive=root._drives[Number(event.target.closest('[data-act]').dataset.index)]
        busy(true); note(`Looking up ${drive.name}…`)
        try{
          const code=$('startCountry').value
          const [a,b]=await Promise.all([geocode(drive.from,code),geocode(drive.to,code)])
          const options=await findRoutes(a,b)
          busy(false)
          showOptions(options,drive.name)
        }catch(error){
          busy(false); note(error.message||'Could not find that drive.')
        }
        return
      }

      if(act==='freeState'){
        const code=$('startCountry').value
        const state=$('startState').value
        const where=state||COUNTRIES.find((c)=>c.code===code)?.name
        busy(true); note(`Finding roads in ${where}…`)
        try{
          const place=await geocode(where,code)
          const options=await findLoopFrom(place)
          await begin(options[0],where)
        }catch(error){
          busy(false); note(error.message||`Could not find roads in ${where}.`)
        }
        return
      }

      if(act==='plan'){
        const from=$('startFrom').value.trim(),to=$('startTo').value.trim()
        if(!from||!to){note('Give a place to start and a place to finish.');return}
        busy(true); note('Looking up those places…')
        try{
          const code=$('startCountry').value
          const [a,b]=await Promise.all([geocode(from,code),geocode(to,code)])
          note('Asking for the roads between them…')
          const options=await findRoutes(a,b)
          busy(false)
          showOptions(options,`${a.label} to ${b.label}`)
        }catch(error){
          busy(false); note(error.message||'Could not find those places.')
        }
        return
      }

      if(act==='pick'){
        const index=Number(event.target.closest('[data-act]').dataset.index)
        const option=root._options[index]
        await begin(option,root._title)
      }
    })

    function showOptions(options,title){
      root._options=options
      root._title=title
      const box=$('startResults')
      box.hidden=false
      box.innerHTML=options.map((option,i)=>`
        <button class="startOption" data-act="pick" data-index="${i}">
          <strong>${(option.distanceM/1000).toFixed(1)} km</strong>
          <span>${Math.round(option.durationS/60)} min${option.via.length?' · via '+option.via.join(', '):''}</span>
          ${i===0?'<em>fastest</em>':''}
        </button>`).join('')
      note(`${options.length} road${options.length===1?'':'s'} found. Pick one.`)
    }
  })
}

/**
 * Place name to coordinate.
 *
 * Nominatim asks for no more than one request a second and a real referrer,
 * which a browser sends on its own. Two lookups per trip is well inside that.
 */
async function geocode(query,countryCode){
  // Scoped to the chosen country, because place names collide across them:
  // unscoped, "Birmingham" is the one in England; scoped to us, Alabama.
  const scope=countryCode?`&countrycodes=${countryCode}`:''
  const url=`${NOMINATIM}?format=jsonv2&limit=1${scope}&q=${encodeURIComponent(query)}`
  const response=await fetch(url,{signal:AbortSignal.timeout(15000)})
  if(!response.ok)throw Error('Place lookup is unavailable right now.')
  const results=await response.json()
  if(!results.length)throw Error(`Could not find “${query}”.`)
  const hit=results[0]
  return {lat:Number(hit.lat),lon:Number(hit.lon),label:hit.display_name.split(',')[0]}
}

export {ROAD_NAME}
