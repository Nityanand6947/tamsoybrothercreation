// Optional, explicitly requested in-engine review. One silent, temporary
// isolated profile per run. Never takes control of a user's own game.
import {chromium} from 'playwright'
import {inspectDrive} from './road-profile.mjs'
import {pathToFileURL} from 'node:url'
import {mkdir,readFile,writeFile} from 'node:fs/promises'
import path from 'node:path'
import os from 'node:os'
import assert from 'node:assert/strict'
const scenario=process.argv[2]||'seats'
const out=path.resolve('temp',process.env.CHECK||'review-'+scenario)
const viewport={width:Number(process.env.WIDTH||1440),height:Number(process.env.HEIGHT||810)}
assert(viewport.width>=320&&viewport.height>=300&&viewport.width*viewport.height<=2440000)
assert(os.freemem()>9*2**30,'Low free memory, skip graphics checks')
await mkdir(out,{recursive:true})
const result={started:new Date(),version:2,viewport,shots:{},errors:[],warnings:[]}
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-gpu','--mute-audio','--use-angle=d3d11']})
let timeout
try{
  timeout=setTimeout(()=>{result.errors.push('Time budget exceeded');void browser.close()},76000)
  const page=await browser.newPage({viewport,deviceScaleFactor:1,hasTouch:!!process.env.TOUCH})
  page.on('request',req=>{if(/^https?:/.test(req.url()))result.errors.push('External resource requested')})
  page.on('console',m=>{
    if(m.type()==='error')result.errors.push(m.text().slice(0,1200))
    if(m.type()==='warning')result.warnings.push(m.text().slice(0,360))
  })
  page.on('pageerror',m=>{result.errors.push(String(m));console.error(String(m).slice(0,240))})
  const url=pathToFileURL(path.resolve(process.env.CANDIDATE?'temp/candidate/Ghat.html':'play/Ghat.html'))
  url.searchParams.set('diagnostics','1')
  if(process.env.GL_CHECK){
    await page.addInitScript(()=>{
      const api=WebGL2RenderingContext.prototype
      const get=api.getProgramInfoLog
      const sources=new WeakMap()
      const attach=api.attachShader
      api.attachShader=function(program,shader){
        const arr=sources.get(program)||[]
        arr.push([this.getShaderParameter(shader,this.SHADER_TYPE),this.getShaderSource(shader)])
        sources.set(program,arr)
        return attach.apply(this,arguments)
      }
      window.driverNotes=[]
      api.getProgramInfoLog=function(program){
        const info=get.apply(this,arguments)
        if(info)window.driverNotes.push({info,sources:sources.get(program)})
        return info
      }
    })
  }
  if(process.env.TRACE_BOOT){
    result.trace=[]
    page.on('console',m=>{
      if(!m.text().startsWith('ghat-timing '))return
      result.trace.push(JSON.parse(m.text().slice(14)))
    })
    await page.addInitScript(()=>{
      window.__ghatBootTrace=(...args)=>console.debug('ghat-timing '+JSON.stringify([Math.round(performance.now()),...args]))
      document.addEventListener('DOMContentLoaded',()=>window.__ghatBootTrace('document'))
      const listener=new MutationObserver(()=>{
        if(document.querySelector('#loadMessage')){
          listener.disconnect()
          const label=document.getElementById('loadMessage')
          new MutationObserver(()=>window.__ghatBootTrace('phase',label.textContent)).observe(label,{childList:true})
          window.__ghatBootTrace('phase',label.textContent)
        }
      })
      listener.observe(document,{subtree:true,childList:true})
    })
  }
  await page.goto(url.href,{waitUntil:'domcontentloaded',timeout:20000})
  await page.waitForFunction(()=>window.ready||document.querySelector('#load.error'),null,{polling:200,timeout:process.env.TRACE_BOOT?59200:48000})
  if(!await page.evaluate(()=>window.ready))throw Error(await page.locator('#loadMessage').textContent())
  Object.assign(result,await page.evaluate(()=>{
    const gl=game.r.getContext(),info=gl.getExtension('WEBGL_debug_renderer_info')
    app.saving=true
    return {gpu:info?gl.getParameter(info.UNMASKED_RENDERER_WEBGL):'Unknown',startup:Math.round(performance.now()),files:Object.keys(window.__ghatFiles).length,
      deformationWorker:!!game.crashes?.jobs?.worker, programs:game.r.info.programs.length}
  }))
  if(process.env.GL_CHECK){
    const diagnostics=await page.evaluate(()=>window.driverNotes)
    await writeFile(path.join(out,'shader-log.json'),JSON.stringify(diagnostics))
  }
  console.log(result.gpu,result.startup,result.files,result.deformationWorker,result.programs)
  assert.doesNotMatch(result.gpu,/swiftshader|llvmpipe/i,'Hardware acceleration inactive')
  async function shot(id){
    result.shots[id]=await page.evaluate(()=>({
      car:game.car.data.id,d:Math.round(state.d),camera:game.camIndex,scale:game.scale,mode:state.mode,page:app.menu.page,
      view:game.view?.label,overflow:game.nature.overflow,atlas:game.cubeTarget.width,shadow:game.shadowTex.width,forest:game.nature.sets[17].total,
      calls:game.r.info.render.calls,triangles:game.r.info.render.triangles,
      size:[game.r.domElement.width,game.r.domElement.height],
      gear:state.gear,rank:state.race?.place,kmh:Math.round(state.kmh),
      damage:state.bodyWear,critical:state.wrecked,active:state.nearby.length,worker:!!game.crashes.jobs.worker,programs:game.r.info.programs.length,
      top:[...document.querySelectorAll('.panel nav,.panel .stack,.objective,.corner')].map(e=>[e.scrollWidth-e.clientWidth,e.scrollHeight-e.clientHeight])
    }))
    await page.screenshot({path:path.join(out,id+'.png'),timeout:5200})
    console.log(id,JSON.stringify(result.shots[id]))
  }
  async function setup(options){
    await page.evaluate(async({d=0,car=0,camera=0,mode='drive',weather=1,sky=0,menu='',off=false,motion=0,rain=0,layout=0,l,quality=0,frameLimit=0})=>{
      app.still=true
      app.restart(0,'drive')
      await app.select(car)
      Object.assign(app.prefs,{weather,camera,sky,car,layout,quality,frameLimit})
      app.restart(d,mode)
      if(l!==undefined)state.l=l
      if(rain)state.time=rain
      if(motion){
        state.started=true
        state.time=state.runTime=14
        state.vel=motion/3.6
        state.gear=4
        state.rpm=4800
      }
      app.hud.update(state,performance.now(),0)
      if(menu)app.menu.show(menu)
      app.hud.root.hidden=off||!!menu
      window.freezeShot=async(n=4,orb=app.menu.page?app.menu.orbit:null)=>{
        game.draw(state,state.time,orb,true)
        for(let i=1;i<n;i++)game.refine(state,i)
        app.dirty=false;app.samples=8
        await new Promise(resolve=>requestAnimationFrame(resolve))
      }
      await freezeShot()
    },{quality:+process.env.Q||0,frameLimit:+process.env.LIMIT||0,...options})
  }
  async function visit(name,options){await setup(options);await shot(name)}
  // Optional per-call CPU diagnostics. Only wrap calls in the dedicated
  // impact session. Ordinary frame measurements have no instrumented GL.
  async function profileHit(){
    await page.evaluate(()=>{
      const gl=game.r.getContext()
      window.events=[]
      let start=0,now,upload,category
      const observe=(object,name,label=name)=>{
        const run=object[name]
        if(!run)return
        object[name]=function(...args){
          const begin=performance.now()
          const prev=category
          let key=label
          if(name==='render'){
            key=args[1]===game.camera?'primary':category??'offscreen'
          }
          category=key
          if(name==='bufferData'||name==='bufferSubData')upload+=args[name==='bufferData'?1:2]?.byteLength||0
          const result=run.apply(this,args)
          const elapsed=performance.now()-begin
          if(now&&(elapsed>.72||name==='linkProgram'))now.push([key,+(begin-start).toFixed(2),+elapsed.toFixed(2),prev])
          category=prev
          return result
        }
      }
      for(const name of ['bufferData','bufferSubData','drawElements','createProgram','compileShader','linkProgram','getProgramInfoLog','getShaderInfoLog','getUniformLocation','getUniformBlockIndex','getActiveAttrib','getAttribLocation','getProgramParameter','useProgram','drawArrays','texImage2D','texSubImage2D','getActiveUniform'])observe(gl,name)
      for(const name of ['updateTraffic','mirror','reflections','updateCar','stream','shadow'])observe(game,name)
      observe(game.r,'render')
      for(const [object,k,label] of [[game.nature.groveView,'update','groveView'],[game.cockpit,'reflect','rearview'],
        [game.riva,'update','riva'],[game.understory,'update','clumps'],[game.scene,'updateMatrixWorld','scene']]){
        if(object)observe(object,k,label)
      }
      observe(game.optics,'finish')
      observe(game.crashes,'update','body damage')
      observe(game.barriers,'apply','rails')
      observe(game.nature,'populate','forest')
      const draw=game.draw
      game.draw=function(...args){
        start=performance.now()
        now=[];upload=0;category='draw'
        const n=game.r.info.programs.length
        const result=draw.apply(this,args)
        const ms=performance.now()-start
        const changed=game.r.info.programs.length-n
        if(ms>14||changed||upload>2600000||state.d>46&&state.d<50){
          events.push({d:state.d,ms:+ms.toFixed(2),upload,changed,worker:!!game.crashes.jobs.worker,wear:state.bodyWear,calls:now})
        }
        now=null
        return result
      }
    })
  }
  async function measure(id,mode){
    await page.evaluate(mode=>{
      window.periods=[]
      const clock=app.workTimer,close=clock?.cost
      window.work=[]
      if(clock)clock.cost=function(){const t=close.call(this);work.push([Math.round(state.d),t,game.scale]);return t}
      const original=game.draw
      game.draw=function(...args){
        const t=performance.now()
        const res=original.apply(this,args)
        if(!app.still)periods.push([t,performance.now()-t,game.scale,state.d,state.kmh,game.r.info.render.calls,game.r.info.render.triangles])
        return res
      }
      window.stopDriving=()=>{
        if(clock)clock.cost=close
        app.saving=true;game.draw=original;app.clearInput();return {log:periods,work}
      }
      app.saving=false
      if(mode==='drive')app.action('pilot')
      else{app.input.keys.add('KeyW');app.invalidate()}
    },mode)
    await page.waitForFunction(()=>state.started&&state.kmh>4,null,{timeout:5600})
    await page.waitForTimeout(Math.min(9900,+process.env.DRIVE_MS||4300))
    const {log,work}=await page.evaluate(()=>stopDriving())
    const part=log.filter(r=>r[0]>=log[0][0]+620)
    // Measure consecutive completed frame submissions, including a slow
    // last submission even if the driver was stopped while it was queued.
    const end=v=>v[0]+v[1]
    const frames=part.slice(1).map((v,i)=>end(v)-end(part[i]))
    const stats=a=>{a.sort((x,y)=>x-y);return [0.5,.95,1].map(q=>+a[Math.floor((a.length-1)*q)].toFixed(2))}
    const report={n:frames.length,fps:+(frames.length*1000/(end(part.at(-1))-end(part[0]))).toFixed(2),
      frameMs:stats(frames),submitMs:stats(part.map(row=>row[1])),stalls:frames.filter(t=>t>150).length,scale:part.at(-1)[2],meters:Math.round(part.at(-1)[3]),speed:Math.round(part.at(-1)[4])}
    result[id]={...report,log,work}
    console.log(id,report)
    await shot(id)
  }
  if(scenario==='horizon'){
    await visit('marked',{d:23.61,car:1,camera:1,weather:3,sky:2,l:1.763,off:true})
    await visit('first',{d:0,car:0,weather:1,sky:1,off:true})
    for(const [d,az,id,pitch,height,fov] of [[394,.935,'pines',.225,1.45,47],[590,-.86,'bank',.168,1.66,47],[20833,.412,'crinale',.415,1.35,27]]){
      await setup({d,off:true})
      await page.evaluate(async({az,pitch,height,fov})=>freezeShot(6,{azimuth:az,radius:5.7,pitch,height,fov}),{az,pitch,height,fov})
      await shot(id)
    }
  }else if(scenario==='lago'||scenario==='maple'){
    const setting={car:1,camera:1,weather:3,sky:2,l:1.763,off:true,quality:+process.env.Q||0}
    await visit('marked',{...setting,d:23.61})
    if(scenario==='maple'){
      for(const [name,ids] of [['close',[17]],['far',[0,1,2,3,4,18,19,20,21,22]],['bare',[17,0,1,2,3,4,18,19,20,21,22]]]){
        await page.evaluate(async ids=>{
          game.nature.populate(state.d,true,false,false,game.camera)
          for(const i of ids)game.nature.sets[i].total=0
          game.force=false
          await freezeShot(5)
        },ids)
        await shot(name)
      }
    }else{
      for(const d of [0,14,21,25,30,44,55,78,185,550])await visit('start'+d,{...setting,d})
      await visit('water',{...setting,d:23.61,weather:1,sky:1})
    }
  }else if(scenario==='interiorLens'){
    const car=+(process.env.MODEL??'1')
    await setup({car,camera:4,d:23.61,motion:83,weather:+process.env.WEATHER||3,sky:1,off:true})
    const update=async (id,seat,keys,n)=>{
      const camera=await page.evaluate(async({keys,n})=>{
        const m=app.menu,g=game
        try{
          app.saving=false
          for(const key of keys){
            if(key==='KeyP'&&!m.page)app.action('photo')
            else if(key==='lookBack')g.look.update({back:true},.02,false,true)
            else if(key==='return')g.look.update({},.02,false,true)
            else if(key==='pan'){
              m.gesture.start(7,400,155)
              m.gesture.move(m.orbit,7,575,330)
              m.gesture.end(7)
            }else m.key(key)
          }
        }finally{app.saving=true}
        await freezeShot(n)
        const hands=g.cockpit.root.getObjectByName('Tejas | racing gloves')
        return [m.page?m.orbit?.seat??0:-1,g.cockpit.root.visible,g.car.visible,g.camera.near,hands.visible,m.orbit?.aperture,m.orbit?.focus]
      },{keys,n})
      assert.equal(camera[0],seat)
      const cabin=seat>0||seat===-1&&id!=='lookBack'
      assert.equal(camera[1],cabin)
      assert.equal(camera[2],!cabin)
      assert.equal(camera[3],cabin?(seat>0?.038:.077):.222)
      if(cabin)assert.equal(camera[4],seat===-1)
      console.log(id,'state',camera.join(','))
      await shot(id)
    }
    await update('driver',1,['KeyP'],8)
    await update('passenger',2,['KeyC','KeyF'],16)
    await update('dials',3,['KeyC','KeyF','KeyG','KeyG'],16)
    const [download]=await Promise.all([
      page.waitForEvent('download',{timeout:17500}),
      page.evaluate(async()=>{
        app.saving=false
        await app.photo()
        app.saving=true
      })
    ])
    const png=path.join(out,'export.png')
    await download.saveAs(png)
    const data=await readFile(png)
    assert.equal(data.readUint32BE(0),0x89504e47)
    assert.match(download.suggestedFilename(),/^Ghat - Pawna Sarovar - \d+\.png$/i)
    result.export=[data.readUInt32BE(16),data.readUInt32BE(20),data.length]
    assert(result.export[0]*result.export[1]>=2070000)
    console.log('Saved',result.export)
    await update('pan',3,['pan','Minus'],16)
    await update('selector',4,['KeyC','KeyG'],16)
    await update('exterior',0,['KeyF','KeyC'],8)
    await update('lookBack',-1,['KeyP','lookBack'],4)
    await update('return',-1,['return'],6)
  }else if(scenario==='console'){
    for(const [car,id] of ['corsa','falco','strale'].entries()){
      if(process.env.MODEL!=null&&Number(process.env.MODEL)!==car)continue
      await setup({car,camera:4,d:23.61,motion:83,weather:+process.env.WEATHER||3,sky:1,off:true})
      for(const [name,x,y,z,pitch,azimuth,fov] of [
        ['wide',.292,1.099,.267,.429,-.613,63],
        ['console',-.336,1.105,.219,.52,.558,65],
        ['detail',-.288,1.012,.29,.734,.592,40],
        ['door',-.336,1.105,.219,.535,-.855,72],
        ['floor',.292,1.099,.267,.535,-.73,72]
      ]){
        await page.evaluate(async v=>{
          const [name,x,y,z,pitch,azimuth,fov]=v
          Object.assign(state,{brake:.3,throttle:.6,gear:3})
          await freezeShot(6,{x,y,z,pitch,azimuth,fov,seat:2,focus:0,aperture:0})
        },[name,x,y,z,pitch,azimuth,fov])
        await shot(id+'-'+name)
      }
    }
  }else if(scenario==='interior'){
    for(const [car,id] of ['corsa','falco','strale'].entries()){
      if(process.env.MODEL!=null&&Number(process.env.MODEL)!==car)continue
      await setup({car,camera:4,d:23.61,motion:83,weather:+process.env.WEATHER||3,sky:1,off:true})
      for(const next of ['driver','passenger','wheel','selector','outside','left','right']){
        if(next==='outside'&&car!==1)continue
        const camera=await page.evaluate(async next=>{
          const m=app.menu,g=game
          try{
            app.saving=false
            if(next==='driver')app.action('photo')
            else if(next==='left'||next==='right'){
              if(m.page)m.close()
              g.look.update({look:next==='left'?-1:1},.02,false,true)
            }else m.key('KeyC')
          }finally{app.saving=true}
          m.root.hidden=true;app.hud.root.hidden=true
          await freezeShot(6)
          return [g.cockpit.root.visible,g.car.visible,g.camera.near,g.camera.fov]
        },next)
        assert.equal(camera[0],next!=='outside')
        assert.equal(camera[1],next==='outside')
        await shot(id+'-'+next)
      }
      await page.evaluate(()=>{game.look.update({look:0},.02,false,true)})
    }
  }else if(scenario==='trim'){
    for(const [car,id] of ['corsa','falco','strale'].entries()){
      await visit(id,{car,camera:4,d:23.61,motion:83,weather:3,sky:1,off:true})
      await page.evaluate(async car=>{
        const position=game.positionCamera
        const [x,y,z,pitch,yaw,fov]=[[-.339,1.076,.177,-.331,-.017,36.8],[-.339,1.053,.195,-.352,-.018,36],[-.342,1.051,.15,-.332,-.018,34]][car]
        try{
          game.cockpit.hands=false
          game.positionCamera=function(s,orbit){
            position.call(this,s,orbit)
            const c=this.camera,root=this.cockpit.root
            c.position.set(x,y,z).applyQuaternion(root.quaternion).add(root.position)
            c.rotation.set(pitch,yaw,0,'YXZ')
            c.quaternion.premultiply(root.quaternion)
            c.near=.038;c.fov=fov
            c.updateProjectionMatrix();c.updateMatrixWorld()
            this.u.eyePos.value.copy(c.position)
          }
          await freezeShot(6)
        }finally{game.positionCamera=position;game.cockpit.hands=true}
      },car)
      await shot(id+'Detail')
    }
  }else if(scenario==='review'){
    await visit('shore5230',{d:5230,car:1,camera:1,weather:1,off:true})
    await visit('shore5238',{d:5238,car:1,camera:1,weather:1,off:true})
    await visit('corsa',{camera:4,d:170,motion:102})
    await visit('falco',{camera:4,car:1,d:4046,motion:122})
    await visit('strale',{camera:4,car:2,d:23928,sky:2,motion:98})
    await visit('road',{d:0})
    await visit('brook',{d:5240,weather:1})
    await visit('reeds',{d:4090,car:1,camera:0,weather:1})
  }else if(scenario==='detail'){
    await visit('shore5238',{d:5238,car:1,camera:1,weather:1,off:true})
    await visit('road',{d:0})
    for(const [d,az,id,pitch,height,fov,car] of [[4,1.19,'cut',.084,1.48,41,0],[5235,1.04,'ford',.321,1.48,41,0],[8822,1.72,'v1side',.091,.619,30,1],[8822,2.45,'v0quarter',.182,.619,30,0]]){
      await setup({d,car,off:true})
      await page.evaluate(async({az,pitch,height,fov})=>freezeShot(5,{azimuth:az,radius:5.7,pitch,height,fov}),{az,pitch,height,fov})
      await shot(id)
    }
    for(const [name,car,d,angle] of [['corsa',0,170,.134],['falco',1,4046,-.097],['strale',2,23926,-.182]]){
      await setup({d,car,camera:4,motion:72})
      await page.evaluate(async angle=>{
        state.steer=angle
        state.shift=.11
        await freezeShot(6)
      },angle)
      await shot(name)
    }
  }else if(scenario==='cape'){
    for(const [name,d,sky,camera,weather,car] of [
      ['mark',23.61,2,1,3,1],['forest',5238,1,1,3,1],['wet',5230,1,0,1,1],
      ['approach',20711,2,0,1,1],['sunset',22636,2,0,1,1],['costa',23650,2,1,1,1],
      ['finish',23947,2,0,1,2],['dawn',22636,1,2,1,2]
    ])await visit(name,{d,sky,camera,weather,car,off:true})
    for(const [name,d,sky] of [['tower',22636,1],['cape',23650,2],['vista',23955,1]]){
      await setup({d,camera:1,car:1,sky,weather:1,off:true})
      await page.evaluate(({d})=>{
        const g=game,c=g.camera
        const src=g.positionCamera.bind(g)
        g.positionCamera=function(s,o){
          src(s,o)
          c.fov=13
          c.lookAt(-586,177,-24782)
          c.updateProjectionMatrix();c.updateMatrixWorld()
        }
        try{
          g.force=true
          g.draw(state,0,null,true)
          for(let j=1;j<8;j++)g.refine(state,j)
        }finally{g.positionCamera=src}
      },{d})
      await shot(name)
    }
  }else if(scenario==='light'){
    for(const [name,d,sky,camera,weather,car] of [
      ['morning',0,1,0,1,0],['mark',23.61,2,1,3,1],['pines',210,1,0,1,0],
      ['squall',8837,1,3,2,1],['sound',9118,1,3,1,2],['peaks',17899,0,2,0,1],
      ['mare',20711,2,2,1,1],['sunset',22636,2,0,1,1],['costa',23650,2,1,1,1],
      ['dawn',22636,1,2,1,2]
    ])await visit(name,{d,sky,camera,weather,car,off:true})
  }else if(scenario==='weather'){
    await visit('road',{d:0,weather:0})
    await visit('bend',{d:49,weather:1,car:1})
    await visit('pines',{d:210,weather:1,off:true})
    await visit('shore5238',{d:5238,car:1,camera:1,weather:1,off:true})
    await visit('squall',{d:4660,weather:0,car:1,rain:42})
    await visit('pass',{d:17312,weather:0,car:2})
    await visit('cliff',{d:20262,weather:1,car:0})
    await visit('sunset',{d:22636,sky:2,car:1,off:true})
    await visit('stella',{d:23937,sky:2,car:2})
  }else if(scenario==='strata'){
    const shots=[[4,1.19,'cut',.084,1.48,41],[394,.935,'pines',.225,1.45,47],[590,-.86,'bank',.168,1.66,47],[17683,1.12,'pass',.073,1.372,39]]
    for(const [d,az,id,pitch,height,fov] of shots){
      await setup({d,off:true})
      await page.evaluate(async({az,pitch,height,fov})=>freezeShot(5,{azimuth:az,radius:5.7,pitch,height,fov}),{az,pitch,height,fov})
      await shot(id)
    }
  }else if(scenario==='ground'){
    await visit('marked',{car:1,camera:1,weather:3,sky:2,l:1.763,d:23.61,off:true,quality:+process.env.Q||0})
    await visit('first',{car:1,camera:1,weather:1,sky:1,l:1.763,d:23.61,off:true,quality:+process.env.Q||0})
    await visit('shore5238',{d:5238,car:1,camera:1,weather:1,off:true})
    await visit('falls',{d:4090,car:1,camera:0,weather:1})
    await visit('road',{d:0})
    for(const [d,az,id,pitch,height,fov] of [[824,-.58,'bridge',.187,2.1,50],[5235,1.04,'ford',.321,1.48,41],[4,1.19,'cut',.084,1.48,41],[394,.935,'pines',.225,1.45,47],[17683,1.12,'pass',.073,1.372,39],[5230,1.19,'shoal',.73,.39,42]]){
      await setup({d,off:true})
      await page.evaluate(async({az,pitch,height,fov})=>freezeShot(6,{azimuth:az,radius:5.7,pitch,height,fov}),{az,pitch,height,fov})
      await shot(id)
    }
  }else if(scenario==='joins'){
    await visit('shore5238',{d:5238,car:1,camera:1,weather:1,off:true})
    await visit('falls',{d:4090,car:1,camera:0,weather:1})
    await visit('road',{d:0})
    await setup({d:5235,off:true})
    await page.evaluate(async()=>freezeShot(6,{azimuth:1.04,radius:5.7,pitch:.321,height:1.48,fov:41}))
    await shot('ford')
    for(const [car,az,pitch,id] of [[2,Math.PI,.087,'v2face'],[0,2.45,.182,'v0quarter'],[1,1.72,.091,'v1side']]){
      await setup({d:8822,car,off:true})
      await page.evaluate(async({az,pitch})=>freezeShot(6,{azimuth:az,radius:5.72,pitch,height:.619,fov:30}),{az,pitch})
      await shot(id)
    }
  }else if(scenario==='river'){
    await visit('shore5238',{d:5238,car:1,camera:1,weather:1,off:true})
    await visit('falls',{d:4090,car:1,camera:0,weather:1})
    await visit('mist',{d:4062,camera:4,car:1,weather:1,motion:96})
    await visit('bend',{d:5224,car:1,camera:0,weather:1,off:true})
    await visit('road',{d:0})
    await visit('dusk',{d:0,sky:2})
    await setup({d:5235,off:true})
    await page.evaluate(async()=>freezeShot(6,{azimuth:1.04,radius:5.7,pitch:.321,height:1.48,fov:41}))
    await shot('ford')
  }else if(scenario==='lamps'){
    for(let car=2;car>=0;car--){
      await setup({d:8822,car,off:true})
      for(const [name,az,pitch,height,fov] of [['face',Math.PI,.087,.58,29],['quarter',2.45,.182,.66,33],['side',1.72,.091,.912,25]]){
        await page.evaluate(async({az,pitch,height,fov})=>freezeShot(6,{azimuth:az,radius:5.72,pitch,height,fov}),{az,pitch,height,fov})
        await shot('v'+car+name)
      }
      await setup({d:1502,car,off:true,sky:2})
      await page.evaluate(async()=>freezeShot(5,{azimuth:Math.PI-.09,radius:5.02,pitch:.083,height:.58,fov:29}))
      await shot('v'+car+'tunnel')
    }
  }else if(scenario==='woods'){
    for(const d of [0,182,390,4098,5224,5230,5238,5246]){
      await visit('shore'+d,{d,car:1,camera:1,weather:1,off:true})
    }
  }else if(scenario==='rock'){
    for(const d of [0,37,223,4062,5238,7302,11108,17322,20683,22786]){
      await visit('bank'+d,{d,camera:0,weather:1,off:true})
    }
  }else if(scenario==='seats'){
    await visit('touring',{camera:4,d:170,motion:102})
    await visit('falco',{camera:4,car:1,d:4046,motion:122})
    await visit('strale',{camera:4,car:2,d:23928,sky:2,motion:98})
    await visit('pause',{d:22302,menu:'pause',sky:2})
    await visit('grid',{d:0,menu:'race'})
    await visit('race',{mode:'race'})
    await visit('summit',{d:17274})
    await visit('pass',{d:393,camera:0,motion:175})
  }else if(scenario==='measure'){
    await setup({d:304,weather:0})
    await measure('forest','drive')
    await setup({mode:'race'})
    await measure('start','race')
    await setup({d:8839,camera:4})
    await measure('cabin','drive')
  }else if(scenario==='canopy'||scenario==='frustum'){
    // Same physical camera, simulation, temporal and shadow sample. Only
    // change the age of the visibility packet, including the wet-road pass.
    result.canopy=[]
    for(const d of [23.61,81,161,322,881,1431,3072,4090,5202,8721,10803,15360,17376,20161,22636,22954,23123,23452]){
      const camera=d===4090||d===8721?4:d===23.61||d===5202?1:0
      await setup({d,camera,car:1,sky:1,weather:1,l:1.75})
      const metrics=await page.evaluate(({d,isolate,culling})=>{
        const g=game,c=g.camera,gl=g.r.getContext()
        const frame=(offset,group='all')=>{
          const driver=g.cockpit.root.visible
          c.updateProjectionMatrix()
          g.u.canopySample.value.set(0,0)
          const grove=g.nature.groveView
          if(culling)grove.enabled=offset===0
          g.nature.populate(d+(culling?0:offset),true,false,driver,c)
          g.riva.update(g.nature,false,true,c)
          if(group==='all')g.mirror(d)
          g.visible(d,74,g.view.ahead)
          g.nature.selectPass(0)
          if(group!=='all'&&group!=='main'){
            g.nature.sets.forEach((m,k)=>{
              const tag=k<5||k===17||k>=18&&k<=22?'tree':k<11?'stone':'shrubs'
              m.visible=m.visible&&tag===group
              const preview=grove?.streams[k]?.mesh
              if(preview)preview.visible=preview.visible&&tag===group
            })
            for(const q of ['falesia','pietra','banks'])g.nature[q].root.visible=group==='stone'
          }
          g.refine(state,0)
          const out=new Uint8Array(gl.drawingBufferWidth*gl.drawingBufferHeight*4)
          gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,out)
          return out
        }
        const evaluate=group=>{
        const original=frame(-5.65,group),fresh=frame(0,group)
        let abs=0,worst=0,broken=0,x=0,y=0,top=0
        for(let i=0;i<original.length;i+=4){
          let err=0
          for(let k=i;k<i+3;k++)err=Math.max(err,Math.abs(original[k]-fresh[k]))
          abs+=err
          if(err>worst){
            worst=err
            x=i/4%gl.drawingBufferWidth
            y=gl.drawingBufferHeight-1-Math.floor(i/4/gl.drawingBufferWidth)
          }
          if(err>5){
            broken++
            if(i>original.length*.5)top++
          }
        }
        return {mean:abs*4/fresh.length,worst,broken,x,y,top}
        }
        const metrics=evaluate('all')
        if(isolate&&metrics.broken>30){
          for(const tag of ['main','tree','stone','shrubs'])metrics[tag]=evaluate(tag).broken
          g.nature.selectPass(0)
        }
        return metrics
      },{d,isolate:!!process.env.ISOLATE,culling:scenario==='frustum'})
      console.log(d,metrics)
      result.canopy.push({d,...metrics})
    }
    assert(result.canopy.every(q=>q.mean<.001&&q.broken<24),'Scenery changed at a visibility packet boundary or lens cut')
  }else if(scenario==='solids'){
    // Render the same frozen game using each submission path. Disable the
    // jitter and use the exact camera that was used in the original pass.
    result.parity=[]
    const cases=[[23.61,0],[322,1],[1440,0],[1573,4],[4090,4],[5231,1],
      [8724,4],[11149,0],[14111,4],[17376,4],[18505,1],[20100,4],[23894,4]]
    for(const [d,camera] of cases){
      const car=result.parity.length%3
      await setup({d,camera,car,sky:1,weather:1,motion:102})
      const metrics=await page.evaluate(()=>{
        const g=game,c=g.camera,gl=g.r.getContext()
        g.setFidelity(g.view,.74,.498,true)
        g.force=true
        g.draw(state,23.1,null,true)
        const frame=(join,prepass)=>{
          c.updateProjectionMatrix();c.updateMatrixWorld()
          for(const m of g.cockpit.depth)m.visible=prepass
          if(join)g.bands.begin(c)
          try{g.refine(state,0)}finally{if(join)g.bands.end()}
          const out=new Uint8Array(gl.drawingBufferWidth*gl.drawingBufferHeight*4)
          gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,out)
          return {out,calls:g.r.info.render.calls,tris:g.r.info.render.triangles}
        }
        const original=frame(false,false)
        function compare(b){
          let abs=0,worst=0,broken=0
          for(let i=0;i<original.out.length;i+=4){
            let err=0
            for(let k=i;k<i+3;k++)err=Math.max(err,Math.abs(original.out[k]-b.out[k]))
            abs+=err;worst=Math.max(worst,err)
            if(err>5)broken++
          }
          return {mean:abs*4/b.out.length,worst,broken,saved:original.calls-b.calls,extra:b.tris-original.tris}
        }
        const strips=compare(frame(true,false))
        const cabin=g.cockpit.root.visible?compare(frame(false,true)):undefined
        for(const m of g.cockpit.depth)m.visible=false
        return {strips,cabin}
      })
      console.log(d,car,JSON.stringify(metrics))
      result.parity.push({d,car,...metrics})
    }
    assert(result.parity.every(t=>t.strips.mean<.002&&t.strips.broken<24&&(!t.cabin||t.cabin.broken<4)))
  }else if(scenario==='depth'){
    result.parity=[]
    for(const d of [4,23.61,321,812,4090,5231,17376,20100,23894]){
      await setup({d,camera:d===5231?1:0,car:1,sky:2,weather:1})
      const metrics=await page.evaluate(()=>{
        const g=game,c=g.camera,gl=g.r.getContext()
        const frame=depth=>{
          if(depth)c.layers.enable(9)
          else c.layers.disable(9)
          g.refine(state,0)
          const out=new Uint8Array(gl.drawingBufferWidth*gl.drawingBufferHeight*4)
          gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,out)
          return out
        }
        const original=frame(false),fast=frame(true)
        let abs=0,worst=0,broken=0
        for(let i=0;i<original.length;i+=4){
          let err=0
          for(let k=i;k<i+3;k++)err=Math.max(err,Math.abs(original[k]-fast[k]))
          abs+=err;worst=Math.max(worst,err)
          if(err>5)broken++
        }
        return {mean:abs*4/fast.length,worst,broken}
      })
      console.log(d,metrics)
      result.parity.push({d,...metrics})
      if(d<5||d===5231)await shot('z'+d)
    }
    assert(result.parity.every(t=>t.mean<.037))
  }else if(scenario==='swap'){
    result.swaps=[]
    await setup({d:23.61})
    for(const id of [1,2,0,1,2,0]){
      const step=await page.evaluate(async id=>{
        const gl=game.r.getContext(),begin=performance.now()
        const rgb=new Uint8Array(4)
        const before=game.r.info.programs.map(p=>p.id)
        await app.select(id)
        const bound=performance.now()
        const removed=before.filter(p=>!game.r.info.programs.some(o=>o.id===p))
        app.restart(23.61,'drive')
        game.draw(state,state.time,null,true)
        gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,rgb)
        const end=performance.now()
        const linked=game.r.info.programs.filter(p=>!before.includes(p.id)).map(p=>p.id)
        const c=game.car
        const first=game.r.info.programs.filter(p=>linked.includes(p.id)).map(p=>p.cacheKey.slice(0,142))
        return {id,first,binding:Math.round(bound-begin),draw:Math.round(end-bound),removed,linked,
          model:c.data.id,actor:game.crashes.player.car===c,mirror:game.reflector.data.id,
          pristine:game.crashes.player.pristine===c.data.body&&!game.crashes.player.damaged,material:c.material.id,
          geometries:game.r.info.memory.geometries,programs:game.r.info.programs.length}
      },id)
      result.swaps.push(step)
      console.log('swap',JSON.stringify(step))
      assert.equal(step.id,step.model)
      assert.equal(step.id,step.mirror)
      assert.ok(step.actor&&step.pristine)
      if(result.swaps.length<=3)await shot('swap'+id)
    }
  }else if(scenario==='bodyDepth'){
    result.parity={}
    for(const [name,d,car,camera] of [['corsa',13,0,0],['mark',23,1,1],['forest',5235,1,1],['strale',21550,2,0],['end',23939,0,1]]){
      await setup({d,car,camera,off:true,sky:1,weather:1,motion:102})
      const metrics=await page.evaluate(async()=>{
        const g=game,s=state
        const check=(on,units)=>{
          g.bodyDepth=on
          const m=g.car.cover.material
          m.polygonOffset=units>0
          m.polygonOffsetFactor=units>0?.23:0
          m.polygonOffsetUnits=units
          g.optics.cycle=1
          g.frame=0;g.force=true
          g.draw(s,s.time,null,false)
          const b=new Uint8Array(g.mainTarget.width*g.mainTarget.height*4)
          g.r.readRenderTargetPixels(g.mainTarget,0,0,g.mainTarget.width,g.mainTarget.height,b)
          return b
        }
        let a=check(false,0),out={}
        for(const depth of [0,1,4,8,12]){
          const b=check(true,depth)
          let bad=0,alpha=0,worst=0,total=0
          for(let i=0;i<a.length;i+=4){
            if(a[i+3]!==b[i+3])alpha++
            const v=Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]))
            if(v>4)bad++
            if(v>worst)worst=v
            total+=v
          }
          out[depth]={bad,alpha,worst,total}
        }
        return out
      })
      result.parity[name]=metrics
      console.log(name,JSON.stringify(metrics))
    }
  }else if(scenario==='reconstruct'){
    for(const [name,d,car,camera] of [['corsa',13,0,0],['falco',5235,1,1],['dash',246,1,4],['strale',21550,2,0]]){
      await setup({d,car,camera,off:true,sky:1,weather:1,motion:102})
      for(const path of ['old','new','native']){
        const metrics=await page.evaluate(async({path,d})=>{
          const g=game,s=state
          const density=path==='native'?1:.48
          g.reconstruct=path==='new'
          g.bodyDepth=path!=='old'
          g.reflectionCrop=true
          g.setFidelity(g.view,density,.422,true)
          g.optics.cycle=0
          g.frame=0;g.force=true
          g.look.enabled=false
          const pause=()=>new Promise(r=>requestAnimationFrame(r))
          for(let i=0;i<30;i++){
            s.d=d+(i-29)*.47;s.time=17+i/60
            g.draw(s,s.time,null,false)
            if(!(i%3))await pause()
          }
          await pause()
          return [g.mainTarget.width,g.mainTarget.height,g.r.domElement.width,g.r.domElement.height]
        },{path,d})
        await shot(name+'-'+path)
        console.log('Resolutions',name,path,metrics)
      }
    }
  }else if(scenario==='profile'){
    result.profile={}
    const profileScenes=[['bosco',5231,1,1],['opening',14,0,0],['waterfall',4090,1,4]]
    for(const [name,d,car,camera] of profileScenes){
      if(process.env.WHICH&&!process.env.WHICH.includes(name))continue
      await setup({d,car,camera,weather:1,motion:102})
      for(const variant of (process.env.VARIANTS||'base').split(',')){
        const metrics=await page.evaluate(inspectDrive,{steps:+process.env.STEPS||36,scale:+process.env.BASE||.67,
          details:!!process.env.DETAILS,variant,fixed:d})
        result.profile[name+'_'+variant]=metrics
        const elapsed=metrics.frames.at(-1).start-metrics.frames[3].start
        console.log(name,variant,metrics.timer,metrics.disjoint,'fps',Math.round((metrics.frames.length-4)*1000/elapsed))
      }
    }
  }else if(scenario==='coast'){
    await setup({d:5184,car:1,camera:1,weather:1})
    if(process.env.CPU_TRACE)await profileHit()
    await measure('bosco','drive')
    await setup({d:0,car:0,weather:1})
    await measure('opening','drive')
    await setup({d:4035,car:1,camera:4,weather:1})
    await measure('waterfall','drive')
    if(process.env.CPU_TRACE)result.events=await page.evaluate(()=>events)
  }else if(scenario==='impact'){
    await setup({mode:'race'})
    await profileHit()
    await measure('contact','race')
    result.events=await page.evaluate(()=>events)
    console.log('Longest frames',result.events.slice().sort((a,b)=>b.ms-a.ms).slice(0,3))
    assert(result.shots.contact.damage>0)
  }else if(scenario==='tyres'){
    const view={azimuth:1.28,radius:5.2,height:.58,pitch:.158,fov:33}
    for(const id of [0,1,2]){
      await setup({d:100,car:id,weather:1,sky:0})
      const status=await page.evaluate(async({view})=>{
        Object.assign(state,{vel:42,yaw:.28,l:3.79,sideVel:14,started:true,runTime:2,time:2})
        for(let i=0;i<42&&!state.ride.burstMask;i++)state.tick()
        await freezeShot(1,view)
        for(let i=0;i<9;i++)state.tick()
        await freezeShot(3,view)
        app.hud.update(state,performance.now(),0)
        return {mask:state.ride.burstMask,particles:game.crashes.fragments.active.length,
          delta:state.contact?.deltaV,fold:[...game.car.params.tyreFold.value],text:document.querySelector('#signal').textContent}
      },{view})
      console.log('Sidewall',id,status)
      assert.ok(status.mask&&status.fold.some(v=>v>.005)&&status.particles)
      await shot('release-'+id)
      await page.evaluate(async()=>{
        for(let j=0;j<7;j++){
          for(let i=0;i<9;i++)state.tick()
          await freezeShot(1)
        }
        app.hud.update(state,performance.now(),0)
        await freezeShot(3)
      })
      await shot('road-'+id)
      await page.evaluate(async()=>{
        app.hud.root.hidden=true
        // Inspect the damaged right side in the open lane after the real
        // contact. This keeps the diagnostic lens outside the guardrail.
        const pose={l:state.l,yaw:state.yaw}
        state.l=-1.52;state.yaw=0
        await freezeShot(5,{azimuth:-2.06,radius:4.87,height:.59,pitch:.082,fov:35})
        Object.assign(state,pose)
      })
      await shot('wheel-'+id)
      await page.evaluate(async()=>{
        const pose={l:state.l,yaw:state.yaw}
        state.l=-1.82;state.yaw=0
        await freezeShot(5,{azimuth:-1.55,radius:4.41,height:.44,pitch:.044,fov:25,shift:-.275})
        Object.assign(state,pose)
      })
      await shot('casing-'+id)
      const repaired=await page.evaluate(async()=>{
        state.recover()
        app.hud.root.hidden=false
        app.hud.update(state,performance.now(),0)
        await freezeShot(2)
        return [state.ride.burstMask,...game.car.params.tyreFold.value,Number(!document.getElementById('signal').hidden)]
      })
      assert.ok(repaired.every(v=>v===0))
    }
  }else if(scenario==='crash'){
    await setup({d:3443,car:1})
    await page.evaluate(async()=>{
      Object.assign(state,{vel:58.3,yaw:-.714,l:-1.55,started:true,runTime:2,time:2})
      for(let i=0;i<78&&!state.wrecked;i++)state.tick()
      await freezeShot(1)
      for(let i=0;i<7;i++)state.tick()
      await freezeShot(2)
      app.hud.update(state,performance.now(),0)
    })
    await shot('impact')
    await page.evaluate(async()=>{
      for(let i=0;i<4;i++){for(let j=0;j<14;j++)state.tick();await freezeShot(1)}
      await freezeShot(4)
      app.hud.update(state,performance.now(),0)
    })
    await shot('critical')
    await page.evaluate(async()=>{
      app.hud.root.hidden=true
      await freezeShot(5,{azimuth:2.41,radius:5.74,height:.59,pitch:.279,fov:36})
    })
    await shot('dent')
    await page.evaluate(async()=>{
      game.camIndex=4;app.hud.root.hidden=false
      app.hud.updatePrefs({...app.prefs,camera:4})
      state.incident=null
      await freezeShot()
    })
    await shot('glass')
    await page.evaluate(async()=>{
      app.action('recover');game.camIndex=0
      app.hud.updatePrefs({...app.prefs,camera:0})
      app.hud.update(state,performance.now(),0)
      await freezeShot()
    })
    await shot('repair')
    assert(result.shots.impact.damage>0)
    assert.equal(result.shots.repair.damage,0)
  }else if(scenario==='screen'){
    await visit('game',{d:173,car:0,motion:163})
    await visit('startingGrid',{mode:'race'})
    for(const menu of ['pause','settings','garage','race','controls','route'])await visit(menu,{d:8106,car:1,menu})
    await visit('reduced',{d:17246,layout:1,motion:226})
    if(process.env.TOUCH){
      assert(await page.evaluate(()=>document.querySelector('.instruments').getBoundingClientRect().bottom<=document.querySelector('.touchDrive').getBoundingClientRect().top))
      await page.locator('[data-do="camera"]').tap()
      assert.equal(await page.evaluate(()=>app.prefs.camera),1)
      await page.locator('[data-do="pause"]').tap()
      await page.locator('[data-action="settings"]').tap()
      const scroller=page.locator('.settings nav')
      assert(await scroller.isVisible())
      await scroller.evaluate(n=>{n.scrollTop=n.scrollHeight})
      assert(await scroller.evaluate(n=>n.scrollHeight-n.clientHeight-n.scrollTop<=1))
      await page.locator('[data-action="tab-4"]').tap()
      assert(await page.locator('[data-action="set-steering"]').isVisible())
      await page.locator('[data-action="tab-0"]').tap()
      assert(await page.locator('[data-action="set-quality"]').isVisible())
      await page.locator('[data-action="back"]').last().tap()
      assert(await page.locator('.pause nav').isVisible())
      await page.setViewportSize({width:375,height:812})
      await visit('portrait',{mode:'race'})
      await visit('paint',{menu:'garage',car:1})
      await visit('profile',{menu:'workshop',car:1})
      await visit('thin',{menu:'settings',car:1})
    }
  }else throw Error('Unknown test selection')
  assert.equal(result.errors.length,0,result.errors.join('\n'))
}finally{
  clearTimeout(timeout)
  await browser.close()
  result.ended=new Date()
  await writeFile(path.join(out,'result.json'),JSON.stringify(result,null,2))
  console.log('Warnings',result.warnings.slice(0,4),'Errors',result.errors)
}
