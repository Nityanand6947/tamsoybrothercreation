// Silent checks. "node tools/check-audio.mjs --browser --clips" adds a
// muted headless Chrome pass over the minified module, plus short PCM takes
// under temp. Use --motion --clips without a browser for the three cars,
// guardrail strike, race grid and severe collision. Set HOST to check
// the running development modules as well.
// Pass --sites for just the roadside signal and geometry checks in Node.
// Pass --motion for silent powertrain, contact and rival checks alone.
import assert from 'node:assert/strict'
import {mkdir,readFile,unlink,writeFile} from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {gunzipSync} from 'node:zlib'
import {engineBank,MotorSynth,motorWorklet} from '../src/engine.js'
import {readFunivia,sampleCarrier} from '../src/funivia.js'
import {Drive} from '../src/drive.js'
import {AudioDirector,tracks} from '../src/audio.js'
import {climate} from '../src/climate.js'
import {createGlassState} from '../src/cockpit-weather.js'
import {SonicState,railAt} from '../src/sonic-state.js'
import {setup} from '../src/chassis.js'
import {smooth} from '../src/route.js'
import {checkMotion} from './check-audio-motion.mjs'

const here=fileURLToPath(new URL('../',import.meta.url))
const tmp=name=>path.join(here,'temp','sonic-'+name)
const clips=process.argv.includes('--clips')
const db=x=>+(20*Math.log10(Math.max(1e-12,x))).toFixed(2)
const {min,max,abs,sqrt}=Math
if(clips||process.argv.includes('--browser'))await mkdir(path.join(here,'temp'),{recursive:true})

function wave(L,R,rate){
  const n=L.length,b=Buffer.alloc(44+4*n)
  b.write('RIFF',0);b.writeUInt32LE(36+4*n,4);b.write('WAVEfmt ',8)
  b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(2,22)
  b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*4,28);b.writeUInt16LE(4,32)
  b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(4*n,40)
  const pcm=x=>Math.round(min(1,max(-1,x))*32767)
  for(let i=0;i<n;i++){
    b.writeInt16LE(pcm(L[i]),44+4*i)
    b.writeInt16LE(pcm(R[i]),46+4*i)
  }
  return b
}

function stats(L,R=L,i0=0,end=L.length){
  let peak=0,sum=0,dc=0,diff=0,delta=0,stereo=0
  for(let i=i0;i<end;i++){
    const l=L[i],r=R[i],m=(l+r)*.5
    sum+=.5*(l*l+r*r)
    peak=max(peak,abs(l),abs(r))
    dc+=m
    stereo+=(l-r)**2
    if(i>i0){
      delta=max(delta,abs(l-L[i-1]),abs(r-R[i-1]))
      diff+=.5*((l-L[i-1])**2+(r-R[i-1])**2)
    }
  }
  const n=end-i0,rms=sqrt(sum/n)
  assert(Number.isFinite(rms),'Non-finite signal')
  return {rms:db(rms),peak:db(peak),dc:db(abs(dc/n)),stereo:db(sqrt(stereo/n)),detail:db(sqrt(diff/n)),step:db(delta)}
}

function sweep(rate,car,bank,duration=4.8){
  const s=new Drive(),sonic=new SonicState(),voice=new MotorSynth(rate,bank)
  s.select(car)
  s.nearby=[]
  const sr=setup[car].redline
  const frames=Math.ceil(duration*rate/128)*128
  const L=new Float32Array(frames),R=L.slice()
  const other={active:true,sign:-1,throttle:.34,speed:22,l:-1.84,id:1}
  const start=process.cpuUsage()
  let sync=0
  for(let i=0;i<frames;i+=128){
    const t=i/rate
    if(t>=sync){
      sync+=1/60
      const u=smooth(.394,1.71,t),v=smooth(1.71,1.85,t)
      const w=smooth(1.846,2.77,t),coast=smooth(2.84,4.52,t)
      const rpm=933+(sr*.973-933)*u-sr*.393*v+sr*.421*w
      const gas=smooth(.364,.452,t)*smooth(2.81,2.9,5.71-t)
      s.rpm=rpm*(1-coast)+933*coast
      s.throttle=s.driveLoad=gas
      s.shiftLength=.141;s.shift=t>=1.71?max(0,1.851-t):0
      s.vel=(26*u+28*w)*(1-coast)
      s.slip=smooth(3.043,3.291,t)*smooth(3.863,3.33,t)
      s.abs=smooth(3.007,3.321,t)*smooth(4.29,3.731,t)
      s.d=330+t*20
      s.time=t
      other.d=s.d+74*(2.224-t)
      if(t>1.8&&t<2.8)s.nearby[0]=other
      else s.nearby.length=0
      voice.set(sonic.sample(s,t>3.95?4:0))
    }
    voice.process(L.subarray(i,i+128),R.subarray(i,i+128))
  }
  const use=process.cpuUsage(start)
  const cpu=+((use.user+use.system)/(10000*duration)).toFixed(2)
  const levels=stats(L,R)
  assert(levels.rms> -28&&levels.rms< -9,'Motion has unexpected level')
  assert(levels.peak<-.3,'Motor approaching digital full scale')
  assert(levels.dc< -47,'Motor has DC offset')
  assert(levels.stereo> -38,'Lost stereo image')
  assert(levels.step< -9,'Large high-frequency transient')
  const idle=stats(L,R,Math.floor(.075*rate),Math.floor(.35*rate)).rms
  const pull=stats(L,R,Math.floor(1.091*rate),Math.floor(1.647*rate)).rms
  assert(pull-idle>4&&idle> -39,'Idle or load response lost')
  voice.set(0)
  const l=L.slice(0,128),r=l.slice()
  for(let j=0;j<rate*.25;j+=128)voice.process(l,r)
  assert(l.every(x=>x===0)&&r.every(x=>x===0),'Mute stuck')
  voice.set(1)
  for(let j=0;j<32;j++)voice.process(l,r)
  assert(stats(l,r).rms> -58,'Resume stuck')
  return {L,R,metrics:{rate,car,idle,pull,...levels,cpu}}
}

