// Assemble the 13 lossless camera takes. The millisecond MKV timebase is
// replaced with one point per source picture in a 60 Hz timeline. No
// motion interpolation, duplication, gameplay HUD or post-render overlays.
import {readFileSync,writeFileSync,copyFileSync,mkdirSync,renameSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve,join,basename} from 'node:path'
import {spawnSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {shots,frames,FPS} from './film-plan.mjs'
import {credits,directory,ff,movie,probe,take,takes,title} from './film-common.mjs'

const run=process.argv[2]||'take1'
const revised=process.argv.includes('--revised')
const review=revised?'review30':'review'
const root=directory(run),test=process.argv.includes('--excerpt')
const master=join(root,test?'opening.mp4':'master.mp4')
const list=join(root,'picture.ffconcat')
const audio=test?directory('preview'):root
const sound=join(audio,'master.wav')
const captured=test?shots.slice(0,3).map(shot=>take(root,shot)):takes(root)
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
const cuts=captured.map(c=>(c.start/FPS).toFixed(9)).join(',')
const video=['settb=expr=1/60','setpts=N',
  'scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int+full_chroma_inp',
  'format=yuv420p','setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709','fade=in:s=0:n=12','fade=out:s='+(count-41)+':n=39']
const filters=['atrim=end_sample='+Math.round(seconds*48000),'asetpts=PTS-STARTPTS']
if(test)filters.push('afade=out:st='+(seconds-.31).toFixed(5)+':d=0.31')
console.log('Edit',captured.length,'shots',count,'frames',seconds,'seconds')
const retag=process.argv.includes('--retag')
const vui='h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0'
if(retag){
  // Some builds inherit unspecified primaries from an RGB source clip.
  // Correct the stream header in place without touching picture samples.
  const input=probe(master)
  assert.equal(input.streams[0].color_space,'bt709')
  assert.equal(input.streams[0].color_range,'tv')
  assert.equal(input.streams[0].nb_frames,String(count))
  const fixed=join(root,'rec709.mp4')
  ff(['-i',master,'-map','0','-map_metadata','0','-c','copy','-bsf:v',vui,
      '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
      '-video_track_timescale','60000','-movflags','+faststart+write_colr',fixed])
  const correct=probe(fixed)
  for(const param of ['color_space','color_transfer','color_primaries'])assert.equal(correct.streams[0][param],'bt709')
  assert.equal(correct.streams[0].nb_frames,String(count))
  renameSync(fixed,master)
}else if(!process.argv.includes('--verify-only'))ff(['-f','concat','-safe','1','-i',list,'-threads','1','-i',sound,
  '-map','0:v:0','-map','1:a:0','-map_metadata','-1','-map_chapters','-1',
  '-vf',video.join(','),'-af',filters.join(','),'-c:v','libx264','-preset',test?'fast':'medium',
  '-crf','14','-pix_fmt','yuv420p','-profile:v','high','-level:v','4.2','-maxrate','50M','-bufsize','60M',
  '-threads:v','2','-x264-params','aq-mode=3:aq-strength=0.85:rc-lookahead=36:lookahead-threads=1',
  '-force_key_frames',cuts,'-g','120','-keyint_min','1','-fps_mode','cfr','-r',String(FPS),
  '-video_track_timescale','60000','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
  '-c:a','aac','-b:a','320k','-ac','2','-ar','48000','-threads:a','1',
  '-metadata','title='+title,'-metadata','artist=Ghat','-metadata','comment='+credits,
  '-metadata','description=Tejas Garud R, captured in the Ghat browser game.',
  '-metadata:s:v:0','handler_name=Ghat • Camera','-metadata:s:a:0','handler_name=Scott Buckley • Race The Sun + Ghat',
  '-bsf:v',vui,'-movflags','+faststart+write_colr',master])
const meta=probe(master,['-count_packets'])
assert.equal(meta.streams[0].nb_read_packets,String(count))
assert.equal(meta.streams[0].avg_frame_rate,'60/1')
assert(Math.abs(+meta.format.duration-seconds)<.002)
console.log('Encoded',master,meta.format.size,'bytes',meta.format.duration+'s')
if(!test){
  const check=spawnSync(process.execPath,['tools/film-qc.mjs','master',master],
    {stdio:'inherit',windowsHide:true,env:{...process.env,SHEETS:'',QC_REVIEW:review}})
  assert.equal(check.status,0,'Delivery validation failed')
  const delivery=resolve('media')
  mkdirSync(delivery,{recursive:true})
  const out=join(delivery,revised?'Ghat-Garud-R-30s.mp4':movie)
  const text=[title,'','Music credit for the video description','',credits,'',
    'For a YouTube upload, include the music credit and links above in the description.',''].join('\r\n')
  writeFileSync(join(delivery,'Music-credit.txt'),text)
  copyFileSync(master,out+'.new')
  renameSync(out+'.new',out)
  copyFileSync(join(directory(review),'verification.json'),join(delivery,revised?'Film-check-30s.json':'Film-check.json'))
  console.log('Verified',out)
}
