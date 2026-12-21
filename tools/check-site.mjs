// Verify hosted bytes, including every packed model, against the Vite output.
// Supply either an assembled Sites folder or the public game address.
import path from 'node:path'
import {readFile,readdir} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {packedModels} from '../src/asset.js'

const target=process.argv[2]||'sites/ghat-bhor-sandhya/dist'
const remote=/^https?:/.test(target)
const reads=new Set()
let bytes=0,original=0
const hash=data=>createHash('sha256').update(data).digest('hex')
const request=async url=>{
  assert(/^\.\/[a-zA-Z0-9._/-]+$/.test(url)&&!url.includes('..'))
  assert(!reads.has(url),'Fetched twice '+url)
  reads.add(url)
  const res=remote?await fetch(new URL(url==='./index.html'?'./':url,target),{redirect:'error'}):new Response(await readFile(path.resolve(target,url)))
  assert(res.ok,'HTTP '+res.status+' for '+url)
  const data=await res.arrayBuffer()
  bytes+=data.byteLength
  return new Response(data)
}
const html=await (await request('./index.html')).text()
const index=JSON.parse(html.match(/<script type="application\/json" id="ghat-packs">([^<]+)<\/script>/)[1])
const load=packedModels(index,request)
let count=0
for(const dir of ['models','surface','sound','plates','assets']){
  const files=await readdir('dist/'+dir)
  for(const name of files){
    const src=dir+'/'+name
    const raw=await readFile('dist/'+src)
    const served=await load('./'+src)
    const body=Buffer.from(await served.arrayBuffer())
    assert.equal(hash(body),hash(raw),src)
    if(dir==='assets')assert(html.includes(src))
    original+=raw.length
    count++
  }
}
for(const match of html.matchAll(/<link rel="preload" href="(.+?)"/g))assert(reads.has(match[1]))
for(const forbidden of ['file:///','Users/User','/temp/','D:/','__ghatFiles='])assert(!html.includes(forbidden))
console.log('Verified',count,'assets,',reads.size,'requests,',bytes,'bytes. Saved',original+Buffer.byteLength(html)-bytes,'bytes.')