function signalChecks(){
  const s=new Drive(),state=new SonicState()
  assert(state.sample(s).every(Number.isFinite))
  Object.assign(s,{d:521,l:1.75,vel:54,driveLoad:.876,rpm:6300,throttle:1})
  const t={active:true,sign:-1,d:544,l:-1.86,speed:21,throttle:.45,id:0}
  s.nearby=[t]
  const before=state.sample(s).slice()
  t.d=s.d
  const alongside=state.sample(s).slice()
  t.d=498
  const after=state.sample(s).slice()
  assert(before[22]>alongside[22]&&alongside[22]>after[22],'Doppler direction')
  assert(before[21]<alongside[21]&&alongside[21]>after[21]&&alongside[23]<-.5,'Near pass stereo')
  const second={...t,id:1,d:s.d+32,l:2,sign:1}
  s.nearby.push(second)
  state.sample(s)
  second.d=s.d+4;s.nearby.reverse()
  state.sample(s)
  assert(state.voices[0]===t&&state.voices[1]===second,'Traffic swapped oscillators')
  s.nearby=[]
  assert.equal(state.sample(s)[21],0)
  state.water=x=>x>s.l?1:0
  assert(state.sample(s)[30]>.48,'Right wheels should make more spray')
  state.water=x=>x<s.l?1:0
  assert(state.sample(s)[30]<-.48,'Left wheels should make more spray')
  assert(railAt(28,-1)&&!railAt(28,1)&&!railAt(1531,-1),'Roadside fixture mismatch')
  s.d=8208.227
  assert(state.sample(s)[35]>state.packet[36],'Khopoli fountain is left of the car')
  s.d=1531
  const tunnel=state.sample(s,4)
  assert(tunnel[14]===1&&tunnel[5]<before[5]&&state.tunnel>.9)
  s.d=734
  assert(state.sample(s)[15]>.9)
  s.impact(16,1)
  assert(state.sample(s)[17]>.99&&state.packet[10]===0)
  s.wreckTime=4.6
  assert.equal(state.sample(s)[17],0)
  s.recover()
  assert.equal(state.sample(s)[10],1)
  let ctor
  class Worklet{constructor(){this.port={}}}
  const bank=engineBank(48000)
  new Function('registerProcessor','AudioWorkletProcessor','sampleRate',motorWorklet)((name,c)=>{ctor=c},Worklet,48000)
  const node=new ctor({processorOptions:{bank}}),l=new Float32Array(128),r=l.slice()
  const fallback=new MotorSynth(48000,bank),fl=l.slice(),fr=r.slice()
  // The blob has no module scope. Exercise both turbo types, the V10,
  // a moving opponent and changing microphones in that isolated scope.
  for(const id of [0,1,2]){
    s.select(id)
    Object.assign(s,{rpm:5340,vel:31,gear:3,driveLoad:.79,throttle:.75,rain:.36})
    s.nearby=[{...t,d:s.d+6}]
    const packet=state.sample(s,[0,4,3][id])
    node.port.onmessage({data:packet})
    fallback.set(packet)
    for(let i=0;i<12;i++){
      assert(node.process([],[[l,r]]))
      fallback.process(fl,fr)
      assert.deepEqual(l,fl);assert.deepEqual(r,fr)
    }
    assert(l.some(v=>Math.abs(v)>0))
  }
}

