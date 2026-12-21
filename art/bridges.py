"""GHAT | I ponti del Bhor Sandhya
Original road engineering and architecture in Blender. All dimensions in metres.

Build with the project Python environment, then headless Blender:
  python art/bridges.py --surface
  blender --background --factory-startup --threads 2 --python-exit-code 1 --python art/bridges.py

The optional -- --audit flag on the Blender command checks the saved source
against the game mesh. Use -- --probe for a two-bridge development export.

Both passes ask the game's route.js for the current road survey using Node.
Re-run these commands after regrading or moving the route. No external models,
photographs, scans, or downloaded texture data are used.
"""
from pathlib import Path
from math import *
import sys, subprocess, json, os, gzip, struct, time
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SURFACE=ROOT/'public'/'surface'/'bridges.webp'
MODELS=ROOT/'public'/'models'/'bridges.bin'
SCENE=ROOT/'art'/'Viaducts.blend'
MARK=time.perf_counter()

# The positive lateral offset is right. +Y in Blender points along the road at
# heading zero. Supplying real centreline points avoids bending cables across
# traffic on the high pass, where the curvature changes sign four times.
survey="""
import {bridges,roadPoint,bank,heading} from './src/route.js';
console.log(JSON.stringify(bridges.map(([a,b])=>{
  const rows=[];
  for(let d=a-28;d<=b+28;d++){
    const p=roadPoint(d)
    rows.push([p.x,-p.z,p.y,heading(d),bank(d)])
  }
  return [a,b,rows]
})))
"""
def measure_route():
    node=os.getenv('NODE_BINARY','node')
    opts=dict(cwd=ROOT)
    if os.name=='nt':opts['creationflags']=subprocess.CREATE_NO_WINDOW
    return json.loads(subprocess.check_output([node,'--input-type=module','-e',survey],**opts))
routes=measure_route()
names=[
    "Ponte dell'Alba","Viadotto delle Fonti","Ponte del Bosco",
    "Ponte Khopoli","Ponte del Vento","Viadotto della Rocca",
    "Viadotto delle Aquile","Ponte di Ferro","Ponte dei Gabbiani",
    "Ponte della Torre","Ponte della Stella"
]

