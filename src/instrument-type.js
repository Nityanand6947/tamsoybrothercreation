// Officina. Original centreline drawings for the etched legends. All three
// sets use a 100 unit cap and tabular digits within each face, so a change
// of gear cannot shift the readout sideways.
const drawings={
  0:[68,'M34 0 C55 0 64 14 64 35 L64 65 C64 86 55 100 34 100 C13 100 4 86 4 65 L4 35 C4 14 13 0 34 0 Z'],
  1:[68,'M9 22 L38 1 L41 1 L41 105'],
  2:[68,'M4 28 C6 10 18 0 35 0 C53 0 64 10 64 26 C64 38 57 45 45 56 L4 94 L4 99 L68 99'],
  3:[68,'M5 24 C7 9 17 0 34 0 C53 0 63 10 63 24 C63 40 51 48 36 48 L23 48 M36 48 C53 48 65 56 65 74 C65 90 53 100 34 100 C15 100 4 90 3 74'],
  4:[68,'M47 -2 L2 68 L2 72 L71 72 M53 32 L53 105'],
  5:[68,'M63 1 L10 1 L6 48 C12 42 21 38 33 38 C54 38 65 50 65 68 C65 89 53 100 34 100 C17 100 5 92 3 77'],
  6:[68,'M61 20 C58 7 48 0 35 0 C15 0 4 14 4 42 L4 64 C4 87 15 100 35 100 C53 100 65 88 65 69 C65 52 53 39 35 39 C18 39 5 50 4 65'],
  7:[68,'M0 1 L65 1 L65 4 L21 102'],
  8:[68,'M34 47 C52 47 65 57 65 73 C65 89 53 100 34 100 C15 100 3 89 3 73 C3 57 16 47 34 47 Z M34 47 C51 47 61 38 61 23 C61 9 50 0 34 0 C18 0 7 9 7 23 C7 38 17 47 34 47 Z'],
  9:[68,'M7 80 C10 93 20 100 33 100 C53 100 64 86 64 58 L64 36 C64 13 53 0 33 0 C15 0 3 12 3 31 C3 48 15 61 33 61 C50 61 63 50 64 35'],
  A:[73,'M0 100 L35 0 L38 0 L73 100 M12 70 L61 70'],
  B:[65,'M3 1 L3 99 L35 99 C55 99 63 91 63 73 C63 56 54 48 36 48 L3 48 M36 48 C52 48 60 40 60 24 C60 9 51 1 36 1 L3 1'],
  C:[67,'M64 28 C62 9 52 0 34 0 C14 0 3 10 3 36 L3 64 C3 89 13 100 34 100 C53 100 62 92 64 72'],
  D:[69,'M3 1 L3 99 L31 99 C55 99 66 88 66 62 L66 38 C66 12 55 1 31 1 Z'],
  E:[58,'M58 1 L3 1 L3 99 L58 99 M3 48 L53 48'],
  F:[58,'M58 1 L3 1 L3 100 M3 48 L50 48'],
  G:[69,'M64 26 C62 9 52 0 34 0 C14 0 3 11 3 37 L3 63 C3 89 13 100 34 100 C56 100 65 88 65 67 L65 54 L35 54'],
  H:[69,'M3 0 L3 100 M3 48 L66 48 M66 0 L66 100'],
  I:[10,'M5 0 L5 100'],
  J:[53,'M0 79 C3 95 11 100 23 100 C42 100 50 90 50 71 L50 0'],
  K:[68,'M3 0 L3 100 M65 0 L3 67 M29 39 L68 100'],
  L:[57,'M3 0 L3 99 L57 99'],
  M:[87,'M3 100 L3 1 L6 1 L43 74 L44 74 L81 1 L84 1 L84 100'],
  N:[70,'M3 100 L3 0 L5 0 L65 100 L67 100 L67 0'],
  O:[69,'M34 0 C57 0 66 11 66 36 L66 64 C66 89 57 100 34 100 C12 100 3 89 3 64 L3 36 C3 11 12 0 34 0 Z'],
  P:[65,'M3 100 L3 1 L33 1 C53 1 62 9 62 30 C62 50 53 59 33 59 L3 59'],
  Q:[70,'M34 0 C57 0 66 11 66 36 L66 64 C66 89 57 100 34 100 C12 100 3 89 3 64 L3 36 C3 11 12 0 34 0 Z M43 76 L72 104'],
  R:[67,'M3 100 L3 1 L33 1 C53 1 62 9 62 29 C62 48 53 56 33 56 L3 56 M36 56 L66 100'],
  S:[64,'M60 19 C54 5 45 0 31 0 C13 0 4 8 4 24 C4 39 11 44 32 49 C54 54 61 59 61 74 C61 92 51 100 32 100 C14 100 6 94 1 81'],
  T:[67,'M0 1 L67 1 M33.5 1 L33.5 100'],
  U:[68,'M3 0 L3 67 C3 89 13 100 34 100 C55 100 65 89 65 67 L65 0'],
  V:[70,'M0 0 L34 100 L36 100 L70 0'],
  W:[100,'M0 0 L23 100 L25 100 L49 8 L51 8 L75 100 L77 100 L100 0'],
  X:[68,'M1 0 L67 100 M67 0 L1 100'],
  Y:[68,'M0 0 L34 56 L68 0 M34 56 L34 100'],
  Z:[63,'M1 1 L61 1 L61 4 L2 96 L2 99 L62 99'],
  a:[56,'M5 46 C7 34 15 28 29 28 C44 28 52 35 52 49 L52 103 M52 58 L29 58 C11 58 3 66 3 80 C3 92 11 100 24 100 C41 100 52 91 52 79'],
  b:[59,'M4 -4 L4 103 M4 55 C4 39 14 28 29 28 C46 28 55 40 55 60 L55 69 C55 89 46 100 29 100 C14 100 4 89 4 73'],
  c:[54,'M51 51 C49 36 41 28 28 28 C12 28 3 40 3 60 L3 68 C3 89 12 100 28 100 C41 100 49 92 51 77'],
  d:[59,'M55 -4 L55 103 M55 55 C55 39 45 28 30 28 C13 28 4 40 4 60 L4 69 C4 89 13 100 30 100 C45 100 55 89 55 73'],
  e:[57,'M53 81 C50 94 42 100 29 100 C12 100 3 88 3 69 L3 58 C3 39 13 28 29 28 C45 28 54 40 54 58 L54 64 L4 64'],
  f:[36,'M12 104 L12 18 C12 5 18 -1 31 -1 L38 -1 M-2 30 L36 30'],
  g:[59,'M55 25 L55 98 C55 117 45 126 29 126 C17 126 8 122 5 111 M55 55 C55 39 45 28 30 28 C13 28 4 40 4 60 L4 67 C4 86 13 97 30 97 C45 97 55 86 55 70'],
  h:[58,'M4 -4 L4 104 M4 55 C4 39 16 28 31 28 C46 28 54 38 54 54 L54 104'],
  i:[11,'M5.5 -4 L5.5 9 M5.5 25 L5.5 104'],
  j:[14,'M8 -4 L8 9 M8 25 L8 103 C8 119 2 126 -15 126'],
  k:[54,'M4 -4 L4 104 M53 26 L4 74 M23 55 L55 102'],
  l:[13,'M6 -4 L6 104'],
  m:[89,'M4 25 L4 104 M4 52 C4 38 14 28 26 28 C38 28 45 36 45 50 L45 104 M45 52 C45 38 55 28 67 28 C79 28 85 36 85 50 L85 104'],
  n:[58,'M4 25 L4 104 M4 55 C4 39 16 28 31 28 C46 28 54 38 54 54 L54 104'],
  o:[58,'M29 28 C46 28 55 39 55 59 L55 69 C55 89 46 100 29 100 C12 100 3 89 3 69 L3 59 C3 39 12 28 29 28 Z'],
  p:[59,'M4 25 L4 130 M4 55 C4 39 14 28 29 28 C46 28 55 40 55 60 L55 69 C55 89 46 100 29 100 C14 100 4 89 4 73'],
  q:[59,'M55 25 L55 130 M55 55 C55 39 45 28 30 28 C13 28 4 40 4 60 L4 69 C4 89 13 100 30 100 C45 100 55 89 55 73'],
  r:[36,'M4 25 L4 104 M4 57 C4 38 16 28 35 28'],
  s:[51,'M47 46 C45 35 38 28 25 28 C12 28 4 35 4 46 C4 55 11 60 26 63 C42 66 49 71 49 82 C49 94 39 100 25 100 C12 100 3 94 2 81'],
  t:[37,'M13 5 L13 82 C13 94 18 99 30 99 L37 99 M-1 30 L36 30'],
  u:[58,'M54 25 L54 103 M54 73 C54 89 42 100 27 100 C12 100 4 90 4 74 L4 25'],
  v:[54,'M0 26 L26 99 L28 99 L54 26'],
  w:[83,'M0 26 L18 99 L21 99 L40 30 L43 30 L62 99 L65 99 L83 26'],
  x:[52,'M1 26 L51 102 M51 26 L1 102'],
  y:[55,'M1 26 L28 99 M54 26 L25 107 C19 123 13 126 0 126'],
  z:[51,'M1 29 L48 29 L48 31 L3 96 L3 99 L51 99'],
  '°':[35,'M17 0 C38 0 38 31 17 31 C-4 31 -4 0 17 0 Z'],
  '%':[87,'M17 0 C38 0 38 35 17 35 C-4 35 -4 0 17 0 Z M70 65 C91 65 91 100 70 100 C49 100 49 65 70 65 Z M9 100 L78 0'],
  '.':[12,'M6 85 L6 100'],':':[12,'M6 24 L6 39 M6 75 L6 90'],
  "'":[14,'M10 0 L5 26'],'/':[42,'M0 108 L42 -8'],
  '+':[60,'M0 50 L60 50 M30 20 L30 80'],'-':[53,'M0 52 L53 52'],
  '!':[13,'M6 0 L6 69 M6 86 L6 100'],
  '(':[26,'M24 -7 C7 10 3 29 3 50 C3 71 7 90 24 107'],
  ')':[26,'M2 -7 C19 10 23 29 23 50 C23 71 19 90 2 107'],
  '×':[57,'M3 29 L54 80 M54 29 L3 80'],
  ' ':[28,'']
}
// The race cluster has shorter radii, a wider stance and cut terminals.
// Curves into the flats leave enough aperture in 3, 6, 8 and 9 at speed.
const race={
  0:[79,'M24 1 L55 1 C68 1 74 7 74 20 L74 80 C74 93 68 99 55 99 L24 99 C11 99 5 93 5 80 L5 20 C5 7 11 1 24 1 Z'],
  1:[79,'M8 25 L42 1 L51 1 L51 106'],
  2:[79,'M4 23 L4 19 C4 7 11 1 24 1 L56 1 C68 1 75 6 75 18 L75 29 C75 39 70 44 59 50 L16 72 C8 76 4 80 4 90 L4 99 L80 99'],
  3:[79,'M3 1 L56 1 C68 1 74 7 74 18 L74 29 C74 41 68 48 54 48 L24 48 M54 48 C69 48 75 55 75 68 L75 80 C75 93 68 99 55 99 L1 99'],
  4:[79,'M51 -2 L4 64 L4 72 L84 72 M58 33 L58 106'],
  5:[79,'M77 1 L9 1 L5 46 L53 46 C68 46 75 53 75 66 L75 79 C75 93 68 99 53 99 L1 99'],
  6:[79,'M70 1 L27 1 C11 1 5 9 5 26 L5 78 C5 93 11 99 26 99 L54 99 C68 99 75 93 75 79 L75 64 C75 51 68 45 54 45 L26 45 C13 45 5 52 5 65'],
  7:[79,'M0 1 L74 1 L74 10 L24 104'],
  8:[79,'M25 47 L54 47 C69 47 75 54 75 66 L75 80 C75 93 68 99 54 99 L25 99 C11 99 4 93 4 80 L4 66 C4 54 10 47 25 47 Z M25 47 C12 47 6 41 6 29 L6 18 C6 7 12 1 25 1 L54 1 C67 1 73 7 73 18 L73 29 C73 41 67 47 54 47'],
  9:[79,'M8 99 L52 99 C68 99 74 91 74 74 L74 22 C74 7 68 1 53 1 L25 1 C11 1 4 7 4 21 L4 36 C4 49 11 55 25 55 L53 55 C66 55 74 48 74 35'],
  N:[83,'M4 106 L4 1 L14 1 L69 99 L79 99 L79 -6'],
  R:[81,'M5 106 L5 1 L56 1 C69 1 75 7 75 20 L75 36 C75 49 69 55 56 55 L5 55 M43 55 L79 103']
}
// The hand-printed numerals on the Baan keep the open bowls and narrow
// proportions of a mechanical speedometer, including its little foot on 1.
const classic={
  0:[59,'M29.5 0 C48 0 56 18 56 50 C56 82 48 100 29.5 100 C11 100 3 82 3 50 C3 18 11 0 29.5 0 Z'],
  1:[59,'M8 19 C18 16 26 9 31 1 L34 1 L34 99 M10 99 L56 99'],
  2:[59,'M4 28 C6 10 15 0 30 0 C46 0 55 11 55 25 C55 46 40 56 16 83 L3 98 L3 99 L59 99'],
  3:[59,'M4 24 C6 8 16 0 29 0 C44 0 54 9 54 23 C54 38 44 46 28 47 L21 47 M28 47 C46 48 56 57 56 73 C56 89 45 100 29 100 C13 100 4 89 2 74'],
  4:[59,'M46 104 L46 1 L43 1 L2 68 L2 71 L63 71'],
  5:[59,'M55 1 L10 1 L5 47 C12 40 21 37 29 37 C46 37 56 50 56 68 C56 88 46 100 29 100 C15 100 5 91 3 77'],
  6:[59,'M49 -1 C28 14 4 39 4 66 C4 87 13 100 30 100 C46 100 56 87 56 69 C56 51 46 38 30 38 C18 38 7 47 4 64'],
  7:[59,'M0 1 L56 1 L56 4 C37 33 23 71 19 104'],
  8:[59,'M29 47 C45 47 56 58 56 74 C56 89 45 100 29 100 C14 100 3 89 3 74 C3 58 14 47 29 47 Z M29 47 C43 47 53 37 53 23 C53 10 43 0 29 0 C15 0 6 10 6 23 C6 37 15 47 29 47 Z'],
  9:[59,'M10 101 C31 86 55 61 55 34 C55 13 46 0 29 0 C13 0 3 13 3 31 C3 49 13 62 29 62 C41 62 52 53 55 36']
}
const normalize=value=>String(value).replace(/[–−]/g,'-').replace(/’/g,"'")
const paths=new Map()
const families={standard:drawings,race,classic}
// The studio keeps the original curves as editable splines. Export the
// drawings as data, without depending on how this module is formatted.
export function instrumentGlyphs(){return families}
const glyph=(key,face)=>face[key]??drawings[key]??drawings[' ']
export function measureLegend(str,tracking=22,style='standard'){
  const text=normalize(str),face=families[style]??drawings
  let length=0
  for(let i=0;i<text.length;i++)length+=glyph(text[i],face)[0]+(i?tracking:0)
  return length
}
export function label(c,txt,x,y,size,color='#f4f3ec',weight=500,align='center',style='',limit=999){
  const family=style==='race'||style==='classic'?style:'standard'
  const face=families[family]
  const italic=String(weight).startsWith('italic')||face===race
  const bold=parseInt(String(weight).replace('italic ',''),10)||500
  const small=size<24
  const stroke=9.4+(bold-400)*.021+(small?2.45:0)
  const tracking=style==='wide'?32:face===race?22:small?23:19
  const scale=size*(face===race?.721:.699)/100
  const body=normalize(txt)
  const advance=measureLegend(body,tracking,family)
  const shear=italic?.137:0
  const margin=.5*(stroke+shear*100)
  const breadth=Math.min(scale,limit/(advance+2*margin))
  const origin=align==='center'?-advance*.5:align==='right'?-advance-margin:margin
  if(typeof Path2D==='undefined'||typeof c.transform!=='function'){
    // Record the nominal point size and the fitted dimensions independently.
    c.lettering={family,tracking,stroke,origin,shear,width:breadth/size,height:scale/size}
    c.textAlign=align;c.textBaseline='middle'
    c.font=(italic?'italic ':'')+bold+' '+size+'px Officina'
    c.fillStyle=color;c.fillText(String(txt),x,y,limit)
    return
  }
  c.save()
  c.translate(x,y)
  c.transform(breadth,0,-shear*breadth,scale,0,0)
  c.translate(origin,-50)
  c.lineCap='butt'
  c.lineJoin=face===race?'miter':'round'
  c.miterLimit=2.2
  c.strokeStyle=color
  c.lineWidth=stroke
  for(let i=0;i<body.length;i++){
    const [width,drawing]=glyph(body[i],face)
    if(drawing){
      let shape=paths.get(drawing)
      if(!shape){shape=new Path2D(drawing);paths.set(drawing,shape)}
      c.stroke(shape)
    }
    c.translate(width+tracking,0)
  }
  c.restore()
}