function wiperChecks(){
  const s=new Drive(),sonic=new SonicState(),u={rain:{value:0}}
  const early=new AudioDirector({camera:4}),glass=createGlassState(u)
  const stops=[]
  function frame(t,d,mode=2,camera=4){
    s.time=t;s.d=d
    climate(s,mode,d)
    early.prefs.camera=camera
    early.update(s)
    const p=sonic.sample(s,camera)
    assert.equal(early.sonic.packet[14],p[14],'Microphone before first gesture')
    assert(abs(s.rain-p[37])<1e-6,'Rain should already account for cover')
    if(camera!==4){
      assert(!p[38]&&!p[39]&&!p[40],'Exterior wiper')
      return
    }
    u.rain.value=s.rain
    glass.update(s)
    assert.equal(sonic.blade,glass.uniforms.phase.value,'Wiper phase')
    assert.equal(early.sonic.blade,sonic.blade,'Clock before first audio gesture')
    assert(abs(p[39]-glass.uniforms.sweep.value)<1e-6,'Wiper position')
    if(p[40])stops.push(p[40])
  }
  // Idle view at 15 fps. Complete the last return stroke on wet asphalt.
  for(let i=0;i<53;i++)frame(i/15,521,i<=33?2:1)
  assert.deepEqual(stops,[1,-1,1,-1,1,-2])
  assert.equal(sonic.blade,0)
  assert(sonic.packet[5]>.99&&!sonic.packet[37],'After-rain surface')
  // Cover, camera changes, a repair, a clock reset, variable rainfall.
  stops.length=0
  for(let i=0;i<139;i++){
    if(i===90){sonic.reset();glass.repair()}
    frame(8+i/36,1392+i*2,2,i>27&&i<47?0:4)
    if(i===70)assert.equal(sonic.packet[37],0,'Tunnel roof')
  }
  frame(0,4065,0)
  for(let i=1;i<=180;i++)frame(i/24,4065+i*7,0)
  assert(stops.length>=7&&!early.ac)
  glass.uniforms.fissures.value.dispose()
}

function rainChecks(rate,bank){
  // The dry reference has identical wet tyres, engine, pose and seed.
  // Subtract it to inspect only the weather from the actual motor path.
  const s=new Drive(),sonic=new SonicState()
  const wet=new MotorSynth(rate,bank),dry=new MotorSynth(rate,bank)
  const frames=Math.ceil(7.5*rate/128)*128
  const L=new Float32Array(frames),R=L.slice()
  const l=L.slice(0,128),r=l.slice(),ref=sonic.packet.slice()
  s.nearby=[]
  s.wetness=1;s.d=521
  let next=0,stops=0
  for(let i=0;i<frames;i+=128){
    const t=i/rate
    if(t>=next){
      next+=1/30
      s.time=t
      s.rain=t<1||t>=5.58?0:t<2?.16:1
      s.vel=t>=4.6&&t<5.58?68:0
      const p=sonic.sample(s,t>=3.3?4:0)
      if(p[40])stops++
      ref.set(p);ref.fill(0,37,41)
      wet.set(p);dry.set(ref)
    }
    wet.process(L.subarray(i,i+128),R.subarray(i,i+128))
    dry.process(l,r)
    for(let j=0;j<128;j++){L[i+j]-=l[j];R[i+j]-=r[j]}
  }
  const take=(a,b)=>stats(L,R,Math.floor(a*rate),Math.floor(b*rate))
  const overall=stats(L,R)
  const drizzle=take(1.2,2),storm=take(2.26,3.3),cab=take(3.54,4.6),speed=take(4.85,5.58)
  assert.equal(take(0,1).peak,-240,'Rain on wet pavement only')
  assert.equal(take(7.3,7.5).peak,-240,'Weather tail after parking')
  assert(stops>=5&&take(5.93,6.16).rms> -58,'Missing final return stroke')
  assert(drizzle.rms> -61&&storm.rms-drizzle.rms>8,'Rain intensity')
  assert(storm.rms> -41&&storm.rms< -31&&storm.stereo> -42,'Exterior rain')
  assert(cab.rms-storm.rms>1.3&&speed.rms>cab.rms,'Panel rain and windscreen speed')
  assert(cab.detail-cab.rms<storm.detail-storm.rms-2,'Glass treble damping')
  assert(overall.dc< -65&&overall.step< -12&&overall.peak< -5,'Weather transient')
  // A downpour should leave no drops queued across a mute.
  s.rain=1
  wet.set(sonic.sample(s,4))
  for(let i=0;i<.23*rate;i+=128)wet.process(l,r)
  wet.set(0)
  for(let i=0;i<.23*rate;i+=128)wet.process(l,r)
  assert.equal(stats(l,r).peak,-240)
  assert(!wet.weather.tail&&!wet.weather.ringL.some(Boolean)&&!wet.weather.ringR.some(Boolean))
  wet.set(ref);wet.set(1);wet.process(l,r)
  assert.equal(wet.weather.tail,0,'Stale rain after unmuting')
  return {L,R,row:{rate,drizzle:drizzle.rms,storm:storm.rms,cabin:cab.rms,speed:speed.rms,peak:overall.peak,stops}}
}

