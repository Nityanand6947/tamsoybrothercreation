import {CanvasTexture} from 'three'
import {kits} from './sign-kits.js'
import {atlasSize,faces} from './sign-layout.js'
import {roadType} from './sign-type.js'

const white='#faf9f4',ink='#0b1014',red='#c91a1e',amber='#ffbf13',blue='#08569b'

function box(c,x,y,w,h,r,fill){
  c.beginPath()
  c.roundRect(x,y,w,h,r)
  c.fillStyle=fill
  c.fill()
}
function polygon(c,points,fill){
  c.beginPath()
  for(const [x,y] of points)c.lineTo(x,y)
  c.closePath()
  c.fillStyle=fill
  c.fill()
}
function frame(c,{w,h,r},d,fill){
  box(c,d,d,w-2*d,h-2*d,Math.max(.003,r-d),fill)
}

function warning(c,{w,h,r},cell){
  // The press die and both rings of red ink use the same inset triangle.
  // The apex travels twice the inset, keeping all three strokes parallel.
  function triangle(d,fill){
    const a=w/2,x=Math.sqrt(3)*d,y=h-d,rad=Math.max(.006,r-d)
    c.beginPath();c.moveTo(a,y)
    c.arcTo(x,y,a,2*d,rad)
    c.arcTo(a,2*d,w-x,y,rad)
    c.arcTo(w-x,y,x,y,rad)
    c.closePath()
    c.fillStyle=fill
    c.fill()
  }
  triangle(0,white)
  triangle(.016,red)
  triangle(.105,white)
  // Draw the pictogram on a 1000-unit die. Keep a clear white margin
  // around the tip, even on the first sign in the low-resolution view.
  c.scale(w/1000,w/1000)
  if(cell===3){
    // The scree falls from the uphill shoulder on the right of the pass.
    polygon(c,[[559,364],[758,710],[471,710],[564,641],[587,589],
      [538,542],[556,489],[537,421]],ink)
    polygon(c,[[452,374],[504,386],[496,435],[451,448],[419,409]],ink)
    polygon(c,[[392,497],[433,510],[449,559],[397,593],[350,567],[352,526]],ink)
    polygon(c,[[282,649],[330,631],[378,668],[360,711],[263,711],[252,681]],ink)
    polygon(c,[[427,644],[457,622],[502,644],[467,679],[431,677]],ink)
  }else{
    c.lineWidth=73;c.lineCap='butt';c.lineJoin='round'
    c.strokeStyle=ink
    c.beginPath()
    if(cell===2){
      c.moveTo(389,714);c.lineTo(389,694)
      c.arcTo(389,646,623,566,63)
      c.arcTo(623,566,500,477,55)
      c.arcTo(500,477,500,415,62)
      c.lineTo(500,415)
      c.stroke()
      polygon(c,[[407,435],[500,290],[593,435]],ink)
    }else{
      c.moveTo(395,714);c.lineTo(395,609)
      c.bezierCurveTo(395,526,432,488,523,488)
      c.stroke()
      polygon(c,[[502,395],[626,488],[502,581]],ink)
    }
  }
}

function limit(c,{w},speed){
  for(const [radius,colour] of [[.5,white],[.481,red],[.382,white]]){
    c.beginPath()
    c.arc(w/2,w/2,w*radius,0,Math.PI*2)
    c.fillStyle=colour;c.fill()
  }
  roadType(c,speed,w*.5,w*.5,.269,.392,ink,11)
}

function distance(c,sheet,text){
  const {w,h}=sheet
  frame(c,sheet,.018,ink)
  frame(c,sheet,.032,white)
  roadType(c,text,w/2,h/2,.132,.467,ink,9)
  for(const x of [.102,w-.102]){
    polygon(c,[[x-.014,.232],[x-.014,.132],[x-.047,.132],[x,.063],
      [x+.047,.132],[x+.014,.132],[x+.014,.232]],ink)
  }
}

function tunnel(c,sheet){
  const {w,h}=sheet
  frame(c,sheet,.028,blue)
  c.translate(w*.5,h*.5)
  polygon(c,[[-.332,.291],[-.332,-.119],[-.167,-.291],
    [.167,-.291],[.332,-.119],[.332,.291]],white)
  c.beginPath()
  c.arc(0,.026,.228,Math.PI,0)
  c.lineTo(.228,.291);c.lineTo(-.228,.291);c.closePath()
  c.fillStyle=ink;c.fill()
  for(const s of [-1,1]){
    polygon(c,[[s*.21,.291],[s*.142,.291],[s*.034,.051],[s*.05,.051]],white)
  }
  // Foreshortened centre dashes inside the opening.
  polygon(c,[[-.015,.285],[.015,.285],[.01,.209],[-.01,.209]],white)
  polygon(c,[[-.009,.156],[.009,.156],[.006,.112],[-.006,.112]],white)
}

function destination(c,sheet,name){
  const {h}=sheet
  frame(c,sheet,.027,blue)
  // A single provincial shield, optical centre for each destination and
  // an unmistakable through arrow. The long pass name gets two lines.
  box(c,.115,.194,.408,.476,.037,white)
  box(c,.132,.211,.374,.442,.023,'#104577')
  roadType(c,'SP',.319,.329,.152,.288,white,12)
  roadType(c,'24',.319,.535,.164,.288,white,11)
  // Set in capitals, which is what the glyph set has and what a road sign
  // uses. Done here rather than in roadType, where it would also capitalise
  // the 'km' that has its own lowercase glyphs.
  name=name.toUpperCase()
  const split=name.lastIndexOf(' ')
  if(name.length>13&&split>0){
    roadType(c,name.slice(0,split),1.405,h/2-.138,.207,1.56,white)
    roadType(c,name.slice(split+1),1.405,h/2+.134,.207,1.56,white)
  }else roadType(c,name,1.405,h/2,.238,1.575,white)
  polygon(c,[[2.426,.691],[2.426,.397],[2.278,.441],[2.488,.157],
    [2.698,.441],[2.55,.397],[2.55,.691]],white)
}

export function signage(){
  const cn=document.createElement('canvas')
  cn.width=cn.height=atlasSize
  const c=cn.getContext('2d',{alpha:false})
  // Continue the dominant ink into the gutters. A white gap between
  // enamel plates would wash out their colour on the lower mip levels.
  // Long direction panels get twice the old horizontal resolution.
  c.fillStyle=white;c.fillRect(0,0,atlasSize,atlasSize)
  for(const {cell,kind,x,y,width,height,label,pad} of new Set(faces)){
    const sheet=kits[kind],{w,h}=sheet
    c.save()
    c.fillStyle=kind==='chevron'?ink:kind==='speed'||kind==='warning'?red:kind==='distance'?white:blue
    c.fillRect(x,y,width,height)
    c.translate(x+pad,y+pad)
    c.scale((width-2*pad)/w,(height-2*pad)/h)
    if(kind!=='warning'&&kind!=='speed')frame(c,sheet,0,white)
    if(kind==='chevron'){
      frame(c,sheet,.018,ink)
      polygon(c,[[.079,.054],[.312,.054],[.575,.401],[.312,.748],[.079,.748],[.342,.401]],amber)
    }else if(kind==='warning')warning(c,sheet,cell)
    else if(kind==='speed')limit(c,sheet,label)
    else if(kind==='distance')distance(c,sheet,label)
    else if(kind==='tunnel')tunnel(c,sheet)
    else destination(c,sheet,label)
    c.restore()
  }
  const t=new CanvasTexture(cn)
  t.name='Segnali · reflective faces'
  t.anisotropy=4
  return t
}
