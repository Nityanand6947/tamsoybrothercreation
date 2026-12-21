// Play the real production build over a disposable Worker + SQLite session.
// No camera, microphone, accounts, remote keys or screenshots of live invites.
import assert from 'node:assert/strict'
import {chromium} from 'playwright'
import {mkdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {freemem} from 'node:os'
import {pathToFileURL} from 'node:url'
import {previewDrive} from './drive-preview.mjs'

const action=id=>'[data-action="'+id+'"]'
const args=['--enable-gpu','--use-angle=d3d11','--disable-backgrounding-occluded-windows',
  '--disable-background-timer-throttling','--disable-renderer-backgrounding','--mute-audio']
const desktop={width:976,height:605},phone={width:844,height:390}
const here=process.env.CHECK||'duo'
const folder=resolve('temp',here)
const shot=(p,name)=>p.screenshot({path:resolve(folder,name+'.png'),timeout:8500})
const wait=(p,f,timeout=14000)=>p.waitForFunction(f,null,{timeout})
const act=(p,id)=>p.locator(action(id)).first().click({timeout:4000})
const tap=(p,id)=>p.locator(action(id)).first().tap({timeout:4000})
async function ready(page){
  await wait(page,()=>window.ready||document.getElementById('load')?.classList.contains('error'),120000)
  if(!await page.evaluate(()=>!!window.ready))throw Error('Game failed to initialise.')
  await page.waitForFunction(()=>document.getElementById('load')?.hidden)
  assert.equal(await page.evaluate(()=>location.hash.length),0,'Secrets must be cleared from the address bar')
}
async function view(page){
  return page.evaluate(()=>({
    d:Math.round(state.d*10)/10,peer:state.pair?Math.round(state.pair.peer.d*10)/10:null,
    l:Math.round(state.l*100)/100,mode:app.menu.page,match:!!state.pair,active:state.pair?.peer.active||false,
    cars:[state.carId,state.pair?.peer.id],direct:app.duo.link?.fast,online:app.duo.online,
    vel:Math.round(state.vel),stale:app.duo.link?.failures,foreground:!document.hidden,
    alert:document.querySelector('.driveMessage')?.textContent?.slice(0,40)
  }))
}
async function playPhone(p){
  const xy=async id=>{
    const loc=p.locator('[data-hold="'+id+'"]')
    const box=await loc.boundingBox()
    assert(box,'No mobile target for '+id)
    const {x,y,width,height}=box
    assert(width>=40&&height>=40&&x>=0&&y>=0&&x+width<=phone.width+1&&y+height<=phone.height+1)
    return {x:x+width*.5,y:y+height*.5}
  }
  const steer={...await xy('steer'),id:0},gas={...await xy('throttle'),id:1},brake={...await xy('brake'),id:1}
  const touch=await p.context().newCDPSession(p)
  const send=(type,...touchPoints)=>touch.send('Input.dispatchTouchEvent',{type,touchPoints})
  const read=()=>p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve({...app.input.read()})))))
  await send('touchStart',steer)
  await send('touchStart',steer,gas)
  const straight=await read()
  assert.equal(straight.throttle,1)
  await p.waitForTimeout(1520)
  steer.x-=22
  await send('touchMove',steer,gas)
  const turn=await read()
  assert(turn.turn<-.05&&turn.throttle>.99,'Simultaneous steering and acceleration')
  await send('touchMove',steer,brake)
  const stop=await read()
  console.log('after slide',stop)
  assert(stop.turn<-.05&&stop.throttle===0&&stop.brake>.99,'Slide onto brake while steering')
  await send('touchCancel')
  const up=await read()
  assert.equal(up.turn+up.throttle+up.brake,0)
  await touch.detach()
  return {throttle:straight.throttle,turn:turn.turn.toFixed(2),brake:stop.brake,cancel:up.turn+up.throttle+up.brake}
}
// Set only starting poses. The production 120 Hz solver, data channel,
// deformation worker, tyre model and repair action do the rest.
async function collisionPass(host,guest){
  const grid=async(p,d,l)=>p.evaluate(({d,l})=>{
    state.recover()
    Object.assign(state,{d,l,vel:0,sideVel:0,rot:0,yaw:0,started:true})
    app.clearInput()
  },{d,l})
  await Promise.all([grid(host,4150,.35),grid(guest,4158,.35)])
  await wait(host,()=>state.pair.solid&&Math.abs(state.pair.peer.d-4158)<1)
  await wait(guest,()=>game.trafficLookup(state.pair.peer)?.data.lite===false)
  await host.evaluate(()=>{state.vel=20})
  await Promise.all([host,guest].map(p=>wait(p,()=>state.contact?.traffic&&state.bodyWear>.02,6800)))
  await wait(host,()=>state.pair.pending.length===0)
  for(const p of [host,guest]){
    await wait(p,()=>game.crashes.player.events&&game.trafficLookup(state.pair.peer)?.panelDamage?.events,4800)
    const report=await p.evaluate(()=>({
      dv:state.contact.deltaV,own:game.crashes.player.events,other:game.trafficLookup(state.pair.peer)?.panelDamage?.events,
      ack:state.pair.ack,pending:state.pair.pending.length,wear:state.bodyWear
    }))
    console.log('Car-to-car',report)
    assert(report.dv>6&&report.own>=1&&report.other>=1,'Both cars must have deformed panels')
  }
  await shot(host,'contact')
  await Promise.all([grid(host,4210,1.3),grid(guest,4199,-1.2)])
  await wait(guest,()=>state.pair.peer.d>4209&&!state.pair.peer.tyres)
  await host.evaluate(()=>{Object.assign(state,{l:3.79,yaw:.28,vel:42,sideVel:14})})
  await wait(guest,()=>state.pair.peer.lastImpact&&state.pair.peer.tyres&&game.trafficLookup(state.pair.peer)?.panelDamage?.events,5400)
  // Wait for the spring to settle beyond 15 mm. The first telemetry
  // packet can contain a mid-collapse sample (~13 mm) just after release.
  await wait(guest,()=>game.trafficLookup(state.pair.peer)?.params.tyreFold?.value.some(x=>x>.015),4300)
  const corner=await guest.evaluate(()=>{
    const t=state.pair.peer,m=game.trafficLookup(t)
    return {wear:state.bodyWear,tyres:t.tyres,force:t.lastImpact.deltaV,
      lit:!m.data.lite,flat:[...m.params.tyreFold.value],glass:m.panelDamage?.glass.active,
      rpm:t.rpm,pressure:t.visualRide?.wheels.map(w=>w.pressure),torn:m.rims.filter(w=>w.userData.belt?.visible).length}
  })
  console.log('Remote wheel and rail',corner)
  assert.equal(corner.wear,0)
  assert(corner.rpm>500&&corner.pressure?.includes(0)&&corner.torn>0)
  assert(corner.lit&&corner.tyres>0&&corner.flat.some(v=>v>.015))
  await shot(guest,'other-rail');await shot(host,'own-rail')
  const warning=host.locator('#signal')
  assert.match(await warning.textContent(),/tyre.*burst/i)
  await warning.tap({timeout:2600})
  await wait(host,()=>!state.ride.burstMask&&document.querySelector('#signal').hidden)
  await wait(guest,()=>!state.pair.peer.lastImpact&&!state.pair.peer.tyres)
  await wait(guest,()=>!game.trafficLookup(state.pair.peer)?.panelDamage?.damaged)
  await wait(guest,()=>{
    const car=game.trafficLookup(state.pair.peer)
    return car&&!car.data.lite&&car.params.tyreFold.value.every(v=>v===0)&&
      !car.rims.some(w=>w.userData.belt?.visible)&&state.pair.peer.visualRide?.wheels.every(w=>w.pressure===1)
  })
  await shot(guest,'other-repair')
}
export async function playDuo({origin,host,root='dist',relay=false,live=false,reload=false,impact=false,manual=false,same=false,retina=false}={}){
  if(freemem()<8*1024**3)throw Error('Not enough spare RAM for two WebGL contexts.')
  if(!live)mkdirSync(folder,{recursive:true})
  const local=!live?await previewDrive({root}):null
  if(local){origin=local.origin;host=local.host}
  if(!origin||!host)throw Error('Missing credentials')
  let browser,page1,page2,phase='start',errors=[],admitted=false
  async function driver(mobile,fragment){
    const c=await browser.newContext({viewport:mobile?phone:desktop,deviceScaleFactor:mobile&&retina?3:1,isMobile:mobile,
      hasTouch:mobile,acceptDownloads:false})
    await c.addInitScript(({mobile,relay,retina})=>{
      const key='ghat-bhor-sandhya-1'
      if(!localStorage.getItem(key))localStorage.setItem(key,JSON.stringify({quality:mobile&&retina?0:1,car:mobile?1:0,frameLimit:1,muted:true,
        motion:false,traffic:false,weather:mobile?1:0,sky:mobile?2:0}))
      if(relay)Object.defineProperty(window,'RTCPeerConnection',{value:undefined})
    },{mobile,relay,retina})
    const page=await c.newPage()
    page.setDefaultTimeout(7500)
    page.on('pageerror',e=>errors.push(e.message.split('\n')[0].slice(0,150)))
    page.on('console',m=>{if(m.type()==='error'&&m.text().includes('THREE.'))errors.push('WebGL renderer error')})
    await page.goto(origin+'/?diagnostics=1'+fragment,{waitUntil:'domcontentloaded',timeout:85000})
    await ready(page)
    return page
  }
  try{
    browser=await chromium.launch({channel:'chrome',headless:true,args})
    phase='open host'
    page1=await driver(true,'#host='+host)
    assert.equal((await view(page1)).mode,'lobby')
    if(!live)await shot(page1,'host')
    await tap(page1,'duo-sector')
    await tap(page1,'duo-create')
    phase='make invitation'
    await wait(page1,()=>document.querySelector('.roomCode,.driveMessage'))
    if(!await page1.locator('.roomCode').count())throw Error('No invitation. The live room could be occupied.')
    if(!live)await shot(page1,'invitation')
    const join=await page1.evaluate(()=>new URL(app.duo.invitation).hash)
    assert(/^#join=[A-Z0-9]{12}$/.test(join),'Invalid invitation')
    console.log('Mobile host created private invitation')
    phase='open guest'
    page2=await driver(false,manual?'':join)
    if(manual){
      await page2.keyboard.press('Escape')
      await act(page2,'lobby')
      await page2.locator('#driveCode').pressSequentially(join.slice(6).toLowerCase(),{delay:43})
    }
    if(same){
      await act(page2,'duo-car')
      await wait(page2,()=>!app.duo.busy&&state.carId===1)
    }
    if(!live)await shot(page2,'guest')
    if(manual){
      const input=page2.locator('#driveCode')
      assert.equal((await input.inputValue()).replaceAll(' ',''),join.slice(6))
      await input.press('Enter')
    }else await act(page2,'duo-join')
    phase='check both numbers'
    await wait(page1,()=>document.querySelector('[data-action="duo-admit"]'))
    const pin=await page1.locator('.pairCode').textContent()
    assert(/^\d\d \d\d$/.test(pin)&&pin===await page2.locator('.pairCode').textContent(),'The two screens must agree')
    assert(!(await view(page2)).match)
    console.log('Both drivers confirmed. No pre-approval driving.')
    if(!live)await shot(page1,'check')
    await tap(page1,'duo-admit')
    admitted=true
    phase='countdown'
    const gate=p=>wait(p,()=>state.pair?.peer.active&&!app.duo.locked,22000)
    await Promise.all([gate(page1),gate(page2)])
    const [a,b]=await Promise.all([view(page1),view(page2)])
    console.log('Grid',a,b)
    assert.deepEqual(a.cars,[1,same?1:0])
    assert.deepEqual(b.cars,[same?1:0,1])
    assert(a.d>1000&&a.l<0&&b.l>0&&Math.abs(a.d-b.d)<1)
    if(relay)assert(!a.direct&&!b.direct)
    if(!live){await shot(page1,'pair-phone');await shot(page2,'pair-desktop')}
    phase='two controls'
    await page2.keyboard.down('w')
    const controls=await playPhone(page1)
    await page2.keyboard.up('w')
    await page1.waitForTimeout(450)
    const [m,n]=await Promise.all([view(page1),view(page2)])
    console.log('Motion',controls,m,n)
    assert(m.d>a.d+1&&n.d>b.d+1&&m.peer>b.d+1&&n.peer>a.d+1,'Two cars visible and moving for both drivers')
    assert(Math.abs(m.peer-n.d)<8&&Math.abs(n.peer-m.d)<8,'The predicted positions should agree')
    phase='pause and regroup'
    await page1.locator('[data-do="pause"]').tap()
    await wait(page2,()=>state.pair.peer.paused)
    if(!live)await shot(page1,'pause-pair')
    await tap(page1,'duo-regroup')
    await wait(page2,()=>!state.pair.peer.paused)
    if(reload){
      phase='reconnect after reload'
      // Stop exactly where the player lets go, including in the interval
      // between two direct-channel heartbeats to the server.
      const refreshing=reload==='host'?page1:page2
      if(refreshing===page1)await refreshing.locator('[data-do="pause"]').tap()
      else await refreshing.keyboard.press('Escape')
      await wait(refreshing,()=>app.menu.page==='pause')
      const before=await view(refreshing)
      await refreshing.reload({waitUntil:'domcontentloaded',timeout:60000})
      await ready(refreshing)
      await gate(page2);await gate(page1)
      const after=await view(refreshing)
      console.log('Reloaded same seat',before.d,after)
      assert(Math.abs(before.d-after.d)<.15,'Lost the position of the parked car on reload')
      assert.equal(after.vel,0)
      assert.deepEqual(after.cars,before.cars)
    }
    if(!live&&impact){
      phase='shared impacts and repair'
      await collisionPass(page1,page2)
    }
    phase='close from pause'
    await page1.locator('[data-do="pause"]').tap()
    await tap(page1,'exitPair')
    await tap(page1,'duo-leave')
    await Promise.all([page1,page2].map(p=>wait(p,()=>!state.pair&&!app.duo.link)))
    assert.equal(errors.length,0,'Browser errors')
    console.log('Both drivers back in solo. Passed.')
  }catch(e){
    console.log('Failed at',phase)
    for(const p of [page1,page2])if(p){
      if(!live)await shot(p,p===page1?'issue-mobile':'issue-laptop').catch(()=>{})
      console.log(await view(p).catch(()=>({})))
    }
    if(!live){
      console.error(errors)
      throw e
    }
    throw Error('Live check failed at '+phase)
  }finally{
    // Do not call replace on a pre-existing room. Only close our own session.
    if(page1)await page1.evaluate(async()=>{if(app.duo.link?.linked)await app.duo.link.leave()}).catch(()=>{})
    if(page2&&admitted)await page2.evaluate(async()=>{if(app.duo.link?.linked)await app.duo.link.leave()}).catch(()=>{})
    if(page1)await page1.waitForTimeout(550).catch(()=>{})
    await browser?.close()
    local?.close()
  }
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  const flag=name=>process.argv.includes('--'+name)
  await playDuo({
    manual:flag('code'),same:flag('same'),retina:flag('retina'),impact:flag('impact'),
    relay:flag('relay'),reload:flag('reload-host')?'host':flag('reload'),root:process.env.WEB_ROOT||'dist'
  })
}