function fingerprintChecks(){
  const bank=engineBank(48000),s=new Drive(),sonic=new SonicState()
  s.nearby=[]
  sonic.water=()=>1
  function steady(car,speed,wet,camera){
    const synth=new MotorSynth(48000,bank)
    const L=new Float32Array(24064),R=L.slice()
    s.select(car)
    s.driveLoad=s.throttle=speed?.08:.8
    s.rpm=3600;s.wetness=wet;s.vel=speed
    synth.set(sonic.sample(s,camera))
    for(let i=0;i<L.length;i+=128)synth.process(L.subarray(i,i+128),R.subarray(i,i+128))
    return L.subarray(12000,24000)
  }
  // At 3600 RPM there are 180 firings/sec on both sixes and 300 on the
  // ten. The V6's 90/150-degree cadence produces strong half-orders. Test
  // the entire harmonic family instead of one resonance of the silencer.
  function at(buf,hz){
    let c=0,s=0
    for(let i=0;i<buf.length;i++){
      const a=i*hz*Math.PI/24000
      c+=buf[i]*Math.cos(a);s+=buf[i]*Math.sin(a)
    }
    return db(Math.hypot(c,s)/buf.length)
  }
  const [flat,ten,six]=[0,1,2].map(id=>steady(id,0,0,0))
  const family=(buf,hz)=>10*Math.log10(hz.reduce((e,f)=>e+10**(at(buf,f)/10),0))
  const main=[180,360,540,720,900],half=[90,270,450,630,810]
  for(const a of [flat,six])assert(family(a,[...main,...half])>at(a,300)+13)
  assert(at(ten,300)>at(ten,180)+12)
  const cadence=a=>family(a,half)-family(a,main)
  assert(cadence(flat)<-5&&cadence(six)>3&&cadence(six)-cadence(flat)>12,
    'The sixes have lost their distinct cadences')
  const dry=stats(steady(0,44,0,0))
  const wet=stats(steady(0,44,1,0))
  const cabin=stats(steady(0,44,1,4))
  assert(wet.detail>dry.detail+4,'Puddles need more tyre spray')
  assert(cabin.detail<wet.detail-5&&cabin.rms>wet.rms-8,'Cabin perspective')
  // Hold speed and blade position fixed to isolate body transmission.
  s.time=.202;s.vel=0;s.rain=1
  const pose=sonic.sample(s,4),delta=pose.slice().fill(0)
  const shells=[0,1,2].map(id=>{
    const rain=new MotorSynth(48000,bank).weather
    const L=new Float32Array(16384),R=L.slice()
    for(let i=0;i<L.length;i+=128)rain.add(L.subarray(i,i+128),R.subarray(i,i+128),pose,delta,1,1,id)
    return stats(L,R).rms
  })
  assert(shells[2]>shells[1]&&shells[1]>shells[0]&&shells[2]-shells[0]<1.7,'Cabin insulation')
}

async function siteChecks(){
  const a=new AudioDirector({}),sonic=a.sonic,s=new Drive()
  s.nearby=[]
  function at(d,vel=0,l=1.84,time=0,camera=0){
    Object.assign(s,{d,vel,l,time})
    return sonic.sample(s,camera).slice()
  }
  const river=at(4235),left=at(4235,0,-2.8)
  assert(river[41]>.6&&river[41]>left[41]*1.3&&river[43]>.4,'Creek reach')
  assert(!at(4800)[41]&&at(5037)[41]>.5&&!at(5037,71)[41],'Creek extent or wind masking')
  s.lat=9
  assert(at(4235)[44]>1.014,'Moving towards the water')
  s.lat=-9
  assert(at(4235)[44]<.986,'Moving away from the water')
  s.lat=0
  const shore=at(23925),bridge=at(17930)
  assert(shore[46]>.81&&shore[43]<-.4&&at(521)[46]<.01,'Shore or forest occlusion')
  assert(bridge[45]>1.4*at(17680)[45]&&at(768)[49]>.9,'Viaduct wind')
  assert(at(746,26)[44]>1.04&&at(793,26)[44]<.96,'Cable fan Doppler')
  assert(!at(17233)[47],'Unexpected lift without survey')
  let bytes=await readFile(path.join(here,'public/models/funivia.bin'))
  if(bytes[0]===31)bytes=gunzipSync(bytes)
  const {root,run}=readFunivia(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength))
  root.traverse(o=>{o.geometry?.dispose();o.material?.dispose()})
  await a.surfaceMaps(null,null,run)
  const {events,period}=sonic.sites.lift
  assert.equal(events.length,48)
  const cabin={}
  for(const e of events){
    let distance=Infinity
    for(let i=0;i<run.cabins;i++){
      sampleCarrier(run,e.at,i,cabin)
      distance=min(distance,Math.hypot(cabin.t-e.t,cabin.h-e.h,cabin.q-e.q))
    }
    assert(distance<.001,'Lift contact out of step with mesh')
  }
  const lift=at(17233)
  assert(lift[48]-at(17233,0,1.84,4)[48]>.5,'Passing cabin')
  at(run.origin)
  const count=[15,60].map(fps=>{
    const n=Math.ceil(fps*period)
    let taps=0
    const cues={roller(g,t,pan,pitch){
      assert(g>0&&t>=0&&t<.3&&abs(pan)<1&&pitch===1)
      taps++
    }}
    for(let i=1;i<=n;i++)sonic.sites.rollers((i-1)*period/n,i*period/n,cues)
    const actual=taps
    sonic.sites.rollers(0,period,cues)
    assert.equal(taps,actual,'Seek should not play skipped contacts')
    return taps
  })
  assert(count[0]===count[1]&&count[0]>=32,'Missed or duplicated contacts')
  return {river,left,cabin:at(4235,0,1.84,0,4),moving:at(4235,32),lift,bridge,shore,tunnel:at(1531)}
}

