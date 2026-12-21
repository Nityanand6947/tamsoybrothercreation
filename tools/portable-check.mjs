// Check the local file edition with a mock HTML container. Intercept the
// application import after decoding; no page, renderer or audio is started.
import {readFile,readdir,stat} from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
import {runInNewContext} from 'node:vm'
import assert from 'node:assert/strict'
import {asset} from '../src/asset.js'

const digest=x=>createHash('sha256').update(x).digest('hex')
const file=process.env.CANDIDATE?'temp/candidate/Ghat.html':'play/Ghat.html'
const html=await readFile(file,'utf8')
const metadata=await stat(file)
const scan=/<script type="application\/octet-stream" data-file="([^"]+)" data-type="([^"]+)"( data-gzip)?>/g
const ordered=new Set()
const nodes=[]
let match
while((match=scan.exec(html))){
  const [tag,name,mime,zipped]=match
  assert(!ordered.has(name)&&!name.includes('..')&&!name.includes(':'))
  ordered.add(name)
  const start=match.index+tag.length,end=html.indexOf('</script>',start)
  assert(end>start&&((end-start)%4===0),'base64 length '+name)
  assert.equal(!!zipped,/\.(bin|car|js)$/.test(name))
  const node={
    textContent:html.slice(start,end),
    dataset:{file:name,type:mime},
    hasAttribute(k){assert.equal(k,'data-gzip');return !!zipped},
    replaceChildren(){this.textContent=''},
    remove(){this.removed=true}
  }
  nodes.push(node)
  scan.lastIndex=end+9
}
const load=html.lastIndexOf('<script>')
assert(load>0)
const script=html.slice(load+8,html.indexOf('</script>',load))
assert.equal((script.match(/import\(entry\)/g)??[]).length,1)
assert(!/<(script|link|img)[^>]*?(?:src|href)="(?:\.\/|https?:|\/)/i.test(html))
const distFiles=await readdir('dist',{recursive:true,withFileTypes:true})
const names=distFiles.filter(f=>f.isFile()).map(f=>path.relative('dist',path.join(f.parentPath,f.name)).replaceAll('\\','/'))
const style=names.find(n=>n.endsWith('.css'))
const js=names.find(n=>n.endsWith('.js'))
assert.equal(names.filter(n=>n.endsWith('.js')).length,1,'unexpected external chunks')
assert.deepEqual(new Set(names.filter(n=>!n.endsWith('.html')&&!n.endsWith('.css'))),ordered)
assert(html.includes('<style>'+await readFile('dist/'+style,'utf8')+'</style>'))
assert(!/@import|url\(\s*['"]?https?:/.test(await readFile('dist/'+style,'utf8')))
let entry,progress=0
const label={textContent:''}
const screen={style:{setProperty(key,x){assert.equal(key,'--loaded');assert(x>progress&&x<=.211);progress=x}}}
const document={
  querySelectorAll(s){assert.equal(s,'script[data-file]');return nodes},
  getElementById(id){assert(['load','loadMessage'].includes(id));return id==='load'?screen:label}
}
const win={DecompressionStream}
await runInNewContext(script.replace('import(entry)','intercept(entry)'),{
  window:win,document,URL,Uint8Array,DecompressionStream,Response,Blob,atob,console,
  intercept(x){entry=x}
})
assert.equal(label.textContent,'')
assert.equal(screen.className,undefined)
assert(progress>.209)
assert(nodes.every(v=>v.removed&&v.textContent===''))
const registry=win.__ghatFiles
assert.equal(entry,registry[js])
assert.equal(Object.keys(registry).length,ordered.size)
globalThis.__ghatFiles=registry
let total=0
for(const n of nodes){
  const name=n.dataset.file
  const src=asset('./'+name)
  assert.equal(src,asset(name))
  assert(src.startsWith('blob:'))
  const r=await fetch(src)
  assert(r.ok)
  assert.equal(r.headers.get('Content-Type'),n.dataset.type)
  const bytes=new Uint8Array(await r.arrayBuffer())
  total+=bytes.byteLength
  const hash=digest(bytes)
  assert.equal(hash,digest(await readFile('dist/'+name)),'dist mismatch '+name)
  if(name!==js)assert.equal(hash,digest(await readFile('public/'+name)),'public mismatch '+name)
  else{
    const code=new TextDecoder().decode(bytes)
    assert(code.includes('__ghatFiles')&&code.includes('new Worker('))
    assert(!/from\s*["'](?:\.\/|\.\.\/|three)/.test(code),'unexpected external module import')
  }
  URL.revokeObjectURL(src)
}
delete globalThis.__ghatFiles
assert.equal(asset('./models/0.car'),'./models/0.car')
console.log('Portable loader verified. Files',nodes.length,'unpacked bytes',total,'installed bytes',metadata.size)
console.log('SHA256',digest(html))
