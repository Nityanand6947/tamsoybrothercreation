// Run with 'ensemblePreview' to audition an edit decision list, or the name of
// the capture folder to mix the actual engine, collision, gear and camera keys.
import {readFileSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {audioSource,directory,ff,level,music,takes} from './trailer-common.mjs'
import {FPS,frames,scoreIn,contactFrame} from './trailer-plan.mjs'
import {renderStem,wave24} from './trailer-sfx.mjs'

const source=audioSource()
const name=process.argv[2]||'ensemblePreview',dir=directory(name)
const preview=name==='ensemblePreview'
const captures=preview?[]:takes(dir)
const telemetry=preview?JSON.parse(readFileSync('temp/film/ensemble/plan.json')):captures.flatMap(t=>t.sound)
const signature=createHash('sha256').update(JSON.stringify(telemetry)).digest('hex')
const file=x=>join(dir,x)
const stem=file('road.wav'),sum=file('sum.f32'),master=file('master.wav')
const sampleRate=48000,seconds=frames/FPS,count=seconds*sampleRate
const effects=renderStem(telemetry)
assert.equal(effects.stats.impacts[0],contactFrame)
writeFileSync(stem,wave24(effects))
console.log('Engine, cabin, contact and landscape',effects.stats)
function decoded(path,filters,head=0){
  // Decode from the MP3 start so the lead-in and bit reservoir stay stable
  // across FFmpeg versions. Count samples after the resampler.
  const start=Math.round(head*sampleRate)
  const res=ff(['-i',path,'-vn','-sn','-af',
    ['aresample=48000:filter_size=64','atrim=start_sample='+start+':end_sample='+(start+count),
      'asetpts=PTS-STARTPTS',...filters].join(','),'-ac','2','-f','f32le','pipe:1'])
  assert.equal(res.stdout.length,count*2*4)
  return new Float32Array(res.stdout.buffer,res.stdout.byteOffset,count*2)
}
const musicPCM=decoded(source,['highpass=f=23'],scoreIn)
const roadPCM=decoded(stem,['highpass=f=32','bass=g=1.85:f=122:t=q:w=0.76','equalizer=f=467:t=o:w=1.42:g=-3.76',
  'equalizer=f=1034:t=o:w=1.65:g=-2.83','equalizer=f=2159:t=o:w=1.23:g=-1.6',
  'equalizer=f=4388:t=o:w=1.6:g=0.56'])
function smooth(a,b,t){
  const u=Math.max(0,Math.min(1,(t-a)/(b-a)))
  return u*u*(3-2*u)
}
function envelope(points){
  let j=0
  return t=>{
    while(j+2<points.length&&points[j+1][0]<t)j++
    const [a,y]=points[j],[b,z]=points[j+1]
    return 10**((y+(z-y)*smooth(a,b,t))/20)
  }
}
// First section leaves room for the starter and the six-car launch.
// The score goes behind the torn metal and returns on the Garud's first beat.
const scoreLevel=envelope([
  [0,-9.6],[.51,-7.12],[1.23,-4.34],[1.85,-5.22],[3.32,-4.84],[4.07,-5.02],
  [5.55,-3.69],[7.92,-3.52],[8.46,-5.25],[9.63,-4.32],[10.49,-4.23],[11.74,-4.1],
  [12.26,-6.02],[13.17,-4.73],[14.12,-4.9],[15.35,-3.35],[16.77,-4.06],
  [17.36,-4.64],[18.54,-4.34],[19.85,-4.9],[20.76,-5.08],[20.988,-13.6],
  [21.37,-12.1],[21.98,-8.7],[22.87,-7.34],[23.36,-6.18],[23.76,-4.16],
  [24.36,-4.39],[25.34,-5.17],[26.32,-4.81],[27.58,-5.62],[28.69,-4.61],
  [29.73,-5.8],[30.97,-4.25],[31.86,-3.62],[32.76,-4.12],[33.25,-5.47],
  [33.82,-3.9],[34.86,-4.03],[35.67,-4.64],[36.99,-3.28],[37.4,-3.1],[40,-2.14]
])
const roadLevel=envelope([
  [0,5.6],[.58,5.32],[1.39,3.54],[2.67,1.28],[3.78,1.12],[4.4,.74],[5.16,.22],
  [5.74,-.83],[6.71,-1.34],[7.72,.44],[8.36,3.69],[9.2,1.72],[10.29,-1.23],[11.54,-1.08],
  [12.31,3.54],[13.08,.44],[14.43,1.07],[15.35,-1.04],[16.63,-.71],
  [17.04,.34],[17.71,-1.09],[18.85,.21],[19.68,2.13],[20.78,4.58],[21.01,4.42],
  [21.35,3.94],[22.71,4.69],[23.29,4.57],[23.76,.86],[24.71,-.98],[25.37,-1.87],
  [26.11,-2.36],[26.89,.59],[27.91,1.16],[28.74,-.87],[29.81,1.22],[30.91,-.68],
  [31.68,.04],[32.34,1.25],[33.2,4.32],[33.81,2.44],[34.86,-.42],[35.42,.61],
  [36.29,-.47],[37.36,-1.46],[38.16,-5.9],[38.83,-13.43],[39.64,-40],[40,-80]
])
const bus=new Float32Array(count*2),filtered=[0,0]
for(let i=0;i<count;i++){
  const t=i/sampleRate
  const musicGain=scoreLevel(t)*smooth(.012,.696,t)*smooth(40,39.364,t)
  const roadGain=roadLevel(t)*smooth(39.69,39.19,t)
  const under=smooth(20.941,21.072,t)*smooth(23.717,22.058,t)
  const one=1-Math.exp(-2*Math.PI*880/sampleRate)
  for(let k=0;k<2;k++){
    const j=2*i+k
    filtered[k]+=(musicPCM[j]-filtered[k])*one
    const song=musicPCM[j]+(filtered[k]-musicPCM[j])*under*.87
    bus[j]=song*musicGain+roadPCM[j]*roadGain
  }
}
writeFileSync(sum,Buffer.from(bus.buffer))
const pcm=['-f','f32le','-ar',String(sampleRate),'-ac','2']
const input=level(sum,pcm)
const gain=-14.03-input.lufs
const filters=['volume='+gain.toFixed(5)+'dB','aresample=192000',
  'alimiter=limit=0.821:attack=4:release=92:level=0:latency=1',
  'aresample=48000','apad=whole_len='+count,'atrim=end_sample='+count]
ff([...pcm,'-i',sum,'-af',filters.join(','),'-c:a','pcm_s24le',master])
const output=level(master)
const report={source:music.source,hash:music.hash,scoreIn,seconds,sampleRate,frames,signature,
  pictures:captures[0]?.revision,effects:effects.stats,input,gain,output}
writeFileSync(file('mix.json'),JSON.stringify(report,null,2))
console.log('Pre-master',input,'Gain',gain.toFixed(2),'Final',output)
assert(Math.abs(output.lufs+14)<.51&&output.truePeak<=-1.28)