async function ambienceChecks(rate,bank,scenes){
  const items=Object.entries(scenes)
  const n=Math.ceil(rate*.821/128)*128
  const L=new Float32Array(n*items.length),R=L.slice()
  const level={},row={rate}
  for(const [k,[name,p]] of items.entries()){
    const field=new MotorSynth(rate,bank).field
    const delta=p.slice().fill(0),start=n*k,end=start+n
    for(let i=start;i<end;i+=128)field.add(L.subarray(i,i+128),R.subarray(i,i+128),p,delta,1,1)
    const m=level[name]=stats(L,R,start,end)
    if(['river','lift','bridge','shore'].includes(name))row[name]=m.rms
    assert(m.peak< -8&&m.dc< -66&&m.step< -17,'Roadside transient or DC')
    if(name==='river'||name==='shore'){
      const side=stats(R,R,start,end).rms-stats(L,L,start,end).rms
      assert(name==='river'?side>6:side< -6,'Water direction')
    }
    for(let i=0;i<rate*.02;i++){
      const gain=i/(rate*.02)
      L[start+i]*=gain;R[start+i]*=gain
      L[end-1-i]*=gain;R[end-1-i]*=gain
    }
  }
  assert.equal(level.tunnel.peak,-240)
  assert(level.cabin.rms<row.river-5&&level.moving.rms<row.river-3)
  assert(row.river>level.left.rms+2&&row.river< -30)
  assert(row.shore> -46&&row.bridge> -48&&row.lift> -46)
  if(clips&&rate===48000)await writeFile(tmp('landmarks.wav'),wave(L,R,rate))
  return row
}

signalChecks()
const quick=process.argv.includes('--quick')
const sitesOnly=process.argv.includes('--sites')
const motionOnly=process.argv.includes('--motion')
if(motionOnly||(!quick&&!sitesOnly)){
  fingerprintChecks()
  const take=checkMotion(engineBank(48000),stats,clips)
  console.table(take.rows)
  if(clips)for(const {name,L,R} of take.clips)await writeFile(tmp(name+'.wav'),wave(L,R,48000))
}
if(!motionOnly)await checkEnvironment()

async function checkEnvironment(){
  const rainRows=[],rows=[],places=[]
  if(!sitesOnly)wiperChecks()
  const scenes=await siteChecks()
  for(const rate of quick?[48000]:[44100,48000,96000]){
    const bank=engineBank(rate)
    places.push(await ambienceChecks(rate,bank,scenes))
    if(sitesOnly)continue
    const rain=rainChecks(rate,bank)
    rainRows.push(rain.row)
    if(clips&&rate===48000)await writeFile(tmp('rain.wav'),wave(rain.L,rain.R,rate))
    if(!quick){
      for(let i=0;i<3;i++){
        const {L,R,metrics}=sweep(rate,i,bank)
        rows.push(metrics)
        if(clips&&rate===48000)await writeFile(tmp('motor-'+i+'.wav'),wave(L,R,rate))
      }
    }
  }
  if(!sitesOnly)console.table(rainRows)
  console.table(places)
  if(!quick){
    for(const k of ['river','shore','bridge','lift']){
      const rms=places.map(r=>r[k])
      assert(max(...rms)-min(...rms)<2.1,'Ambience sample-rate drift')
    }
  }
  if(!quick&&!sitesOnly){
    for(const k of ['storm','cabin','speed']){
      const rms=rainRows.map(r=>r[k])
      assert(max(...rms)-min(...rms)<2.1,'Rain sample-rate drift')
    }
    for(const car of [0,1,2]){
      const rms=rows.filter(r=>r.car===car).map(r=>r.rms)
      assert(max(...rms)-min(...rms)<2.1,'Sample rate drift')
    }
    console.table(rows)
  }

  if(!sitesOnly&&process.argv.includes('--browser'))await browserChecks()
}

