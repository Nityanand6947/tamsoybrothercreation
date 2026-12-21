// Conform the actual 60 Hz takes. The final and compact versions both
// come from the RGB masters, each with a single AVC encode.
import {readFileSync,writeFileSync,copyFileSync,mkdirSync,renameSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve,join,basename} from 'node:path'
import {spawnSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {shots,frames,FPS,actionCuts} from './trailer-plan.mjs'
import {credits,directory,ff,movie,probe,checkedTake,takes,title} from './trailer-common.mjs'
import {filmGraph,endStrip} from './trailer-cut.mjs'
const run=process.argv[2]||'treMotori'
const root=directory(run),test=process.argv.includes('--excerpt')
const clean=process.argv.includes('--clean')
const share=process.argv.includes('--share')
const suffix=(clean?'-Clean':'')+(share?'-Share':'')
const master=join(root,(test?'opening':'master')+suffix+'.mp4')
const list=join(root,(test?'excerpt':'picture')+suffix+'.ffconcat')
const audio=test?directory('ensemblePreview'):root
const sound=join(audio,'master.wav')
const captured=test?shots.slice(0,2).map(shot=>checkedTake(root,shot)):takes(root)
const mix=JSON.parse(readFileSync(join(audio,'mix.json')))
const count=captured.reduce((sum,t)=>t.count+sum,0)
const seconds=count/FPS
if(!test){
  assert.equal(count,frames)
  const raw=JSON.stringify(captured.flatMap(c=>c.sound))
  assert.equal(createHash('sha256').update(raw).digest('hex'),mix.signature,'Mix does not match these pictures')
  assert.equal(captured[0].revision,mix.pictures)
}
assert.equal(mix.sampleRate,48000)
const edit=captured.map(c=>"file '"+basename(c.file)+"'\nduration "+(c.count/FPS).toFixed(9))
writeFileSync(list,['ffconcat version 1.0',...edit,''].join('\n'))
const cuts=[...captured.map(c=>c.start),...actionCuts.filter(n=>n<count)].sort((a,b)=>a-b)
  .map(n=>(n/FPS).toFixed(9)).join(',')
const filters=['atrim=end_sample='+Math.round(seconds*48000),'asetpts=PTS-STARTPTS']
if(test)filters.push('afade=out:st='+(seconds-.31).toFixed(5)+':d=0.31')
const branded=!test&&!clean
const logo=branded?['-threads','1','-loop','1','-framerate',String(FPS),'-t',((count-endStrip.start)/FPS).toFixed(9),'-i',join(root,'endmark.png')]:[]
console.log('Edit',captured.length,'takes',count,'frames',seconds,'seconds',suffix)
const vui='h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0'
if(!process.argv.includes('--verify-only'))ff(['-f','concat','-safe','1','-i',list,'-threads','1','-i',sound,
  ...logo,'-filter_complex',filmGraph(count,branded),'-map','[picture]','-map','1:a:0','-map_metadata','-1','-map_chapters','-1',
  '-af',filters.join(','),'-c:v','libx264','-preset',test?'fast':'medium',
  '-crf',share?'19':'14','-pix_fmt','yuv420p','-profile:v','high','-level:v','4.2',
  '-maxrate',share?'8800k':'50M','-bufsize',share?'14M':'60M',
  '-threads:v','2','-x264-params','aq-mode=3:aq-strength=0.85:rc-lookahead=36:lookahead-threads=1',
  '-force_key_frames',cuts,'-g','120','-keyint_min','1','-fps_mode','cfr','-r',String(FPS),
  '-video_track_timescale','60000','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
  '-c:a','aac','-b:a',share?'256k':'320k','-ac','2','-ar','48000','-threads:a','1',
  '-metadata','title='+title,'-metadata','artist=Ghat','-metadata','comment='+credits,
  '-metadata','description=Baan 82, Shakti 6S and Garud R. Captured in the Ghat browser game.',
  '-metadata:s:v:0','handler_name=Ghat • Camera','-metadata:s:a:0','handler_name=Nihilore • A Dangerous Gravity + Ghat',
  '-bsf:v',vui,'-movflags','+faststart+write_colr',master])
const meta=probe(master,['-count_packets'])
assert.equal(meta.streams[0].nb_read_packets,String(count))
assert.equal(meta.streams[0].avg_frame_rate,'60/1')
assert(Math.abs(+meta.format.duration-seconds)<.002)
console.log('Encoded',master,meta.format.size,'bytes',meta.format.duration+'s')
if(!test){
  const review='review40'+suffix
  const check=spawnSync(process.execPath,['tools/film-qc.mjs','master',master,'--trailer'],
    {stdio:'inherit',windowsHide:true,env:{...process.env,SHEETS:'',QC_REVIEW:review}})
  assert.equal(check.status,0,'Delivery validation failed')
  const delivery=resolve('media')
  mkdirSync(delivery,{recursive:true})
  const out=join(delivery,movie.replace('.mp4',suffix+'.mp4'))
  const text=[title,'','Include these four lines in the video description when posting.','',credits,''].join('\r\n')
  writeFileSync(join(delivery,'Trailer-credit.txt'),text)
  copyFileSync(master,out+'.new')
  renameSync(out+'.new',out)
  copyFileSync(join(directory(review),'verification.json'),join(delivery,'Trailer-check'+suffix+'.json'))
  console.log('Verified',out)
}
