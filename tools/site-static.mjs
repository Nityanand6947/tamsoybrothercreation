// Assemble the Vite client for a static or Worker-backed deployment. Keep the public checkout separate from art
// sources, local profiles, film files, captures and development utilities.
import {readFile,mkdir,writeFile,copyFile,readdir,unlink,stat} from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'
import {buildPacks} from './site-packs.mjs'
const root=fileURLToPath(new URL('../',import.meta.url))
const input=path.resolve(root,'dist')
const worker=process.argv[3]==='worker'
const scratch=process.argv[3]==='stage'
const project=scratch?path.resolve(root,'temp','ghat-worker'):path.resolve(root,'sites',process.argv[3]==='preview'?'ghat-bhor-sandhya':'ghat-release')
const manifest=JSON.parse(await readFile(path.join(project,'.openai','hosting.json'),'utf8'))
if(worker||scratch){assert.equal(manifest.d1,'DB');assert(!manifest.static)}
else assert.equal(manifest.static.directory,'dist')
assert(manifest.project_id)
const dist=path.resolve(project,'dist',worker||scratch?'client':'.')
const url=new URL(process.argv[2])
assert(url.hostname.endsWith('.chatgpt.site')&&url.protocol==='https:'&&url.pathname==='/')
await mkdir(dist,{recursive:true})
const html=await readFile(path.join(input,'index.html'),'utf8')
const license=await readFile(path.join(root,'node_modules','three','LICENSE'),'utf8')+'\nQR Code Generator\n'+await readFile(path.join(root,'QR-LICENSE.txt'),'utf8')
const {manifest:packs,content,markup}=await buildPacks(input)
const lines=[
  ...markup,
  '<meta name="referrer" content="no-referrer">',
  '<meta name="description" content="Take the wheel on a 24 km drive from an alpine lake to the Italian coast. Three sports cars, six stages, time trials and racing.">',
  '<meta property="og:type" content="website">',
  '<meta property="og:title" content="Ghat — Bhor Sandhya">',
  '<meta property="og:description" content="Drive the 24 km mountain road to Korlai Dipstambh in your browser.">',
  '<meta property="og:url" content="'+url.origin+'/">',
  '<meta property="og:image" content="'+url.origin+'/ghat.png">',
  '<meta property="og:image:width" content="1440">',
  '<meta property="og:image:height" content="810">',
  '<meta property="og:image:alt" content="Shakti 6S in the morning light on the forest road">',
  '<meta name="twitter:card" content="summary_large_image">',
  '<!-- Three.js\n'+license+'\n-->'
]
const page=html.replace('</head>','  '+lines.join('\n  ')+'\n</head>')
assert(page.includes('<canvas id="world"')&&page.includes('og:image'))
const keep=new Set()
for(const dir of ['assets','models','sound','surface','plates']){
  await mkdir(path.join(dist,dir),{recursive:true})
  const names=await readdir(path.join(input,dir))
  for(const name of names){
    assert(/^[a-zA-Z0-9_-]+\.(bin|car|webp|png|mp3|js|css)$/.test(name),name)
    if(dir==='assets')assert(page.includes('./assets/'+name))
    const file=path.join(dir,name)
    assert((await stat(path.join(input,file))).size<24*1024*1024)
    if(packs.files[dir+'/'+name])continue
    keep.add(file)
    await copyFile(path.join(input,file),path.join(dist,file))
  }
}
for(const [file,bytes] of content){
  keep.add(path.normalize(file))
  await writeFile(path.join(dist,file),bytes)
}
// Remove only superseded build artifacts in this checkout's staged site.
for(const name of await readdir(path.join(dist,'models'))){
  const key=path.join('models',name)
  if(keep.has(key))continue
  if(!packs.files['models/'+name]&&!/^set-[a-z]+-[a-f0-9]{16}\.bin$/.test(name))continue
  await unlink(path.join(dist,key))
}
await copyFile(path.join(root,'media','Ghat.png'),path.join(dist,'ghat.png'))
await writeFile(path.join(dist,'index.html'),page)
for(const name of await readdir(path.join(dist,'assets'))){
  const key=path.join('assets',name)
  if(keep.has(key))continue
  assert(/^index-[a-zA-Z0-9_-]+\.(css|js)$/.test(name),name)
  await unlink(path.join(dist,key))
}
await writeFile(path.join(project,'.gitattributes'),'* -text\n')
if(worker||scratch){
  const dir=path.join(project,'dist','server')
  const built=path.join(project,'dist','.openai')
  const migrations=path.join(project,'drizzle')
  for(const name of [dir,built,migrations,path.join(project,'worker')])await mkdir(name,{recursive:true})
  const code=await readFile(path.join(root,'server','index.js'),'utf8')
  for(const sql of await readdir(path.join(root,'server','drizzle'))){
    assert(/^\d{4}_[a-z0-9_]+\.sql$/.test(sql))
    const file=path.join(migrations,sql),next=await readFile(path.join(root,'server','drizzle',sql),'utf8')
    const old=await readFile(file,'utf8').catch(e=>{if(e.code!=='ENOENT')throw e})
    if(old===undefined)await writeFile(file,next,{flag:'wx'})
    else assert.equal(next.replaceAll('\r',''),old.replaceAll('\r',''),'Published migration is immutable')
  }
  await writeFile(path.join(project,'worker','index.js'),code)
  await copyFile(path.join(project,'.openai','hosting.json'),path.join(built,'hosting.json'))
  // Serve the tiny HTML shell at / even where asset routing is file-only.
  const source=code.replace('const rootPage=null',()=> 'const rootPage='+JSON.stringify(page))
  assert(source.includes('id=\\"world\\"'))
  await writeFile(path.join(dir,'index.js'),source)
}
console.log('Prepared',keep.size+2,'client files',worker||scratch?'with private drive server':'')