async function browserChecks(){
  const {chromium}=await import('playwright')
  const {build}=await import('vite')
  const entry='sonic-check-entry.js'
  const result=await build({
    root:here,configFile:false,logLevel:'error',esbuild:{legalComments:'none'},
    plugins:[{
      name:'audio-check',
      resolveId(id){if(id.endsWith(entry))return '\0'+entry},
      load(id){
        if(id==='\0'+entry)return [
          'export * from "/src/audio.js";','export * from "/src/engine.js";',
          'export {Drive} from "/src/drive.js";'
        ].join('\n')
      }
    }],
    build:{write:false,minify:'esbuild',lib:{name:'AudioCheck',entry,formats:['iife']}}
  })
  const js=(Array.isArray(result)?result[0]:result).output.find(item=>item.type==='chunk').code
  const fixture=tmp('test-'+process.pid+'.html')
  const main='<meta charset=utf-8><title>Silent test</title><button>Start</button>'
  const samples=[]
  for(const track of tracks.slice(0,2)){
    const bytes=await readFile(path.join(here,'public','sound',track+'.mp3'))
    samples.push(['sound/'+track+'.mp3',bytes.subarray(0,320000).toString('base64')])
  }
  const injection='globalThis.__ghatFiles={}; for(const [key,b64] of '+JSON.stringify(samples)+')'+
    '__ghatFiles[key]=URL.createObjectURL(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"audio/mpeg"}))'
  const browser=await chromium.launch({
    channel:'chrome',headless:true,
    args:['--mute-audio','--disable-gpu','--renderer-process-limit=1']
  })
  try{
    await writeFile(fixture,main+'<script>'+injection+'</script><script>'+js+'</script>')
    const file=pathToFileURL(fixture).href
    for(const mode of [...(process.env.HOST?['dev']:[]),'portable','fallback']){
      const p=await browser.newPage()
      const faults=[]
      p.on('pageerror',err=>faults.push(err.message))
      p.on('console',msg=>{if(msg.type()==='error')faults.push(msg.text())})
      if(mode==='dev'){
        const url=new URL('/sonic-check.html',process.env.HOST).href
        await p.route(url,route=>route.fulfill({contentType:'text/html',body:main}))
        await p.goto(url)
        await p.evaluate(async()=>{
          window.AudioCheck={...await import('/src/audio.js'),...await import('/src/engine.js'),...await import('/src/drive.js')}
        })
      }else await p.goto(file)
      await p.evaluate(mode=>{
        if(mode==='fallback')window.AudioWorkletNode=undefined
        const {AudioDirector,Drive}=window.AudioCheck
        const prefs={camera:4,track:0,muted:false,music:.38,sfx:.8}
        const a=window.director=new AudioDirector(prefs)
        const s=window.drive=new Drive((type,data)=>a.cue(type,data))
        s.rain=1
        a.apply()
        a.cue('tap')
        a.update(s)
        if(a.ac)throw Error('Created audio before first gesture')
        document.querySelector('button').onclick=()=>{
          a.start()
          a.start()
          a.cue('confirm')
          s.tick({turn:0,brake:0,throttle:1,hand:0},.2)
          a.update(s)
          window.meter=a.ac.createAnalyser()
          a.engine.connect(meter)
        }
      },mode)
      await p.locator('button').click()
      await p.waitForFunction(()=>director.music.currentTime>.083&&(director.motor||director.simple)&&director.ac.currentTime>.22,null,{timeout:13000})
      const now=await p.evaluate(()=>{
        const a=director,s=drive
        const data=new Float32Array(meter.fftSize)
        meter.getFloatTimeDomainData(data)
        const peak=Math.max(...data.map(Math.abs))
        const init={worklet:!!a.motor,api:!!a.ac.audioWorklet,reason:a.motorError,peak,rate:a.ac.sampleRate,music:a.music.currentTime}
        if(a.sonic.packet[37]!==1||!a.sonic.packet[38])throw Error('Missing downpour or sweep')
        a.bird=-1
        const chirp=a.cues.bird
        a.cues.bird=()=>{throw Error('Bird sang in heavy rain')}
        a.update(s)
        a.cues.bird=chirp
        a.cues.bird({rain:0,tunnel:0,speed:0,forest:1},s)
        if(!a.cues.flock)throw Error('Missing spatial source')
        a.cues.bell({d:9065,l:1.75,vel:54})
        a.cues.positionBell({d:9128,l:1.75,vel:54})
        for(let i=0;i<4;i++){
          s.impact(20,1)
          a.update(s)
          a.cue('finish')
          a.cue('tap')
        }
        init.voices=a.cues.ids.size
        a.paused(true)
        const original=a.music
        original.dispatchEvent(new Event('ended'))
        if(a.i!==1||a.music===original)throw Error('Track advance failed')
        original.dispatchEvent(new Event('ended'))
        if(a.i!==1)throw Error('A stale media event skipped an extra track')
        a.switchTrack(0)
        a.switchTrack(1)
        return init
      })
      assert.equal(now.worklet,mode!=='fallback',JSON.stringify({now,faults}))
      assert(now.peak>.001&&now.peak<1,JSON.stringify(now))
      assert(now.voices<=72)
      await p.waitForFunction(()=>director.music.currentTime>.075&&!director.motorActive,null,{timeout:12000})
      await p.evaluate(()=>director.sleep(true))
      await p.waitForFunction(()=>director.ac.state==='suspended'&&director.music.paused)
      await p.evaluate(()=>{
        const a=director,s=drive
        a.sleep(false);a.paused(false)
        a.prefs.camera=4
        s.recover()
        s.select(2)
        a.update(s)
        a.prefs.muted=true
        a.apply()
        // Change weather and cross a stop while the effects bus is off.
        s.rain=0;s.time+=.55;a.update(s)
        s.rain=.97;s.time+=.23;a.update(s)
        s.time+=.23;a.update(s)
        if(a.sonic.packet[40]!==1)throw Error('Muted wiper clock lost')
      })
      await p.waitForFunction(()=>director.music.paused&&!director.motorActive&&director.cues.ids.size===0&&!director.cues.ring&&!director.cues.flock,null,{timeout:5500})
      await p.evaluate(()=>{
        const a=director
        a.prefs.muted=false
        a.apply()
        const target=a.simple?.synth.target
        if(target&&(target[40]||Math.abs(target[37]-.97)>.001))throw Error('Stale stop or weather after resume')
        a.start()
      })
      await p.waitForFunction(()=>!director.music.paused&&director.motorActive&&director.ac.state==='running')
      const outcome=await p.evaluate(async()=>{
        const a=director
        a.paused(true)
        a.sleep(true)
        await a.ac.close()
        return {deck:a.i,queued:a.simple?.queue.size||0,camera:a.sonic.packet[14]}
      })
      assert.deepEqual(outcome,{deck:1,queued:0,camera:1})
      if(mode==='portable'){
        await renderCalls(p)
        await renderWorld(p)
        await stressMix(p)
      }
      if(mode==='dev'){
        const mask=await p.evaluate(async()=>{
          const {weather,fields}=await (await import('/src/light.js')).fetchMaps(['weather','fields'])
          const {WebGLRenderer}=await import('/node_modules/three/build/three.module.js')
          const renderer=new WebGLRenderer()
          await director.surfaceMaps({weather,fields},renderer)
          renderer.dispose()
          let low=1,high=0
          for(const l of [-2.61,-1.89,1.91,2.52])for(let d=0;d<120;d+=.22){
            const wet=director.sonic.water(l,d)
            low=Math.min(low,wet);high=Math.max(high,wet)
          }
          return {low,high,mid:director.sonic.water(1.91,23.32)}
        })
        assert(mask.low<.1&&mask.high>.9&&Number.isFinite(mask.mid),JSON.stringify(mask))
        console.log('Road mask',mask)
      }
      assert.deepEqual(faults,[])
      console.log(mode,now)
      await p.close()
    }
  }finally{
    await browser.close()
    await unlink(fixture).catch(()=>{})
  }
}

