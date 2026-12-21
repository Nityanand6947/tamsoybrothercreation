// File and validation helpers shared by the trailer's sound and picture edit.
import {spawnSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,statSync} from 'node:fs'
import {resolve,join} from 'node:path'
import assert from 'node:assert/strict'
import {shots,frames,FPS} from './film-plan.mjs'

export const music={
  filename:'temp/music/sb_racethesun.mp3',
  hash:'b970c977d46db35139e7639d99b5e628513a900988a69f539195d5fc138e129f',
  source:'https://www.scottbuckley.com.au/library/race-the-sun/',
  license:'https://creativecommons.org/licenses/by/4.0/',
  line:"'Race The Sun' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au",
  changes:'A 30-second excerpt was edited, faded and mixed with the engine and road sounds from Ghat.'
}
export const credits=[music.line,music.source,music.license,music.changes].join('\n')
export const title='Ghat • Bhor Sandhya — Tejas Garud R'
export const movie='Ghat-Garud-R.mp4'
export function directory(id){
  assert(id&&/^[\w-]+$/.test(id),'Give a reel name')
  const dir=resolve('temp/film',id)
  mkdirSync(dir,{recursive:true})
  return dir
}
export function audioSource(){
  const file=resolve(process.env.GHAT_MUSIC||music.filename)
  const checksum=createHash('sha256').update(readFileSync(file)).digest('hex')
  assert.equal(checksum,music.hash,'Expected original MP3 from '+music.source)
  return file
}
function run(file,args,options){
  const res=spawnSync(file,args,{windowsHide:true,maxBuffer:64*1024*1024,...options})
  if(res.error)throw res.error
  if(res.status!==0)throw Error(file+' exited with '+res.status+'\n'+res.stderr?.toString().slice(-1800))
  return res
}
export function ff(args,options){
  return run('ffmpeg',['-hide_banner','-nostdin','-loglevel','error','-y','-threads','1',
    '-filter_threads','1','-filter_complex_threads','1',...args],options)
}
export function probe(file,extra=[]){
  return JSON.parse(run('ffprobe',['-v','error','-threads','1','-print_format','json',
    '-show_format','-show_streams',...extra,file]).stdout)
}
export function level(file,args=[]){
  const m=ff(['-loglevel','info',...args,'-i',file,'-vn','-sn','-af',
    'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json','-f','null','-']).stderr.toString()
  const p=JSON.parse(m.match(/\{\s*"input_i"[^}]+\}/)?.[0]||'{}')
  const r={lufs:+p.input_i,truePeak:+p.input_tp,range:+p.input_lra}
  assert(Object.values(r).every(Number.isFinite),'No loudness measurement')
  return r
}
export function takeFile(dir,shot){
  return join(dir,String(shot.index+1).padStart(2,'0')+'-'+shot.name)
}
export function take(dir,shot){
  const stem=takeFile(dir,shot),file=stem+'.mkv'
  const data=JSON.parse(readFileSync(stem+'.json','utf8'))
  assert.equal(data.mode,'render')
  assert.equal(data.name,shot.name)
  assert.equal(data.start,shot.frame)
  assert.equal(data.count,shot.length)
  assert.equal(data.log.length,shot.length)
  assert.equal(data.sound.length,shot.length)
  assert.equal(data.width,1920)
  assert.equal(data.height,1080)
  assert.equal(data.quality,5)
  for(const [i,row] of data.log.entries()){
    assert.equal(row.frame,shot.frame+i)
    assert.equal(data.sound[i].shot,shot.name)
    assert(row.tris>0&&row.calls>0&&row.ms>0)
  }
  assert(statSync(file).size>50000)
  const info=probe(file,['-count_packets'])
  const [v]=info.streams
  assert.equal(info.streams.length,1)
  assert.equal(v.width,data.width);assert.equal(v.height,data.height)
  assert.equal(v.codec_name,'h264')
  assert.equal(v.pix_fmt,'gbrp')
  assert.equal(+v.nb_read_packets,shot.length)
  assert.equal(v.r_frame_rate,FPS+'/1')
  return {...data,stem,file}
}
export function takes(dir){
  const all=shots.map(shot=>take(dir,shot))
  assert.equal(all.reduce((sum,t)=>sum+t.count,0),frames)
  const note=join(dir,'pickup.json')
  const pickup=existsSync(note)?JSON.parse(readFileSync(note)):null
  if(pickup){
    assert.equal(pickup.camera,'cambio')
    const cue=all.find(t=>t.name===pickup.camera)
    assert.equal(pickup.start,cue.start)
    assert.equal(pickup.count,cue.count)
    assert.notEqual(pickup.base.revision,pickup.pickup.revision)
  }
  for(const t of all){
    for(const k of ['paint','design','samples'])assert.deepEqual(t[k],all[0][k],k+' changed during the render')
    const ref=pickup?(t.name===pickup.camera?pickup.pickup:pickup.base):all[0]
    for(const k of ['revision','scripts'])assert.equal(t[k],ref[k],k+' changed during the render')
  }
  return all
}
