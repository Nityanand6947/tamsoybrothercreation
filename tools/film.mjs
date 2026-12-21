// Capture the client renderer in fixed time. One isolated, muted browser,
// one frame in transit, one encoder. No screenshots of the desktop.
import {chromium} from 'playwright'
import {createServer} from 'node:http'
import {once} from 'node:events'
import os from 'node:os'
import {mkdir,readFile,writeFile,rename,stat,statfs} from 'node:fs/promises'
import {createReadStream} from 'node:fs'
import {spawn} from 'node:child_process'
import {randomBytes,createHash} from 'node:crypto'
import {setTimeout as delay} from 'node:timers/promises'
import assert from 'node:assert/strict'
const ensemble=process.env.GHAT_ENSEMBLE==='1'
const {shots,simulation,model,FPS,audioFrame,contactFrame,actionCuts}=await import(ensemble?'./trailer-plan.mjs':'./film-plan.mjs')
import {director} from './film-browser.mjs'
const env=process.env,mode=process.argv[2]||'boards',board=mode==='boards',trial=mode==='test'
assert(['boards','test','render'].includes(mode))
const pick=process.argv.slice(3)
const work=pick.length?shots.filter(c=>pick.includes(c.name)):shots
assert(work.length>0&&(!pick.length||work.length===pick.length))
const file=env.CANDIDATE?'temp/candidate/Ghat.html':'play/Ghat.html'
const run=env.REEL||(ensemble?'ensemble-':'')+mode
assert(/^[a-zA-Z0-9_-]+$/.test(run))
const folder='temp/film/'+run
const quality=+(env.FILM_QUALITY||(board?3:5))
const width=+(env.FILM_WIDTH||(board?864:1920)),height=width*9/16,bytes=width*height*4
const samples=+(env.FILM_SAMPLES||(board?4:ensemble?16:8))
const density=+(env.PICKS||3),limit=trial?Number(env.CLIP||18):Infinity
assert(width>=480&&width<=2304&&height%2===0&&samples>=1&&samples<=24)
assert(density>=1&&density<=9&&Number.isInteger(density))
assert(Number.isInteger(quality)&&quality>0&&quality<=5)
await mkdir(folder,{recursive:true})
const gameHash=createHash('sha256')
for await (const chunk of createReadStream(file))gameHash.update(chunk)
const revision=gameHash.digest('hex')
const scriptHash=createHash('sha256')
for(const filename of ['tools/film.mjs',...(ensemble?['tools/trailer-plan.mjs']:[]),'tools/film-plan.mjs','tools/film-browser.mjs']){
  scriptHash.update(await readFile(filename))
}
const scripts=scriptHash.digest('hex')
const entry=await stat(file)
const cap=()=>assert(os.freemem()>8*2**30,'Free memory below the capture reserve')
cap()
let next=-1,writer=null,base,open,encoderError
const id=randomBytes(24).toString('hex')
const location='/'+id+'/Ghat.html'
const post='/'+id+'/frame'
const server=createServer(async(req,res)=>{
  res.setHeader('Cache-Control','no-store')
  try{
    if(req.headers.host!==base.host){res.writeHead(403).end();return}
    if(req.method==='GET'&&req.url===location+'?diagnostics=1'){
      res.writeHead(200,{'Content-Type':'text/html;charset=utf-8','Content-Length':entry.size})
      createReadStream(file).on('error',()=>res.destroy()).pipe(res)
      return
    }
    if(req.url==='/favicon.ico'){res.writeHead(204).end();return}
    if(!writer||req.method!=='POST'||req.url!==post+'/'+next||+req.headers['content-length']!==bytes||
       req.headers.origin!==base.origin){res.writeHead(404).end();return}
    let received=0
    for await(const data of req){
      received+=data.byteLength
      assert(received<=bytes)
      if(!writer.write(data))await once(writer,'drain')
    }
    assert.equal(received,bytes)
    next++
    res.writeHead(204).end()
  }catch(e){encoderError=e;res.destroy()}
})
server.listen(0,'127.0.0.1')
await once(server,'listening')
base=new URL('http://127.0.0.1:'+server.address().port)
const errors=[]
async function setup(){
  const browser=await chromium.launch({channel:'chrome',headless:true,timeout:65000,args:[
    '--enable-gpu','--mute-audio','--use-angle=d3d11','--disable-background-networking'
  ]})
  try{
    const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1})
    await page.route(/^https?:\/\/(?!127\.0\.0\.1:)/,route=>{
      const url=route.request().url()
      if(url.startsWith('blob:')||url.startsWith('data:')||url.startsWith(base.origin+'/'))return route.continue()
      errors.push('External URL');return route.abort()
    })
    page.on('console',msg=>{
      if(msg.type()==='error')errors.push(msg.text().slice(0,1700))
      if(msg.type()==='warning'&&!msg.text().includes('ReadPixels'))console.log('Warning',msg.text().slice(0,230))
    })
    page.on('pageerror',err=>errors.push(String(err)))
    await page.goto(base.origin+location+'?diagnostics=1',{waitUntil:'domcontentloaded',timeout:65000})
    await page.waitForFunction(()=>window.ready||document.querySelector('#load.error'),null,{polling:250,timeout:110000})
    if(!await page.evaluate(()=>window.ready))throw Error(await page.locator('#loadMessage').textContent())
    const info=await page.evaluate(director)
    assert.doesNotMatch(info.gpu,/swiftshader|llvmpipe/i,'Hardware acceleration inactive')
    console.log('Engine',info,revision)
    assert(!errors.length,errors.join('\n'))
    return {browser,page,info}
  }catch(e){await browser.close();throw e}
}
// All mutable properties used by the pictures, including actual suspension,
// gear cut, moving air brake, pad temperatures and surface water history.
function snapshot(s){
  const dst={}
  for(const [key,value] of Object.entries(s)){
    if(typeof value==='number'||typeof value==='boolean')dst[key]=value
  }
  dst.ride=structuredClone(s.ride)
  return dst
}
function startEncoder(temp){
  const ff=spawn('ffmpeg',['-hide_banner','-nostdin','-v','error','-y','-threads','1','-filter_threads','1',
    '-f','rawvideo','-pix_fmt','rgba','-s',width+'x'+height,'-r',String(FPS),'-i','pipe:0',
    '-vf','vflip,format=bgr0','-an','-c:v','libx264rgb','-crf','0','-preset','ultrafast','-threads','2','-g','60',
    '-f','matroska',temp],{windowsHide:true,stdio:['pipe','ignore','pipe']})
  ff.stderr.on('data',msg=>console.error(msg.toString().slice(-320)))
  ff.stdin.on('error',e=>{encoderError=e})
  ff.on('error',e=>{encoderError=e})
  writer=ff.stdin
  return {ff,closed:once(ff,'close')}
}
async function capture(cue){
  cap()
  const disk=await statfs(folder)
  assert(disk.bsize*disk.bavail>9*2**30,'Disk reserve')
  const stem=folder+'/'+String(cue.index+1).padStart(2,'0')+'-'+cue.name
  const temp=stem+'.partial.mkv'
  const take={name:cue.name,revision,scripts,width,height,samples,quality,mode,start:cue.frame,count:0,log:[],sound:[]}
  const {page}=open
  const paint=cue.paint??+(env.TINT||1)
  const design=cue.design??(env.TRIM||'3,2,3').split(',').map(Number)
  const dims=await page.evaluate(data=>film.setShot(data),{shot:cue,quality,model:cue.model??model,width,height,paint,design})
  console.log('Set',cue.name,JSON.stringify(dims))
  take.paint=paint;take.design=design
  if(ensemble)take.model=cue.model
  const sample=simulation(cue)
  const start=performance.now()
  const heads=board?Array.from({length:density},(_,i)=>cue.frame+Math.round((density===1?.5:i/(density-1))*(cue.length-1))):
    Array.from({length:Math.min(cue.length,limit)},(_,i)=>cue.frame+i)
  if(board&&cue.crash){
    const cuts=[actionCuts[0]-1,...actionCuts,contactFrame-7,contactFrame-1,contactFrame,contactFrame+5,contactFrame+18,contactFrame+48,actionCuts[1]+35,actionCuts[2]+20]
    heads.splice(0,heads.length,...[...new Set([...heads,...cuts])].sort((a,b)=>a-b))
  }
  const output=board?null:startEncoder(temp)
  next=cue.frame
  try{
    for(const i of heads){
      if(encoderError)throw encoderError
      if(errors.length)throw Error(errors.join('\n'))
      if(!(take.count%12))cap()
      const req={samples:[],frame:i,post,still:board}
      for(let j=0;j<samples;j++){
        const fraction=((j+.5)/samples-.5)*cue.shutter
        const result=sample(i,fraction)
        const {s,cam,impacts}=result
        req.samples.push({state:ensemble?s:snapshot(s),cam,impacts})
        if(j===Math.floor(samples/2))take.sound.push(audioFrame(cue,s,cam,i,result))
      }
      const draw=performance.now()
      const data=await page.evaluate(req=>film.frame(req),req)
      const ms=performance.now()-draw
      if(!board)assert.equal(next,i+1)
      if(!board&&cue.crash){
        if(i>=contactFrame&&!data.dented)throw Error('Missing on-camera panel damage')
        if(data.fire)take.sound.at(-1).fire=true
      }
      if(board)await writeFile(stem+'-'+i+'.png',Buffer.from(data,'base64'))
      take.log.push({frame:i,ms:Math.round(ms),...(!board?data:{})})
      take.count++
      if(!(take.count%24)||board)console.log(cue.name,i,Math.round(ms)+' ms',Math.round((performance.now()-start)/100)/10+' s')
      // Release GPU time between complete exposures, especially under
      // concurrent workloads. Never queue another frame while encoding.
      if(!board)await delay(Math.max(32,Math.min(2000,Math.ceil(ms*Number(env.FRAME_REST||.28)))))
      if(board&&process.env.PREVIEW_REST)await delay(+process.env.PREVIEW_REST)
      if(!board&&take.count%60===0)await delay(850)
    }
    if(output){
      writer.end();writer=null
      const [code]=await output.closed
      if(code!==0||encoderError)throw encoderError||new Error('Encoder exited '+code)
      await rename(temp,stem+'.mkv')
    }
    assert(!errors.length,errors.join('\n'))
    take.durationMs=Math.round(performance.now()-start)
    await writeFile(stem+'.json',JSON.stringify(take,null,2))
    console.log('Captured',cue.name,take.count,take.durationMs+' ms')
  }finally{
    if(writer){writer.destroy();writer=null}
    if(output&&output.ff.exitCode==null)output.ff.kill()
  }
}
try{
  open=await setup()
  for(const cue of work){
    const alarm=setTimeout(()=>{errors.push('Shot timed out');void open.browser.close()},board?115000:32*60*1000)
    try{await capture(cue)}finally{clearTimeout(alarm)}
  }
  assert(!errors.length,errors.join('\n'))
  console.log('Finished',mode,work.length)
}finally{
  await open?.browser?.close().catch(()=>{})
  server.closeAllConnections()
  server.close()
  if(errors.length)console.error(errors.slice(0,5))
}
