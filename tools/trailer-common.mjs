// The audio source stays outside the game and site. Require the exact master
// download so that all transients stay aligned with the 60 Hz cut list.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {take} from './film-common.mjs'
import {frames,shots,contactFrame} from './trailer-plan.mjs'
export {directory,ff,level,probe,take,takeFile} from './film-common.mjs'

export const music={
  filename:'temp/music/A-Dangerous-Gravity.mp3',
  hash:'58fdd037bd7076f4d3c55b70d4b6295102fc6906d5d9cea01aaf581447c7bada',
  source:'https://www.nihilore.com/synthwave',
  license:'https://creativecommons.org/licenses/by/4.0/',
  line:'“A Dangerous Gravity” by Nihilore – CC BY 4.0',
  changes:'A 40-second excerpt was edited, filtered, faded and mixed with driving and impact sounds.'
}
export const credits=[music.line,music.source,music.license,music.changes].join('\n')
export const title='Ghat • Bhor Sandhya — Tre motori'
export const movie='Ghat-40s.mp4'
export function audioSource(){
  const file=resolve(process.env.GHAT_TRAILER_MUSIC||music.filename)
  const checksum=createHash('sha256').update(readFileSync(file)).digest('hex')
  assert.equal(checksum,music.hash,'Expected original MP3 from '+music.source)
  return file
}

export function checkedTake(dir,shot){
  const t=take(dir,shot)
  for(const key of ['paint','model','design'])assert.deepEqual(t[key],shot[key],shot.name+' '+key)
  assert(t.sound.every(row=>row.model===shot.model),'Different engine requested')
  if(shot.crash){
    const hits=t.sound.map((s,i)=>s.impact&&s.impact.critical?i+t.start:-1).filter(i=>i>0)
    assert.equal(hits[0],contactFrame,'Contact is off the beat')
    const onset=t.log.find(row=>row.dented)
    assert.equal(onset.frame,contactFrame)
    assert(onset.fire&&onset.wear>0&&onset.rail>0)
    assert(t.log.every(r=>r.frame<contactFrame||r.dented))
    assert(t.log.at(-1).rail>onset.rail)
  }
  return t
}
export function takes(dir){
  const all=shots.map(shot=>checkedTake(dir,shot))
  assert.equal(all.reduce((sum,t)=>sum+t.count,0),frames)
  for(const t of all){
    for(const key of ['samples','revision','scripts']){
      assert.deepEqual(t[key],all[0][key],key+' changed during the render')
    }
  }
  return all
}