// Isolate each family from the engine and score for audibility, transient
// and direction checks. Nothing in this test connects to the hardware.
async function renderCalls(p){
  const rows=await p.evaluate(async()=>{
    const {AudioDirector,Drive}=AudioCheck
    const rate=48000,ac=new OfflineAudioContext(2,rate*7.5,rate)
    const a=new AudioDirector({camera:0,music:0,sfx:.8,track:0,muted:false})
    a.initGraph(ac);a.apply()
    const s=new Drive()
    s.nearby=[]
    const events=[['grove',.09,4235],['village',1.72,8098],['mountain',3.49,17212],['coast',5.09,23922],['roller',6.9,17242]]
    const changes=events.map(([kind,t,d])=>ac.suspend(t).then(async()=>{
      try{
        a.cues.clear()
        if(kind==='roller'){
          a.cues.roller(.56,.063,-.653,.965)
          a.cues.roller(.53,.174,-.645,.951)
        }else{
          s.d=d;s.time=t
          a.sonic.sample(s)
          a.cues.bird(a.sonic,s)
          if(!a.cues.flock)throw Error('Missing call near '+d)
        }
      }finally{await ac.resume()}
    }))
    const [take]=await Promise.all([ac.startRendering(),...changes])
    const L=take.getChannelData(0),R=take.getChannelData(1)
    return events.map(([kind,t])=>{
      let left=0,right=0,peak=0,steps=0
      const start=Math.floor(t*rate),end=Math.min(start+rate*.87,L.length)
      for(let j=start;j<end;j++){
        left+=L[j]*L[j];right+=R[j]*R[j]
        peak=Math.max(peak,Math.abs(L[j]),Math.abs(R[j]))
        steps+=(L[j]-L[j-1])**2+(R[j]-R[j-1])**2
      }
      const db=q=>+(10*Math.log10(q+1e-22)).toFixed(2)
      return {kind,peak:db(peak*peak),rms:db((left+right)/(2*(end-start))),pan:db(right/left),bright:db(steps/(left+right))}
    })
  })
  console.table(rows)
  for(const row of rows)assert(row.peak< -24&&row.peak> -68&&row.rms> -81,JSON.stringify(row))
  assert(rows[0].bright>rows[1].bright+6,'Bird timbres')
  assert(rows[3].pan< -4&&rows[4].pan< -4,'Coast and left tower placement')
}

// Exercise the entire graph, including the score, with both volume sliders
// at maximum. Short offline contexts are silent even without the mute flag.
async function stressMix(p){
  const rows=await p.evaluate(async()=>{
    const {AudioDirector,Drive,MotorSynth,engineBank}=AudioCheck
    const score=await (await fetch(__ghatFiles['sound/Highline.mp3'])).arrayBuffer()
    const result=[]
    for(const sr of [44100,96000]){
      const length=Math.ceil(sr*1.17)
      const a=new AudioDirector({camera:4,music:1,sfx:1,track:1,muted:false})
      const ac=new OfflineAudioContext(2,length,sr)
      a.initGraph(ac)
      a.apply()
      const deck=ac.createBufferSource()
      deck.buffer=await ac.decodeAudioData(score.slice(0))
      deck.connect(a.score)
      deck.start(0,2.1)
      const s=new Drive(),v=new MotorSynth(sr,engineBank(sr))
      s.select(1)
      // Intentionally stack the maximum weather and tunnel levels.
      Object.assign(s,{d:1517,rain:1,time:.221,throttle:1,driveLoad:1,rpm:8760,vel:87,slip:.81,abs:.77,scrape:.94,nearby:[]})
      v.set(a.sonic.sample(s,4))
      a.room.update(a.sonic,0)
      const src=ac.createBufferSource(),buf=ac.createBuffer(2,length,sr)
      const L=buf.getChannelData(0),R=buf.getChannelData(1)
      for(let j=0;j<length;j+=128)v.process(L.subarray(j,j+128),R.subarray(j,j+128))
      src.buffer=buf
      src.connect(a.engine)
      src.start()
      const event=ac.suspend(.316).then(async()=>{
        try{
          a.cue('impact',{force:1,critical:true,deltaV:27,side:-1,traffic:true})
          a.cue('pass',2.1)
          a.cue('shift',1)
          a.cue('finish')
        }finally{await ac.resume()}
      })
      const [take]=await Promise.all([ac.startRendering(),event])
      let peak=0,power=0
      for(let c=0;c<2;c++)for(const x of take.getChannelData(c)){
        power+=x*x
        peak=Math.max(peak,Math.abs(x))
      }
      result.push({rate:sr,peak:20*Math.log10(peak),rms:10*Math.log10(power/(length*2))})
    }
    return result
  })
  for(const row of rows)assert(row.peak<-.63&&row.peak> -9&&row.rms> -25,JSON.stringify(row))
  assert(abs(rows[0].rms-rows[1].rms)<2.1,'Mix sample-rate drift')
  console.table(rows)
}

