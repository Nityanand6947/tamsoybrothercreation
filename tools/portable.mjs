// Make a browser-only edition of the same production build. Convert one
// payload at a time so base64 decoding doesn't require a second 70 MB string.
import {mkdir,readFile,open,readdir,rename} from 'node:fs/promises'
import {gzipSync} from 'node:zlib'
import {extname} from 'node:path'

const folder=process.env.CANDIDATE?'temp/candidate':'play'
await mkdir(folder,{recursive:true})
const html=await readFile('dist/index.html','utf8')
const modulePath=html.match(/<script[^<>]*src="\.\/(assets\/[^"]+?\.js)"/)?.[1]
const stylesPath=html.match(/<link[^<>]*href="\.\/(assets\/[^"]+?\.css)"/)?.[1]
if(!modulePath||!stylesPath)throw Error('Missing production files. Run the Vite build first.')
const css=await readFile('dist/'+stylesPath,'utf8')
const licence=await readFile('node_modules/three/LICENSE','utf8')+'\nQR Code Generator\n'+await readFile('QR-LICENSE.txt','utf8')
// The first plate is visible even as the browser parses the offline archive.
const poster='data:image/webp;base64,'+(await readFile('dist/plates/2.webp')).toString('base64')
const initial=html.replace(/src="\.?\/plates\/2\.webp"/,'src="'+poster+'"').replace(/<script[^<>]*src="\.\/assets\/[^"]+?\.js"><\/script>/,'')
  .replace(/<link[^<>]*href="\.\/assets\/[^"]+?\.css">/,()=>'<style>'+css+'</style>')
  .replace('</body>','').replace('</html>','').trimEnd()
const kinds={'.png':'image/png','.webp':'image/webp','.mp3':'audio/mpeg','.js':'text/javascript'}
const order=[]
for(const dir of ['plates','models','surface','sound']){
  for(const name of (await readdir('dist/'+dir)).sort()){
    if(!/\.(car|bin|webp|png|mp3)$/.test(name))continue
    order.push(dir+'/'+name)
  }
}
order.push(modulePath)
const temporary=folder+'/Ghat.partial'
const handle=await open(temporary,'w')
try{
  await handle.writeFile(initial+'\n<!-- Three.js\n'+licence+'\n-->\n')
  for(const name of order){
    const type=kinds[extname(name)]||'application/octet-stream'
    let contents=await readFile('dist/'+name)
    const zip=/\.(bin|car|js)$/.test(name)
    if(zip)contents=gzipSync(contents,{level:7})
    const encoded=contents.toString('base64')
    const tag='<script type="application/octet-stream" data-file="'+name+'" data-type="'+type+'"'+(zip?' data-gzip':'')+'>'
    await handle.writeFile(tag+encoded+'</script>\n')
  }
  await handle.writeFile('<script>\n('+boot.toString()+')()\n</script>\n</body>\n</html>\n')
  console.log('Bundled',order.length,'files in',((await handle.stat()).size/1048576).toFixed(2),'MiB')
}finally{await handle.close()}
await rename(temporary,folder+'/Ghat.html')

async function boot(){
  const files=window.__ghatFiles=Object.create(null)
  const screen=document.getElementById('load')
  const label=document.getElementById('loadMessage')
  function bytes(s){
    if(Uint8Array.fromBase64)return Uint8Array.fromBase64(s)
    const raw=atob(s)
    const a=new Uint8Array(raw.length)
    for(let i=0;i<raw.length;i++)a[i]=raw.charCodeAt(i)
    return a
  }
  try{
    if(!('DecompressionStream' in window))throw new Error('Open this game in a recent browser with gzip support.')
    const list=document.querySelectorAll('script[data-file]')
    let index=0,entry
    for(const node of list){
      const name=node.dataset.file,type=node.dataset.type
      const input=new Blob([bytes(node.textContent)],{type})
      node.replaceChildren()
      node.remove()
      let file=input
      if(node.hasAttribute('data-gzip')){
        const stream=input.stream().pipeThrough(new DecompressionStream('gzip'))
        file=await new Response(stream,{headers:{'Content-Type':type}}).blob()
      }
      files[name]=URL.createObjectURL(file)
      if(type==='text/javascript')entry=files[name]
      screen.style.setProperty('--loaded',.03+.18*++index/list.length)
    }
    await import(entry)
  }catch(error){
    screen.hidden=false
    screen.className='error'
    label.textContent='The offline game could not start. '+error.message
    console.error(error)
  }
}
