// Mobile layouts share one small canvas. Keep only one WebGL page alive at a time.
import {chromium} from 'playwright'
import {mkdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {previewDrive} from './drive-preview.mjs'
import assert from 'node:assert/strict'
const web=await previewDrive({root:process.env.WEB_ROOT||'dist'})
const folder=resolve('temp',process.env.CHECK||'interface')
mkdirSync(folder,{recursive:true})
const failures=[]
let browser
try{
 browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-gpu','--mute-audio','--use-angle=d3d11']})
 for(const mobile of [true,false]){
  const context=await browser.newContext({viewport:mobile?{width:844,height:390}:{width:1400,height:788},isMobile:mobile,hasTouch:mobile,deviceScaleFactor:1})
  const p=await context.newPage()
  const shot=async n=>p.screenshot({path:resolve(folder,n+'.png')})
  const act=async id=>p.locator('[data-action="'+id+'"]').first()[mobile?'tap':'click']({timeout:4000})
  p.on('pageerror',e=>failures.push(e.message))
  await p.addInitScript(()=>localStorage.setItem('ghat-bhor-sandhya-1',JSON.stringify({quality:1,muted:true,frameLimit:1})))
  await p.goto(web.origin+'/?diagnostics=1')
  await p.waitForFunction(()=>window.ready,null,{timeout:85000})
  const viewports=mobile?[[844,390],[667,375],[568,320],[390,844],[320,568]]:[[1400,788],[1024,640]]
  for(const [width,height] of viewports){
   const capture=async name=>shot(width+'-'+name)
   await p.setViewportSize({width,height})
   await p.evaluate(()=>{app.menu.close();app.prefs.gearbox=0;app.prefs.controlSize=1;app.prefs.leftPedals=false;app.prefs.steering=0;app.applyPrefs()})
   await p.waitForTimeout(380)
   await capture('road')
   if(mobile){
    await p.locator('[data-do="pause"]').tap()
   }else await p.keyboard.press('Escape')
   const check=async (name,selector='.panel nav')=>{
    const report=await p.evaluate(sel=>{
      const root=document.querySelector(sel)
      const rows=Array.from(root?.querySelectorAll('.row')||[])
      const bounds=root?.getBoundingClientRect()
      const issues=[]
      if(!root)return {error:'missing '+sel}
      for(const row of rows){
        const {left,right,height}=row.getBoundingClientRect()
        if(left<-1||right>innerWidth+1||row.scrollWidth-row.clientWidth>2||height<35)issues.push([row.dataset.action,Math.round(row.scrollWidth-row.clientWidth),height])
      }
      return {overflow:Math.round(root.scrollHeight-root.clientHeight),issues,clip:Math.round(bounds.bottom-innerHeight)}
    },selector)
    if(report.error||report.issues.length||report.clip>1)failures.push([width,name,report])
    if(report.overflow>3)console.log(width,name,'scroll',report.overflow)
   }
   await capture('pause')
   await check('pause')
   await act('settings')
   await act('tab-0')
   await capture('settings')
   for(const i of [0,1,2,3,4]){
    await act('tab-'+i);await check('tab'+i)
    if(i===3&&[1400,844,390].includes(width))await capture('audio')
   }
   await capture('touch')
   await act('set-leftPedals')
   await act('set-steering')
   await act('set-controlSize')
   assert(await p.evaluate(()=>app.prefs.leftPedals&&app.prefs.steering===1&&app.prefs.controlSize===2))
   const minus=p.locator('[data-action="set-controlSize"] .options svg').first()
   await minus[mobile?'tap':'click']({timeout:4000})
   assert.equal(await p.evaluate(()=>app.prefs.controlSize),1)
   if(mobile)await act('back')
   else{
     await act('tab-3')
     const slider=p.locator('[data-action="set-sfx"] input')
     await slider.focus()
     const start=Number(await slider.inputValue())
     await p.keyboard.press(start>0?'ArrowLeft':'ArrowRight')
     assert.equal(Number(await slider.inputValue()),start>0?start-1:start+1)
     await p.keyboard.press('Escape')
     assert.equal(await p.evaluate(()=>app.menu.page),'pause')
   }
   await act('controls')
   await capture('controls')
   await act('back')
   await act('lobby')
   await capture('join')
   await check('join','.panel .stack')
   // The preview has a fresh, disposable host pass. Production credentials
   // never enter a test page or a screenshot.
   await p.evaluate(host=>{app.duo.host=host;app.duo.joinForm=false;app.duo.refresh(true)},web.host)
   await check('host','.panel .stack')
   await act('duo-create')
   await p.waitForFunction(()=>!!document.querySelector('.roomCode'))
   await capture('invite')
   await check('invitation','.panel .stack')
   const info=await p.evaluate(()=>{
     const box=node=>document.querySelector(node).getBoundingClientRect()
     const qr=box('.scan'),code=box('.roomCode'),clip=box('.lobbyBody')
     return {size:qr.width,above:clip.top-qr.top,below:qr.bottom-clip.bottom,code:code.right-clip.right}
   })
   if(info.size<134||info.above>2||info.below>2||info.code>2)failures.push([width,'invitation',info])
   await act('duo-cancel')
   await p.evaluate(()=>{app.duo.host='';app.duo.joinForm=true})
   await act('resume')
   if(mobile){
     await p.evaluate(()=>{app.prefs.gearbox=1;app.applyPrefs()})
     await p.waitForTimeout(145)
     await capture('alternate')
     const overlap=await p.evaluate(()=>{
       const rects=[...document.querySelectorAll('#touch button,.quick button')].map(b=>[b.getBoundingClientRect(),b.ariaLabel]).filter(([r])=>r.width>0)
       const res=[]
       for(const [i,[a,label]]of rects.entries()){
         if(a.left<-.5||a.right>innerWidth+.5||a.bottom>innerHeight+.5||a.top<-.5)res.push(['clipped',label])
         for(const [b,z]of rects.slice(i+1))if(a.right>b.left+1&&a.left<b.right-1&&a.top<b.bottom-1&&a.bottom>b.top+1)res.push(['overlap',label,z])
       }
       return res
     })
     if(overlap.length)failures.push([width,...overlap])
   }
   console.log(width,'checked')
  }
  await context.close()
 }
}finally{await browser?.close();web.close()}
assert.deepEqual(failures,[])
console.log('All layouts passed.')
