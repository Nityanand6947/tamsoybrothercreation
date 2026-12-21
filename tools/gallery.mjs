// Import the nine selected Photo mode exports, at native pixel dimensions.
// WebP strips the local file info and keeps the first visit lightweight.
import {readFileSync,mkdirSync,statSync} from 'node:fs'
import {join} from 'node:path'
import {spawnSync} from 'node:child_process'
import {homedir} from 'node:os'
import assert from 'node:assert/strict'
const from=process.argv[2]||join(homedir(),'Downloads')
const ids=['060349','420461','399413','353426','317004','213916','142604','117709','079700']
mkdirSync('public/plates',{recursive:true})
for(const [i,id] of ids.entries()){
  const source=join(from,'Ghat - '+(i===1?'Pawna Sarovar':'Bhor Ghat')+' - 1797170'+id+'.png')
  const src=readFileSync(source)
  assert.equal(src.toString('ascii',1,4),'PNG')
  const [w,h]=[src.readUInt32BE(16),src.readUInt32BE(20)]
  assert(w>h&&w<=4096&&h<=2500)
  const out='public/plates/'+(i+1)+'.webp'
  const run=spawnSync('ffmpeg',['-hide_banner','-loglevel','error','-y','-threads','1','-filter_threads','1',
    '-i',source,'-map_metadata','-1','-frames:v','1','-pix_fmt','yuv420p','-c:v','libwebp',
    '-quality','85','-compression_level','5','-threads','1',out],{windowsHide:true})
  if(run.status!==0)throw Error(run.stderr.toString())
  console.log(w,h,statSync(out).size,out)
}
