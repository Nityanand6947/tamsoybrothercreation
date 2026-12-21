// Local isolated test adapter for the deployed Worker. Ephemeral storage and
// an unrelated host key on each launch. Never reads production credentials.
import {DatabaseSync} from 'node:sqlite'
import {createHash,randomBytes} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {createServer} from 'node:http'
import {createReadStream,statSync} from 'node:fs'
import {resolve,sep,extname} from 'node:path'
import {pathToFileURL} from 'node:url'
import {Readable} from 'node:stream'
import {exchange} from '../server/index.js'

export const sha=s=>createHash('sha256').update(s).digest('hex')
export const randomKey=()=>randomBytes(32).toString('base64url')
export function previewDatabase(host=randomKey()){
  const db=new DatabaseSync(':memory:')
  db.exec(readFileSync(new URL('../server/drizzle/0000_private_drive.sql',import.meta.url),'utf8'))
  const DB={prepare(sql){
    const query=db.prepare(sql)
    return {bind(...args){return {async first(){return query.get(...args)??null}}}}
  }}
  return {db,host,env:{DB,GHAT_HOST_SHA256:sha('host/'+host)}}
}

const types={'.html':'text/html;charset=utf-8','.css':'text/css;charset=utf-8','.js':'text/javascript;charset=utf-8',
  '.webp':'image/webp','.png':'image/png','.mp3':'audio/mpeg','.svg':'image/svg+xml'}
export async function previewDrive({port=0,root='dist',now=Date.now}={}){
  const files=resolve(root)+sep
  const {db,host,env}=previewDatabase()
  const server=createServer(async(req,res)=>{
    try{
      const url=new URL(req.url,origin)
      if(url.origin!==origin)throw Error('Host')
      if(url.pathname==='/api/drive'){
        const data=req.method==='POST'?{body:Readable.toWeb(req),duplex:'half'}:{}
        const result=await exchange(new Request(url,{method:req.method,headers:req.headers,...data}),env,now())
        res.writeHead(result.status,Object.fromEntries(result.headers))
        res.end(await result.text())
        return
      }
      const target=url.pathname==='/'?'index.html':decodeURIComponent(url.pathname.slice(1))
      const file=resolve(root,target)
      if(!file.startsWith(files)||!/^([a-z0-9_\-.]+\/)*[a-z0-9_\-.]+$/i.test(target)||!statSync(file).isFile())throw Error('Path')
      res.writeHead(200,{'Content-Type':types[extname(file)]||'application/octet-stream','Cache-Control':'no-store'})
      createReadStream(file).pipe(res)
    }catch{res.writeHead(404);res.end()}
  })
  await new Promise((ok,fail)=>{server.once('error',fail);server.listen(port,'127.0.0.1',ok)})
  const origin='http://127.0.0.1:'+server.address().port
  return {origin,host,db,close(){server.close();server.closeAllConnections();db.close()}}
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  const {origin,host}=await previewDrive({port:5194})
  console.log('Local preview only. This test access ends when the server closes.')
  console.log(origin+'/#host='+host)
}
