// This file generates a private, standalone host pass. Its output belongs
// outside the project. Only the digest printed on stdout goes to the server.
import {createHash,randomBytes} from 'node:crypto'
import {homedir} from 'node:os'
import {resolve,dirname,sep} from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {writeFile,readFile,realpath} from 'node:fs/promises'
import {scanCode} from '../src/invite-qr.js'
import {brand} from '../src/icons.js'

export function hostPage(origin,secret,license){
  const url=origin+'/#host='+secret
  return `<!doctype html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Ghat · Privater Zugang</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:radial-gradient(ellipse at 86% 16%,#202e36,transparent 58%),#0a0f14;color:#f6f7f5;font:17px/1.53 "Segoe UI",system-ui,sans-serif}
main{width:min(90vw,900px);margin:7vh auto}header{display:flex;align-items:center;justify-content:space-between;gap:12px;border-bottom:1px solid #ffffff30;padding-bottom:24px}
.brand{width:clamp(115px,21vw,180px)}svg{display:block;width:100%}
h1{font:650 clamp(32px,5.2vw,56px)/1.07 Bahnschrift,system-ui,sans-serif;letter-spacing:-.04em;margin:0 0 .45em}
section{display:grid;grid-template-columns:1.55fr 1fr;gap:clamp(32px,6.1vw,76px);margin:44px 0}
p,li{color:#c3cdd5;margin:.2em 0 1em}ol{padding-left:1.45em;margin-bottom:0}li{padding-left:.2em}li::marker{font-weight:600;color:#ffca60}b,strong{color:#fcfcfc;font-weight:600}small{color:#ffcb5c;letter-spacing:.13em;text-transform:uppercase;font:550 13px/1.2 Bahnschrift,system-ui}
a,summary{display:block;text-decoration:none;font-weight:600;cursor:pointer;padding:15px 20px;text-align:center;border-radius:6px;line-height:1.25;color:#11171c;background:#ffc04a}
a:hover{background:#ffcf77}summary{margin-top:12px;color:#fff;border:1px solid #ffffff50;background:#ffffff08}
summary:hover{border-color:#ffca60}summary::-webkit-details-marker{display:none}details[open] summary{font-size:0;padding:9px}details[open] summary:before{content:"QR-Code ausblenden";font-size:15px}
.scan{margin:16px auto;width:min(100%,276px);background:white;border-radius:5px}
footer{padding-top:20px;border-top:1px solid #ffffff30;font-size:15px;color:#c3cdd5}
aside p{font-size:15px;margin-top:1.05em}
@media(max-width:700px){section{display:block;margin:30px 0}main{margin:40px auto}aside{margin-top:30px}small{font-size:11px}}
</style>
</head>
<body><main>
<header>`+brand+`<small>Privater Zugang</small></header>
<section><div>
<h1>Zu zweit auf die Strecke</h1>
<p>Öffne das Spiel hier am Rechner oder scanne den QR-Code mit deinem eigenen Handy.</p>
<ol>
<li>Wähle Auto und Startort. Tippe auf <b>Create invitation</b>.</li>
<li>Teile nur den neuen <b>Einladungslink</b> oder den <b>12-stelligen Code</b>. Auf dem anderen Gerät geht das über <b>Pause → Private drive → Request to join</b>.</li>
<li>Vergleicht die vier Ziffern auf beiden Geräten. Stimmen sie überein, tippe auf <b>Start together</b>.</li>
</ol>
</div><aside>
<a href="`+url+`" rel="noreferrer noopener" target="_blank">Am Rechner starten</a>
<details><summary>QR-Code für mein Handy</summary>`+scanCode(url,'Eigener Zugang zur privaten Fahrt')+`</details>
<p>Mit <b>Remember this device</b> kannst du den Zugang auf deinem eigenen Gerät speichern.</p>
</aside></section>
<footer><strong>Diese Datei bleibt bei dir.</strong> Mit diesem QR-Code oder dem Startlink kann man Einladungen erstellen und eine laufende Fahrt ersetzen. Schicke beides an niemanden.</footer>
</main></body>
<!-- QR Code Generator
`+license+`
--></html>`
}
export async function makePass(origin,file=resolve(homedir(),'GHAT-Privat.html')){
  const link=new URL(origin)
  if(link.protocol!=='https:'||link.href!==link.origin+'/')throw Error('Use an HTTPS site origin.')
  const base=await realpath(fileURLToPath(new URL('../',import.meta.url)))+sep
  const destination=await realpath(dirname(resolve(file)))+sep
  if(destination.toLowerCase().startsWith(base.toLowerCase())||!file.endsWith('.html'))throw Error('Save the HTML pass outside the game and server folders.')
  const license=await readFile(new URL('../QR-LICENSE.txt',import.meta.url),'utf8')
  let secret=randomBytes(32).toString('base64url')
  try{
    await writeFile(file,hostPage(link.origin,secret,license),{flag:'wx',mode:0o600})
  }catch(e){
    if(e.code!=='EEXIST')throw e
    const saved=await readFile(file,'utf8')
    const match=saved.match(/href="([^"]+)\/#host=([A-Za-z0-9_-]{43})"/)
    if(!match||match[1]!==link.origin)throw Error('A different file already exists at that location.')
    secret=match[2]
  }
  return createHash('sha256').update('host/'+secret).digest('hex')
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url)
  console.log(await makePass(process.argv[2],process.argv[3]))
