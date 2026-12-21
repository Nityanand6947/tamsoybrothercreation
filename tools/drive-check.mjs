// A single temporary silent Chrome profile. The default checks the packaged
// file, and the optional WEBSITE checks a published copy from a fresh session.
import {chromium} from 'playwright'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile} from 'node:fs/promises'
import path from 'node:path'
import os from 'node:os'
import assert from 'node:assert/strict'
const web=process.env.WEBSITE?new URL(process.env.WEBSITE):null
const out=path.resolve('temp',process.env.CHECK||'drive-check')
await mkdir(out,{recursive:true})
const result={started:new Date(),version:1,freeGB:+(os.freemem()/2**30).toFixed(2),captures:{},errors:[],warnings:[]}
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-gpu','--mute-audio','--use-angle=d3d11']})
let timeout
try{
  timeout=setTimeout(()=>{result.errors.push('Time budget exceeded');void browser.close()},web?129000:82000)
  const page=await browser.newPage({viewport:{width:1440,height:810},deviceScaleFactor:1})
  page.on('request',req=>{if(/^https?:/.test(req.url())&&new URL(req.url()).origin!==web?.origin)result.errors.push('External resource requested')})
  result.milestones=[]
  await page.addInitScript(()=>{
    let last=''
    new MutationObserver(()=>{
      const screen=document.getElementById('load')
      const phase=screen&&screen.style.getPropertyValue('--loaded')
      if(!phase||phase===last)return
      last=phase
      console.info('PROGRESS',Math.round(performance.now()),phase)
    }).observe(document,{subtree:true,attributes:true,attributeFilter:['style']})
  })
  page.on('console',m=>{
    if(m.text().startsWith('PROGRESS'))result.milestones.push(m.text())
    if(m.type()==='error')result.errors.push(m.text().slice(0,1200))
    if(m.type()==='warning')result.warnings.push(m.text().slice(0,360))
  })
  page.on('pageerror',m=>{result.errors.push(String(m));console.error(String(m).slice(0,240))})
  const url=web??pathToFileURL(path.resolve(process.env.CANDIDATE?'temp/candidate/Ghat.html':'play/Ghat.html'))
  url.searchParams.set('diagnostics','1')
  page.on('response',resp=>{if(resp.status()>=400)result.errors.push(resp.status()+' '+new URL(resp.url()).pathname)})
  await page.goto(url.href,{waitUntil:'domcontentloaded',timeout:20000})
  await page.waitForFunction(()=>window.ready||document.querySelector('#load.error'),null,{polling:200,timeout:web?94000:56500})
  if(!await page.evaluate(()=>window.ready))throw Error(await page.locator('#loadMessage').textContent())
  Object.assign(result,await page.evaluate(()=>{
    const gl=game.r.getContext(),info=gl.getExtension('WEBGL_debug_renderer_info')
    return {gpu:info?gl.getParameter(info.UNMASKED_RENDERER_WEBGL):'Unknown',startup:Math.round(performance.now()),files:window.__ghatFiles?Object.keys(window.__ghatFiles).length:performance.getEntriesByType('resource').filter(r=>r.name.startsWith(location.origin)).length}
  }))
  console.log(result.gpu,result.startup,result.files)
  assert.doesNotMatch(result.gpu,/swiftshader|llvmpipe/i,'Hardware acceleration inactive')
  async function shot(id){
    await page.waitForFunction(()=>!app.dirty&&(!app.still||app.samples>=8),null,{timeout:4300})
    result.captures[id]=await page.evaluate(()=>({
      car:game.car.data.id,d:Math.round(state.d),camera:game.camIndex,scale:game.scale,
      calls:game.r.info.render.calls,triangles:game.r.info.render.triangles,
      size:[game.r.domElement.width,game.r.domElement.height],
      gear:state.gear,clock:game.timing.root.visible
    }))
    await page.screenshot({path:path.join(out,id+'.png'),timeout:3700})
    console.log(id,JSON.stringify(result.captures[id]))
  }
  await page.waitForTimeout(510)
  await shot('road')
  await page.evaluate(()=>{
    window.periods=[]
    const original=game.draw
    game.draw=function(...args){
      if(!app.still)window.periods.push([performance.now(),game.scale,state.d])
      return original.apply(this,args)
    }
  })
  await page.keyboard.press('v')
  await page.waitForFunction(()=>state.autopilot&&state.kmh>10,null,{timeout:5500})
  await page.waitForTimeout(5100)
  result.drive=await page.evaluate(()=>{
    const log=window.periods,measure=log.filter(row=>row[0]>log[0][0]+950)
    const first=measure[0],last=measure[measure.length-1]
    if(!first||measure.length<2)throw Error('Insufficient drive samples')
    const frames=measure.slice(1).map((v,i)=>v[0]-measure[i][0]).sort((a,b)=>a-b)
    const pct=p=>+frames[Math.floor(p*(frames.length-1))].toFixed(2)
    return {fps:+(frames.length*1000/(last[0]-first[0])).toFixed(1),displayed:frames.length,
      medianMs:pct(.5),p95Ms:pct(.95),maxMs:pct(1),stalls:frames.filter(t=>t>150).length,
      startScale:first[1],endScale:last[1],kmh:Math.round(state.kmh),meters:Math.round(state.d),
      hudOn:!app.hud.root.hidden,appFPS:app.fps,log}
  })
  console.log('Drive',JSON.stringify({...result.drive,log:undefined}))
  await page.keyboard.press('Escape')
  // Pin the simulation between checks. With no RAF loop the scene needs only
  // a handful of samples per stop, even if screenshot encoding takes longer.
  await page.evaluate(()=>{app.saving=true})
  async function visit(name,d,car,camera=0,mode='drive',weather=0,sky=0,az=null){
    await page.evaluate(async({d,car,camera,mode,weather,sky,az})=>{
      await app.select(car)
      Object.assign(app.prefs,{weather,camera,sky,car})
      if(car===1){app.prefs.designs[1]=[2,2,2];app.applyDesign()}
      app.still=true
      app.restart(d,mode)
      if(mode==='trial'){
        state.started=true;state.runTime=846;state.time=846;state.sector=5;state.penalty=2
        app.trial.show(state,2)
      }
      const orbit=az==null?null:{azimuth:az,radius:5.87,height:.84,pitch:.225,fov:33}
      app.hud.root.hidden=!!orbit
      app.hud.update(state,performance.now(),0)
      game.draw(state,state.time,orbit,true)
      for(let i=1;i<5;i++)game.refine(state,i)
      app.dirty=false;app.samples=8
    },{d,car,camera,mode,weather,sky,az})
    await shot(name)
  }
  await visit('falls',4097,0,1)
  await visit('harbour',8725,1,0,'drive',1,1,-.82)
  await visit('summit',17193,2,0,'drive',1,1)
  await visit('inside',2234,2,4,'drive',2)
  await visit('finish',23973,1,0,'trial',1,2)
  assert(result.captures.finish.clock)
  assert(result.drive.meters>2&&result.drive.hudOn)
  assert.equal(result.errors.length,0,result.errors.join('\n'))
}finally{
  clearTimeout(timeout)
  await browser.close()
  result.ended=new Date()
  await writeFile(path.join(out,'result.json'),JSON.stringify(result,null,2))
  console.log('Warnings',result.warnings.slice(0,4),'Errors',result.errors,result.milestones.slice(-3))
}