async function renderWorld(p){
  const output=await p.evaluate(async()=>{
    const {AudioDirector,Drive,MotorSynth,engineBank}=AudioCheck
    const sr=48000,frames=sr*5,ac=new OfflineAudioContext(2,frames,sr)
    const a=new AudioDirector({camera:0,track:0,muted:false,music:.38,sfx:.8})
    a.initGraph(ac)
    a.apply()
    const source=ac.createBufferSource(),score=ac.createBufferSource()
    const buf=ac.createBuffer(2,frames,sr),L=buf.getChannelData(0),R=buf.getChannelData(1)
    const car=new MotorSynth(sr,engineBank(sr)),s=new Drive()
    s.select(2)
    Object.assign(s,{d:9077,rpm:6540,vel:49,driveLoad:1,throttle:1,nearby:[]})
    for(let i=0;i<frames;i+=128){
      const t=i/sr
      s.time=t
      if(t>1.13&&t<1.46){s.scrape=.7;s.slip=.53}
      else{s.scrape=0;s.slip=0}
      if(t>=2.166){
        s.wrecked=true;s.wreckTime=t-2.166
        s.rpm=933;s.throttle=s.driveLoad=0
        s.vel=Math.max(0,49-74*s.wreckTime)
      }
      car.set(a.sonic.sample(s))
      car.process(L.subarray(i,i+128),R.subarray(i,i+128))
    }
    source.buffer=buf
    source.connect(a.engine)
    source.start()
    score.buffer=await ac.decodeAudioData(await (await fetch(__ghatFiles['sound/Afterglow.mp3'])).arrayBuffer())
    score.connect(a.score)
    score.start(0,1.2)
    a.cues.bell({d:9065,vel:54})
    const events=[
      [.28,()=>{a.cue('shift',1);a.cues.positionBell({d:9080,l:1.6,vel:54})}],
      [.69,()=>{a.cue('pass',2.43);a.cues.positionBell({d:9103,l:1.6,vel:54})}],
      [1.01,()=>a.cues.positionBell({d:9121,l:1.6,vel:53})],
      [1.13,()=>a.cue('impact',{force:.37,deltaV:3.74,side:-1,scrape:true})],
      [1.576,()=>a.room.update({packet:a.sonic.packet,tunnel:1,bridge:0,village:0,forest:0},ac.currentTime)],
      [2.166,()=>a.cue('impact',{force:1,deltaV:24,side:1,critical:true,traffic:true})],
      [4.1,()=>a.cue('finish')]
    ]
    const pending=events.map(([t,act])=>ac.suspend(t).then(async()=>{
      try{act()}finally{await ac.resume()}
    }))
    let timer
    const deadline=new Promise((_,fail)=>{timer=setTimeout(()=>fail(Error('Offline audio timed out')),20000)})
    const [result]=await Promise.race([Promise.all([ac.startRendering(),...pending]),deadline])
    clearTimeout(timer)
    let b64=''
    for(let i=0;i<2;i++){
      const data=new Uint8Array(result.getChannelData(i).buffer)
      for(let j=0;j<data.length;j+=12288)b64+=btoa(String.fromCharCode(...data.subarray(j,j+12288)))
    }
    return b64
  })
  const bytes=Buffer.from(output,'base64')
  const f=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/4)
  const L=f.subarray(0,240000),R=f.subarray(240000)
  assert.equal(R.length,L.length)
  const total=stats(L,R)
  assert(total.peak<-.63&&total.peak> -9,JSON.stringify(total))
  const scene={}
  for(const [name,from,to] of [['bridge',.2,1.1],['scrape',1.14,1.41],['tunnel',1.78,2.16],['wreck',2.168,2.69],['debris',3.2,4.1]]){
    scene[name]=stats(L,R,Math.round(from*48000),Math.round(to*48000))
  }
  console.table(scene)
  if(clips)await writeFile(tmp('world.wav'),wave(L,R,48000))
}