def create_atlas():
    from PIL import Image,ImageDraw,ImageFont
    from scipy.ndimage import map_coordinates,gaussian_filter
    N=376
    rng=np.random.default_rng(128457)
    Y,X=np.mgrid[:N,:N].astype(np.float32)/N
    canvas=Image.new('RGB',(1536,1536))
    def tile(i,im,wrap=True):
        padded=np.pad(np.asarray(im,dtype=np.uint8),[(4,4),(4,4),(0,0)],mode='wrap' if wrap else 'edge')
        canvas.paste(Image.fromarray(padded),(384*(i%4),384*(i//4)))
    def field(w,h=None,u=X,v=Y):
        h=h or w
        return map_coordinates(rng.standard_normal((h,w),np.float32),[v*h,u*w],order=3,mode='grid-wrap')
    def grain():
        return rng.standard_normal(X.shape,np.float32)
    sat=lambda t:np.clip(t,0,1)
    def store(i,light,height,patina):
        tile(i,np.rint(255*sat(np.stack((light,height,patina),-1))))
    def edge(p,w):return sat(1-np.abs((p+.5)%1-.5)/w)
    haze=field(3)*.51+field(7)*.4+field(15)*.329+field(31)*.245+field(62)*.192+field(125)*.146
    grime=field(30,4)*.7+field(88,8)*.37+field(240,41)*.21
    dust=grain()
    # Board-formed concrete. A pair of horizontal board joints and tiny
    # recessed tie plugs collect runoff below each formwork seam.
    x=X+.00052*field(41);y=Y+.00064*field(58)
    panel=np.maximum(edge(x*2,.011),edge(y*4,.018))
    plug=np.hypot((X*4)%1-.5,(Y*4)%1-.5)
    hole=sat(1-plug*22)
    halo=sat(1-np.abs(plug-.047)*70)
    run=edge(x*4+.5,.065)*np.exp(-((y*4+.504)%1)*3.)
    dust2=grain()
    h=.535-.149*panel-.314*hole+.104*halo-.119*run+.044*haze+.024*grime+.039*dust
    store(0,h,.5-.248*panel-.38*hole+.063*halo+.028*dust+.039*haze,sat(.445+.111*haze+.087*grime-.043*panel))
    # Offset stone bond, granite flags and ochre brick. Each course has its own
    # widths, damaged arrises, mortar recesses and mineral colour.
    for i,cols,rows,scale,seam in ((1,6,11,.007,.054),(3,3,6,.001,.025),(6,11,19,.00125,.075)):
        x=X+scale*(field(21)+.53*field(82))+.00077*dust
        y=Y+scale*(field(18)+.41*field(67))+.00051*dust2
        j=np.floor(y*rows).astype(int)%rows
        u=x*cols+(j%2)*.5
        if i==1:u+=rng.uniform(-.27,.27,rows)[j]+.18*field(6,11)
        k=np.floor(u).astype(int)%cols
        v=y*rows
        light=rng.uniform(-1,1,(rows,cols))[j,k]
        tint=rng.uniform(-1,1,(rows,cols))[j,k]
        dist=np.minimum(np.abs((u+.5)%1-.5)*rows/cols,np.abs((v+.5)%1-.5))
        joint=sat(1-dist/seam)
        bevel=sat(1-dist/(seam*2.15))
        rough=.044*field(77)+.035*dust+.061*haze
        val=.532+light*(.067 if i!=3 else .039)+rough-.174*bevel-.17*joint
        elev=.619-.403*bevel-.083*joint+.084*light+.76*rough
        stain=.41+.213*tint+.091*haze+.03*grime
        if i==6:
            val+=.496*joint
            stain-=.181*joint
        store(i,val,elev,stain)
    # Pitted painted iron, including orange-brown corrosion patches.
    pocks=np.power(sat(field(11)*.27+field(36)*.17+field(158)*.087+.096*dust-.28),.53)
    flakes=sat(.06+.31*haze+.24*field(25)+.091*dust)
    rust=sat(pocks*1.35+.47*flakes)
    store(2,.502+.025*dust+.015*haze-.14*pocks,.5+.026*dust+.033*grime-.266*rust,rust)
    # Verdigris on hand-folded copper and milled stainless guard rails.
    rib=edge(X*6,.077)
    oxidation=.511+grime*.119+haze*.186+field(5)*.09
    store(4,.36+.286*oxidation+.045*dust-.094*rib,.5+.31*rib+.034*grime+.021*dust,oxidation)
    brushed=field(6,256)
    store(5,.5+.037*brushed+.019*dust+.022*haze,.526+.012*brushed+.008*dust,.42+.103*brushed+.131*haze)
    # Carved travertine. Pinholes and wavy bedding lines break up dressed faces.
    vein=field(9,127,X,Y+field(4)*.014)
    pores=sat((.645*field(112)+.194*dust+.103*vein-1.11)*2)
    store(7,.518+.027*vein+.035*dust+.045*haze-.26*pores,.504+.017*vein+.016*dust+.018*haze-.287*pores,.482+.121*haze+.094*vein)
    def font(n,serif=False):
        for path in (['C:/Windows/Fonts/timesbd.ttf','DejaVuSerif-Bold.ttf'] if serif else ['C:/Windows/Fonts/arialbd.ttf','DejaVuSans-Bold.ttf']):
            try:return ImageFont.truetype(path,int(n))
            except OSError:pass
        return ImageFont.load_default(size=int(n))
    def age(im,g=1.):
        return np.uint8(np.clip(np.asarray(im)*(1+(haze*.047+grain()*.038)[:,:,None]*g),0,255))
    # Eleven enamel name plaques. Hand-drawn arched bridge road pictogram and
    # the surveyed crossing length. The twelfth slot is a date inscription.
    for i in range(4):
        im=Image.new('RGB',(N,N),(75,50,33))
        for sub in range(3):
            idx=i*3+sub
            block=Image.new('RGB',(N,120),(91,61,40))
            ctx=ImageDraw.Draw(block)
            white=(245,244,225)
            ctx.rounded_rectangle((5,5,N-5,115),radius=10,outline=white,width=3)
            if idx<len(routes):
                ctx.rounded_rectangle((17,23,88,96),5,fill=white)
                ink=(80,60,44)
                ctx.rectangle((23,38,81,62),fill=ink)
                ctx.polygon([(29,38),(33,29),(37,38),(67,38),(71,29),(75,38)],fill=ink)
                for k in (34,52,70):
                    ctx.ellipse((k-7,44,k+7,68),fill=white)
                for q in (69,79):
                    ctx.line([(x,int(q+2*sin(x*.32))) for x in range(23,82)],fill=(45,79,98),width=3)
                label=names[idx]
                size=34
                while ctx.textlength(label,font=font(size))>257:size-=1
                ctx.text((228,42),label,font=font(size),anchor='mm',fill=white)
                a,b,_=routes[idx]
                ctx.text((228,83),f'{b-a} m',font=font(25),anchor='mm',fill=white)
            else:
                ctx.text((188,58),'M D C C C L I I',font=font(39,True),anchor='mm',fill=white)
            im.paste(block,(0,sub*125+3))
        tile(i+8,age(im,.54),False)
    # Old Khopoli clock with three dial rings, individually placed Roman
    # numerals, gilded hands and their cast shadows.
    def radial(r,a,ctr=188):return (ctr+r*sin(a),ctr-r*cos(a))
    def circle(ctx,r,col,w=0):
        box=(188-r,188-r,188+r,188+r)
        if w:ctx.ellipse(box,outline=col,width=w)
        else:ctx.ellipse(box,fill=col)
    im=Image.new('RGB',(N,N),'#50443a');ctx=ImageDraw.Draw(im)
    for r,col in ((186,'#292924'),(180,'#c7ab66'),(172,'#40352d'),(167,'#caba94'),(131,'#f1e2bb'),(111,'#ddc799'),(88,'#ccbb91')):circle(ctx,r,col)
    for i in range(60):
        a=tau*i/60
        ctx.line((radial(161,a),radial(151 if i%5 else 147,a)),fill='#473d29',width=2 if i%5 else 4)
    for i,num in enumerate('XII I II III IV V VI VII VIII IX X XI'.split()):
        ctx.text(radial(134,tau*i/12),num,font=font(27,True),anchor='mm',fill='#332c26')
    for a,l in ((tau*.613,104),(tau*.849,151)):
        for y,b in ((4,'#998158'),(0,'#26261d')):
            ctx.polygon([(x,z+y) for x,z in (radial(-28,a),radial(l*.38,a-.151),radial(l,a),radial(l*.38,a+.151))],fill=b)
    circle(ctx,14,'#5d503e');circle(ctx,10,'#d7c378')
    tile(12,age(im),False)
    im=Image.new('RGB',(N,N),'#998e80');ctx=ImageDraw.Draw(im)
    for r,col in ((187,'#88765d'),(175,'#c6af7c'),(161,'#584736'),(155,'#ab9a76'),(148,'#28495b'),(119,'#31556d')):circle(ctx,r,col)
    for i in range(16):
        a=tau*i/16
        b=134 if i%4==0 else 89 if i%2==0 else 62
        ctx.polygon((radial(b,a),radial(38,a+.196),(188,188)),fill='#947041')
        ctx.polygon((radial(b,a),radial(38,a-.196),(188,188)),fill='#e8ca85')
    circle(ctx,19,'#5a4434');circle(ctx,13,'#ecdb97')
    tile(13,age(im),False)
    im=Image.new('RGB',(N,N),'#182d28');ctx=ImageDraw.Draw(im)
    for i in range(0,N,20):
        ctx.rectangle((4,i+2,N-4,i+12),fill='#395849')
        ctx.line((4,i+13,N-4,i+13),fill='#52735e',width=3)
    for i in (0,177,351):ctx.rectangle((i,1,i+25,N-1),fill='#314d42')
    tile(14,age(im),False)
    im=Image.new('RGB',(N,N),'#111a22');ctx=ImageDraw.Draw(im)
    for i in range(-N,N*2,24):
        for a in (-1,1):
            ctx.line((i,0,i+N*a,N),fill='#82807b',width=3)
    tile(15,age(im),False)
    SURFACE.parent.mkdir(exist_ok=True,parents=True)
    canvas.save(SURFACE,quality=92,method=4)
    print('Bridge materials',SURFACE.stat().st_size,'bytes',flush=True)

if '--surface' in sys.argv:
    create_atlas()
    sys.exit(0)

import bpy
from mathutils import Vector


UP=Vector((0.,0.,1.))
MX=Vector((1.,0.,0.))
MY=Vector((0.,1.,0.))
SAMPLING=1024
MAT_NAMES={}
MATS={}
def finish(label,kind,hexcol):
    rgb=tuple(bytes.fromhex(hexcol))
    p=(kind,*rgb)
    MAT_NAMES[p]=label
    return p

VAPOUR=finish('Bianco • pearl fairing',0,'d6d3c8')
CEMENT=finish('Weathered concrete',0,'a39f96')
DARK=finish('Understructure',0,'6f706d')
STONE=finish('Ashlar • warm granite',1,'ad9b7f')
ROCK=finish('Ashlar • slate',1,'847b6c')
SLATE=finish('Basalt',1,'646366')
IRON=finish('Cast iron',2,'373938')
BLUE=finish('Laguna • painted box section',2,'376679')
SAGE=finish('Bosco • painted box section',2,'3c574f')
SAGE_L=finish('Bosco • rail trim',2,'546858')
WINE=finish('Rosso • plate girders',2,'9f3c27')
WINE_L=finish('Rosso • flashing',2,'be5536')
CREAM=finish('Sera • white enamel',2,'d7d4ca')
OCHRE=finish('Primer',2,'ae702e')
PAVING=finish('Mica granite',3,'988e7e')
GUTTER=finish('Storm strip',3,'6d6c6d')
VERDE=finish('Aged copper',4,'567974')
PATINA=finish('Aged copper • cap',4,'3e5a56')
SILVER=finish('Brushed zinc',5,'958e84')
SHALE=finish('Gunmetal',5,'515a60')
WIRE=finish('Galvanized cable',5,'aba695')
STAY=finish('Stainless stay',5,'ede5cf')
WIRE_D=finish('Braided steel cable',5,'494745')
GOLD=finish('Oiled bronze',5,'ac7a38')
BRICK=finish('Terracotta',6,'bf7959')
CREMA=finish('Pietra serena',7,'bdb4a0')
MARBLE=finish('Istrian stone',7,'d3c8b3')
BASALT=finish('Blue gneiss',7,'686865')
BLACK=finish('Powder coat',7,'201f20')
OAK=finish('Walnut',7,'6b3f26')
OAK_DARK=finish('Waxed walnut',7,'55351e')
LIGHT=finish('Lamp • amber',24,'ffe695')
LED=finish('Lamp • white',25,'fff8d8')
PORT=finish('Aviation • vermilion',26,'ff2a0a')
GLOW=finish('Reflector',27,'ff9817')
PLATES=[finish(names[i],8+i,'ffffff') for i in range(len(names))]
DATE=finish('MDCCCLII',19,'f0e2c6')
DIAL=finish('Campanile • roman dial',20,'ffffff')
CREST=finish('Eight-pointed star',21,'ffffff')
SHUT=finish('Persiane • venetian shutter',22,'ffffff')
MESH=finish('Inspection hatch',23,'c1bbb6')
TILES=np.asarray([4.47,3.98,2.426,2.408,3.117,2.1,2.552,2.121]+[1.]*24,np.float32)
TEX=None

def surface_nodes():
    # A single material group keeps the editable Blender asset compact. The
    # browser's live lighting pass adds local moisture, glaze and reflections.
    g=bpy.data.node_groups.new('Ponti • quarried and formed surfaces','ShaderNodeTree')
    for key,kind in [('Tint','NodeSocketColor'),('Offset','NodeSocketVector'),('Depth','NodeSocketFloat')]:
        g.interface.new_socket(name=key,in_out='INPUT',socket_type=kind)
    for key,kind in [('Colour','NodeSocketColor'),('Normal','NodeSocketVector')]:
        g.interface.new_socket(name=key,in_out='OUTPUT',socket_type=kind)
    def node(code,x,y,operation=None):
        n=g.nodes.new(code);n.location=(x,y)
        if operation:n.operation=operation
        return n
    link=g.links.new
    group=node('NodeGroupInput',-845,273)
    output=node('NodeGroupOutput',587,125)
    uv=node('ShaderNodeUVMap',-1282,28);uv.uv_map='Metres'
    frac=node('ShaderNodeVectorMath',-1091,28,'FRACTION')
    scale=node('ShaderNodeVectorMath',-886,28,'SCALE');scale.inputs[3].default_value=376./1536.
    offset=node('ShaderNodeVectorMath',-690,28,'ADD')
    image=node('ShaderNodeTexImage',-485,28);image.image=TEX
    channels=node('ShaderNodeSeparateColor',-185,28)
    channels.mode='RGB'
    link(uv.outputs[0],frac.inputs[0]);link(frac.outputs[0],scale.inputs[0])
    link(scale.outputs[0],offset.inputs[0]);link(group.outputs['Offset'],offset.inputs[1])
    link(offset.outputs[0],image.inputs['Vector']);link(image.outputs['Color'],channels.inputs[0])
    shade=node('ShaderNodeAttribute',-214,361);shade.attribute_name='Shelter'
    grain=node('ShaderNodeMath',25,128,'MULTIPLY_ADD')
    grain.inputs[1].default_value=1.492;grain.inputs[2].default_value=.254
    mix=node('ShaderNodeMath',221,246,'MULTIPLY')
    tint=node('ShaderNodeVectorMath',402,291,'SCALE')
    link(channels.outputs[0],grain.inputs[0]);link(grain.outputs[0],mix.inputs[0])
    link(shade.outputs['Fac'],mix.inputs[1])
    link(group.outputs['Tint'],tint.inputs[0]);link(mix.outputs[0],tint.inputs[3])
    link(tint.outputs[0],output.inputs['Colour'])
    bump=node('ShaderNodeBump',248,-90)
    bump.inputs['Strength'].default_value=.719
    link(group.outputs['Depth'],bump.inputs['Distance']);link(channels.outputs[1],bump.inputs['Height'])
    link(bump.outputs['Normal'],output.inputs['Normal'])
    return g

def make_materials():
    global TEX
    TEX=bpy.data.images.load(str(SURFACE))
    TEX.name='Ponti • aged masonry, painted metal, insignia'
    TEX.pack()
    TEX.colorspace_settings.name='Non-Color'
    surface=surface_nodes()
    for k,name in MAT_NAMES.items():
        tile,*rgb=k
        m=MATS[k]=bpy.data.materials.new(name)
        rgb=tuple((v/255.)**2.2 for v in rgb)
        m.diffuse_color=rgb+(1.,)
        m.metallic=.63 if tile in (2,4,5) else .0
        m.roughness=.356 if tile in (2,4,5) else .761
        if not m.node_tree:m.use_nodes=True
        nodes=m.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=m.diffuse_color
        bs.inputs['Metallic'].default_value=m.metallic
        bs.inputs['Roughness'].default_value=m.roughness
        link=m.node_tree.links.new
        if tile>=24:
            bs.inputs['Emission Color'].default_value=m.diffuse_color
            bs.inputs['Emission Strength'].default_value=1.5
        elif tile>=8:
            uv=nodes.new('ShaderNodeUVMap');uv.uv_map='Surface';uv.location=(-791,257)
            image=nodes.new('ShaderNodeTexImage');image.image=TEX;image.location=(-545,245)
            gamma=nodes.new('ShaderNodeGamma');gamma.inputs['Gamma'].default_value=2.2
            gamma.location=(-215,216)
            link(uv.outputs[0],image.inputs['Vector']);link(image.outputs['Color'],gamma.inputs['Color'])
            link(gamma.outputs['Color'],bs.inputs['Base Color'])
        else:
            group=nodes.new('ShaderNodeGroup');group.node_tree=surface
            group.location=(-465,263);group.width=295
            group.inputs['Tint'].default_value=m.diffuse_color
            group.inputs['Offset'].default_value=((tile%4)*.25+4/1536,(3-tile//4)*.25+4/1536,0.)
            group.inputs['Depth'].default_value=.026 if tile in (1,6) else .0015 if tile in (2,4,5) else .007
            link(group.outputs['Colour'],bs.inputs['Base Color']);link(group.outputs['Normal'],bs.inputs['Normal'])

def zpoint(p,h):
    return Vector((p.x,p.y,h))
def axes(a):
    s,c=sin(a),cos(a)
    return Vector((c,-s,0)),Vector((s,c,0))
def framing(p,q,guide=UP):
    z=(q-p).normalized()
    x=z.cross(guide)
    if x.length_squared<.0025:x=z.cross(MX if abs(z.x)<.9 else MY)
    x.normalize()
    return x,z.cross(x)
def round_profile(width,depth,r=.0):
    x=width*.5;y=depth*.5
    if r<=0:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    r=min(x*.98,y*.98,r)
    return [(-x+r,-y),(x-r,-y),(x,-y+r),(x,y-r),(x-r,y),(-x+r,y),(-x,y-r),(-x,-y+r)]
def circle_profile(r,n=8,offset=.0):
    return [(r*cos(i*tau/n+offset),r*sin(i*tau/n+offset)) for i in range(n)]

class Crossing:
    def __init__(self,index,packed):
        self.index=index
        self.a,self.b,self.rows=routes[index]
        self.name=names[index]
        self.mid=(self.a+self.b)*.5
        self.span=self.b-self.a
        self.origin=Vector(self.row(self.mid)[:3])
        self.display=((index%4-1.5)*288,(1-index//4)*518,0)
        self.collection=bpy.data.collections.new(f'{index+1:02d} • {self.name} — {self.span} m')
        bpy.context.scene.collection.children.link(self.collection)
        self.out=packed
        self.vertices=[];self.faces=[];self.paint=[];self.uvs=[];self.occlusion=[];self.curved=[]
        self.triangles=0
        self.parts=[]
        self.footway_lights=[]
        self.section('Deck and sidewalks')
    def row(self,d):
        t=d-self.a+28
        i=int(t)
        if i==t:return self.rows[i]
        return tuple(v+(w-v)*(t-i) for v,w in zip(self.rows[i],self.rows[i+1]))
    def p(self,d,l=0,h=0,flat=False):
        x,y,z,a,b=self.row(d)
        return Vector((x+cos(a)*l,y-sin(a)*l,z+h+(0. if flat else l*b)))-self.origin
    def basis(self,d):return axes(self.row(d)[3])
    def section(self,role,below=False):
        if self.vertices:self.flush()
        self.role=role
        self.below=below
    def poly(self,material,points,ao=1.,uv=None,hidden=None):
        pts=tuple(points)
        if len(pts)<3:raise ValueError('face needs three corners')
        n=len(self.vertices)
        self.vertices.extend(pts)
        self.faces.append(range(n,n+len(pts)))
        self.paint.append((material,self.below if hidden is None else hidden))
        if uv is not None:self.uvs.append((n,uv))
        if isinstance(ao,(tuple,list)):self.occlusion.extend(ao)
        else:self.occlusion.extend([ao]*len(pts))
    def connect(self,prev,ring,material,ao=1.,closed=True,hidden=None):
        if isinstance(ao,(tuple,list)):ao=(ao[0],ao[0],ao[1],ao[1])
        for i in range(len(ring)-(0 if closed else 1)):
            j=(i+1)%len(ring)
            mat=material if isinstance(material,tuple) else material[i]
            coord=((0.,0.),(1.,0.),(1.,1.),(0.,1.)) if mat==LIGHT else None
            self.poly(mat,(prev[i],prev[j],ring[j],ring[i]),ao,coord,hidden)
    def extrude(self,p,q,outline,material,x,y,cap=True,ao=1.,top=None,hidden=None):
        low=[p+x*u+y*v for u,v in outline]
        high=[q+x*u+y*v for u,v in (top if top is not None else outline)]
        self.connect(low,high,material,ao,hidden=hidden)
        capmat=material if isinstance(material,tuple) else material[0]
        if cap:
            self.poly(capmat,low[::-1],ao[0] if isinstance(ao,tuple) else ao,hidden=hidden)
            self.poly(capmat,high,ao[1] if isinstance(ao,tuple) else ao,hidden=hidden)
    def beam(self,p,q,w,h,mat,guide=UP,cap=True,ao=1.,r=.0,hidden=None):
        x,y=framing(p,q,guide)
        self.extrude(p,q,round_profile(w,h,r),mat,x,y,cap,ao,hidden=hidden)
    def box(self,d,l,h,w,b,t,mat,ao=1.,r=0.,flat=False,hidden=None):
        p=self.p(d,l,h-t*.5,flat)
        self.extrude(p,p+UP*t,round_profile(w,b,r),mat,*self.basis(d),ao=ao,hidden=hidden)
    def tube(self,p,q,r,mat,n=6,rt=None,cap=False,ao=1.,hidden=None):
        x,y=framing(p,q)
        index=len(self.vertices)
        self.extrude(p,q,circle_profile(r,n),mat,x,y,cap,ao,circle_profile(rt,n) if rt is not None else None,hidden)
        # Custom barrel normals keep a small silhouette budget without a
        # faceted reflection crawling down every stay during the drive.
        if n>=5:
            correction=(q-p)*((r-(rt if rt is not None else r))/max(1e-8,(q-p).length_squared))
            normals=[(x*cos(i*tau/n)+y*sin(i*tau/n)+correction).normalized() for i in range(n)]
            strip=[]
            for j,u in enumerate(normals):
                v=normals[(j+1)%n]
                strip.extend((u,v,v,u))
            self.curved.append((index,strip))
    def lathe(self,p,profile,n=8,rotation=0.,cap=True,hidden=None):
        prev=None
        for h,r,mat,*params in profile:
            ring=[p+Vector((x,y,h)) for x,y in circle_profile(r,n,rotation)]
            light=params[0] if params else 1.
            if prev is None:
                if cap:self.poly(mat,ring[::-1],light,hidden=hidden)
            else:self.connect(prev,ring,mat,(last,light),hidden=hidden)
            last=light;prev=ring
        if cap:self.poly(mat,prev,light,hidden=hidden)
    def panel(self,centre,east,w,h,mat,yaxis=UP,ao=1.):
        x=east*w*.5;y=yaxis*h*.5
        self.poly(mat,(centre-x-y,centre+x-y,centre+x+y,centre-x+y),ao,((0.,0.),(1.,0.),(1.,1.),(0.,1.)))
    def face_disc(self,p,axis,r,mat,n=24):
        # Clock or enamel crest. Project the whole dial into its circle.
        outline=circle_profile(.5,n)
        self.poly(mat,[p+(axis*x+UP*y)*(2*r) for x,y in outline],1.,[(.5+x,.5+y) for x,y in outline])

    def flush(self):
        # Maintain an editable Blender source grouped by bridge and construction
        # element. The shipping asset is sampled from Blender's mesh data.
        if not self.faces:return
        label=f'{self.index+1:02d} • {self.role}'
        mesh=bpy.data.meshes.new(label)
        # Weld construction seams in the editable mesh. The browser stores
        # its discontinuous shading data on split corners, like Blender loops.
        coords,remap=np.unique(np.asarray(self.vertices,np.float32),axis=0,return_inverse=True)
        remap=remap.reshape(-1)
        faces=[remap[f.start:f.stop].tolist() for f in self.faces]
        mesh.from_pydata(coords.tolist(),[],faces)
        assert not mesh.validate(verbose=True,clean_customdata=False),label
        mesh.calc_loop_triangles()
        obj=bpy.data.objects.new(label,mesh)
        self.collection.objects.link(obj)
        obj.location=self.display
        obj['road_start_m']=self.a;obj['road_end_m']=self.b
        obj['world_origin_m']=tuple(self.origin)
        obj['surface_family']=self.role
        mv,mp,mt=len(mesh.loops),len(mesh.polygons),len(mesh.loop_triangles)
        spatial=np.empty(len(mesh.vertices)*3,np.float32)
        mesh.vertices.foreach_get('co',spatial)
        loops=np.empty(mv,np.int32)
        mesh.loops.foreach_get('vertex_index',loops)
        assert np.array_equal(loops,remap),label
        xyz=spatial.reshape(-1,3)[loops]
        face_normals=np.empty(mp*3,np.float32)
        mesh.polygons.foreach_get('normal',face_normals)
        face_normals=face_normals.reshape(-1,3)
        indices=np.empty(mt*3,np.int32)
        mesh.loop_triangles.foreach_get('loops',indices)
        lengths=np.fromiter((len(f) for f in self.faces),np.int32,count=mp)
        normal=np.repeat(face_normals,lengths,axis=0)
        resources={m:i for i,m in enumerate(dict.fromkeys(m for m,_ in self.paint))}
        for key in resources:mesh.materials.append(MATS[key])
        mesh.polygons.foreach_set('material_index',np.fromiter((resources[m] for m,_ in self.paint),np.int32,count=mp))
        palette=np.array([(m[0]+(32 if b else 0),m[1],m[2],m[3]) for m,b in self.paint],np.uint8)
        code=np.repeat(palette,lengths,axis=0)
        # Automatically project mineral grain in metres, rotating each surface
        # to keep the projected area well conditioned on curved deck edges.
        plane=np.argmax(np.abs(normal),axis=1)
        x,y,z=xyz.T
        uv=np.stack((np.where(plane==0,y,x),np.where(plane==2,y,z)),axis=1)
        uv/=TILES[code[:,0]%32,None]
        if self.curved:
            for offset,coords in self.curved:normal[offset:offset+len(coords)]=coords
            mesh.polygons.foreach_set('use_smooth',np.ones(mp,np.bool_))
            mesh.normals_split_custom_set(normal)
        uv[code[:,0]%32==24]=(.5,.5)
        for offset,coords in self.uvs:uv[offset:offset+len(coords)]=coords
        shade=np.asarray(self.occlusion,np.float32)
        attr=mesh.attributes.new('Shelter','FLOAT','CORNER')
        attr.data.foreach_set('value',shade)
        # Both sets of UVs are deliberately retained for further editing in
        # Blender. The first is a physical repeat, the second is the atlas.
        raw=code[:,0]%32
        metric=uv.copy();metric[raw==3,0]*=2.
        mesh.uv_layers.new(name='Metres').data.foreach_set('uv',np.ascontiguousarray(metric.ravel()))
        sign=(raw>=8)&(raw<20)
        region=np.where(sign,8+(raw-8)//3,np.where(raw>=20,raw-8,raw))
        uva=np.mod(uv,1.)
        uva[raw>=8]=uv[raw>=8]
        uva[sign,1]=1.-(4.+(1.-uva[sign,1])*118.+((raw[sign]-8)%3)*125.)/376.
        uva=(uva*376+4)/384
        uva[:,0]=(uva[:,0]+region%4)/4.
        uva[:,1]=(uva[:,1]+(3-region//4).astype(np.int8))/4.
        mesh.uv_layers.new(name='Surface').data.foreach_set('uv',np.ascontiguousarray(uva.ravel()))
        mesh.uv_layers.active_index=1
        mesh.update()
        if self.role=='Road alignment reference':
            obj.hide_render=True
            obj['guide_only']=True
        else:
            assert np.isfinite(xyz).all() and np.isfinite(normal).all()
            assert np.all(np.sum(normal*normal,axis=1)>.91),label
            # The Y-up runtime uses -Z as forward. Fixed-point local positions
            # quantize to 0.98 mm and keep repeated strips watertight.
            pos=np.round(xyz[:,[0,2,1]]*SAMPLING).astype('<i4')
            pos[:,2]*=-1
            dirs=np.empty((mv,4),np.int8)
            dirs[:,:3]=np.rint(normal[:,[0,2,1]]*127).astype(np.int8)
            dirs[:,2]*=-1;dirs[:,3]=code[:,0]
            tint=np.empty((mv,4),np.uint8)
            tint[:,:3]=code[:,1:]
            # A face's planar projection is enough to reconstruct authored
            # physical UVs in the vertex shader. On signs, swap unused tint
            # channels for the two local coordinates. Preserve sub-mm positions.
            tint[:,3]=np.rint(np.clip(shade,0.,1.)*63).astype('u1')+64*plane.astype('u1')
            img=((raw>=8)&(raw<=24))|(raw==3)
            assert np.all((uv[img]>=0.) & (uv[img]<=1.)),label
            tint[img,:2]=np.rint(255*uv[img]).astype('u1')
            # Classify whole Blender faces, keeping all triangles of an
            # inscription, cap or arch block in the same rendering tier.
            faces=np.empty(mt,np.int32)
            mesh.loop_triangles.foreach_get('polygon_index',faces)
            tri=indices.reshape(-1,3)
            a,b,c=np.swapaxes(xyz[tri],0,1)
            norm=lambda v:np.sqrt(np.einsum('ij,ij->i',v,v))
            longest=np.maximum(np.maximum(norm(a-b),norm(b-c)),norm(c-a))
            thickness=norm(np.cross(b-a,c-a))/np.maximum(longest,1.e-6)
            emit=raw[tri[:,0]]>=24
            def sharp(radius,distance,width,stroke):
                return emit | ((longest>=radius) & ((thickness>width) |
                    ((longest>distance)&(thickness>stroke)) | (longest>8.34)))
            medium=sharp(.364,2.66,.075,.039)
            low=sharp(.652,3.797,.103,.066)
            tier=np.where(low,0,np.where(medium,1,2))
            group=np.full(mp,2,np.uint8)
            np.minimum.at(group,faces,tier)
            self.parts.append((pos,dirs,tint,tri.astype('<i4'),group[faces]))
            self.triangles+=mt
        self.vertices.clear();self.faces.clear();self.paint.clear();self.occlusion.clear();self.uvs.clear();self.curved.clear()

    def pack(self):
        if self.vertices:self.flush()
        pos,dirs,tint=[np.concatenate(group,axis=0) for group in list(zip(*self.parts))[:3]]
        # Bake broad, signed footway irradiance into the spare blue byte of
        # the UV-mapped flagstones. The shader blends these light pools in
        # with dusk. No per-lamp scene objects or draw calls are required.
        paved=(dirs[:,3]%32)==3
        footway=pos[paved].astype(np.float32)/SAMPLING
        flux=np.zeros(len(footway),np.float32)
        for lamp,warmth in self.footway_lights:
            x,y,z=lamp
            q=footway-(x,z,-y)
            rr=np.einsum('ij,ij->i',q,q)
            flux+=warmth*np.minimum(1.,16.22/np.maximum(rr,1.)) * np.exp(-.034*(q[:,0]**2+q[:,2]**2))
        tint[paved,2]=np.rint(127.5+127.5*np.clip(flux,-1.,1.)).astype('u1')
        ix=[];offset=0
        for p,n,c,indices,tiers in self.parts:
            ix.append(indices+offset);offset+=len(p)
        indices=np.concatenate(ix,axis=0)
        tiers=np.concatenate([part[4] for part in self.parts])
        # Divide by spatial section for the frustum, mirror and shadow passes.
        # A long cable is included in the radius of its own granite anchor.
        yz=pos[:,2]
        order=np.argsort(np.mean(yz[indices],axis=1),kind='stable')
        total=0
        for section in np.array_split(order,ceil(len(indices)/10960)):
            # One shared stream, no new draws. At distance the renderer can
            # skip the trailing runs of tiny hardware and decorative trim.
            current=np.sort(section)
            level=tiers[current]
            low=int((level==0).sum())*3
            medium=int((level<=1).sum())*3
            sub=indices[current[np.argsort(level,kind='stable')]]
            points,remap=np.unique(sub.reshape(-1),return_inverse=True)
            assert len(points)<65536
            n=len(points)
            origin=(self.origin.x,self.origin.z,-self.origin.y)
            # A shared position palette lets an edge retain two sharp normals
            # and two materials without shipping the XYZ a second time.
            unique,first,slots=np.unique(pos[points],axis=0,return_inverse=True,return_index=True)
            sequence=np.argsort(first)
            xyz=unique[sequence]
            position_index=np.argsort(sequence)[slots.reshape(-1)]
            def delta(a):
                result=a.copy()
                result[1:]=np.diff(a,axis=0)
                return result
            lo=np.min(xyz,axis=0)/SAMPLING
            hi=np.max(xyz,axis=0)/SAMPLING
            packed=np.ascontiguousarray(delta(xyz).astype('<i4')).view('u1').T
            block=[
                struct.pack('<ff3f3f3fIIIHH',self.a,self.b,*origin,*lo,*hi,n,sub.size,len(xyz),low,medium),
                packed.tobytes(),dirs[points].tobytes(),tint[points].tobytes(),
                delta(position_index).astype('<u2').tobytes(),delta(remap.reshape(-1)).astype('<u2').tobytes()
            ]
            if (n+sub.size)%2:block.append(b'\0\0')
            self.out.append(b''.join(block))
            total+=n
        self.parts.clear()
        print(f'{self.name:24} {self.triangles:7} triangles  {total:7} vertices  {time.perf_counter()-MARK:4.1f}s',flush=True)



# Width at each edge, engraved course and painted steelwork. The pedestrian
# railing is set further back than the game's own steel vehicle barrier.
layout=[
    (7.94,'stay',CREAM),
    (6.59,'stone',IRON),
    (6.74,'truss',SAGE),
    (7.59,'stone',PATINA),
    (6.85,'bow',BLUE),
    (6.63,'stone',IRON),
    (6.39,'pier',SHALE),
    (6.87,'bow',WINE),
    (8.34,'stay',SHALE),
    (6.76,'stone',PATINA),
    (7.83,'stay',GOLD)
]
cable_stations={0:[768.,874.,978.],8:[20662.,20788.,20914.],10:[23642.,23742.]}
promenades={
    1:[(2952.,-1,True),(3024.,1,False),(3088.,-1,True)],
    3:[(8991.,-1,False),(9054.,1,False),(9181.,-1,False),(9253.,1,False)],
    5:[(14174.,-1,True),(14284.,-1,True),(14370.,1,False)],
    9:[(22572.,-1,True),(22676.,-1,True)]
}
def approach(c,d):
    t=min(1.,max(.0,min(d-c.a+24,c.b+24-d)/20.))
    return t*t*(3.-2.*t)
def width(c,d):return 4.974+(c.w-4.974)*approach(c,d)
def setbacks(c,s):
    # Cut the coping back neatly where it meets the doorways and balconies.
    cuts=[(d,.958) for d,side,_ in promenades.get(c.index,[]) if side==s]
    if c.index==3:cuts.append((9118.,4.881 if s<0 else 1.356))
    if c.index==9 and s==1:cuts.append((22641.,4.881*.729))
    if c.style=='stay':cuts.extend((d,1.534) for d in cable_stations[c.index])
    return cuts
def rail_end(c,entry):
    # Fold the exposed end of the right-hand road barrier back into a low
    # slotted anchor. The continuous downhill rail belongs to road.js.
    d=c.a-2 if entry else c.b+4
    sign=-1 if entry else 1
    shape=[(.08,.451),(.006,.477),(-.008,.545),(.045,.601),(.046,.65),
           (-.006,.711),(-.006,.774),(.065,.81),(.136,.801),(.136,.451)]
    previous=None
    for ds,l,h in [(0.,0.,0.),(.64,.015,-.008),(1.89,.129,-.187),(2.83,.166,-.53)]:
        q=d+ds*sign
        ring=[c.p(q,4.68+l+r,z+h) for r,z in shape]
        if previous:c.connect(previous,ring,[SHALE,SILVER,SILVER,SHALE,SILVER,SILVER,SILVER,SILVER,SHALE,SHALE])
        previous=ring
    q=d+1.144*sign
    c.box(q,4.851,.388,.092,.137,.552,SHALE)
    c.box(d+2.882*sign,4.913,.223,.348,.563,.224,DARK,r=.047)
    c.box(d+2.846*sign,4.914,.341,.278,.475,.031,SILVER)
    for k in (-1,1):
        p=c.p(d+2.853*sign+.156*k,5.003,.343)
        c.tube(p,p+UP*.054,.029,SHALE,6,cap=True)
    for h in (.551,.715):
        p=c.p(d+1.006*sign,4.693,h-.068)
        c.tube(p,p+c.basis(d)[0]*.083,.022,SILVER,6,cap=True)

def deck(c):
    a,b=c.a,c.b
    historic=c.style=='stone'
    edge=CREMA if historic else CEMENT
    side=STONE if historic else CEMENT
    corner=ROCK if historic else DARK
    faces=(edge,edge,PAVING,PAVING,edge,edge,corner,side,side,DARK)
    for s in (-1,1):
        previous=None
        last=None
        for d in range(a-24,b+25,2):
            w=width(c,d)
            v=approach(c,d)
            lip=.124+.119*min(1.,v*3.)
            surface=.121+.051*min(1.,v*3.)
            profile=[(4.35,-.074),(4.35,.105),(4.37,.124),(4.66,.127+.01*v),
                     (w-.236,surface),(w-.224,lip),(w,lip),(w,-.267),
                     (w-.286,-.311),(w-.62,-.854),(w-1.024,-1.35)]
            pts=[c.p(d,l*s,h) for l,h in profile]
            if previous:
                approach_curb=s>0 and (d<=a-2 or d>b+4)
                for j,mat in enumerate(faces):
                    if j<3 and approach_curb:continue
                    stitch=j==3 and approach_curb
                    if stitch:
                        # Meet the existing roadside curb on the approaches.
                        prev=c.p(d-2,4.608*s,.121)
                        cur=c.p(d,4.608*s,.121)
                    else:prev=previous[j];cur=pts[j]
                    corners=(prev,previous[j+1],pts[j+1],cur)
                    if mat==PAVING:
                        # Each course of granite flags turns with the local
                        # tangent and bank. Four metres fit the packed U range.
                        u0=(4.608 if stitch else profile[j][0])-4.35
                        uv=[(u0*.25,0.),((old[j+1][0]-4.35)*.25,0.),
                            ((profile[j+1][0]-4.35)*.25,1.),(u0*.25,1.)]
                        ao=(.85,.991,.991,.85) if j==2 else (.991,.76,.76,.991)
                        c.poly(mat,corners,ao,uv)
                    else:
                        c.poly(mat,corners,.82 if j in (0,7) else .684 if j>7 else 1.,hidden=j>=6)
                if s==1:
                    # Only the underside is closed below the game's live asphalt.
                    c.poly(DARK,(last,previous[-1],pts[-1],c.p(d,1.024-w,-1.35)),.66,hidden=True)
            if d in (a-24,b+24):
                # Blunt, rounded-out shoulders are sealed even when the terrain
                # falls away a few centimetres beside the asphalt.
                c.poly(edge,pts[:8]+[c.p(d,4.458*s,-.223)],.846)
            previous=pts;old=profile;last=c.p(d,1.024-w,-1.35)
        # Recessed expansion joints on the footway at each structural bay.
        for d in range(a+18,b-3,32):
            left=4.66;right=c.w-.231
            c.poly(IRON,(c.p(d-.041,s*left,.143),c.p(d+.041,s*left,.143),c.p(d+.041,s*right,.18),c.p(d-.041,s*right,.18)),.794)
        for d in range(a+9,b-3,16):
            # Flush drainage grate in a cast frame, set off the road lip.
            l=s*5.019
            h=.137+.035*(abs(l)-4.66)/(c.w-.236-4.66)
            grid=[c.p(d+q,l+r,h+.013) for r,q in ((-.144,.299),(-.144,-.299),(.144,-.299),(.144,.299))]
            c.poly(MESH,grid,.745,((0.,0.),(1.,0.),(1.,1.),(0.,1.)))
            for p,q in zip(grid,grid[1:]+grid[:1]):c.beam(p,q,.021,.022,SHALE,UP,False,.69)
        # Pair of profiled rail caps and interrupted stone coping.
        margin=.954 if c.style=='stay' else .31 if not historic else .427
        cuts=setbacks(c,s)
        steps=[d for d in range(a-16,b+17,4) if not any(abs(d-k)<u+.992 for k,u in cuts)]
        steps.extend(k+r*u for k,u in cuts for r in (-1,1))
        steps.sort()
        previous=None
        for i,d in enumerate(steps):
            x=s*max(5.192,width(c,d)-margin)
            if historic:
                profile=[(-.159,.148),(-.159,.44),(-.206,.482),(-.206,.576),(.199,.576),(.199,.43),(.162,.16)]
                pieces=[side,edge,edge,edge,edge,side]
            else:
                profile=[(-.039,1.131),(-.039,1.223),(.047,1.223),(.047,1.131),(-.039,1.131)]
                pieces=[c.trim,SILVER,c.trim,SHALE]
            pts=[c.p(d,x+s*l,h) for l,h in profile]
            mid=(d+steps[i-1])*.5
            if previous and not any(abs(mid-k)<u for k,u in cuts):
                c.connect(previous,pts,pieces,closed=False)
                q=c.p(d,x,.838 if historic else .713)
                old=c.p(steps[i-1],prev_x,.838 if historic else .713)
                c.beam(old,q,.037,.04,c.trim,cap=False)
                if historic:c.beam(old+UP*.34,q+UP*.34,.068,.071,c.trim,cap=False)
            previous=pts;prev_x=x
            c.beam(c.p(d,x,.44 if historic else .144),c.p(d,x,1.199),.081,.109,c.trim,c.basis(d)[1],False,(.56,1.))
            if i==0 or i==len(steps)-1 or any(abs(abs(d-k)-u)<.01 for k,u in cuts):
                c.box(d,x,.643,.23,.198,1.114,edge if historic else SHALE,r=.034)
            if historic and (d-a)%16==0:
                c.box(d,x,.748,.571,.559,1.22,edge,(.67,1.),r=.055)
                c.box(d,x,1.357,.692,.688,.159,MARBLE,.962,r=.052)
                c.box(d,x,1.46,.542,.532,.075,edge,r=.042)
    for entry in (True,False):rail_end(c,entry)
    c.section('River foundations',True)
    # The abutment continues into solid terrain through the full approach ramp.
    for d in (a-9,b+9):
        x,y=c.basis(d)
        p=c.p(d,0,-1.231)
        bottom=zpoint(p,-.021-c.origin.z)
        c.extrude(bottom,p,round_profile(c.w*1.52,10.43,1.12),side,x,y,False,(.68,.77),round_profile(c.w*1.51,10.43,1.12))
        c.extrude(p-UP*.814,p+UP*.31,round_profile(c.w*1.69,11.02,.654),edge,x,y,True,.66)

def pier(c,d,head=0.,masonry=False,along=4.04):
    # A two-stage cutwater at lake level, tapered shaft, bearings and hammerhead.
    x,y=c.basis(d)
    top=c.p(d,0,head-1.537)
    base=zpoint(top,-.015-c.origin.z)
    tall=top.z-base.z
    width0=(c.w-1.321)*2 if masonry else 5.84
    stone=ROCK if masonry else DARK
    structural=STONE if masonry else CEMENT
    ed=CREMA if masonry else CEMENT
    taper=min(5.,tall*.026)
    height=min(4.,tall*.231)
    head_h=2.31 if masonry else 3.682
    toe=base+UP*height
    worn=round_profile(width0+taper+1.6,along+taper+2.,1.161)
    c.extrude(base,toe,worn,stone,x,y,True,(.416,.885))
    c.extrude(toe-UP*.13,toe+UP*.511,worn,ed,x,y,True,.92,round_profile(width0+taper+.16,along+taper+.17,.637))
    cap=top-UP*head_h if tall>head_h+height+1.53 else top-UP*.464
    upper=round_profile(width0,along,.496)
    stem=toe+UP*.365
    shaft=max(.1,cap.z-stem.z)
    count=max(1,ceil(shaft/45))
    for k in range(count):
        def outline(f):return round_profile(width0+taper*(1.-f),along+taper*(1.-f),.578-.082*f)
        v=k/count;t=(k+1)/count
        c.extrude(stem+UP*shaft*v,stem+UP*shaft*t,outline(v),structural,x,y,False,(.789+.101*v,.789+.101*t),outline(t))
        if k:
            w=width0+taper*(1-v)
            l=along+taper*(1-v)
            c.extrude(stem+UP*(shaft*v-.136),stem+UP*(shaft*v+.163),round_profile(w+.12,l+.12,.69),stone,x,y,False,.872)
    c.extrude(cap,top-UP*.192,upper,structural,x,y,False,(.73,.655),round_profile(2*c.w-1.61,along+.748,.412))
    c.extrude(top-UP*.34,top+UP*.341,round_profile(2*c.w-1.46,along+.938,.326),ed,x,y,True,.731)

def arches(c,n):
    # Barrel vaults with separate radial voussoirs, a pale archivolt and a
    # narrow drip course. Each arch follows the deck while its piers are plumb.
    a=c.a-1.;b=c.b+1.
    span=(b-a)/n
    r=span*.5-1.641
    h=min(r*.87,15.)
    for i in range(n+1):
        ctr=a+i*span
        pier(c,ctr,-h-.19,True,3.966)
        c.box(ctr,0,-h*.5-1.88,c.w*2-2.612,3.66,h+1.19,STONE,.765,r=.26)
        c.box(ctr,0,-h-1.343,c.w*2-2.111,3.955,.637,CREMA,.836,r=.116)
    for i in range(n):
        mid=a+(i+.5)*span
        last=None
        for j in range(19):
            angle=pi*j/18
            k=mid-r*cos(angle)
            m=k-.596*cos(angle)
            inner=-2.411-h+h*sin(angle)
            outer=inner+.566*sin(angle)
            these=[]
            for side in (-1,1):
                l=(c.w-1.34)*side
                pts=[c.p(k,l,inner),c.p(k,l+side*.109,inner),c.p(m,l+side*.109,outer),c.p(m,l,outer),c.p(m,l,-1.245)]
                if j:
                    col=[CREMA,CREMA if j%2 else MARBLE,ROCK,STONE]
                    c.connect(last[side>0],pts,col,.856,False)
                these.append(pts)
            if j:c.poly(ROCK,(last[0][0],last[1][0],these[1][0],these[0][0]),.613)
            last=these

def plaque(c):
    # Keep the enamel name plate in the verge just before the first arch.
    def score(d):
        penalty=abs(d-c.a+6)*.14
        for q in range(c.a-18,c.a+14,2):
            if q%14==0 or q%358==22:penalty+=max(.0,4-abs(q-d))
        return penalty
    d=min(range(c.a-8,c.a-2),key=score)
    x,y=c.basis(d)
    ribs=(5.209,min(6.548,width(c,d)-.118))
    l=sum(ribs)*.5
    w=2.271
    p=c.p(d,l,2.371)
    for u in ribs:
        q=c.p(d,u,.16)+y*.094
        c.tube(q,p+x*(u-l)+UP*.214+y*.094,.043,SILVER,6,cap=True)
        c.tube(q,q+UP*.249,.112,SHALE,6,rt=.092,cap=True)
        c.tube(q+UP*.241,q+UP*.317,.046,SILVER,6)
    c.box(d,l,2.371,w,.057,.746,SHALE,.983,r=.019)
    c.panel(p-y*.032,x,w-.022,.726,PLATES[c.index])
    for h in (-.162,.159):
        q=p+UP*h+y*.077
        c.beam(q-x*1.019,q+x*1.019,.042,.049,SILVER)
        for u in ribs:
            m=q+x*(u-l)
            c.tube(m,m+y*.104,.038,SHALE,6,.026,True)

def led_head(c,p,inward,long=.84):
    # Sealed opal diffuser in a die-cast shoe with a rolled metal brim.
    a=p-inward*.144+UP*.022
    b=a+inward*long
    c.footway_lights.append(((a+b)*.5,-1.))
    c.beam(a,b,.297,.147,SHALE,UP,True,1.,.049)
    c.beam(a+inward*.042-UP*.048,b-inward*.048-UP*.048,.311,.031,SILVER,cap=False)
    c.beam(a+inward*.04-UP*.086,b-inward*.072-UP*.084,.239,.026,LED,cap=False)
    c.beam(a+inward*.082+UP*.074,b-inward*.091+UP*.072,.152,.036,IRON,cap=False)

def lamps(c,points,sides=(-1,1),historic=False,short=False):
    for at in points:
        for s in sides:
            d=at
            if historic:
                # The lamps sit beside the ashlar coping, never on a doorway
                # or in the opening of a belvedere.
                def clear(z):
                    if min((z-c.a)%16,(c.a-z)%16)<.883:return False
                    return all(abs(z-p)>4.234 for p,k,_ in promenades[c.index] if k==s)
                d=next(at+r for n in range(10) for r in (n,-n) if clear(at+r))
            east,north=c.basis(d)
            girder=c.style=='bow'
            l=s*(c.w-(1.281 if c.style=='stay' else .828 if historic else .646 if girder else .856))
            p=c.p(d,l,.968 if girder else .142)
            inward=-east*s
            if historic:
                # Slender cast pedestals, bronze collars, swept scrollwork
                # and a six-sided lantern with a standing-seam copper roof.
                angle=pi/6.-c.row(d)[3]
                c.footway_lights.append((p+UP*4.011,1.))
                c.lathe(p,[(0,.216,IRON,.61),(.16,.211,IRON),(.214,.163,SILVER),(.689,.126,IRON),
                    (.814,.132,IRON),(.919,.081,GOLD),(3.46,.055,IRON),(3.582,.138,IRON),
                    (3.635,.118,GOLD),(3.748,.231,IRON),(4.274,.318,LIGHT),(4.309,.364,IRON),
                    (4.382,.318,VERDE),(4.648,.066,PATINA),(4.813,.021,GOLD)],6,angle)
                for k in range(6):
                    a=k*tau/6+angle
                    offset=Vector((cos(a),sin(a),0))
                    c.beam(p+offset*.229+UP*3.732,p+offset*.319+UP*4.29,.032,.029,IRON,offset,False)
                for side in (-1,1):
                    end=p+east*(side*.274)+UP*3.721
                    lip=p+east*(side*.257)+UP*3.5
                    c.beam(end,p+UP*3.721,.051,.041,IRON,UP,False)
                    c.beam(lip,end,.045,.041,IRON,north,False)
                    c.beam(p+UP*3.292,lip,.041,.046,IRON,north,False)
            else:
                h=4.176 if girder else 4.896 if short else 6.719
                c.lathe(p,[(0,.171,SHALE,.61),(.132,.176,SHALE),(.198,.139,SILVER),(.743,.116,SHALE),
                    (.838,.09,SILVER),(h-.52,.063,SHALE)],8)
                for k in (-1,1):
                    q=p+east*(.107*k)+UP*.11
                    c.tube(q,q+UP*.062,.031,SILVER,6,cap=True)
                prev=None
                for j in range(5):
                    a=pi*.125*j
                    q=p+inward*(.531*(1-cos(a)))+UP*(h-.531*(1-sin(a)))
                    if prev:c.tube(prev,q,.066,SHALE)
                    prev=q
                t=p+UP*h+inward*(.97 if short else 1.761)
                c.tube(prev,t,.063,SHALE)
                led_head(c,t,inward)

def guide(c):
    # Non-exported road alignment, kept in Blender for editing spans.
    c.section('Road alignment reference')
    for d in range(c.a-24,c.b+24,2):
        c.poly(IRON,(c.p(d,-4.34),c.p(d,4.34),c.p(d+2,4.34),c.p(d+2,-4.34)))
        for x in (-3.937,.0,3.937):
            if x==0 and d%8>1:continue
            c.poly(MARBLE,(c.p(d,x-.051,.018),c.p(d,x+.051,.018),c.p(d+2,x+.051,.018),c.p(d+2,x-.051,.018)))



def tendon(c,a,b,colour=STAY,collar=SHALE,r=.071):
    axis=(b-a).normalized()
    c.tube(a,b,r,colour,6)
    c.tube(a-axis*.16,a+axis*1.436,r*2.35,collar,8,r*1.813,True)
    c.tube(a+axis*1.342,a+axis*1.638,r*2.192,SILVER,8,r*1.641,True)
    c.tube(b-axis*.882,b+axis*.15,r*1.553,collar,6,r*2.12)
    c.tube(a+axis*.19,a+axis*.332,r*2.74,GOLD,8)

def cable_stayed(c,stations,variant):
    # Three surveyed fan families. Dawn has a tall A-frame, the coast uses
    # a cupped crosshead at each end of an H-frame, and the final two portals
    # form a lyre around an enamel mariner's star.
    for index,d in enumerate(stations):
        c.section(f'{index+1} / Caisson and hammerhead',True)
        pier(c,d,along=5.28)
        ex,ey=c.basis(d)
        ctr=c.p(d)
        center=variant==1 and index==1
        height=(33.6,41.3,34.8)[variant]*(1.12 if center else 1.)
        cap=(1.376,3.298,2.139)[variant]
        foundation=c.w-.942
        lean=(1.136,5.747*(1-index),3.119*(1-2*index))[variant]
        tone=VAPOUR if variant!=1 else CEMENT
        trim=(SHALE,PATINA,GOLD)[variant]
        def width_at(z):
            t=max(0.,z/height)
            if variant==0:return foundation+(cap-foundation)*t**1.162
            if variant==1:return foundation+.481*sin(t*pi)+(cap-foundation)*t**1.768
            return foundation+(cap-foundation)*sin(t*pi*.593)+.965*max(0.,(t-.68)/.32)**1.62
        def size(h):
            t=max(0.,h/height)
            return (1.967-.726*t,2.978-.867*t)
        c.section(f'{index+1} / Inclined concrete portal')
        for side in (-1,1):
            def leg(z):
                return ctr+ex*(side*width_at(z))+ey*lean*max(0.,z/height)+UP*z
            q=leg(-1.91)
            c.extrude(q,leg(1.412),round_profile(2.42,3.54,.34),CEMENT,ex,ey,True,(.54,.931),round_profile(2.239,3.399,.324))
            c.extrude(leg(1.144),leg(1.317),round_profile(2.323,3.494,.321),trim,ex,ey,True,.953)
            c.extrude(leg(1.347),leg(1.514),round_profile(2.293,3.427,.358),MARBLE,ex,ey,True,.968)
            # Lane-facing inspection grilles and paired handrail brackets.
            # The walkway passes between each hatch and the traffic barrier.
            centerline=leg(-1.91).lerp(leg(1.412),.806)
            face=-ex*side
            q=centerline+face*1.175
            c.beam(q-UP*.302,q+UP*.302,1.076,.192,trim,face)
            c.panel(q+face*.111,ey,.908,.474,MESH)
            for u in (-1,1):
                p=q+ey*(u*.439)
                c.tube(p,p+face*.148,.038,GOLD,6,.031,True)
            for sign in (-1,1):
                q=c.p(d,side*(foundation-.018),.783)+ey*sign*1.778
                c.beam(q-UP*.278,q+UP*.369,.261,.271,trim,ey)
                c.beam(q+UP*.283,q+UP*.384,.279,.302,SILVER,ey)
                for u in (-1,1):
                    p=q+ex*(u*.071)
                    c.tube(p,p+ey*sign*.18,.032,SILVER,6,.028,True)
            prev=None
            for z in [1.32,2.136,.16*height,.295*height,.47*height,.62*height,.754*height,.866*height,height]:
                p=leg(z)
                w,h=size(z)
                ring=[p+ex*a+ey*b for a,b in round_profile(w,h,.171)]
                if prev:
                    c.connect(prev,ring,[tone,MARBLE,tone,tone,tone,MARBLE,tone,tone],(.93,.989))
                    for f in (-1,1):
                        a=last+ey*(f*(lastSize*.5+.013))
                        b=p+ey*(f*(h*.5+.013))
                        if variant==0:
                            c.beam(a,b,.429,.043,trim,ey,False,.778)
                            c.beam(a+ey*f*.031,b+ey*f*.031,.168,.032,LED,ey,False,.871)
                        elif variant==1:
                            # Twin folded edges line a recessed copper flashing.
                            c.beam(a,b,.786,.046,trim,ey,False,.882)
                            for sign in (-1,1):
                                shift=ey*f*.044+ex*(sign*.322)
                                c.beam(a+shift,b+shift,.113,.067,GOLD,ey,False,.944)
                        else:
                            c.beam(a,b,.578,.054,SHALE,ey,False,.872)
                            c.beam(a+ey*f*.073,b+ey*f*.073,.351,.073,GOLD,ey,False)
                            c.beam(a+ey*f*.126,b+ey*f*.126,.094,.052,MARBLE,ey,False)
                prev=ring;last=p;lastSize=h
            p=leg(height)
            c.extrude(p-UP*.052,p+UP*.231,round_profile(1.365,2.238,.174),trim,ex,ey)
            c.extrude(p+UP*.231,p+UP*.327,round_profile(1.297,2.152,.167),MARBLE,ex,ey)
            c.tube(p+UP*.269,p+UP*.81,.095,IRON)
            c.tube(p+UP*.78,p+UP*1.115,.147,PORT,8,rt=.092,cap=True)
            c.tube(p+UP*.28+ey*.48,p+UP*1.977+ey*.48,.029,IRON,4)
            # Straight world-space stays, even where the deck is banked.
            for f in (-1,1):
                if f<0:reach=d-c.a-5 if not index else (d-stations[index-1])*.5-3.1
                else:reach=c.b-d-5 if index==len(stations)-1 else (stations[index+1]-d)*.5-3.1
                count=8 if variant==1 else 7
                for j in range(count):
                    ratio=j/(count-1)
                    rise=(.569+.39*ratio)*height
                    foot=d+f*(13.9+(reach-13.9)*ratio)
                    anchor=c.p(foot,side*(c.w-.287),.511)
                    socket=leg(rise)+ey*f*(size(rise)[1]*.5-.02)
                    c.box(foot,side*(c.w-.287),.266,.52,1.04,.622,CEMENT,.906,r=.066)
                    c.box(foot,side*(c.w-.287),.587,.451,.934,.102,trim,.921)
                    cross,along=c.basis(foot)
                    for u in (-1,1):
                        base=anchor+cross*(u*.141)+along*(f*.352)+UP*.122
                        c.tube(base,base+UP*.081,.046,SILVER,5,.042,True)
                    tendon(c,anchor,socket,STAY if variant!=1 else WIRE,trim,.086 if variant==1 else .077)
        # A tapered crosshead, with an inset drip rail front and back.
        z=(.537,.355,.412)[variant]*height
        p=ctr+UP*z+ey*(z/height)*lean
        half=width_at(z)+.138
        last=None
        for j in range(17):
            f=j/8.-1.
            outer=p+ex*(f*half)
            if variant==1:
                outer+=UP*(.917*sin(pi*abs(f))-.42*abs(f))
                h=-.724-abs(f)*.41
            else:
                h=-.579-f*f*1.42
            v=outer+UP*h
            ring=[outer-ey*1.125+UP*.44,outer+ey*1.125+UP*.44,v+ey*1.125,v-ey*1.125]
            if j:
                c.connect(last,ring,[tone,tone,trim,tone])
                for s in (-1,1):
                    offset=ey*(s*1.139)+UP*.156
                    c.beam(old+offset,v+offset,.083,.086,GOLD,ey,False)
            last=ring;old=v
        if variant==1:
            # The upper tie closes the H-frame above the opening. Its flared
            # haunches pick up the outside faces of the swept legs.
            z=.792*height
            ctr2=ctr+UP*z+ey*lean*.792
            half=width_at(z)
            a,b=ctr2-ex*half,ctr2+ex*half
            c.beam(a,b,1.747,.914,tone)
            c.beam(a-UP*.482,b-UP*.482,1.791,.142,PATINA)
            c.beam(a+UP*.484,b+UP*.484,1.821,.135,CREMA)
            for sign in (-1,1):
                q=ctr2+ex*(half*sign)
                c.beam(ctr2+ex*(half*sign*.431),q-UP*2.347,1.198,.476,tone,UP,False)
        if variant==2:
            for sign in (-1,1):
                face=ey*sign
                q=p-UP*.104+face*1.228
                c.tube(q-face*.342,q,.987,GOLD,24,cap=True)
                c.tube(q-face*.041,q+face*.081,.906,SHALE,24,cap=True)
                c.face_disc(q+face*.097,-ex*sign,.862,CREST,28)
    c.section('Aerial inspection lamps')
    # Light poles beside the pylons preserve the open views between fans.
    lamps(c,[d+3.479 for d in stations],short=True)
    lamps(c,[(a+b)*.5 for a,b in zip(stations[:-1],stations[1:])])

def truss(c):
    nbay=3
    width=c.w-.797
    stations=np.linspace(c.a+1.663,c.b-1.663,nbay+1).tolist()
    for d in stations:pier(c,d,along=3.214)
    material=SAGE
    rim=SAGE_L
    for z,(first,last) in enumerate(zip(stations,stations[1:])):
        c.section(f'{z+1} / Riveted Pratt truss')
        points=np.linspace(first+.452,last-.452,7).tolist()
        depth=7.121
        for s in (-1,1):
            x=s*width
            outer=s*(width+.219)
            inner=s*(width-.218)
            def girder(a,b,w=.249,r=.262):
                # Web, two flange bars and a painted lip where the old oxide
                # finish would wear from runoff and maintenance.
                chord=(b-a).normalized()
                flat=(c.basis((first+last)*.5)[0])
                t=flat.cross(chord).normalized()
                c.beam(a,b,w,r,material,flat,False)
                for q in (-1,1):
                    c.beam(a+t*(q*.5*w),b+t*(q*.5*w),.047,r+.092,rim,flat,False,.987 if q>0 else .718)
            for i,d in enumerate(points):
                l=c.p(d,x,.328)
                h=c.p(d,x,depth)
                c.box(d,x,.426,.774,.749,.57,DARK,.945,.063)
                c.box(d,x,.72,.739,.692,.106,SILVER)
                girder(l,h,.46 if i in (0,6) else .244,.398)
                for y in (.924,depth-.278):
                    c.box(d,inner-s*.06,y,.086,.862,.831,material,.913)
                    c.box(d,outer+s*.06,y,.074,.829,.783,material,.924)
                    for b in (-.32,.32):
                        for r in (-.286,.286):
                            p=c.p(d,inner-s*.091,y+r)+c.basis(d)[1]*b
                            c.tube(p,p-c.basis(d)[0]*s*.062,.042,SILVER,5,.029,True)
                if i:
                    girder(lo,l,.514,.411)
                    girder(hi,h,.417,.412)
                    if i<=3:girder(hi,l,.273,.271)
                    else:girder(lo,h,.273,.271)
                lo=l;hi=h
        for i,d in enumerate(points):
            corners=[c.p(d,side*width,depth) for side in (-1,1)]
            c.beam(*corners,.42,.49,material,UP,False)
            c.beam(corners[0]+UP*.222,corners[1]+UP*.222,.56,.091,rim,UP,False)
            for s in (-1,1):
                x=s*width
                c.beam(c.p(d,x,depth-1.787),c.p(d,x*.634,depth),.237,.211,material,UP,False)
                c.box(d,s*3.872,depth-.276,.82,.39,.156,IRON)
                c.box(d,s*3.872,depth-.369,.632,.334,.046,LED)
                c.footway_lights.append((c.p(d,s*3.872,depth-.369),-1.))
                right,forward=c.basis(d)
                inward=-right*s
                p=c.p(d,x,depth)
                gusset=[(-.182,-.137),(.751,-.137),(.849,.018),(.064,.824),(-.182,.693)]
                for sign in (-1,1):
                    face=forward*sign
                    c.extrude(p+face*.184,p+face*.289,gusset,rim,inward,-UP,True,.877)
                    for u,z in ((.043,.044),(.548,.044),(.043,.543)):
                        q=p+face*.276+inward*u-UP*z
                        c.tube(q,q+face*.087,.047,SILVER,5,.029,True)
            if i:
                for k in (0,1):
                    c.beam(old[k]+UP*.372,corners[1-k]+UP*.372,.124,.139,SAGE_L,UP,False)
                # Retaining saddle where the wind braces pass one another.
                p=.25*(old[0]+old[1]+corners[0]+corners[1])+UP*.372
                c.extrude(p-UP*.101,p+UP*.104,round_profile(.668,.568,.131),material,*c.basis(d))
                for u in (-1,1):
                    q=p+right*(u*.189)-UP*.093
                    c.tube(q,q-UP*.098,.055,SILVER,6,.04,True)
            old=corners

def bowstring(c):
    # The lagoon crossing has plumb hangers. The longer iron arches use
    # pairs of inclined hangers, each set sharing a single bolted shoe.
    lattice=c.index==7
    count=2 if lattice else 3
    stations=np.linspace(c.a+2.,c.b-2.,count+1).tolist()
    w=c.w-.646
    mat=c.trim
    flange=WINE_L if lattice else SILVER
    panels=[flange,flange,mat,mat,mat,flange,flange,flange,mat,mat,mat,flange]
    def profile(u,h,r=.067):
        return [(-u-r,-h),(u+r,-h),(u+r,-h+.069),(u,-h+.069),(u,h-.069),
                (u+r,h-.069),(u+r,h),(-u-r,h),(-u-r,h-.069),(-u,h-.069),
                (-u,-h+.069),(-u-r,-h+.069)]
    for d in stations:pier(c,d,along=4.061)
    for k,(a,b) in enumerate(zip(stations[:-1],stations[1:])):
        c.section(f'{k+1} / Tied arch and anchored hangers')
        h=(b-a)*(.179 if lattice else .183)
        axes=[]
        for i in range(25):
            t=i/24.
            factor=4.*t*(1.-t)
            rise=.744+h*factor
            d=a+1.214+(b-a-2.428)*t
            x=w-1.631*factor
            radius=1.034-.392*factor
            axes.append((d,x,rise,radius))
        for s in (-1,1):
            previous=None
            feet=set()
            for j,(d,x,rise,r) in enumerate(axes):
                lat=s*x
                top=c.p(d,lat,rise)
                right,forward=c.basis(d)
                ring=[top+right*u+UP*v for u,v in profile(r*.5,.604-r*.129)]
                foot=c.p(d,w*s,.585)
                sill=[foot+right*u+UP*v for u,v in profile(.276,.389,.053)]
                if previous:
                    c.connect(previous,ring,panels)
                    c.connect(last,sill,panels,.924)
                else:
                    c.poly(mat,ring[::-1]);c.poly(mat,sill[::-1])
                previous=ring;last=sill
                if j%4==0 and 0<j<24:
                    # Thick bands at the joints between prefabricated sections.
                    def center(t):
                        k,l,z,_=axes[t]
                        return c.p(k,l*s,z)
                    tangent=(center(j+1)-center(j-1)).normalized()
                    band=.207 if lattice else .149
                    c.beam(top-tangent*band,top+tangent*band,r+.241,1.201-r*.206,mat,UP,True,.909,.072)
                    for t in (-1,1):
                        bolt=top+right*(s*(r*.5+.092))+tangent*(t*.079)
                        c.tube(bolt,bolt+right*(s*.091),.047,SILVER,5,.036,True)
                if j%2==0 and 0<j<24:
                    for m in ((-1,1) if lattice else (0,)):
                        bearing=axes[j+m][0]
                        feet.add(bearing)
                        anchor=c.p(bearing-m*.156,w*s,.927)
                        dv=(top-anchor).normalized()
                        c.tube(anchor,top,.067 if lattice else .061,WIRE,6)
                        c.tube(anchor,anchor+dv*.754,.124,SHALE,6,.081)
                        c.tube(anchor+dv*.643,anchor+dv*.786,.094,GOLD,6)
                        c.tube(top-dv*.968,top,.101,IRON,6,.146)
            c.poly(mat,ring);c.poly(mat,sill)
            # Side splice plates, anchor bolts and the retainer above each tie.
            for d in sorted(feet):
                right,forward=c.basis(d)
                c.box(d,s*(w-.296),.588,.082,.632,.581,mat,.891)
                c.box(d,s*w,.988,.422,.653,.062,SHALE,.933)
                for q in (-1,1):
                    for z in (.396,.778):
                        p=c.p(d,s*(w-.329),z)+forward*(q*.206)
                        c.tube(p,p-right*(s*.074),.036,SILVER,5,.031,True)
            for d,x,h0,r in (axes[0],axes[-1]):
                c.box(d,w*s,.411,1.236,2.032,.864,CEMENT,(.527,.962),.159)
                c.box(d,w*s,.842,1.129,1.754,.117,mat)
                # Retaining pin, bearing cap and locknut at each springing.
                right,forward=c.basis(d)
                p=c.p(d,w*s,.998)
                q=p-right*(s*.656)
                c.tube(p+right*(s*.571),q,.341,mat,14,cap=True)
                c.tube(q,q-right*(s*.076),.251,SHALE,12,.214,True)
                c.tube(q-right*(s*.058),q-right*(s*.135),.121,SILVER,6,.111,True)
                for sign in (-1,1):
                    v=p+forward*(sign*.671)-right*(s*.452)-UP*.115
                    c.tube(v,v+UP*.123,.067,SILVER,6,.053,True)
        previous=None
        for i in range(4,21,4):
            d,x,rise,r=axes[i]
            ends=[c.p(d,x*s,rise) for s in (-1,1)]
            c.beam(*ends,.542,.614,mat,UP,False)
            c.beam(ends[0]-UP*.285,ends[1]-UP*.285,.627,.067,flange,UP,False)
            for s in (-1,1):
                c.box(d,x*s*.748,rise-.378,1.08,.296,.176,SHALE)
                c.box(d,x*s*.748,rise-.473,.991,.227,.028,LED)
                c.footway_lights.append((c.p(d,x*s*.748,rise-.473),-1.))
                # Connection plate at the ends of the vertical cross tie.
                c.box(d,x*s*.907,rise,.762,.668,.723,mat,r=.052)
            if previous:
                for j in (0,1):
                    c.tube(previous[j],ends[1-j],.109,mat,6)
            previous=ends
    c.section('Arch footing lighting')
    between=(4 if lattice else 3)/24.
    lamps(c,[a+1.214+(b-a-2.428)*between for a,b in zip(stations[:-1],stations[1:])],(-1,),short=True)

def lookout(c,d,s,canopy=True):
    # A cantilevered octagonal belvedere, projecting on the water side.
    x,y=c.basis(d)
    l=s*(c.w+1.228)
    p=c.p(d,l,.254)
    orientation=pi/8-c.row(d)[3]
    threshold=c.p(d,s*(c.w-.613),.256)
    walk=c.p(d,s*(c.w-1.42),.173)
    c.poly(CREMA,(walk-y*.902,threshold-y*.902,threshold+y*.902,walk+y*.902),.893)
    for sign in (-1,1):
        a=threshold+y*(sign*.902)
        b=walk+y*(sign*.902)
        c.poly(ROCK,(a,b,b-UP*.027,a-UP*.087),.772)
    # Constrain the floor to meet the outer sidewalk. The rib below carries
    # the outer end, with no freestanding columns in the navigation channel.
    for sign in (-1,1):
        a=c.p(d,s*(c.w-1.153),-3.056)+y*sign*1.14
        b=p+x*s*1.486+y*sign*1.14-UP*.411
        c.beam(a,b,.369,.513,ROCK,UP,True,.772,hidden=True)
        c.beam(a-UP*.071,a+UP*2.013,.512,.59,ROCK,x,True,.748,hidden=True)
    c.lathe(p,[(-.86,1.67,ROCK),(-.604,2.139,ROCK),(-.513,2.13,STONE),(-.264,2.42,CREMA),(-.158,2.43,STONE),(.007,2.437,CREMA)],8,orientation,hidden=True)
    offset=[x*u+y*v for u,v in circle_profile(2.143,8,pi/8)]
    frame=PATINA if c.index in (3,9) else IRON
    for i,dim in enumerate(offset):
        v=p+dim
        b=p+offset[(i+1)%8]
        c.lathe(v,[(.0,.151,CREMA),(.36,.129,CREMA),(.395,.148,ROCK),(.457,.094,frame),(.957,.069,frame),(1.142,.091,GOLD)],6)
        if canopy:
            c.tube(v+UP*1.104,v+UP*3.526,.084,frame,8,.066)
            c.tube(v+UP*3.324,v+UP*3.644,.075,GOLD,8,.178)
            c.beam(v+UP*2.872,v.lerp(b,.396)+UP*3.535,.058,.094,frame,UP,False)
            c.beam(b+UP*2.872,b.lerp(v,.396)+UP*3.535,.058,.094,frame,UP,False)
        if s*(dim+offset[(i+1)%8]).dot(x)<-3.39:continue
        for z,r in ((.312,.047),(1.08,.069)):
            c.beam(v+UP*z,b+UP*z,r,r,frame,UP,False)
        c.beam(v+UP*.337,b+UP*1.036,.033,.036,frame,UP,False)
        c.beam(b+UP*.337,v+UP*1.036,.033,.036,frame,UP,False)
    if canopy:
        c.lathe(p,[(3.523,2.341,frame,.67),(3.616,2.51,frame),(3.697,2.558,VERDE),(3.797,2.569,GOLD),(3.898,2.167,VERDE),(4.598,.997,PATINA),(5.171,.322,PATINA),(5.671,.081,VERDE),(5.96,.028,GOLD)],8,orientation)
        for q in offset:
            prev=None
            for z,r in ((3.83,2.478),(4.61,.984),(5.17,.339),(5.73,.074)):
                here=p+q*r/2.143+UP*z
                if prev:c.tube(prev,here,.041,VERDE,5)
                prev=here
        c.tube(p+UP*3.048,p+UP*3.551,.077,IRON,6)
        c.tube(p+UP*2.844,p+UP*3.183,.178,LIGHT,8,.21,True)
        c.footway_lights.append((p+UP*3.014,.661))
        c.tube(p+UP*3.168,p+UP*3.347,.227,frame,8,.084,True)
    # Slatted benches on two faces of the balcony.
    for side in (-1,1):
        q=p+y*side*1.368
        for t in (-.115,.0,.115):
            c.beam(q-x*.796+y*t+UP*.449,q+x*.796+y*t+UP*.449,.094,.069,OCHRE,UP,False)
        for t in (-.642,.642):
            c.beam(q+x*t,q+x*t+UP*.432,.094,.241,IRON,MY,False)

def tower_landing(c,d,s,base,scale,direction):
    # A stone step and cantilevered return provide a real way into the
    # riverside door, which sits partly beyond the edge of the footway.
    east,north=c.basis(d)
    face=north*direction
    right=-east*direction
    side=east*s
    edge=c.w-.427
    gap=4.881*scale
    x=s*(5.433+4.681*scale*.5)
    def at(r,t,h):return base+(side*r+face*t+UP*h)*scale
    def floor(r,t):
        p=at(r,t,0.)
        p.z=max(c.p(d+direction*t*scale,x+s*r*scale,.184).z,base.z+.188*scale)
        return p
    near=gap/scale
    slab=[floor(u,v) for u,v in ((-1.42,2.52),(1.815,2.52),(1.815,near-.227),(1.592,near),(-1.42,near))]
    c.poly(CREMA,slab,.898)
    c.connect([q-UP*.472*scale for q in slab],slab,ROCK,(.731,.918),hidden=True)
    c.poly(ROCK,[q-UP*.471*scale for q in slab],.622,hidden=True)
    c.beam(at(1.05,2.588,-2.16),at(1.05,4.637,-.27),.31,.377,ROCK,UP,hidden=True)
    corners=[floor(1.61,2.846),floor(1.61,near-.217),floor(.532,near-.145),
             c.p(d+gap*direction,s*edge,.182)]
    for v in corners[:-1]:
        c.beam(v,v+UP*.985,.127,.148,IRON,face,False)
        c.beam(v+UP*.936,v+UP*1.056,.196,.183,GOLD,face)
    for a,b in zip(corners,corners[1:]):
        for h in (.287,.955):c.beam(a+UP*h,b+UP*h,.071,.074,IRON,UP,False)
        c.beam(a+UP*.296,b+UP*.949,.046,.039,IRON,UP,False)
        c.beam(b+UP*.296,a+UP*.949,.046,.039,IRON,UP,False)
    def pt(r,h,offset=.0):
        return base+(right*r+face*(2.967+offset)+UP*h)*scale
    c.beam(pt(-.927,.304,.011),pt(.927,.304,.011),.531*scale,.161*scale,CREMA)
    # Segmental surround, hood moulding and a central carved keystone.
    def arch(a,r,o):return pt(r*cos(a),1.656+r*sin(a),o)
    prev=None
    for j in range(13):
        a=pi*j/12.
        verts=[arch(a,.635,-.162),arch(a,.635,.066),arch(a,.846,.066),arch(a,.846,-.162)]
        if j:c.connect(prev,verts,[ROCK,CREMA if j%2 else MARBLE,CREMA,DARK],.94)
        prev=verts
    c.beam(pt(0.,2.261,.059),pt(0.,2.596,.059),.233*scale,.148*scale,MARBLE,face)
    for m in (-1,1):
        a=pt(m*.746,.377,-.039)
        b=pt(m*.746,1.681,-.039)
        c.beam(a,b,.237*scale,.219*scale,CREMA,face)
        c.beam(b-UP*.074*scale,b+UP*.076*scale,.315*scale,.281*scale,MARBLE,face)
    fan=[(cos(pi*j/12),sin(pi*j/12)) for j in range(13)]
    c.poly(MESH,[pt(u*.647,1.644+v*.636,-.021) for u,v in fan],.693,[(.5+.5*u,v) for u,v in fan])
    c.panel(pt(0.,1.02,-.018),right,1.29*scale,1.34*scale,BLACK)
    for k in range(8):
        x0=(k-3.5)*.156
        c.panel(pt(x0,1.025),right,.145*scale,1.274*scale,OAK if k%3 else OAK_DARK)
    for h in (.524,1.404,1.659):
        c.beam(pt(-.642,h,.019),pt(.642,h,.019),.042*scale,.069*scale,IRON)
    for x0 in (-.099,.099):
        q=pt(x0,1.024,.012)
        c.tube(q,q+face*.094*scale,.049*scale,GOLD,7,.068*scale,True)
    # Cast year panel and copper pin heads under the first pair of windows.
    p=base+(face*2.628+UP*3.746)*scale
    c.beam(p-right*1.103*scale,p+right*1.103*scale,.107*scale,.775*scale,CREMA)
    c.panel(p+face*.062*scale,right,2.062*scale,.641*scale,DATE)
    for m in (-1,1):
        q=p+right*(.957*m*scale)
        c.tube(q,q+face*.117*scale,.026*scale,GOLD,6,cap=True)

def tower(c,d,s,scale=1.,clock=True):
    # River tower, clock and open bell cupola. Each clock is modelled on
    # four elevations so the turn is still readable in photo mode.
    east,north=c.basis(d)
    w=4.681*scale
    x=s*(5.433+w*.5)
    y=w*1.1
    base=c.p(d,x,.01)
    floor=zpoint(base,-.03-c.origin.z)
    c.extrude(floor,base+UP*.153,round_profile(w+1.441,y+1.44,.535),ROCK,east,north,True,(.556,.78),round_profile(w+.592,y+.592,.329),True)
    def story(z,depth,width,mat,ao=1.,r=.0):
        c.box(d,x,z*scale,width*scale,(width+.465)*scale,depth*scale,mat,ao,r*scale)
    story(.322,.724,5.402,CREMA,.882,.218)
    story(1.723,2.137,5.188,ROCK,(.818,.991),.153)
    story(2.779,.412,5.359,MARBLE,.976,.159)
    story(7.823,9.948,4.681,BRICK if clock else STONE,.921)
    story(8.255,.197,4.934,CREMA,.985)
    story(12.596,.252,4.861,ROCK,.916)
    story(12.868,.388,5.164,CREMA,.911,.083)
    story(13.137,.212,5.441,MARBLE,1.,.112)
    story(13.308,.159,5.267,ROCK,.887,.113)
    for sign in (-1,1):tower_landing(c,d,s,base,scale,sign)
    for k in range(4):
        ag=pi*.5*k
        facing=east*sin(ag)-north*cos(ag)
        right=east*cos(ag)+north*sin(ag)
        depth=(2.341 if k%2 else 2.574)*scale
        side=(2.574 if k%2 else 2.341)*scale
        centre=base+facing*(depth+.032)
        for j in (-1,1):
            # Alternating lengths of corner quoins and tall louvered openings.
            q=centre+right*(side-.172*scale)*j
            c.beam(q+UP*2.873*scale,q+UP*12.644*scale,.384*scale,.19*scale,CREMA,facing,False,.943)
            for h in (3.31,4.81,6.31,7.81,9.31,10.81,12.31):
                r=q-right*j*.131*scale+UP*h*scale
                c.beam(r-UP*.282*scale,r+UP*.282*scale,.611*scale,.277*scale,CREMA,facing,False,.982)
            q=centre+right*j*.961*scale+UP*5.961*scale
            c.panel(q,right,1.044*scale,2.375*scale,BLACK)
            c.panel(q+facing*.019,right,.872*scale,2.214*scale,SHUT)
            for m in (-1,1):
                latch=q+UP*(m*.687*scale)+facing*.046
                c.beam(latch-right*.468*scale,latch+right*.468*scale,.037*scale,.044*scale,IRON,UP,False)
            for m in (-1,1):
                p=q+UP*m*1.238*scale
                c.beam(p-right*.681*scale,p+right*.681*scale,.311*scale,.196*scale,CREMA,UP)
            for m in (-1,1):
                p=q+right*m*.609*scale
                c.beam(p-UP*1.149*scale,p+UP*1.149*scale,.171*scale,.197*scale,CREMA,facing)
        pivot=centre+UP*10.438*scale
        for off,rad,mat in ((.021,1.634,CREMA),(.103,1.526,GOLD),(.157,1.422,DARK)):
            p=pivot+facing*off
            c.tube(p-facing*.087,p+facing*.018,rad*scale,mat,24,cap=True)
        c.face_disc(pivot+facing*.183,right,1.36*scale,DIAL if clock else CREST,32)
        # Arcaded belfry with alternating shaded carved blocks.
        spring=base+facing*(depth-.51*scale)+UP*15.464*scale
        half=1.521*scale
        for j in (-1,1):
            q=spring+right*j*(half+.183*scale)
            c.beam(q-UP*2.317*scale,q+UP*.172*scale,.418*scale,.441*scale,CREMA,facing,True,.89)
            c.beam(q-UP*.099*scale,q+UP*.137*scale,.572*scale,.673*scale,MARBLE,facing)
        prev=None
        for i in range(11):
            a=pi*i/10
            ray=right*cos(a)+UP*sin(a)
            q=spring+ray*half
            r=spring+ray*(half+.384*scale)
            ring=[q-facing*.193*scale,q+facing*.193*scale,r+facing*.193*scale,r-facing*.193*scale]
            if prev:c.connect(prev,ring,[ROCK,MARBLE if i%2 else CREMA,CREMA,CREMA],.913)
            prev=ring
    c.lathe(base,[(h*scale,r*scale,mat) for h,r,mat in ((13.963,.728,GOLD),(14.081,.748,GOLD),(14.163,.581,GOLD),(14.929,.438,GOLD),(15.119,.192,GOLD),(16.242,.077,IRON),(17.532,.07,IRON))],12)
    c.tube(base+UP*13.612*scale,base+UP*14.146*scale,.094*scale,IRON,6)
    c.tube(base+UP*13.641*scale,base+UP*13.889*scale,.162*scale,GOLD,10,.126*scale,True)
    c.tube(base+UP*14.198*scale,base+UP*14.257*scale,.618*scale,PATINA,12,.605*scale)
    c.beam(base+(UP*15.25-east*1.012)*scale,base+(UP*15.25+east*1.012)*scale,.317*scale,.22*scale,OAK_DARK)
    story(17.494,.296,5.115,CREMA,.813)
    story(17.776,.311,5.44,PATINA,1.,.167)
    c.lathe(base,[(h*scale,r*scale,mat) for h,r,mat in ((17.851,3.713,PATINA),(18.107,3.711,VERDE),(18.275,3.548,VERDE),(21.529,1.002,PATINA),(23.135,.391,VERDE),(23.768,.244,GOLD),(24.68,.041,GOLD))],4,pi*.25-c.row(d)[3])
    for q in (-1,1):
        for r in (-1,1):
            axis=(east*q+north*r).normalized()
            a=base+(axis*3.59+UP*18.224)*scale
            b=base+(axis*1.046+UP*21.547)*scale
            t=base+(axis*.241+UP*23.642)*scale
            c.tube(a,b,.064*scale,VERDE,5)
            c.tube(b,t,.041*scale,VERDE,5)

def gateway(c,d):
    # Old customs arch. The soffit springs behind the barrier and clears the
    # whole 8.5 metre carriageway, even where it crosses the superelevation.
    ex,north=c.basis(d)
    mid=c.p(d,0,0)
    for s in (-1,1):
        x=s*6.348
        c.box(d,x,4.257,1.951,2.871,9.562,STONE,.861,.164,True)
        c.box(d,x,1.391,2.169,3.084,2.714,ROCK,.879,.157,True)
        c.box(d,x,2.796,2.241,3.127,.329,CREMA,.97,.111,True)
        c.box(d,x,4.72,2.151,3.214,.274,MARBLE,.966,.113,True)
        for q in (-1,1):
            p=mid+ex*x+north*(q*1.471)+UP*3.802
            c.panel(p,-ex*q,.71,1.272,BLACK)
            c.panel(p+north*q*.018,-ex*q,.61,1.193,SHUT)
            for sign in (-1,1):
                a=p+ex*(sign*.428)
                c.beam(a-UP*.666,a+UP*.666,.162,.221,CREMA,north)
                a=p+UP*(sign*.652)
                c.beam(a-ex*.582,a+ex*.582,.283,.137,MARBLE)
            # Inspection aperture under the tollkeeper's shutter.
            p=mid+ex*x+north*(q*1.583)+UP*1.681
            c.beam(p-UP*.433,p+UP*.433,.923,.251,CREMA,north)
            c.panel(p+north*q*.137,-ex*q,.766,.675,MESH)
            for z in (-.188,.0,.188):
                a=p+ex*z+north*q*.157
                c.beam(a-UP*.353,a+UP*.353,.038,.047,IRON,north,False)
        # Hanging paired lanterns on bronze hooks under the crown.
        p=mid+ex*(3.624*s)+UP*5.932
        c.footway_lights.append((p,1.))
        c.tube(p+UP*.419,p+UP*1.458,.032,IRON,6)
        c.lathe(p,[(-.411,.033,GOLD),(-.301,.239,PATINA),(-.249,.217,IRON),(.246,.27,LIGHT),
                   (.272,.329,IRON),(.353,.294,VERDE),(.522,.07,PATINA),(.618,.055,GOLD)],8)
        for i in range(8):
            axis=Vector((cos(i*tau/8),sin(i*tau/8),0))
            c.beam(p+axis*.218-UP*.272,p+axis*.273+UP*.254,.026,.031,IRON,axis,False)
    prev=None
    for i in range(25):
        a=pi*i/24
        x=5.414*cos(a);z=4.784+3.095*sin(a)
        u=5.813*cos(a);v=4.784+3.579*sin(a)
        cross=[]
        for s in (-1,1):
            def p(X,Y,Z):return mid+ex*X+north*s*Y+UP*Z
            ring=[p(x,1.29,z),p(x,1.572,z),p(u,1.582,v),p(u,1.383,v),p(u,1.383,9.168)]
            if i:c.connect(prev[s>0],ring,[ROCK,CREMA if i%2 else MARBLE,ROCK,STONE],.98,False)
            cross.append(ring)
        if i:c.poly(ROCK,(prev[0][0],prev[1][0],cross[1][0],cross[0][0]),.613)
        prev=cross
    c.box(d,0,9.254,14.696,3.157,.316,CREMA,.976,.096,True)
    c.box(d,0,9.457,14.571,2.81,.086,ROCK,.976,.096,True)
    for j in range(-4,5):c.box(d,j*1.476,9.889,.831,2.689,.811,STONE,.981,.06,True)
    for s in (-1,1):
        p=mid+north*(1.668*s)+UP*8.771
        c.tube(p-north*s*.197,p,.594,GOLD,20,cap=True)
        c.face_disc(p+north*s*.013,-ex*s,.545,CREST,24)

def tall_viaduct(c):
    points=np.linspace(c.a+4,c.b-4,9).tolist()
    for d in points:
        pier(c,d,along=4.781)
        # Haunched girders under the cantilever at each hammerhead.
        for side in (-1,1):
            prev=None
            for dz in (-11.,-7.9,-4.65,-2.16,2.16,4.65,7.9,11.):
                r=max(.0,1.-(abs(dz)-2.16)/8.84)
                edge=c.p(d+dz,side*(c.w-1.397),-1.226)
                x,y=c.basis(d+dz)
                ring=[edge-x*.324,edge+x*.324,edge+x*.219-UP*(.293+1.964*r*r),edge-x*.219-UP*(.293+1.964*r*r)]
                if prev:c.connect(prev,ring,[DARK,CEMENT,DARK,CEMENT],.768)
                prev=ring
    c.section('Asymmetric valley luminaires')
    for i,d in enumerate(points):
        east,north=c.basis(d)
        for side in (-1,1):
            x=side*(c.w-.699)
            base=c.p(d,x,.139)
            outside=east*side
            def tip(r,z):return base+outside*r+UP*z
            # A matching pair of bearing blocks. Alternating high outriggers
            # light the tight bends while leaving the horizon open to view.
            foot=tip(.028,.776)
            c.extrude(tip(0.,-.622),foot,round_profile(.812,1.254,.111),DARK,east,north,
                      True,(.487,.962),round_profile(.672,1.137,.083))
            c.extrude(foot-UP*.024,foot+UP*.068,round_profile(.718,1.223,.092),SILVER,east,north)
            c.extrude(foot+UP*.026,foot+UP*.197,round_profile(.581,.893,.049),SHALE,east,north)
            for k in (-1,1):
                q=foot+north*(k*.512)+UP*.065
                for m in (-1,1):
                    bolt=q+east*(m*.198)
                    c.tube(bolt,bolt+UP*.097,.047,IRON,6,.037,True)
            if (i%2==0)==(side<0):
                p=tip(.079,1.147)
                c.extrude(foot+UP*.111,p,round_profile(.444,.718,.097),SHALE,east,north)
                c.extrude(p,p+UP*.081,round_profile(.466,.74,.1),SILVER,east,north)
                c.extrude(p+UP*.068,p+UP*.135,round_profile(.395,.66,.097),GLOW,east,north)
                c.extrude(p+UP*.135,p+UP*.179,round_profile(.428,.695,.094),SHALE,east,north,
                          True,.955,round_profile(.367,.586,.083))
                continue
            # Windward strut, tapered folded-steel spine and inset stripe.
            prev=None
            for u,z,r,t in [(.038,.816,.475,.762),(.314,1.714,.411,.624),(.723,3.072,.365,.519),
                            (1.116,4.768,.283,.422),(1.376,6.461,.207,.324),(1.483,8.243,.146,.208)]:
                q=tip(u,z)
                ring=[q+outside*a+north*b for a,b in round_profile(r,t,.077)]
                if prev:
                    c.connect(prev,ring,[SHALE,SILVER,CREAM,SILVER,SHALE,SILVER,CREAM,SILVER])
                    for s in (-1,1):
                        a=old+north*(s*(old_t*.5+.013))
                        b=q+north*(s*(t*.5+.013))
                        c.beam(a,b,.071,.036,GOLD,north,False)
                prev=ring;old=q;old_t=t
            c.poly(SILVER,prev)
            c.tube(q-UP*.057,q+UP*.068,.124,SILVER,6,cap=True)
            c.tube(q+UP*.068,q+UP*.231,.094,GLOW,6,.082,True)
            # Paired tension rods pick up the nose of a curved light arm.
            for s in (-1,1):
                c.tube(tip(1.471,8.13)+north*(s*.095),tip(-1.734,6.42)+north*(s*.095),.026,WIRE,5)
            a=tip(1.099,4.648)
            for u,z in ((.851,5.291),(.352,5.813),(-.324,6.211),(-1.264,6.384),(-1.85,6.428)):
                b=tip(u,z)
                c.beam(a,b,.284,.162,SHALE,UP,False,1.,.04)
                c.beam(a-UP*.061,b-UP*.061,.302,.038,SILVER,UP,False)
                a=b
            led_head(c,a,-outside,1.038)
            c.beam(tip(.916,3.82),tip(-.282,6.154),.192,.143,CEMENT,UP,False)
            for h in (1.154,1.467):
                p=tip(.038+(h-.816)*.307,h)-outside*.192
                c.beam(p-north*.344,p+north*.344,.11,.08,GLOW,UP)
    # Braided lower safety lines and bolted ferrules along the open parapet.
    for side in (-1,1):
        for d in range(c.a+4,c.b+1,4):
            x=(c.w-.31)*side
            for z in (.376,.944):
                a=c.p(d-4,x,z)
                b=c.p(d,x,z)
                c.tube(a,b,.018,WIRE,4)
                if (d-c.a)%12==0:
                    t=(b-a).normalized()
                    c.tube(b-t*.178,b+t*.104,.035,SILVER,5)

def build_crossing(index,output):
    c=Crossing(index,output)
    c.w,c.style,c.trim=layout[index]
    deck(c)
    if index==0:
        cable_stayed(c,cable_stations[index],0)
    elif index==1:
        arches(c,8)
        c.section('Historic lamps and octagonal belvederes')
        for q in promenades[index]:lookout(c,*q)
        lamps(c,range(c.a+18,c.b-4,32),historic=True)
    elif index==2:truss(c)
    elif index==3:
        arches(c,13)
        c.section('Dogana di Khopoli')
        tower(c,9118.,-1)
        gateway(c,9118.)
        c.section('Promenade and belvederes')
        for q in promenades[index]:lookout(c,*q)
        lamps(c,[d for d in range(c.a+19,c.b-6,32) if abs(d-9118)>14],historic=True)
    elif index==4:bowstring(c)
    elif index==5:
        arches(c,10)
        c.section('Colonnade over Rajmachi Khind')
        for q in promenades[index]:lookout(c,*q)
        lamps(c,range(c.a+16,c.b-6,36),(-1,),True)
        lamps(c,range(c.a+34,c.b-6,36),(1,),True)
    elif index==6:tall_viaduct(c)
    elif index==7:bowstring(c)
    elif index==8:cable_stayed(c,cable_stations[index],1)
    elif index==9:
        arches(c,6)
        c.section('Punta delle Ore')
        tower(c,22641.,1,.729,False)
        for q in promenades[index]:lookout(c,*q)
        lamps(c,[22537,22573,22609,22678],historic=True)
    elif index==10:cable_stayed(c,cable_stations[index],2)
    c.section('Enamel route plaque')
    plaque(c)
    guide(c)
    c.pack()



def audit():
    """Re-open the saved source without displaying it or launching a render."""
    bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    assert len(scene.collection.children)==len(routes)
    maps=[image for image in bpy.data.images if image.name.startswith('Ponti')]
    assert len(maps)==1 and maps[0].packed_file and maps[0].packed_file.size==SURFACE.stat().st_size
    total=0
    by_span={}
    for collection in scene.collection.children:
        index=int(collection.name[:2])-1
        a,b,_=routes[index]
        count=0;guide=0
        for obj in collection.objects:
            assert obj['road_start_m']==a and obj['road_end_m']==b,obj.name
            mesh=obj.data
            assert not mesh.validate(verbose=True,clean_customdata=False),obj.name
            assert 'Metres' in mesh.uv_layers and 'Surface' in mesh.uv_layers,obj.name
            shade=mesh.attributes.get('Shelter')
            assert shade and len(shade.data)==len(mesh.loops),obj.name
            if obj.get('guide_only'):
                assert obj.hide_render
                guide+=1
                continue
            assert not obj.hide_render
            mesh.calc_loop_triangles()
            count+=len(mesh.loop_triangles)
        assert guide==1 and 0<count<=50000,collection.name
        by_span[(a,b)]=count
        total+=count
    for mat in bpy.data.materials:
        if mat.node_tree:assert all(link.is_valid for link in mat.node_tree.links),mat.name
    stream=gzip.decompress(MODELS.read_bytes())
    version,count=struct.unpack_from('<4sI',stream)
    assert version==b'PNT5'
    offset=8
    for _ in range(count):
        fields=struct.unpack_from('<ff3f3f3fIIIHH',stream,offset)
        a,b=fields[:2]
        n,indices,slots,low,medium=fields[-5:]
        assert 0<low<=medium<=indices and low%3==medium%3==indices%3==0
        by_span[(a,b)]-=indices//3
        offset+=60+12*slots+10*n+2*indices
        if offset%4:offset+=2
    assert offset==len(stream)
    assert all(v==0 for v in by_span.values()),by_span
    print(f'Checked {len(routes)} crossings, {len(scene.objects)} objects, {total:,} exported triangles and packed surface layers.',flush=True)

def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='GHAT • The eleven crossings'
    scene.unit_settings.system='METRIC'
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.world=bpy.data.worlds.new('Lake sky')
    scene.world.color=(.176,.199,.218)
    make_materials()
    output=[]
    probe='--probe' in sys.argv
    for i in ([0,3] if probe else range(len(routes))):
        build_crossing(i,output)
    payload=struct.pack('<4sI',b'PNT5',len(output))+b''.join(output)
    payload=gzip.compress(payload,compresslevel=5,mtime=0)
    print(f'{len(output)} mesh sections, {len(payload)/1e6:.2f} MB',flush=True)
    if probe:
        (ROOT/'temp'/'bridge-probe.bin').write_bytes(payload)
        return
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.color_type='MATERIAL'
            view.shading.show_cavity=True
            view.shading.cavity_type='BOTH'
            view.shading.show_shadows=True
            view.overlay.show_overlays=False
            view.clip_end=5600
            view.lens=48
            view.region_3d.view_distance=302.
            view.region_3d.view_location=(-432.,518.,-11.)
            view.region_3d.view_rotation=Vector((.734,1.,-.317)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(SCENE),compress=True)
    MODELS.parent.mkdir(exist_ok=True,parents=True)
    MODELS.write_bytes(payload)
    print(f'Ready in {time.perf_counter()-MARK:.2f}s',flush=True)

if __name__=='__main__':
    if '--audit' in sys.argv:audit()
    else:run()

