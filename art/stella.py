"""GHAT / Belvedere di Korlai Dipstambh.

This file draws the atlas, builds and saves the editable Blender scene, and
packs its evaluated meshes for WebGL. All distances are metres. Local +Y is the
final road tangent, +X points up the hillside, and the finish is the origin.

    node tools/check-stella.mjs survey
    python art/stella.py --atlas
    blender --background --factory-startup --threads 1 --python-exit-code 1 --python art/stella.py

Only the atlas pass needs Pillow and SciPy. It uses no source imagery.
"""
from pathlib import Path
from math import *
from random import Random
from contextlib import contextmanager
import os, struct, sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SURFACE = ROOT/'public'/'surface'/'stella.webp'
MODELS = ROOT/'public'/'models'/'stella.bin'
SIZE,PADDING = 504,4
PLASTER, STONE, LIMESTONE, COPPI, PATINA, IRON, WOOD, GLASS = range(8)
PAVING, BELVEDERE, COMPASS, ROCK, CYPRESS, BRASS, PLAQUE, FLOWERS = range(8,16)
LENS, WICK, BRANCH, POSTLAMP, SILK = 16,21,28,29,32
OUTCROP, LILAC, TERRACE = 27,31,33
X_FARO,Y_FARO,Z_FARO = -41.6,67.2,-2.75
LENS_HEIGHT=19.12
def atlas():
    from PIL import Image, ImageDraw, ImageFont
    from scipy.ndimage import map_coordinates, gaussian_filter
    rng=Random(511)
    rg=np.random.default_rng(451)
    u=rng.uniform
    n=SIZE
    Y,X=np.mgrid[:n,:n].astype(np.float32)/n
    table=Image.new('RGBA',(4*(n+2*PADDING),)*2)
    def field(nx,ny=None):
        ny=ny or nx
        return map_coordinates(rg.standard_normal((ny,nx),dtype=np.float32),[Y*ny,X*nx],order=3,mode='grid-wrap')
    cloud=field(4)*.43+field(11)*.311+field(25)*.21+field(47)*.207+field(108)*.165+field(212)*.121
    rough=rg.standard_normal(X.shape,dtype=np.float32)
    grit=field(118)*.5+rough*.5
    scale=lambda c,s:tuple(round(max(0,min(i*s,255))) for i in c[:3])
    def normal(c,noise,mask=255):
        m=np.asarray(c,dtype=np.float32)
        pixels=(m+noise[:,:,None])
        return image(pixels,mask)
    def image(pixels,mask=255):
        p=np.zeros((n,n,4),np.uint8)
        p[:,:,:3]=np.clip(pixels,0,255).astype(np.uint8)
        p[:,:,3]=mask
        return Image.fromarray(p)
    def put(slot,im,tile=False):
        a=np.array(im.convert('RGBA'))
        a=np.pad(a,((PADDING,PADDING),(PADDING,PADDING),(0,0)),mode='wrap' if tile else 'edge')
        table.paste(Image.fromarray(a),(slot%4*(n+PADDING*2),slot//4*(n+PADDING*2)))
    def lamp(im):
        return ImageDraw.Draw(im)
    def splash(im,s=.2,b=0):
        arr=np.array(im.convert('RGBA'),dtype=np.float32)
        light=(cloud*15+grit*16+rough*3)*s+b
        return image(arr[:,:,:3]+light[:,:,None],arr[:,:,3])
    def font(filename,size):
        candidates=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/filename,
                    Path('/usr/share/fonts/truetype/dejavu')/'DejaVuSerif.ttf']
        for ff in candidates:
            if ff.exists():return ImageFont.truetype(str(ff),size)
        return ImageFont.load_default(size)
    def centered(draw,x,y,text,face,col,stroke=0):
        draw.text((x,y),text,font=face,anchor='mm',fill=col,stroke_width=stroke)
    def lettering(im,text,w,h,y,ink,face='georgiab.ttf',tr=0):
        layer=Image.new('L',(2200,210))
        d=ImageDraw.Draw(layer)
        f=font(face,131)
        cursor=2
        for c in text:
            d.text((cursor,144),c,font=f,anchor='ls',fill=255)
            cursor+=d.textlength(c,font=f)+tr
        if layer.getbbox() is None:return
        layer=layer.crop(layer.getbbox()).resize((w,h),Image.Resampling.LANCZOS)
        inkLayer=Image.new('RGB',(w,h),ink)
        im.paste(inkLayer,((n-w)//2,y-h//2),layer)
    def rect(d,x0,y0,x1,y1,w,fill,out):
        d.rectangle((x0,y0,x1,y1),fill=fill,outline=out,width=w)
    # Plaster and aggregate. Trace conventional hair cracks and small exposed stones.
    cracks=Image.new('L',(n,n))
    cr=ImageDraw.Draw(cracks)
    def fissure(x,y,k,a):
        for j in range(k):
            a+=u(-.56,.56)
            d=a+u(-.54,.56)
            v=(x+sin(d)*u(.75,5.32),y+cos(d)*u(1.5,7.7))
            cr.line((x,y,*v),fill=int(u(6,43)),width=1)
            if k>12 and u(0,1)<.116:fissure(x,y,rng.randint(3,10),d+.83)
            x,y=v
    for _ in range(9):fissure(u(12,n-12),u(22,n-22),rng.randint(5,28),u(-.8,.8))
    erosion=np.maximum(0,-cloud+field(6,3)*.65+grit*.37-.82)
    lime=.548*cloud*15+rough*8-field(28,9)*2.-erosion*26.-np.array(cracks,dtype=np.float32)
    put(PLASTER,normal([230,225,212],lime),True)
    vein=np.clip(1.-np.abs(field(4,8)+cloud*.31+grit*.121)*12,0,1)
    put(LIMESTONE,normal([225,220,205],cloud*8+grit*10+vein*13.4-erosion*17),True)
    put(IRON,normal([214,210,198],grit*8+rough*5+cloud*16.-erosion*52.),True)
    # Tileable, irregular coursed masonry. Recess each joint by its height gradient.
    def masonry(slot,rows,cols,col,w,chaos,wear=.64):
        face=Image.new('RGB',(n,n),scale(col,.49))
        heights=Image.new('L',(n,n))
        d,h=lamp(face),lamp(heights)
        dy=n/rows;dx=n/cols
        z=np.arange(rows,dtype=float)*dy+rg.uniform(-1,1,rows)*dy*.158*chaos
        for i in range(rows):
            x=np.arange(cols)*dx+rg.uniform(-.292,.292,cols)*dx*chaos+dx*(i%2*.5)
            y1=z[i];y2=z[(i+1)%rows]+(n if i==rows-1 else 0)
            for k in range(cols):
                x1=x[k];x2=x[(k+1)%cols]+(n if k==cols-1 else 0)
                color=scale(col,u(.765,1.306))
                dim=round(u(165,247))
                radius=(y2-y1)*u(.04,.182)*chaos
                for a in range(-1,2):
                    for b in range(-1,2):
                        box=(x1+w+a*n,y1+w+b*n,x2-w+a*n,y2-w+b*n)
                        if box[2]<0 or box[3]<0 or box[0]>=n or box[1]>=n:continue
                        d.rounded_rectangle(box,radius=radius,fill=color)
                        h.rounded_rectangle(box,radius=radius,fill=dim)
        warp=np.array([Y*n+(cloud*2.7+grit)*chaos,X*n+(field(8)*1.13+cloud*1.94+rough*.31)*chaos])
        rise=gaussian_filter(map_coordinates(np.array(heights,dtype=float),warp,mode='grid-wrap'),.86,mode='wrap')
        arr=np.array(face,dtype=np.float32)
        rgb=np.stack([map_coordinates(arr[:,:,i],warp,mode='grid-wrap') for i in range(3)],-1)
        light=(rise-np.roll(rise,1,0))*.698+(rise-np.roll(rise,1,1))*.385
        shade=(light+(rough*13+cloud*18+grit*8)*wear-erosion*21)
        put(slot,image(rgb+shade[:,:,None]),True)
    masonry(STONE,10,5,(159,152,134),1.29,.89,1.12)
    masonry(PAVING,8,5,(181,172,154),1.35,.312,.57)
    # Half cylinders, all overlapped by the tile of the row above.
    a=X*7+.024*cloud; b=Y*6+field(7,3)*.037
    wave=(a%1-.5)
    arc=np.sqrt(np.clip(.25-wave*wave,0,1))
    row=b%1
    rand=rg.uniform(-1,1,(6,7))[np.floor(b).astype(int)%6,np.floor(a).astype(int)%7]
    h=-60+142*arc+wave*63.+rand*27+rough*9+cloud*11-erosion*31
    h+=np.where(row<.09,-61+row*271,0)+np.where(row>.94,20.,0)
    put(COPPI,normal([176,88,48],h),True)
    e=field(66,6)+field(160,11)*.65+field(42,8)*.39
    plank=field(9,1)*18
    wood=cloud*8+e*13.8+grit*9.41+plank-53*np.clip(1-abs((X*8)%1-.5)*53.,0,1)
    # Aged oak, hand-brushed bronze and verdigris. Use different streaks.
    put(WOOD,normal([198,158,112],wood),True)
    patina=cloud*27+field(38,7)*7+grit*10-42*erosion-71*np.clip(1-abs((X*6)%1-.5)*68.,0,1)
    put(PATINA,normal([90,141,129],patina),True)
    put(BRASS,normal([200,159,92],cloud*17.2+grit*6+field(11,220)*4-37*erosion),True)
    # Fractured, veined gneiss along the edge of the spur.
    fold=field(8,3)*.52+field(19,5)*.49+cloud*.62+grit*.126
    scar=np.exp(-np.power((fold+.083)*17.,2))
    cracks=np.exp(-np.power((field(5,9)+.417*fold)*12.,2))
    ledge=field(10,11)+fold*.74+field(7,38)*.33+rough*.25
    light=np.clip((ledge-np.roll(ledge,2,0))*42.,-37.,34.)
    stone=cloud*24.6+fold*9+rough*12+grit*17+scar*41.-cracks*44.+light
    put(ROCK,normal([129,124,111],stone),True)
    pane=normal([47,56,57],grit*3+field(3,5)*8+Y*22.,0)
    d=lamp(pane)
    rect(d,0,0,n-1,n-1,18,None,(63,84,76))
    rect(d,17,17,n-18,n-18,9,None,(184,174,131))
    for x in [n//2]:
        rect(d,x-7,18,x+7,n-18,3,(49,66,61),(153,150,117))
    for y in [n//3,2*n//3]:
        rect(d,18,y-5,n-18,y+5,2,(121,127,99),(63,83,74))
    put(GLASS,pane)

    # Vitreous-enamel arrival plaque and an eight-point compass rose.
    blue=(22,63,69); bronze=(191,146,69); gilt=(241,212,147);bone=(255,244,215)
    def rose(d,x,y,r,sx=1.):
        def p(a,h):
            return x+sx*h*r*sin(a),y-h*r*cos(a)
        for i in [*range(1,8,2),*range(0,8,2)]:
            a=i*pi/4
            tip=p(a,1 if i%2==0 else .719)
            d.polygon([p(0,0),p(a-.3926,.227),tip],fill=gilt)
            d.polygon([p(0,0),p(a+.3926,.227),tip],fill=bronze)
        d.ellipse((x-.052*r*sx,y-.052*r,x+.052*r*sx,y+.052*r),fill=bone)
    emblem=Image.new('RGB',(n,n),blue)
    d=lamp(emblem)
    for r,w in [(249,12),(230,3),(165,4),(150,2)]:
        d.ellipse((252-r,252-r,252+r,252+r),outline=gilt,width=w)
    for k in range(72):
        t=tau*k/72;r=198 if k%3==0 else 214
        d.line((252+r*sin(t),252+r*cos(t),252+226*sin(t),252+226*cos(t)),width=5 if k%3==0 else 2,fill=bronze)
    rose(d,252,252,221)
    put(COMPASS,splash(emblem,.31))
    panel=Image.new('RGB',(n,n),blue)
    d=lamp(panel)
    d.rounded_rectangle((1,1,502,502),radius=27,width=6,outline=bronze)
    d.rounded_rectangle((9,13,494,490),radius=19,width=2,outline=gilt)
    for x in [18,486]:
        for y in [36,468]:d.ellipse((x-3,y-6,x+3,y+6),fill=gilt)
    for x in [66,296]:
        d.line((x,101,x+142,101),fill=bronze,width=4)
    for x in [84,328]:
        d.line((x,365,x+92,365),fill=bronze,width=3)
    rose(d,252,101,64,.474)
    lettering(panel,'PUNTA STELLA',446,105,232,bone,'georgiab.ttf',4)
    lettering(panel,'24 KM',108,39,365,gilt,'georgiab.ttf',16)
    lettering(panel,'BELVEDERE DEL FARO',356,33,433,gilt,'georgia.ttf',24)
    put(BELVEDERE,splash(panel,.325))
    plaque=Image.new('RGB',(n,n),bone)
    rect(lamp(plaque),8,8,495,495,9,None,blue)
    lettering(plaque,'FARO',369,132,142,blue,'georgiab.ttf',18)
    lettering(plaque,'PUNTA STELLA',414,67,280,blue,'georgiab.ttf',7)
    lettering(plaque,'1891',136,42,405,blue,'georgiab.ttf',23)
    put(PLAQUE,splash(plaque,.59))

# Draw branchlets from the inside out. The alpha mask is used on narrow,
    # splayed twig meshes wrapped around distinct 3D cypress crowns.
    brush=Image.new('RGBA',(n,n),(57,70,44,0))
    ds=lamp(brush)
    def twig(x,y,length,a,density,col,thick=2):
        l=length/density
        for i in range(density):
            a=a*.983+u(-.283,.283)
            dx,dy=sin(a)*l,-cos(a)*l
            shade=scale(col,u(.67,1.31)*(1-.37*y/n))
            ds.line((x,y,x+dx,y+dy),fill=shade,width=thick)
            for sign in (-1,1):
                b=a+sign*u(.17,1.19)
                ll=u(.85,2.1)*l
                xx=x+sin(b)*ll; yy=y-cos(b)*ll
                ds.line((x,y,xx,yy),fill=scale(shade,u(.91,1.192)),width=rng.choice([2,4,5]))
                if i%2==0:
                    ds.line((xx,yy,xx+sin(b-.7)*l,yy-cos(b-.7)*l),fill=shade,width=2)
            x+=dx; y+=dy

    for j in range(50):
        sx=251+u(-24,24);sy=496
        a=u(-.736,.736);length=u(192,443)*(1-.434*abs(a))
        hue=scale(rng.choice([(94,118,62),(114,128,64),(84,102,57),(127,142,54)]),u(.54,1.21))
        for i in range(14):
            a=a*.946+u(-.176,.176)
            x=sx+sin(a)*length/14; y=sy-cos(a)*length/14
            ds.line((sx,sy,x,y),fill=scale(hue,.56),width=8-i//3)
            for sign in [-1,1]:
                span=(1-.48*i/14)*u(59,139)
                twig(x,y,span,a+sign*u(.19,1.52),12,hue,3)
            sx=x;sy=y
    put(CYPRESS,splash(brush,.68))
    brush=Image.new('RGBA',(n,n),(98,100,64,0))
    d=lamp(brush)
    def petal(x,y,a,l,w,c):
        x1=x+cos(a)*l;y1=y+sin(a)*l
        ox=sin(a)*w;oy=-cos(a)*w
        d.polygon([(x,y),(.44*x+.56*x1+ox,.44*y+.56*y1+oy),(x1,y1),
                   (.47*x+.53*x1-ox,.47*y+.53*y1-oy)],fill=c)
    for k in range(48):
        x=u(55,n-55);y=n+u(0,40);a=u(-2.356,-.785)
        long=u(136,431)
        for i in range(12):
            q=long/12
            a+=(-pi/2-a)*.16+u(-.32,.32)
            x1=x+q*cos(a); y1=y+q*sin(a)
            if x1<43 or x1>n-43:a=-pi-a;continue
            d.line((x,y,x1,y1),fill=(59,74,38),width=4)
            x=x1;y=y1
            color=scale(rng.choice([(69,91,40),(95,117,43),(134,150,71)]),u(.6,1.32))
            for sign in [-1,1]:
                petal(x,y,a+u(.24,1.28)*sign,u(27,65),u(5,12),color)
        for i in range(rng.randint(3,10)):
            ox=x+u(-29,29);oy=y+u(-26,22)
            c=scale(rng.choice([(208,79,61),(239,156,132),(213,70,91),(243,224,175)]),u(.66,1.28))
            for j in range(5):petal(ox,oy,j*tau/5,u(9,18),7,scale(c,u(.71,1.28)))
            d.ellipse((ox-2,oy-2,ox+2,oy+2),fill=(253,199,101))
    put(FLOWERS,splash(brush,.55))
    SURFACE.parent.mkdir(parents=True,exist_ok=True)
    (ROOT/'temp').mkdir(exist_ok=True)
    table.save(SURFACE,quality=91,method=4,exact=True)
    table.convert('RGB').resize((1024,1024)).save(ROOT/'temp'/'stella-atlas.png')
    print('Packed 16 materials',SURFACE.stat().st_size)

if '--atlas' in sys.argv:
    atlas()
    sys.exit(0)

import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.unit_settings.system='METRIC'

def previews():
    """Connect the same atlas in Blender's material preview. Pack it in the source file."""
    im=bpy.data.images.load(str(SURFACE))
    im.pack()
    im.alpha_mode='CHANNEL_PACKED'
    m=bpy.data.materials.new('Korlai Dipstambh / marble, lime plaster and metal')
    if m.node_tree is None:m.use_nodes=True
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    def node(typ,x,y):
        a=nodes.new(typ);a.location=(x,y);return a
    start=node('ShaderNodeTexCoord',-1300,400)
    wrap=node('ShaderNodeVectorMath',-1090,400);wrap.operation='FRACTION'
    link(start.outputs['UV'],wrap.inputs[0])
    size=node('ShaderNodeVectorMath',-875,400);size.operation='MULTIPLY'
    size.inputs[1].default_value=(SIZE/2048,SIZE/2048,1)
    link(wrap.outputs[0],size.inputs[0])
    tile=node('ShaderNodeAttribute',-856,140);tile.attribute_name='_origin'
    offset=node('ShaderNodeVectorMath',-650,400);offset.operation='ADD'
    link(size.outputs[0],offset.inputs[0]);link(tile.outputs['Vector'],offset.inputs[1])
    tex=node('ShaderNodeTexImage',-480,450);tex.image=im
    link(offset.outputs[0],tex.inputs['Vector'])
    tint=node('ShaderNodeAttribute',-462,35);tint.attribute_name='_tint'
    multiply=node('ShaderNodeMixRGB',-160,329);multiply.blend_type='MULTIPLY';multiply.inputs[0].default_value=1.
    link(tex.outputs[0],multiply.inputs[1]);link(tint.outputs[0],multiply.inputs[2])
    bs=nodes.get('Principled BSDF')
    link(multiply.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=.67
    foliage=m.copy()
    foliage.name='Korlai Dipstambh / cypress and oleander'
    nodes=foliage.node_tree.nodes
    foliage.node_tree.links.new(next(n for n in nodes if n.type=='TEX_IMAGE').outputs['Alpha'],nodes.get('Principled BSDF').inputs['Alpha'])
    pixels=np.empty(2048*2048*4,np.float32)
    im.pixels.foreach_get(pixels)
    small=pixels.reshape(4,512,4,512,4)[::-1,::16,:,::16,:3].mean((1,3))
    return m,foliage,np.power(small.reshape(16,3),1/2.2)

material,greenery,palette=previews()
collection={}
def group(name):
    if name not in collection:
        c=bpy.data.collections.new(name)
        scene.collection.children.link(c)
        collection[name]=c
    return collection[name]

WHITE=(1.,1.,1.)
PARCHMENT=(1.,.945,.851)
TEAK=(.58,.507,.488)
CINDER=(.277,.265,.252)
IRONWORK=(.174,.189,.189)
TAUPE=(.804,.771,.718)
OLIVE=(.284,.376,.283)
BOTTLE=(.183,.304,.278)
SHADOW=(.225,.211,.207)
OXIDE=(.619,.247,.185)
GOLD=(.961,.699,.358)
AO=(.71,.71,.71)
BACK=(.501,.499,.47)
def solid_color(mesh,tone):
    swatch=mesh.color_attributes.new(name='_studio',type='BYTE_COLOR',domain='POINT')
    data=np.ones((len(mesh.vertices),4),np.float32)
    data[:,:3]=np.power(np.clip(tone,0.,1.),2.2)
    swatch.data.foreach_set('color',data.ravel())
    mesh.color_attributes.active_color_index=len(mesh.color_attributes)-1

TILE_SIZES={PLASTER:4.7,STONE:3.34,LIMESTONE:2.5,PAVING:2.88,COPPI:1.55,
            WOOD:1.41,PATINA:1.96,IRON:1.69,ROCK:7.5,TERRACE:2.783,OUTCROP:4.71}
FITTED=[GLASS,BELVEDERE,COMPASS,CYPRESS,FLOWERS,PLAQUE]
def tint(c,h=1.):
    return tuple(x*h for x in c)
def duv(w,h,x=0.,y=0.):
    return [(x,y),(w+x,y),(w+x,h+y),(x,h+y)]
FIT=duv(.986,.986,.007,.007)
def uv(t,w,h,x=0,z=0):
    a=TILE_SIZES.get(t,1.67)
    return FIT if t in FITTED else duv(w/a,h/a,x/a,z/a)

class Kit:
    pieces={}
    footprints=[]
    def __init__(self,id,kind='Near',origin=(0,0,0)):
        self.id=id
        self.kind=kind
        self.near=kind!='Far'
        self.pos=origin
        self.vertices=[];self.faces=[];self.origins=[];self.uvs=[]
        self.pigment=[];self.tiles=[]
        self.plane=0,0,1,0,0
        self.overrides=[]
    @contextmanager
    def at(self,x=0.,y=0.,a=0.,z=0.):
        old=self.plane
        px,py,pz=self.p((x,y,z))
        c,s=old[2:4]
        self.plane=px,py,c*cos(a)-s*sin(a),s*cos(a)+c*sin(a),pz
        try:yield
        finally:self.plane=old
    def p(self,v):
        x,y,c,s,z=self.plane
        return x+c*v[0]-s*v[1],y+s*v[0]+c*v[1],z+v[2]
    def contact(self,x,y,rx,ry,opacity,lamp=0.):
        if self.kind=='Near':
            u,v,_=self.p((x,y,0.))
            self.footprints.append((u,v,rx,ry,*self.plane[2:4],opacity,lamp))
    def face(self,points,t,c=WHITE,coords=FIT,ao=None,normals=None):
        k=len(points);v=len(self.vertices)
        self.faces.append(range(v,v+k))
        self.vertices.extend(map(self.p,points))
        if t==STONE:
            # Avoid stamping the same mortar joint on every pier or bollard.
            x,y=self.plane[:2]
            du=(x*.331+y*.135)%1;dv=(y*.639-x*.147)%1
            self.uvs.extend((a+du,b+dv) for a,b in coords[:k])
        else:self.uvs.extend(coords[:k])
        self.tiles.extend((t,)*k)
        if ao is None:self.pigment.extend([c]*k)
        else:self.pigment.extend([tint(c,i) for i in ao[:k]])
        self.origins.extend([((t%4*512+4)/2048,((3-(t%16)//4)*512+4)/2048,0.)]*k)
        if normals is not None:
            ca,sa=self.plane[2:4]
            for i,(nx,ny,nz) in enumerate(normals[:k]):
                self.overrides.append((v+i,(nx*ca-ny*sa,nx*sa+ny*ca,nz)))
    def front(self,x,y,z,w,h,t,c=WHITE,coords=None,ao=None):
        a,b=x-w*.5,x+w*.5
        self.face([(a,y,z),(b,y,z),(b,y,z+h),(a,y,z+h)],t,c,coords or uv(t,w,h,a,z),ao)
    def block(self,x,y,z,w,d,h,t,c=WHITE,f='frlbut',ao=None):
        a,b=x-w*.5,x+w*.5;p,q=y-d*.5,y+d*.5;r=z+h
        if 'f' in f:self.front(x,p,z,w,h,t,c,ao=ao)
        if 'r' in f:self.face([(b,p,z),(b,q,z),(b,q,r),(b,p,r)],t,c,uv(t,d,h,p,z),ao)
        if 'l' in f:self.face([(a,q,z),(a,p,z),(a,p,r),(a,q,r)],t,c,uv(t,d,h,-q,z),ao)
        if 'b' in f:self.face([(b,q,z),(a,q,z),(a,q,r),(b,q,r)],t,c,uv(t,w,h,-b,z),ao)
        if 't' in f:self.face([(a,p,r),(b,p,r),(b,q,r),(a,q,r)],t,c,uv(t,w,d,a,p))
        if 'u' in f:self.face([(a,q,z),(b,q,z),(b,p,z),(a,p,z)],t,tint(c,.73),uv(t,w,d,a,-q))
    def beam(self,p,q,r,t=IRON,c=IRONWORK,r2=None,k=4):
        a,b=Vector(p),Vector(q)
        e=(b-a).normalized()
        i=Vector((0,0,1)) if abs(e.z)<.947 else Vector((1,0,0))
        v=e.cross(i).normalized();w=e.cross(v)
        def ring(j):return v*cos((j+.5)/k*tau)+w*sin((j+.5)/k*tau)
        for j in range(k):
            l,g=ring(j),ring(j+1)
            self.face([a+l*r,a+g*r,b+g*(r2 or r),b+l*(r2 or r)],t,c,uv(t,r,(a-b).length))
    def lathe(self,x,y,z,profile,t=IRON,c=IRONWORK,k=8,smooth=False,fade=None,offset=.5):
        for i,((z0,r0),(z1,r1)) in enumerate(zip(profile,profile[1:])):
            height=hypot(z1-z0,r1-r0)
            nz=(r0-r1)/height; nr=(z1-z0)/height
            def normal(a):return cos(a)*nr,sin(a)*nr,nz
            w=max(r0,r1)*tau/k
            col=None if fade is None else [fade[i],fade[i],fade[i+1],fade[i+1]]
            for j in range(k):
                a=(j+offset)/k*tau;b=(j+offset+1)/k*tau
                tri=[(x+cos(a)*r0,y+sin(a)*r0,z+z0),(x+cos(b)*r0,y+sin(b)*r0,z+z0),
                     (x+cos(b)*r1,y+sin(b)*r1,z+z1),(x+cos(a)*r1,y+sin(a)*r1,z+z1)]
                if r1==0:tri.pop()
                if r0==0:tri.pop(0)
                data=uv(t,w,height,j*w,z0)
                if z0==z1:
                    scale=TILE_SIZES.get(t,1.67)
                    data=[(u/scale,v/scale) for u,v,_ in tri]
                shading=[normal(a),normal(b),normal(b),normal(a)] if smooth and z1!=z0 else None
                self.face(tri,t,c,data,col,shading)
    def disc(self,x,y,z,r,t,c=WHITE,k=16,start=0,end=tau,h=1.):
        for i in range(k):
            a=start+(end-start)*i/k;b=start+(end-start)*(i+1)/k
            self.face([(x,y,z),(x+r*cos(a),y,z+h*r*sin(a)),(x+r*cos(b),y,z+h*r*sin(b))],t,c,
                      [(.5,.5),(.5+.492*cos(a),.5+.492*sin(a)),(.5+.492*cos(b),.5+.492*sin(b))])
    def arch(self,x,y,z,r,thick,depth,t=LIMESTONE,c=PARCHMENT,k=12,end=pi,h=1.,outer=True):
        # Front voussoirs, inner barrel and raised rim
        def p(a,r,d=0):return (x+r*cos(a),y+d,z+h*r*sin(a))
        for i in range(k):
            a=i*end/k;b=(i+1)*end/k
            col=tint(c,1.-(i*7%5)*.021)
            box=uv(t,thick,(b-a)*r,a,r)
            self.face([p(a,r),p(a,r+thick),p(b,r+thick),p(b,r)],t,col,box)
            if depth:
                self.face([p(b,r),p(b,r,depth),p(a,r,depth),p(a,r)],t,tint(c,.696),box)
                if outer:self.face([p(a,r+thick),p(a,r+thick,depth),p(b,r+thick,depth),p(b,r+thick)],t,c,box)
    def save(self):
        mesh=bpy.data.meshes.new(self.id)
        mesh.from_pydata(self.vertices,[],self.faces);mesh.update()
        obj=bpy.data.objects.new(self.id,mesh)
        folder=group({'Near':'01   /   Belvedere di Korlai Dipstambh','Green':'02   /   Cypress and oleander',
                      'Rotor':'03   /   Rotating Fresnel','Far':'04   /   Approach silhouette'}[self.kind])
        folder.objects.link(obj)
        obj.location=self.pos
        if not self.near:folder.hide_viewport=folder.hide_render=True
        mesh.materials.append(greenery if self.kind=='Green' else material)
        mesh.uv_layers.new(name='Surface UV').data.foreach_set('uv',np.asarray(self.uvs,np.float32).ravel())
        origin=mesh.attributes.new('_origin','FLOAT_VECTOR','POINT')
        origin.data.foreach_set('vector',np.asarray(self.origins,np.float32).ravel())
        tone=mesh.color_attributes.new(name='_tint',type='FLOAT_COLOR',domain='POINT')
        pigment=np.asarray(self.pigment,np.float32)
        colors=np.ones((len(pigment),4),np.float32)
        colors[:,:3]=np.power(pigment,2.2)
        tone.data.foreach_set('color',colors.ravel())
        solid_color(mesh,pigment*palette[np.asarray(self.tiles)%16])
        mesh.attributes.new('_tile','INT','POINT').data.foreach_set('value',np.asarray(self.tiles,np.int32))
        mesh.calc_loop_triangles()
        n=len(mesh.vertices);m=len(mesh.loop_triangles)
        xyz=np.empty(n*3,np.float32);normal=np.empty(n*3,np.float32)
        mesh.vertices.foreach_get('co',xyz)
        mesh.vertices.foreach_get('normal',normal)
        inds=np.empty(m*3,np.int32)
        mesh.loop_triangles.foreach_get('vertices',inds)
        xyz=xyz.reshape(n,3)
        if self.kind!='Rotor':xyz+=np.asarray(self.pos)
        normal=normal.reshape(n,3)
        if self.overrides:
            idx,ns=zip(*self.overrides)
            normal[np.asarray(idx)]=np.asarray(ns,np.float32)
            mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
            mesh.normals_split_custom_set_from_vertices(normal.tolist())
        # Fixed point local coordinates keep the high-detail masonry compact.
        fmt=np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',3),('i','u1'),('rgb','u1',3),('reserve','u1')])
        buf=np.zeros(n,dtype=fmt)
        assert np.max(np.abs(xyz))<127.98 and np.max(np.abs(self.uvs))<127.98 and n<65536
        buf['p']=np.rint(xyz*256)
        buf['uv']=np.rint(np.asarray(self.uvs)*256)
        buf['n']=np.rint(normal*127)
        buf['i']=self.tiles
        buf['rgb']=np.clip(np.rint(pigment*220),0,255)
        self.pieces.setdefault(self.kind,[]).append((buf,inds))
        print(self.id,n,'vertices',m,'triangles')
        return obj

def promenade_contacts():
    # Contact shade and pool of lamplight on the narrow walkway. Work only
    # inside each object's bounds. Texels are 12.5 by 18.6 cm in the world.
    a=np.zeros((1024,128,2),np.float32)
    sy=1024/190
    for x,y,rx,ry,c,s,opacity,lamp in Kit.footprints:
        r=max(rx,ry)
        i=max(0,floor((x+16-r)*8));j=min(128,ceil((x+16+r)*8))
        k=max(0,floor((y+82-r)*sy));m=min(1024,ceil((y+82+r)*sy))
        if j<=i or m<=k:continue
        Y,X=np.mgrid[k:m,i:j].astype(np.float32)
        X=(X+.5)/8-16-x;Y=(Y+.5)/sy-82-y
        rad2=((X*c+Y*s)/rx)**2+((Y*c-X*s)/ry)**2
        fall=np.maximum(0.,1.-rad2)
        if lamp:a[k:m,i:j,1]=np.maximum(a[k:m,i:j,1],lamp*fall**3)
        if opacity:a[k:m,i:j,0]=np.maximum(a[k:m,i:j,0],opacity*fall**1.221)
    return np.rint(255*a).astype('u1').tobytes()

def export():
    blobs=[]
    for kind,pieces in Kit.pieces.items():
        vertices=[];indices=[];total=0
        def flush():
            ni=sum(len(a) for a in indices)
            blobs.append(struct.pack('<8sII',kind.encode('ascii'),total,ni)+
                         b''.join(v.tobytes() for v in vertices)+np.concatenate(indices).astype('<u2').tobytes())
            print('Batch',kind,total,'vertices',ni//3,'triangles')
        for v,i in pieces:
            if len(v)+total>65535:flush();vertices=[];indices=[];total=0
            vertices.append(v);indices.append(i+total);total+=len(v)
        flush()
    MODELS.parent.mkdir(parents=True,exist_ok=True)
    MODELS.write_bytes(struct.pack('<4sIfff',b'STL1',len(blobs),X_FARO,Y_FARO,Z_FARO+LENS_HEIGHT)+b''.join(blobs)+promenade_contacts())
    print('Packed',MODELS.stat().st_size,'bytes')

# Road centre in the finish tangent frame at 2 m intervals, d=23920...24104.
# Last two columns are the change in heading and deck crossfall.
PROFILE=[[-0.9595385,-79.9825348,-0.0374454,0.0585001,0.0084727],
[-0.8476107,-77.9857668,-0.0178605,0.0535196,0.0080909],
[-0.7454004,-75.9884686,0.0007716,0.0487696,0.0076905],
[-0.6524349,-73.9907095,0.0184101,0.0442646,0.0072856],
[-0.5682123,-71.9925538,0.0350136,0.0400193,0.0068789],
[-0.4922008,-69.9940601,0.050542,0.036048,0.0064726],
[-0.4238394,-67.9952816,0.064956,0.0323655,0.0060689],
[-0.3625377,-65.996266,0.0782191,0.0289861,0.0056702],
[-0.3076757,-63.9970557,0.0902973,0.0259244,0.0052787],
[-0.2586083,-61.9976877,0.1011605,0.0231873,0.0048966],
[-0.214782,-59.9981916,0.1107832,0.0206646,0.0045262],
[-0.1758298,-57.9985888,0.1191448,0.0183113,0.0041698],
[-0.1414183,-55.9988977,0.1262306,0.0161223,0.0038296],
[-0.1112245,-53.9991343,0.1320323,0.0140923,0.0035079],
[-0.0849361,-51.9993125,0.1365488,0.0122159,0.003207],
[-0.0622511,-49.9994439,0.1397863,0.0104878,0.002929],
[-0.0428783,-47.9995389,0.1417592,0.0089028,0.0026764],
[-0.0265369,-45.999606,0.1424903,0.0074556,0.002445],
[-0.0129568,-43.9996523,0.1420111,0.0061408,0.002223],
[-0.0018785,-41.9996837,0.1403622,0.0049532,0.0020101],
[0.0069471,-39.9997052,0.1375934,0.0038874,0.0018063],
[0.0137584,-37.9997206,0.1337639,0.0029382,0.0016115],
[0.0187831,-35.9997327,0.1289423,0.0021002,0.0014258],
[0.0222386,-33.999744,0.1232065,0.0013682,0.0012491],
[0.0243313,-31.9997559,0.1166436,0.0007368,0.0010815],
[0.0252573,-29.9997694,0.1093498,0.0002008,0.000923],
[0.025202,-27.9997851,0.10143,-0.0002452,0.0007735],
[0.0243402,-25.9998031,0.0929976,-0.0006063,0.0006331],
[0.0228362,-23.9998231,0.0841737,-0.0008881,0.0005018],
[0.0208436,-21.9998448,0.0750871,-0.0010956,0.0003795],
[0.0185053,-19.9998674,0.0658732,-0.0012344,0.0002663],
[0.0159539,-17.9998902,0.0566738,-0.0013095,0.0001621],
[0.0133111,-15.9999123,0.0476361,-0.0013264,0.000067],
[0.0106881,-13.9999331,0.0389122,-0.0012903,-0.000019],
[0.0081856,-11.9999517,0.0306579,-0.0012066,-0.000096],
[0.0058936,-9.9999675,0.0230322,-0.0010805,-0.0001639],
[0.0038915,-7.9999802,0.0161963,-0.0009173,-0.0002227],
[0.0022482,-5.9999896,0.0103128,-0.0007224,-0.0002725],
[0.0010218,-3.9999957,0.0055444,-0.000501,-0.0003132],
[0.0002601,-1.9999989,0.0020532,-0.0002584,-0.0003449],
[0,0,0,0,-0.0003675],
[0.000268,1.9999999,-0.0004572,0.000269,-0.000381],
[0.0010799,3.9999992,0.0008362,0.0005433,-0.0003855],
[0.002441,5.9999962,0.0040303,0.0008175,-0.0003809],
[0.0043459,7.9999883,0.0092701,0.0010864,-0.0003673],
[0.0067786,9.999973,0.016694,0.0013447,-0.0003446],
[0.0097126,11.999947,0.0264338,0.001587,-0.0003128],
[0.0131107,13.9999069,0.0386131,0.0018081,-0.0002574],
[0.0169251,15.9998489,0.053347,0.0020027,-0.0001321],
[0.0210974,17.9997688,0.0707413,0.0021655,0.0000553],
[0.0255588,19.9996622,0.090892,0.0022911,0.0002923],
[0.0302295,21.9995244,0.1138846,0.0023743,0.0005663],
[0.0350196,23.9993507,0.1397934,0.0024098,0.0008648],
[0.0398281,25.9991362,0.1686817,0.0023923,0.0011753],
[0.0445406,27.9988758,0.2006008,0.00231,0.0014851],
[0.0487135,29.9985651,0.2355904,0.0017832,0.0017817],
[0.0512304,31.9982006,0.2736777,0.000667,0.0020527],
[0.0510177,33.9977759,0.314878,-0.0009339,0.0022853],
[0.047211,35.9972808,0.3591943,-0.0029147,0.0024672],
[0.0391558,37.9967018,0.4066176,-0.0051706,0.0025856],
[0.0264073,39.9960228,0.4571269,-0.0075969,0.0026282],
[0.00873,41.9952267,0.5106894,-0.0100887,0.0025823],
[-0.0139018,43.9942978,0.5672613,-0.0125412,0.0024208],
[-0.0413044,45.9932235,0.6267876,-0.0148498,0.0020849],
[-0.0730845,47.9919963,0.689203,-0.0169095,0.0015699],
[-0.1086397,49.9906158,0.7544323,-0.0186157,0.0008757],
[-0.147158,51.9890895,0.8223909,-0.0198635,0.0000023],
[-0.1876186,53.9874335,0.8929858,-0.0205481,-0.0010503],
[-0.2287911,55.9856718,0.9661159,-0.0205648,-0.0022821],
[-0.2692363,57.9838347,1.0416732,-0.0198088,-0.0036891],
[-0.3073054,59.9819553,1.1195432,-0.0181753,-0.0052206],
[-0.3411407,61.9800652,1.1996061,-0.0155595,-0.0068461],
[-0.3686751,63.9781875,1.2817373,-0.0118566,-0.0085466],
[-0.387632,65.9763282,1.3658087,-0.0069618,-0.0103033],
[-0.3955256,67.9744655,1.4516892,-0.0007705,-0.0120972],
[-0.3896611,69.9725358,1.5392458,0.0068224,-0.0139095],
[-0.3671352,71.970418,1.6283444,0.0159214,-0.0157212],
[-0.324975,73.9679173,1.7188507,0.0264234,-0.0175135],
[-0.2607764,75.9647702,1.8106312,0.0379819,-0.0192675],
[-0.1725086,77.9606496,1.9035538,0.0505305,-0.0209642],
[-0.0582716,79.9551623,1.9974885,0.0640081,-0.0225848],
[0.083705,81.947849,2.0923085,0.0783539,-0.0241104],
[0.2550601,83.9381867,2.1878907,0.0935067,-0.025522],
[0.4572993,85.9255913,2.2841164,0.1094055,-0.0268007],
[0.691793,87.9094216,2.3808717,0.1259895,-0.0279317],
[0.959775,89.8889843,2.4780482,0.1431975,-0.0289467],
[1.262341,91.8635398,2.5755436,0.1609686,-0.0298574],
[1.6004471,93.832309,2.6732617,0.1792418,-0.0306638],
[1.9749094,95.7944802,2.7711131,0.1979561,-0.031366],
[2.3864028,97.7492174,2.8690151,0.2170505,-0.0319638],
[2.8354616,99.6956686,2.9668922,0.236464,-0.0324573],
[3.3224791,101.6329749,3.064676,0.2561356,-0.0328465],
[3.847709,103.5602797,3.162305,0.2760043,-0.0331314]]

def station(d):
    u=(d-23920.)*.5
    i=max(0,min(len(PROFILE)-2,floor(u)))
    t=u-i
    return tuple(x+t*(y-x) for x,y in zip(PROFILE[i],PROFILE[i+1]))

def road(d,l,h=0.):
    x,y,z,a,b=station(d)
    return x+l*cos(a),y-l*sin(a),z+l*b+h

@contextmanager
def verge(g,d,l,h=0.,yaw=0.):
    x,y,z=road(d,l,h)
    with g.at(x,y,yaw-station(d)[3],z):yield

def polar(a,r,z):
    return cos(a)*r,sin(a)*r,z

# ----- Faro di Korlai Dipstambh -------------------------------------------------
INLAID=(.23,.31,.294)
VERMILION=(.905,.255,.193)
LIME=(1.076,1.065,1.021)
DEEP_GREEN=(.238,.413,.382)
GREEN_OAK=(.233,.483,.429)
GUNMETAL=(.177,.211,.211)
SHADOWED=(.551,.592,.632)
SOOT=(.092,.103,.119)
SAND=(.915,.871,.79)
BLUE_GREY=(.594,.661,.729)
WARM=(1.,.945,.764)

def strip(g,z,r0,r1,h,t,c,k=28,fade=None,soft=False):
    g.lathe(0,0,z,[(0,r0),(h,r1)],t,c,k,soft,fade)

def bead(g,z,r,h,t,c,k=28,reveal=.17):
    g.lathe(0,0,z,[(0,r-reveal),(0,r),(.69*h,r),(h,r-.21*h),(h,r-reveal)],t,c,k)

def arched_light(g,z,r,az,w=.71,h=1.53,door=False):
    # All windows are real projections from the tapered shaft. Lintels and
    # stone cheeks return into the plaster to catch grazing light.
    with g.at(a=az):
        t=w*.5
        p=-r-.054
        q=p-.062
        sill=z+h-t
        g.front(0,p+.009,z,w+.14,h-t+.044,IRON,SOOT)
        g.disc(0,p+.009,sill,t+.073,IRON,SOOT,9,end=pi)
        g.front(0,p,z,w,h-t,WOOD if door else GLASS,GREEN_OAK if door else WHITE)
        g.disc(0,p,sill,t,GLASS,WHITE,9,end=pi)
        arch_t=.239 if door else .133
        for sign in (-1,1):
            g.block(sign*(t+.5*arch_t),q+.128,z-.012,arch_t,.287,sill-z+.023,LIMESTONE,PARCHMENT,'frl',(.73,.73,.941,.941))
        g.arch(0,q-.014,sill,t,arch_t,.31,LIMESTONE,LIME,11)
        g.block(0,q+.053,z-.123,w+.54,.445,.13,LIMESTONE,PARCHMENT,'frlbt')
        g.block(0,q+.038,sill-.022,w+.379,.369,.084,LIMESTONE,PARCHMENT,'frlbt')
        if door:
            for x in (-.43,-.14,.14,.43):
                g.front(x,p-.007,z+.087,.25,sill-z-.182,WOOD,tint(GREEN_OAK,.87))
            for z0 in (z+.083,z+1.074,sill-.141):
                g.block(0,p-.021,z0,w-.089,.047,.108,WOOD,GREEN_OAK,'ft')
            g.block(.181,p-.081,z+.874,.082,.211,.163,BRASS,WHITE,'frlt')
            g.block(0,q+.054,sill+t-.023,.249,.34,.316,LIMESTONE,LIME,'frlt')
            for i in range(5):
                g.block(0,q-.216-i*.305,z-.164*(i+1),2.1+i*.086,.457,.172,LIMESTONE,SAND,'ftrl',(.665,.665,.927,.927))

def lighthouse(g):
    k=28 if g.near else 16
    with g.at(a=.559):
        # Heavy faceted water table and plinth over courses of grey gneiss.
        g.lathe(0,0,-.023,[(0,4.19),(.377,4.16),(.61,3.911),(3.568,3.663),
                          (3.684,3.417),(3.838,3.39)],STONE,(1.08,1.055,1.),12,False,
                [.51,.763,.785,1.,.881,.802])
        if g.near:
            bead(g,.337,4.152,.182,LIMESTONE,SAND,12,.347)
            bead(g,3.559,3.72,.21,LIMESTONE,LIME,12,.335)
            for i in range(12):
                with g.at(a=i*tau/12):
                    # Dressed granite piers line up with the plinth corners.
                    g.block(-.96,-3.609,.513,.296,.473,3.02,STONE,PARCHMENT,'frlt',(.581,.581,.937,.937))
            arched_light(g,.817,3.733,0,1.29,2.369,True)
            for a in [pi/2,pi,3*pi/2]:
                arched_light(g,1.274,3.684,a,.812,1.61)
            with g.at(a=.565):
                g.block(0,-3.726,1.549,.698,.231,.852,LIMESTONE,LIME,'frlt')
                g.front(0,-3.854,1.566,.637,.817,PLAQUE)
        # A continuous masonry shaft with two oxide-red daymarks.
        zvals=(3.759,5.804,8.36,10.934,13.49,15.292)
        radius=lambda h:3.375-.0808*(h-zvals[0])
        for i,(z,r) in enumerate(zip(zvals,zvals[1:])):
            pigment=VERMILION if i%2 else LIME
            strip(g,z,radius(z),radius(r),r-z,PLASTER,pigment,k,
                  [.767 if i==0 else .987,.763 if i==4 else .987],True)
        if g.near:
            for i,z in enumerate([4.266,6.434,9.054,11.541,13.842]):
                for a in [pi*(i%2+.333)/2,pi*(i%2+.333)/2+pi]:
                    arched_light(g,z,radius(z),a,.53,1.263)
        # Corbelled watch platform with dual rings of supports and railings.
        if g.near:
            bead(g,15.21,2.731,.179,LIMESTONE,SAND,k,.419)
            for j in range(14):
                a=tau*j/14
                g.beam(polar(a,2.49,15.266),polar(a,3.857,16.653),.151,LIMESTONE,SAND,.212)
        g.lathe(0,0,15.292,[(0,2.443),(.353,2.697),(1.136,3.681),(1.351,4.074),(1.779,4.074),(1.779,0)],
                LIMESTONE,LIME,k,True,[.66,.787,.59,.614,.925,.697])
        if g.near:
            bead(g,16.604,4.179,.128,IRON,GUNMETAL,k,.305)
            bead(g,17.047,4.239,.118,LIMESTONE,LIME,k,.26)
            for j in range(28):
                a=tau*j/28
                g.beam(polar(a,3.995,17.084),polar(a,3.995,18.181),.042,IRON,GUNMETAL)
            for z,h in [(17.246,.073),(17.614,.042),(18.094,.088)]:
                g.lathe(0,0,z,[(0,3.948),(0,4.047),(h,4.047),(h,3.948),(0,3.948)],IRON,GUNMETAL,28)
        else:
            strip(g,17.921,3.989,3.989,.147,IRON,IRONWORK,k)
        # Glazing sits between steel mullions. The lens inside rotates on
        # its own bearing. Narrow panes reflect the sky at a grazing angle.
        g.lathe(0,0,17.063,[(0,2.293),(.768,2.293),(.872,2.391),(.872,0)],
                IRON,GUNMETAL,14)
        g.lathe(0,0,19.998,[(0,2.437),(.453,2.541),(.583,2.714)],IRON,GUNMETAL,14)
        if g.near:
            for j in range(14):
                a=tau*j/14
                g.beam(polar(a,2.259,17.903),polar(a,2.259,20.129),.092,IRON,GUNMETAL)
                b=tau*(j+1)/14
                g.beam(polar(a,2.235,17.94),polar(b,2.235,19.985),.043,BRASS,SAND)
            for z in [17.745,18.963,20.356]:
                strip(g,z,2.282 if z<20 else 2.577,2.282 if z<20 else 2.577,.063,BRASS,WHITE,14)
        else:
            strip(g,17.812,1.781,1.781,2.32,LENS,WARM,12)
        # Oxidized cupola, radial seams and a copper lightning conductor.
        cap=[(0,2.766),(.129,2.766),(.433,2.584),(.893,2.053),(1.25,1.376),(1.458,.667),(1.53,0)]
        g.lathe(0,0,20.54,cap,PATINA,WHITE,k,True)
        if g.near:
            for i in range(14):
                a=i*tau/14
                for (z0,r0),(z1,r1) in zip(cap[1:-2],cap[2:-1]):
                    g.beam(polar(a,r0,20.548+z0),polar(a,r1,20.548+z1),.044,PATINA,SHADOWED)
            g.lathe(0,0,21.918,[(0,.547),(.214,.512),(.268,.266),(.567,.211),(.683,.319),(.887,.284),(.974,.102),(1.664,.012)],BRASS,WHITE,12)
            g.beam((-.737,0,23.135),(.772,0,23.135),.045,IRON,GUNMETAL)
            g.face([(-.684,0,23.135),(-1.027,0,23.473),(-.918,0,23.136),(-1.027,0,22.871)],BRASS,WHITE)
            g.face([(.624,0,23.036),(1.01,0,23.126),(.604,0,23.321)],BRASS,WHITE)
        else:g.beam((0,0,21.865),(0,0,23.552),.207,BRASS,WHITE,.027)

def lantern():
    # The origin sits on the bearing. Positive local X is the optic axis.
    g=Kit('Fresnel   /   rotating lens','Rotor',(X_FARO,Y_FARO,Z_FARO+LENS_HEIGHT))
    for sign in (-1,1):
        g.lathe(0,0,sign*.77,[(-.095,1.118),(.095,1.118),(.095,0)],BRASS,WHITE,16)
        g.beam((0,0,sign*.834),(0,0,sign*1.272),.257,IRON,GUNMETAL,.391,8)
    g.lathe(0,0,0,[(-.69,.75),(-.57,.907),(.57,.907),(.69,.75)],LENS,WARM,18,True)
    for i in range(-3,4):
        g.lathe(0,0,i*.179,[(-.027,.968),(.027,.968)],BRASS,WARM,18)
    for az in (0,pi):
        with g.at(a=az):
            g.block(-.093,-.893,-.731,.148,.21,1.457,IRON,GUNMETAL)
            with g.at(a=pi/2):
                g.disc(0,-.989,0,.745,WICK,WARM,14)
                g.arch(0,-1.,0,.712,.117,.466,BRASS,WHITE,16,tau)
    return g.save()

def signal_flag(g):
    # A tricolore visible between the lighthouse and the last cypresses.
    # UV x measures the free span from the halyard for the real-time breeze.
    with g.at(11.947,-6.271,.16):
        g.beam((0,0,.068),(0,0,10.636),.096,IRON,PARCHMENT,.048,6)
        g.lathe(0,0,0,[(0,.392),(.379,.392),(.619,.212),(.854,.162)],LIMESTONE,SAND,7)
        g.lathe(0,0,10.577,[(0,.157),(.128,.185),(.291,0)],BRASS,WHITE,6)
        if g.near:
            for x in (-.11,.117):g.beam((x,0,1.28),(x*.748,0,10.516),.015,WOOD,SAND)
            for z in (8.508,10.414):
                g.beam((0,0,z),(.225,0,z),.045,BRASS,WHITE)
        nx,ny=(12,3) if g.near else (3,1)
        def p(x,t):
            return (.14+3.066*x,.153*sin(x*11.37+t)*x,8.514+1.904*t-.36*x+.081*sin(x*7.)*x)
        for i in range(nx):
            color=[(.143,.592,.374),LIME,VERMILION][(i*3)//nx]
            x=i/nx;y=(i+1)/nx
            for j in range(ny):
                a=j/ny;b=(j+1)/ny
                g.face([p(x,a),p(y,a),p(y,b),p(x,b)],SILK,color,duv(1./nx,1./ny,x,a))

def keeper_house(g):
    signal_flag(g)
    # The keeper's cottage steps back so the daymarks read from the road.
    w,d,h,r=8.84,6.21,4.59,2.38
    w2,d2=w*.5,d*.5
    with g.at(8.42,3.719,.311):
        g.block(0,0,-.08,w,d,h+.08,PLASTER,(1.054,.912,.721),'frlb',(.539,.539,.967,.967))
        g.block(0,0,-.07,w+.22,d+.22,.724,STONE,SAND,'frlbt',(.633,.633,.981,.981))
        for sign in (-1,1):
            # Flush stucco gables and terracotta slopes.
            g.face([(w2*sign,-d2,h),(w2*sign,d2,h),(w2*sign,0,h+r)],PLASTER,LIME,
                   [(0,0),(1.4,0),(.7,.57)])
            eave=d2+.39
            p=[(-w2-.45,eave*sign,h-.217),(w2+.45,eave*sign,h-.217),
               (w2+.45,0,h+r+.059),(-w2-.45,0,h+r+.059)]
            g.face(p,COPPI,WHITE,duv(5.42,2.87))
            if g.near:
                for a,b in [(0,1),(1,2),(3,0)]:
                    g.beam(p[a],p[b],.133,WOOD,TEAK)
                for x in (-w2+.107,w2-.107):
                    g.block(x,d2*sign,.514,.319,.242,3.991,LIMESTONE,PARCHMENT,'frlb')
                g.beam((w2+.066,sign*d2,-.01),(w2+.066,sign*d2,4.419),.071,PATINA,TAUPE)
            with g.at(w2*sign,0,sign*pi/2):
                g.disc(0,-.033,5.55,.427,GLASS)
                if g.near:g.arch(0,-.086,5.55,.423,.127,.106,LIMESTONE,LIME,12,tau)
                for x in (-1.47,1.47):cottage_window(g,x,.981)
            with g.at(0,-sign*d2,0 if sign==1 else pi):
                for x in (-2.737,2.737):cottage_window(g,x,.993)
                g.front(0,-.12,.191,1.365,2.661,WOOD,GREEN_OAK)
                if g.near:
                    for side in (-1,1):
                        g.block(.759*side,-.13,.157,.165,.309,2.817,LIMESTONE,PARCHMENT,'frl')
                        g.front(.321*side,-.136,1.599,.536,1.174,GLASS)
                    g.block(0,-.137,2.968,1.827,.45,.24,LIMESTONE,LIME,'frlt')
                    g.block(0,-.291,-.041,2.12,.767,.236,LIMESTONE,PARCHMENT,'frlt')
                    g.front(0,-.098,3.388,1.128,.65,PLAQUE)
        if g.near:
            g.beam((-w2-.44,0,h+r+.021),(w2+.44,0,h+r+.021),.134,COPPI,LIME,k=7)
            g.block(2.382,1.66,5.221,.812,.779,2.105,STONE,LIME,'frlb')
            for z in [7.187,7.596]:
                g.block(2.382,1.66,z,1.023,.963,.134,COPPI,PARCHMENT,'frlbt')
            g.block(2.382,1.66,7.315,.621,.672,.29,IRON,SHADOW,'frlb')
            for x in (2.095,2.67):
                for y in (1.315,1.998):g.block(x,y,7.289,.151,.169,.337,LIMESTONE,LIME,'frlb')

def cottage_window(g,x,z):
    g.front(x,-.059,z,1.061,1.829,GLASS)
    for side in (-1,1):
        g.front(x+side*.811,-.065,z,.517,1.811,WOOD,GREEN_OAK)
        if g.near:
            for h in (.18,1.601):
                g.block(x+side*.811,-.073,z+h,.506,.053,.077,WOOD,DEEP_GREEN,'ft')
            g.block(x+side*.527,-.061,z,.13,.177,1.84,LIMESTONE,LIME,'frl')
    if g.near:
        g.block(x,-.08,z-.118,1.597,.363,.16,LIMESTONE,LIME,'frlt')
        g.block(x,-.041,z+1.767,1.356,.22,.21,LIMESTONE,LIME,'frlu')

def bastion(g):
    # The curved citadel rests on a second older ring of native rock. Leave
    # a gap for the stairs arriving from the east.
    k=28 if g.near else 16
    g.lathe(0,0,-8.67,[(0,17.777),(1.217,17.56),(1.633,17.226),(8.629,16.681)],STONE,
            (.996,.97,.939),k,False,[.488,.842,.671,.983])
    g.lathe(0,0,-.062,[(0,16.694),(.062,16.694),(.062,0)],PAVING,PARCHMENT,k)
    if g.near:
        bead(g,-.658,17.038,.311,LIMESTONE,TAUPE,k,.597)
        bead(g,-.344,16.919,.328,LIMESTONE,SAND,k,.442)
        for i in range(k):
            a=tau*i/k
            with g.at(a=pi/2+a):
                g.block(0,-16.989,-8.443,.693,1.076,7.76,STONE,SAND,'frl',(.479,.479,.883,.883))
                g.block(0,-16.882,-1.333,1.118,1.172,.38,LIMESTONE,PARCHMENT,'frlt')
                if i==k-1:continue
                g.block(0,-16.346,-.026,3.725,.489,.688,STONE,LIME,'fb')
                g.block(0,-16.346,.639,3.743,.626,.144,LIMESTONE,LIME,'fbt')
                g.block(-1.809,-16.24,-.029,.489,.581,1.129,LIMESTONE,SAND,'frlbt')
                g.block(-1.809,-16.24,1.066,.611,.663,.171,LIMESTONE,LIME,'frlbt')
        g.lathe(0,0,-16.41,[(0,20.216),(6.331,19.813),(6.89,20.163),(7.81,20.163),(7.81,16.983)],STONE,
                SAND,28,False,[.568,.941,.661,.931,.483])
    # Irregular, staggered cliff rings. Separate angular buttresses break up
    # the upper silhouette and leave the footbridge clear on the lake path.
    rng=Random(519);u=rng.uniform
    n=48 if g.near else 20
    ring=[]
    for h,rad in [(-63,32.),(-44,28.),(-27,25.),(-17,22.),(-12,21.),(-8.8,19.813)]:
        row=[]
        for i in range(n):
            a=tau*i/n
            r=rad*(1-.277*max(.0,cos(a))**4)+u(-1.31,1.61)+sin(11*a)*.862
            if h>-17:r=min(r,19.42)
            row.append(polar(a+u(-.71,.71)/n,r,h+u(-1.707,.059)))
        if ring:
            for i in range(n):
                j=(i+1)%n
                c=tint((.819,.83,.797),u(.721,1.24))
                q=[ring[i],ring[j],row[j],row[i]]
                uvw=[(x/7.6+y/6.4,z/8.5) for x,y,z in q]
                g.face([q[0],q[1],q[2]],ROCK,c,uvw[:3])
                g.face([q[0],q[2],q[3]],ROCK,c,[uvw[0],uvw[2],uvw[3]])
        ring=row
    if g.near:
        for i in range(37):
            a=tau*i/37
            if cos(a)>.899:continue
            r=u(19.2,21.21);x,y,z=polar(a,r,u(-28,-20))
            size=u(.75,2.31)
            v=u(7.21,11.353)
            g.lathe(x,y,z,[(0,size+.616),(v*.722,size),(v,size*.704),(v+u(.519,2.44),0)],
                    ROCK,tint(SAND,u(.72,1.12)),5,False,[.484,.794,.852,1.09])

def footbridge(g):
    # The bridge is independent of the iron viaduct that carries the car.
    # Three tall, unequal stone arcade fronts support the sloping stairway.
    x0,x1=-27.77,-13.923
    y0=63.649
    z0=Z_FARO+.087
    z1=road(24065.8,-12,.214)[2]
    depth=3.778
    span=x1-x0
    z=lambda x:z0+(x-x0)/span*(z1-z0)
    nr=3
    w=span/nr
    with g.at(y=y0):
        for i in range(nr):
            x=x0+w*(i+.5)
            r=(w-1.024)*.5
            top=z(x)-3.923
            g.block(x-r-.512,0,-30,1.211,depth+.082,30+top,STONE,SAND,'frlb',(.45,.45,.891,.891))
            for sign in [-1,1]:
                a=pi if sign>0 else 0
                with g.at(x,sign*.5*depth,a):
                    t=lambda dx:z(x+dx*cos(a))-.573
                    points=[(-r-.52,top),(-r,top)]
                    k=11 if g.near else 6
                    for j in range(1,k+1):
                        th=pi*(1.-j/k)
                        points.append((r*cos(th),top+r*sin(th)))
                    points.append((r+.52,top))
                    for (l,ll),(b,bb) in zip(points,points[1:]):
                        q=[(l,0,ll),(b,0,bb),(b,0,t(b)),(l,0,t(l))]
                        g.face(q,STONE,SAND,[(xx/3.45,h/3.45) for xx,_,h in q])
                    if g.near:
                        g.arch(0,-.097,top,r,.44,depth*.53,LIMESTONE,PARCHMENT,k)
                        g.block(0,-.082,top+r-.133,.496,.277,.794,LIMESTONE,LIME,'frlt')
            if g.near:
                g.block(x-r-.539,0,top-.313,1.38,depth+.291,.359,LIMESTONE,TAUPE,'frlbt')
        g.block(x1,0,-20,1.192,depth+.069,20+z1-.43,STONE,SAND,'frlb')
        n=25 if g.near else 7
        for i in range(n):
            x=x0+(i+.5)*span/n
            g.block(x,0,z(x)-.762,span/n+.01,depth+.091,.763,LIMESTONE,SAND,'frlbt',(.569,.569,1.,1.))
        for sign in (-1,1):
            y=(depth*.5-.169)*sign
            for zt,r,t,c in [(-.145,.306,STONE,TAUPE),(.771,.191,LIMESTONE,PARCHMENT)]:
                g.beam((x0,y,z0+zt),(x1,y,z1+zt),r,t,c)
            for i in range(8):
                x=x0+i*span/7
                g.block(x,y,z(x)-.141,.288,.311,1.054,LIMESTONE,PARCHMENT,'frlbt')
            if g.near:
                g.beam((x0,y,z0+.386),(x1,y,z1+.386),.053,IRON,IRONWORK)
        g.block(x1+.741,0,z1-.399,2.147,depth+.088,.399,LIMESTONE,PARCHMENT,'frlbt')
    if g.near:
        # Return the promenade rail to the first stair post. The landing
        # straddles the change from curved, banked road to level bridge.
        for sign,d in [(-1,24060),(1,24068)]:
            x,y,z=road(d,-width(d)+.191,.191)
            edge=y0+sign*(depth*.5-.169)
            for h,r,t,c in [(0,.325,STONE,SAND),(.432,.041,IRON,GUNMETAL),(.866,.074,IRON,IRONWORK)]:
                g.beam((x,y,z+h),(x1,edge,z1+h),r,t,c)

# ----- Giardini --------------------------------------------------------------
def cypress(g,leaf,x,y,z,height,seed,bed=False):
    """Build the crown in radial sections over an asymmetric leaning trunk.

    The centre has mass and casts a solid shadow. Fine outward-then-upward
    boughs use the drawn cypress cutout. Each tree has its own lean, width,
    spiral arrangement, green tones and irregular live-crown boundary.
    """
    rng=Random(seed);u=rng.uniform
    n=8 if g.near else 5
    k=11 if g.near else 5
    aspect=u(.836,1.08);angle=u(0,tau)
    r=height*u(.066,.099)
    base=u(.083,.169)
    sway=(u(-.026,.028)*height,u(-.023,.022)*height)
    hue=tint(rng.choice([(.899,.967,.796),(.943,.938,.719),(.892,.946,.836)]),u(.846,1.08))
    def size(t):
        # Broader on the lower third, then a long, feathered point.
        q=max(0.,min(1.,t))
        return r*(.089+.916*(1-(1-min(q*4,1))**2))*(1.-q**2.423)**.801
    def point(a,t,R):
        d=(.5+.5*cos((a-angle)*5+.611*t))*.153+.927
        return (x+sway[0]*t+.087*sin(t*4.73+angle)*t+cos(a)*R*d,
                y+sway[1]*t+.117*sin(t*6.86+angle)*t+sin(a)*R*d*aspect,
                z+height*(base+t*(1-base)))
    if bed and g.near:
        g.contact(x,y,1.096,1.162,.71)
        g.lathe(x,y,z-.092,[(0,.682),(.193,.664),(.263,.741),(.364,.741),(.378,.582)],LIMESTONE,
                SAND,9,False,[.421,.753,.764,.963,.674])
        g.lathe(x,y,z+.189,[(0,.639),(0,0)],ROCK,CINDER,9)
    g.beam((x,y,z-.08),point(0,.35,0),min(.18,r*.173),WOOD,CINDER,.062,k=6 if g.near else 4)
    if g.near:
        for i in range(7):
            a=angle+i*2.3999
            g.beam(point(a,.021+u(-.112,.03),0),point(a,.167+u(.01,.132),size(.166)*.81),.054,WOOD,CINDER,.028)
    prior=[]
    Rseed=Random(seed+20)
    for j in range(k+1):
        t=j/k
        row=[]
        for i in range(n):
            a=tau*i/n+j*.194
            h=t+Rseed.uniform(-.041,.051)*(1-t)
            row.append(point(a,h,size(t)*Rseed.uniform(.788,1.029)))
        if j:
            for i in range(n):
                b=(i+1)%n
                q=[prior[i],prior[b],row[b],row[i]]
                if j==k:q.pop()
                def nr(idx,row):
                    a=tau*idx/n+row*.194
                    y=.635*t*t-.441*(1.-t)**4
                    f=sqrt(1-y*y)
                    return (cos(a)*f,sin(a)*f,y)
                g.face(q,BRANCH,tint(hue,Rseed.uniform(.607,.987)),duv(.463,.748,.17*i,.413*j),
                       (.716,.717,.986,1.),[nr(i,j-1),nr(b,j-1),nr(b,j),nr(i,j)])
        prior=row
    if not g.near:return
    num=round(height*13.8)
    for i in range(num):
        t=(i+u(-.46,.46))/num*.983
        a=i*2.399963+angle+u(-.295,.311)
        w=size(t)
        r0=w*u(.632,.847);r1=w*u(.987,1.353);s=u(.373,.678)
        raised=min(1.,t+u(.073,.193)*min(1.165,(1.08-t)*4))
        r2=min(r1+.052,size(raised)*1.69+.043)
        p0=point(a-s*.97,t-u(.022,.086),r0)
        p1=point(a+s,t-u(.014,.067),r1*.822)
        p2=point(a+s*.878,raised,r2*.947)
        p3=point(a-s*.831,raised+u(-.03,.026),r2)
        col=tint(hue,u(.713,1.173))
        nr=lambda a:(cos(a)*.872,sin(a)*.872,.489)
        leaf.face([p0,p1,p2,p3],CYPRESS,col,FIT,(.39,.684,1.147,1.089),
                  [nr(a-s),nr(a+s),nr(a+s),nr(a-s)])

def oleander(g,leaf,w,seed):
    g.contact(0,0,w*.71,.597,.67)
    rng=Random(seed);u=rng.uniform
    g.block(0,0,-.077,w,.548,.469,STONE,SAND,'frlb',(.539,.539,.93,.93))
    g.block(0,0,.382,w+.124,.647,.103,LIMESTONE,LIME,'frlbt')
    g.block(0,0,.483,w-.052,.481,.031,ROCK,CINDER,'t')
    for i in range(ceil(w*4.7)):
        x=u(-w*.471,w*.471)
        with leaf.at(x,u(-.141,.163),i*2.4,.411):
            h=u(.404,.78);a=u(.26,.497)
            leaf.face([(-a,0,0),(a,0,0),(a,-.25,h),(-a,-.25,h*.93)],FLOWERS,
                      tint(WHITE,u(.857,1.074)),FIT,(.378,.568,1.103,.99))

def outcrop(g,d,l,h,rx,ry,rise,rng):
    # Split the local gneiss into angular blocks along a common plane of dip.
    k=6 if g.near else 5
    with verge(g,d,l,h):
        ring=[]
        pitch=rng.uniform(-.4,.4)
        angles=[tau*i/k+rng.uniform(-.272,.272) for i in range(k)]
        offsets=[rng.uniform(.831,1.103) for i in range(k)]
        for t,spread in [(-1.36,1.),(.49,.976),(.882,.811),(1.,.452)]:
            row=[]
            for a,r in zip(angles,offsets):
                dx=cos(a)*r*rx*spread
                dy=sin(a)*r*ry*spread
                row.append((dx+rx*t*.288,dy+ry*t*pitch,t*rise+dx*.33+rng.uniform(-.173,.174)))
            if ring:
                for i in range(k):
                    j=(i+1)%k
                    q=[ring[i],ring[j],row[j],row[i]]
                    uv=[((x*.686+y)/3.774,z/3.774) for x,y,z in q]
                    tone=tint((.898,.881,.859),rng.uniform(.806,1.062))
                    ao=[.622,.678,.884,.907] if t<.7 else [.883,.902,1.,1.]
                    g.face(q,OUTCROP,tone,uv,ao)
            ring=row
        for i in range(k):
            g.face([ring[i],ring[(i+1)%k],(.28*rx,pitch*ry,rise)],OUTCROP,TAUPE)

def hillside(g,leaf):
    # Small dry-stone terraces below the uphill bank. All heights are local
    # to the road. Short returns lead around the monument and the gate pier.
    rng=Random(6204);u=rng.uniform
    rows=[(23947.3,23955.5,1.604),(23955.5,23964,1.413),(23964,23971.53,1.107),
          (23976.11,23982.1,.968),(23982.1,23991.48,1.239),
          (23992.48,24003.1,1.269),(24003.1,24011.3,.979),(24011.3,24017.62,.782)]
    for i,(start,end,ht) in enumerate(rows):
        shoulder=5.144+.027*cos(i*3.13)
        n=ceil((end-start)/2.75)
        def panel(l1,z1,l2,z2,t,c,f1=1.,f2=1.):
            for j in range(n):
                d0=start+(end-start)*j/n;d1=start+(end-start)*(j+1)/n
                q=[road(d1,l1,z1),road(d0,l1,z1),road(d0,l2,z2),road(d1,l2,z2)]
                s=TILE_SIZES.get(t,1.705)
                box=duv((d1-d0)/s,hypot(l2-l1,z2-z1)/s,(23940-d1)/s,(z1+.226*i)/s)
                g.face(q,t,c,box,(f1,f1,f2,f2))
        panel(shoulder,-.35,shoulder+.037,ht-.119,TERRACE,SAND,.447,.947)
        panel(shoulder-.034,ht-.146,shoulder-.034,ht+.019,LIMESTONE,TAUPE,.543,.965)
        panel(shoulder-.034,ht+.019,shoulder+.546,ht+.018,LIMESTONE,PARCHMENT)
        panel(shoulder+.546,ht+.018,shoulder+.546,ht-.123,LIMESTONE,TAUPE)
        panel(shoulder+.53,ht-.096,7.57,ht-.073,ROCK,CINDER)
        if not g.near:continue
        for d in (start,end):
            with verge(g,d,shoulder+.79,-.245):
                g.block(0,0,0,1.576,.109,ht+.178,TERRACE,SAND,'fbl')
                g.block(0,0,ht+.164,1.653,.264,.141,LIMESTONE,SAND,'frlbt')
        mid=(start+end)*.5
        with verge(g,mid,shoulder-.012,max(.366,ht*.394),-pi/2):
            g.disc(0,-.013,0,.108,IRON,SOOT,8)
            g.arch(0,-.039,0,.109,.032,.066,IRON,TEAK,8,tau)
            for x in [-.062,0,.062]:g.front(x,-.043,-.102,.021,.206,IRON,TAUPE)
        # Oleander, upright cypress shoots and trailing evergreen sprays.
        for j in range(ceil((end-start)*1.8)):
            d=start+u(.18,end-start-.18)
            l=shoulder+u(.562,1.)
            with verge(leaf,d,l,ht-.211,-pi/2+u(-.61,.61)):
                r=u(.363,.929)
                h=u(.451,1.143)
                for k in range(4):
                    a=u(-.78,.78);w=r*u(.412,.866)
                    sprig=rng.choice([CYPRESS,CYPRESS,CYPRESS,LILAC,FLOWERS])
                    col=tint(rng.choice([(.946,.955,.883),(.831,.902,.791),(1.074,.985,.627)]),u(.863,1.101))
                    with leaf.at(u(-.136,.186),u(-.208,.286),a):
                        dh=h*u(.792,1.118)
                        leaf.face([(-w,0,0),(w,0,0),(w,-.277,dh),(-w,-.277,dh*.91)],sprig,col,FIT,
                                  (.364,.462,1.08,1.149))
            if j%4==0:
                with verge(leaf,d,shoulder-.076,ht+.055,-pi/2):
                    for k in range(3):
                        w=u(.177,.36);a=u(-.519,.311);h=ht*u(.234,.835)
                        leaf.face([(a-w,-.063,-h),(a+w,-.079,-h),(a+w,.016,.082),(a-w,.023,.082)],
                                  CYPRESS,(.843,.852,.761),duv(.986,-.986,.007,.993),(.845,.749,1.,.952))
    for j,(d,l,h,rx,ry,z) in enumerate([
        (23949,8.35,4.59,1.394,2.738,2.425),(23954,9.52,5.64,1.317,2.419,2.838),
        (23958,7.44,2.44,1.005,1.834,1.483),(23962,9.52,4.34,1.405,2.662,2.976),
        (23966,7.44,2.13,.731,1.361,1.431),(23970,9.52,3.664,1.559,2.581,2.895),
        (23974,10.36,4.53,1.283,2.921,3.454),(23978,8.35,2.43,1.293,2.763,2.453),
        (23982,7.44,1.594,.912,1.636,1.524),(23984,10.36,3.99,1.208,2.921,2.812),
        (23988,8.35,2.37,1.341,2.061,2.417),(23994,9.52,3.23,1.62,3.349,2.807),
        (23998,7.44,1.89,.933,1.671,1.612),(24002,8.35,2.39,1.202,1.953,2.63),
        (24006,9.52,3.23,1.411,2.762,3.418),(24010,10.36,3.636,1.775,2.633,3.116),
        (24014,8.35,1.81,1.022,1.713,2.525),(24016,10.36,3.14,1.391,2.389,3.104)]):
        if not g.near and j%2:continue
        outcrop(g,d,l,h,rx,ry,z,rng)

def gardens(g,leaf):
    trees=[
        (23925,-7.41,8.17),(23938,-7.34,11.38),(23941,-7.15,8.89),
        (23956,-7.47,11.64),(23959.63,-7.29,7.36),(23994.86,-7.44,9.82),
        (24069,-7.75,9.26),(24082,-7.34,7.54),(24097,-7.41,11.47)]
    for i,(d,l,h) in enumerate(trees):
        cypress(g,leaf,*road(d,l,.181),h,1619+47*i,True)
    for i,(d,l,z,h) in enumerate([(23956,8.35,3.669,11.31),(23984,8.35,2.426,8.676),
                                  (24008,8.35,2.421,10.84),(24012,7.44,1.42,8.31)]):
        cypress(g,leaf,*road(d,l,z-.241),h,3782+103*i)
    hillside(g,leaf)
    for i,(x,y,h) in enumerate([(-10.631,-8.712,8.72),(-13.441,-3.947,10.68),(-10.283,6.033,7.49),
                                (2.991,11.379,8.417),(7.814,10.183,7.795)]):
        cypress(g,leaf,X_FARO+x,Y_FARO+y,Z_FARO,h,2627+23*i)
    if not g.near:return
    for i,d in enumerate([23928,23951,23967,23982,23997,24012,24024,24039,24091]):
        with verge(g,d,-7.891,.2,pi/2),verge(leaf,d,-7.891,.2,pi/2):
            oleander(g,leaf,2.088+(i%3)*.517,831+i)
    for i,(x,y,a,w) in enumerate([(-12.15,53.819,.95,3.719),(-12.42,71.2,pi/2,4.031),
                                  (-31.429,59.477,.652,3.811),(-47.037,54.998,-.357,3.737)]):
        z=Z_FARO if x<-20 else road(24000+y,x,.158)[2]
        with g.at(x,y,a,z),leaf.at(x,y,a,z):
            oleander(g,leaf,w,188+i)

# ----- Belvedere ------------------------------------------------------------
def width(d):
    # Broaden the footway at the head of the bridge, with short chamfered
    # returns. Along the driving line the kerb stays clear of the white line.
    return 8.847+min(1.,max(0.,min((d-24042)/12,(24086-d)/12)))*4.464

def promenade(g):
    k=2 if g.near else 4
    for d in range(23920,24104,k):
        def ribbon(near,far,t,c,shade=(1.,1.,1.,1.),outside=False):
            def pos(station,q):
                return road(station,q[0]-(width(station) if outside else 0),q[1])
            q=[pos(d,near),pos(d,far),pos(d+k,far),pos(d+k,near)]
            delta=hypot(near[0]-far[0],near[1]-far[1])
            g.face(q,t,c,uv(t,delta,k,near[0]+near[1],d-24000),shade)
        # Longitudinal drainage channel and travertine kerbstones.
        h=.19
        if g.near:
            ribbon((-4.351,-.084),(-4.351,.145),LIMESTONE,TAUPE,(.399,.851,.851,.399))
            ribbon((-4.351,.145),(-4.394,.197),LIMESTONE,LIME)
            ribbon((-4.394,.197),(-4.798,.197),LIMESTONE,PARCHMENT)
            ribbon((-4.798,.197),(-4.838,.181),LIMESTONE,TAUPE)
            ribbon((-4.838,.181),(-4.981,.183),STONE,CINDER)
        else:
            ribbon((-4.363,-.137),(-4.47,.182),LIMESTONE,TAUPE)
            ribbon((-4.47,.182),(-4.981,.183),LIMESTONE,PARCHMENT)
        x0=-width(d);x1=-width(d+k)
        q=[road(d,x0,h),road(d,-4.981,.183),road(d+k,-4.981,.183),road(d+k,x1,h)]
        coords=[(x/2.88,(y-24000)/2.88) for x,y in [(x0,d),(-4.981,d),(-4.981,d+k),(x1,d+k)]]
        g.face(q,PAVING,PARCHMENT,coords,(.625,.845,.845,.625))
        ribbon((0,h),(0,-13.232),STONE,SAND,(.915,.364,.364,.915),True)
        if g.near:
            ribbon((-.122,-.424),(-.122,.048),LIMESTONE,TAUPE,(.48,.926,.926,.48),True)
            ribbon((-.122,.048),(.109,.192),LIMESTONE,LIME,outside=True)
        if 24060<=d<24068:continue
        if not g.near:
            ribbon((.26,h),(.26,.928),STONE,LIME,outside=True)
            ribbon((.26,.928),(0,.928),LIMESTONE,LIME,outside=True)
            continue
        # A low open parapet preserves the silhouette of the keeper's steps.
        for u,v,t,c in [((.43,.144),(.43,.354),STONE,SAND),
                        ((.43,.354),(.467,.391),LIMESTONE,LIME),
                        ((.467,.391),(-.026,.394),LIMESTONE,PARCHMENT),
                        ((-.026,.394),(-.026,.135),LIMESTONE,SAND)]:
            ribbon(u,v,t,c,outside=True)
        for z,r,c in [(.689,.041,GUNMETAL),(1.074,.072,IRONWORK)]:
            g.beam(road(d,x0+.199,z),road(d+k,x1+.199,z),r,IRON,c)
        if d%4:
            g.beam(road(d,x0+.199,.376),road(d,x0+.199,1.099),.048,IRON,GUNMETAL)
        else:
            with verge(g,d,x0+.191,.162):
                g.block(0,0,0,.441,.437,.944,LIMESTONE,TAUPE,'frlb',(.539,.539,.93,.93))
                g.block(0,0,.881,.583,.533,.143,LIMESTONE,LIME,'frlbt')
    for d in [23920,24104]:
        for u in [-4.749,-8.664]:
            with verge(g,d,u,.015):
                g.block(0,0,-.353,.65,.871,1.207,STONE,SAND,'frlb')
                g.block(0,0,.843,.738,.916,.164,LIMESTONE,LIME,'frlbt')
        x=-width(d)
        g.face([road(d,x,-12),road(d,-4.472,-12),road(d,-4.472,.18),road(d,x,h)],STONE,SAND,duv(1.,3.46))
    if not g.near:return
    # Short marker blocks along the kerb. Dark sockets and salt-whitened tops.
    for d in range(23922,24103,6):
        if abs(d-23992)<2:continue
        with verge(g,d,-4.917,.133):
            g.contact(0,0,.401,.489,.72)
            g.block(0,0,-.033,.418,.449,.126,LIMESTONE,TAUPE,'frlbt')
            g.block(0,0,.078,.297,.337,.421,STONE,TAUPE,'frlb',(.473,.473,1.,1.))
            g.block(0,0,.446,.317,.354,.085,LIMESTONE,LIME,'frlbt')
            g.block(0,0,.528,.313,.349,.067,IRON,SHADOW,'frlbt')
            g.block(0,0,.588,.249,.29,.03,BRASS,TAUPE,'frlbt')
            g.front(0,-.179,.224,.165,.123,IRON,GUNMETAL)
            g.front(0,-.185,.239,.132,.093,PLASTER,WHITE)
    for d in range(23923,24103,12):
        with verge(g,d,-4.646,.202):
            g.block(0,0,-.014,.189,.497,.02,IRON,SHADOW,'t')
            for j in range(6):
                g.block(0,-.194+j*.078,.009,.139,.037,.005,IRON,SOOT,'t')

def lamp(g,fancy=False):
    """Octagonal lantern, verdigris roof and a fluted cast-iron foot."""
    k=7 if fancy else 5
    metal=GUNMETAL
    if not fancy:
        g.contact(0,0,.471,.466,.723)
        g.contact(0,0,3.719,3.719,0.,.982)
        g.lathe(0,0,0,[(0,.247),(.097,.247),(.254,.169),(.803,.143),(.896,.082),(2.447,.066),
                       (2.716,.196),(2.785,.226)],IRON,metal,k)
        z=2.783
    else:z=0
    size=.43 if fancy else .264
    h=size*2.267
    g.lathe(0,0,z,[(0,size*.746),(.079,size),(.163,size)],BRASS,PARCHMENT,k)
    g.lathe(0,0,z,[(.141,size*.842),(h,size*1.04)],POSTLAMP,WARM,k)
    for j in range(k):
        a=(j+.5)/k*tau
        g.beam(polar(a,size*.874,z+.126),polar(a,size*1.079,z+h),.031 if fancy else .022,IRON,metal)
    g.lathe(0,0,z+h,[(0,size*1.114),(.074,size*1.322),(.171,size*1.126),
                     (size+.159,size*.213),(size+.259,0)],PATINA,WHITE,k)
    g.beam((0,0,z+h+size+.117),(0,0,z+h+size+.38),.061,BRASS,WHITE,.035)

def bench(g):
    g.contact(0,0,1.411,.576,.351)
    # Cast iron ends with slats of salt-bleached oak resting against a rail.
    for j in range(5):g.block(0,-.236+.112*j,.422,2.117,.097,.046,WOOD,PARCHMENT,'frlt')
    for j in range(3):g.block(0,.204+.024*j,.594+.123*j,2.122,.044,.097,WOOD,PARCHMENT,'frltb')
    for s in (-1,1):
        x=s*.808
        g.beam((x,-.149,.03),(x,.271,.937),.043,IRON,GUNMETAL)
        g.beam((x,.181,.019),(x,-.215,.495),.055,IRON,GUNMETAL)
        g.beam((x,-.264,.419),(x,.239,.417),.044,IRON,GUNMETAL)
        g.beam((x,-.209,.405),(x,-.221,.637),.032,IRON,GUNMETAL)
        g.beam((x,-.251,.634),(x,.196,.644),.037,IRON,GUNMETAL)

def viewfinder(g):
    # A bronze coin-operated telescope on its pivot, aimed at the lake.
    g.lathe(0,0,-.114,[(0,.336),(.21,.336),(.282,.172),(1.19,.114),(1.31,.237),(1.456,.246)],PATINA,WHITE,8)
    g.beam((0,.54,1.66),(0,-.771,1.436),.153,BRASS,WHITE,.237,9)
    g.block(0,0,1.113,.171,.221,.436,IRON,SHADOW,'frlb')
    for side in (-1,1):
        x=side*.205
        g.beam((x,0,1.26),(x,0,1.66),.067,IRON,GUNMETAL)
        g.beam((side*.101,.487,1.688),(side*.101,.651,1.705),.054,IRON,SOOT,.087,6)
    g.disc(0,-.778,1.436,.2,IRON,(.177,.277,.316),9)

def finish_pylon(g):
    g.contact(0,0,1.219,1.182,.71)
    g.contact(0,0,4.96,4.96,0.,.996)
    # A rose in enamel and two coloured shoulder bands repeat the lighthouse.
    g.block(0,0,-.626,1.143,1.03,1.233,STONE,PARCHMENT,'frlbt',(.419,.419,.984,.984))
    g.block(0,0,.581,1.209,1.114,.203,LIMESTONE,LIME,'frlbt')
    g.block(0,0,.786,.917,.823,1.919,LIMESTONE,LIME,'frlb',(.735,.735,.947,.947))
    for z in (.914,2.34):
        g.block(0,0,z,.966,.857,.119,PLASTER,VERMILION,'frlbt')
        g.block(0,0,z+.127,.983,.867,.037,BRASS,WHITE,'frlbt')
    g.block(0,0,2.591,1.036,.976,.149,LIMESTONE,PARCHMENT,'frlbt')
    g.block(0,0,2.724,1.148,1.039,.124,LIMESTONE,LIME,'frlbt')
    if g.near:
        g.disc(0,-.441,1.724,.373,COMPASS,WHITE,20)
        g.arch(0,-.474,1.724,.369,.052,.082,BRASS,LIME,20,tau)
        with g.at(z=2.829):lamp(g,True)
    else:
        g.lathe(0,0,2.828,[(0,.436),(.988,.521),(1.543,0)],PATINA,WHITE,5)

def monument(g):
    with verge(g,23974,6.767,0,-.947):
        g.block(0,0,-.53,4.782,.801,2.701,STONE,PARCHMENT,'frlb',(.466,.466,.873,.873))
        g.block(0,0,1.914,4.992,1.049,.229,LIMESTONE,SAND,'frlbt')
        g.block(0,0,2.013,4.57,.711,2.407,LIMESTONE,LIME,'frlb')
        g.block(0,0,4.349,4.944,.933,.165,LIMESTONE,PARCHMENT,'frlbt')
        g.block(0,0,4.493,5.144,1.073,.143,LIMESTONE,LIME,'frlbt')
        g.front(0,-.421,2.239,4.264,1.989,BELVEDERE)
        if not g.near:return
        g.block(0,-.372,2.171,4.379,.079,2.13,BRASS,SAND,'frlbt')
        for side in (-1,1):
            x=side*2.241
            g.block(x,-.369,2.103,.171,.24,2.336,LIMESTONE,LIME,'frl')
            g.block(x,-.365,2.179,.248,.322,.107,LIMESTONE,SAND,'frlbt')
            g.block(x,-.365,4.153,.248,.322,.121,LIMESTONE,SAND,'frlbt')
        g.block(0,0,4.617,1.841,.723,.158,STONE,TAUPE,'frlbt')
        g.arch(0,-.329,4.69,.67,.11,.631,LIMESTONE,LIME,16)
        g.disc(0,-.278,4.69,.684,STONE,PARCHMENT,16,end=pi)
        g.disc(0,-.367,4.973,.247,COMPASS,WHITE,14)

def furniture(g):
    for l,a in [(-5.726,.253),(5.774,-.253)]:
        with verge(g,23992,l,.118,a):finish_pylon(g)
    monument(g)
    if not g.near:return
    for d in [23923,23949,23978,24084,24101]:
        with verge(g,d,-5.265,.155):lamp(g)
    for d in [23934,23963.8,23985,24017,24034,24076]:
        with verge(g,d,-7.849,.179,-pi/2):bench(g)
    for d in [24058,24068]:
        with verge(g,d,-12.331,.148):lamp(g)
    with verge(g,24056,-11.618,.224,-1.34):viewfinder(g)
    with g.at(-50.89,59.68,-1.09,Z_FARO):bench(g)

def studio(rotor):
    # This production file is useful without the game. Camera, light and the
    # bearing animation are stored in Blender with the packed atlas.
    scene.world=bpy.data.worlds.new('Lake sky')
    scene.world.color=(.395,.451,.509)
    scene['Source']='art/stella.py'
    scene['Drawing origin']='Metres from the finish. +Y follows the final tangent, +X faces the hillside.'
    scene['Atlas']='Switch to Material Preview to see the enamel signs, limestone and foliage.'
    studio=group('05   /   Site survey')
    def item(data):
        obj=bpy.data.objects.new(data.name,data)
        studio.objects.link(obj)
        return obj
    light=item(bpy.data.lights.new('Lake light','SUN'))
    light.data.energy=3.12;light.data.angle=.088
    light.location=(-39,-35,54)
    light.rotation_euler=Vector((.28,.6,-.84)).to_track_quat('-Z','Y').to_euler()
    camera=item(bpy.data.cameras.new('Belvedere • arrival'))
    camera.location=Vector((1.82,-4.76,1.81))
    view=Vector((-35.,67.,5.72))-camera.location
    camera.rotation_euler=view.to_track_quat('-Z','Y').to_euler()
    camera.data.lens=40.
    scene.camera=camera
    scene.render.resolution_x=1920;scene.render.resolution_y=1080
    scene.render.resolution_percentage=100
    scene.render.fps=30
    scene.frame_start=1;scene.frame_end=324
    drive=rotor.driver_add('rotation_euler',2).driver
    drive.expression='-1.52+(frame-1)*0.0193925472'
    scene.frame_set(1)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            space=area.spaces.active
            space.shading.color_type='VERTEX'
            space.shading.show_cavity=True
            space.region_3d.view_distance=98.
            space.region_3d.view_location=(-29.1,47.1,-.8)
            space.region_3d.view_rotation=Vector((-.38,.826,-.398)).normalized().to_track_quat('-Z','Y')
            space.overlay.show_overlays=False

def build():
    for kind in ('Near','Far'):
        for name,make in [('Faro   /   daymarks and lantern',lighthouse),('Casa   /   keeper cottage',keeper_house),
                          ('Bastione   /   stone terraces',bastion)]:
            obj=Kit(name,kind,(X_FARO,Y_FARO,Z_FARO))
            make(obj)
            obj.save()
        for name,make in [('Scala   /   arcade',footbridge),('Lungolago   /   promenade',promenade),
                          ('Arredo   /   lamps and enamel',furniture)]:
            obj=Kit(name,kind)
            make(obj)
            obj.save()
        obj=Kit('Giardini   /   evergreen crowns',kind)
        leaves=Kit('Giardini   /   feathered foliage','Green')
        gardens(obj,leaves)
        obj.save()
        if kind=='Near':leaves.save()
    rotor=lantern()
    studio(rotor)
    export()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'Stella.blend'),compress=True)

if __name__=='__main__':build()
