"""GHAT | Gallerie del Bhor Sandhya
The ten surveyed road tunnels. All artwork and meshes originate here.

From the game root, after installing the project's dependencies:
  python art/tunnels.py --surface
  blender --background --factory-startup --threads 2 --python-exit-code 1 --python art/tunnels.py

The second pass generates the editable Tunnels.blend and the browser survey.
Use -- --audit to reopen and validate the saved file. For a small inspection
export use -- --probe 0 3 (writes only to temp). Geometry, bank, lighting and
the rock cuts follow route.js. Rebuild after changing that survey.
"""
from pathlib import Path
import gzip, json, os, struct, subprocess, sys, time
from math import ceil, cos, sin, sqrt, pi, tau, radians, atan2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SURFACE=ROOT/'public'/'surface'/'tunnels.webp'
MODEL=ROOT/'public'/'models'/'tunnels.bin'
SOURCE=ROOT/'art'/'Tunnels.blend'
MARK=time.perf_counter()
N=496
MARGIN=8
NAMES=(
    'Riva Bianca','Bosco dei Faggi','Vallombrosa','Khopoli','Valgrande',
    'Rocca Alta','Bhor Ghat','Col di Ferro','Punta del Faro','Stella Maris'
)
# Sample both the banked datum and the exposed cut faces at the exact
# tessellation of the road. Blender +Y is the game's forward direction (−Z).
QUERY="""
import {roadPoint,groundPoint,heading,bank,tunnels,forests,blend} from './src/route.js';
import {tunnelLampColors} from './src/tunnels-light.js';
import {cuts} from './src/scatter.js';
const walls=cuts.filter(x=>x>=6.24&&x<20);
const spans=tunnels.map(([a,b],i)=>{
  let survey=[],terrain=[];
  for(let d=a-16;d<=b+16;d++){
    const p=roadPoint(d)
    survey.push([p.x,-p.z,p.y,heading(d),bank(d)])
    if(d%2===0)terrain.push([-1,1].map(side=>walls.map(l=>{
      return groundPoint(d,side*l).y-roadPoint(d,side*l).y
    })))
  }
  const outboardRail=[a-6,b+6].map(d=>blend(d,forests,28)>.61&&d%88>=10)
  return {a,b,survey,terrain,hue:tunnelLampColors[i],outboardRail}
});
console.log(JSON.stringify({spans,walls}))
"""
opts=dict(cwd=ROOT)
if os.name=='nt':opts['creationflags']=subprocess.CREATE_NO_WINDOW
data=json.loads(subprocess.check_output([os.getenv('NODE_BINARY','node'),'--input-type=module','-e',QUERY],**opts))
spans=data['spans']
cuts=data['walls']
assert len(NAMES)==len(spans)

def paint_surfaces():
    """Each repeating tile carries albedo, micro-relief and a wear channel."""
    from PIL import Image, ImageFont, ImageDraw
    from scipy.ndimage import map_coordinates, gaussian_filter
    rng=np.random.default_rng(20261212)
    Y,X=np.mgrid[:N,:N].astype('f')/N
    canvas=Image.new('RGB',(2048,2048))
    def tile(index,data,wrap=True):
        image=np.pad(np.asarray(data,np.uint8),[(MARGIN,MARGIN),(MARGIN,MARGIN),(0,0)],mode='wrap' if wrap else 'edge')
        canvas.paste(Image.fromarray(image),(index%4*512,index//4*512))
    def noise(w,h=None,x=X,y=Y):
        h=h or w
        return map_coordinates(rng.standard_normal((h,w),np.float32),[y*h,x*w],order=3,mode='grid-wrap')
    def speck():
        return rng.standard_normal(X.shape,np.float32)
    def clamp(v):return np.clip(v,0.,1.)
    def seam(x,r):
        return clamp(1.-np.abs(np.mod(x+.5,1.)-.5)/r)
    def record(i,a,h,w):
        tile(i,np.rint(clamp(np.stack([a,h,w],axis=-1))*255))
    dust=speck()
    smoke=.46*noise(4)+.24*noise(11)+.16*noise(34)+.093*noise(95)
    seep=.37*noise(12,3)+.29*noise(38,7)+.15*noise(91,11)+.086*noise(175,19)
    holes=clamp((noise(149)*.672+.29*dust+.27*smoke-1.11)*1.76)
    # Poured and shuttered concrete. Bolt recesses darken in the cavity,
    # with a chipped ring on the raised lip and a trickle down the wall.
    ties=np.hypot((X*4)%1-.5, (Y*4)%1-.5)
    pits=clamp((.033-ties)*124)+clamp((.019-ties)*133)*.55
    edge=clamp(1.-np.abs(ties-.037)*163)
    joint=np.maximum(seam(X*2,.011),seam(Y*2,.009))
    bleed=seam(X*4+.01*seep,.047)*clamp(.17+.37*smoke+1.-(Y*4)%1)
    timber=noise(152,6)*.051+noise(37,3)*.046
    record(0,.509+.082*smoke+.034*seep+timber*.331+.042*dust-.145*joint-.245*pits-.062*bleed+.061*edge-.183*holes,
           .526+.044*smoke+.017*dust-.202*joint-.288*pits+.273*timber-.195*holes,.472+.196*seep+.35*joint+.18*bleed)
    def courses(index,count,rows,width,warp,offset):
        x=X*count+warp*(noise(33)+.45*noise(85))
        y=Y*rows+warp*(noise(24)+.45*noise(77))
        row=np.floor(y).astype(int)
        x+=np.mod(row,2)*offset
        variation=rng.standard_normal((rows,count),np.float32)[row%rows,np.floor(x).astype(int)%count]
        r=np.minimum(np.abs((x+.5)%1-.5),np.abs((y+.5)%1-.5)*count/rows)
        bevel=clamp(1.-r/(width*1.95))
        joint=clamp((width-r)*(1.55/width))
        rough=[.0,.078,.055,.0,.0,.0,.036,.011,.029][index]
        mineral=rough*(smoke+dust*.63)
        chips=clamp((seep-.59)*1.13)*bevel
        albedo=.519+variation*rough+mineral-.082*bevel-.17*joint-.16*chips
        height=.523+.44*rough*variation+.53*mineral-.18*bevel-.14*joint-.23*chips
        if index==2:albedo+=joint*.303
        if index==6:
            albedo+=.037*dust-.086*holes
            height+=.027*dust-.116*holes
        if index==7:
            # Glazed tile, gently dished between its raised arrises.
            height+=.037*np.cos(x*tau)*np.cos(y*tau)
            albedo+=.019*seep+.011*dust
        if index==8:
            grime=clamp(.21+.41*seep+.3*noise(11))
            albedo-=.11*grime+.05*holes
            height+=.027*smoke-.041*holes
        record(index,albedo,height,.502+.102*variation+.079*smoke+.122*seep+.135*joint)
    courses(1,5,9,.025,.014,.535)
    courses(2,8,20,.041,.009,.5)
    courses(6,4,8,.014,.001,.0)
    courses(7,6,12,.017,.0004,.0)
    courses(8,2,4,.008,.001,.5)
    # Travertine bedding, enamel flakes, milled metal, old lime plaster.
    beds=noise(9,148,X,Y+noise(3)*.008)
    record(3,.51+.038*smoke+.033*beds+.028*dust-.167*holes,
           .52+.026*smoke+.024*beds+.016*dust-.21*holes,.49+.131*smoke+.053*beds)
    pox=clamp(.73*noise(78)+.271*noise(199)+.16*dust+.427*seep-1.36)
    rust=clamp(.08+.17*seep+.058*dust+.86*pox+.14*noise(11))
    record(4,.507+.026*smoke+.021*dust-.123*pox,.523+.026*seep+.014*dust-.238*pox,rust)
    mill=noise(5,284)
    record(5,.502+.029*mill+.017*smoke+.019*dust,.521+.02*mill+.01*dust,.476+.122*seep+.067*smoke)
    lime=.5+.041*smoke+.036*dust+.057*seep-.171*holes
    patch=clamp((.15*noise(17)+smoke-.7)*15)
    record(9,lime-.063*patch,lime*.87+.089-.21*patch,.515+.165*seep+.133*smoke)
    # Striated escarpment stone and an expanded steel vent screen.
    strata=noise(11,63,X,Y+noise(6)*.053)
    rock=smoke*.17+noise(68)*.06+strata*.056+dust*.049
    algae=clamp(.47+.25*smoke+.183*seep+.119*strata)
    record(10,.511+rock,.514+.85*rock,algae)
    slat=np.mod(Y*30,1.)
    gap=clamp((slat-.62)*21)
    join=seam(X*4,.014)
    record(11,.35+.35*slat-.49*gap-.21*join+.028*dust,.201+.634*slat-.41*gap,.44+.084*dust+.114*seep)
    def font(n,serif=False):
        for path in (['C:/Windows/Fonts/georgiab.ttf','DejaVuSerif-Bold.ttf'] if serif else ['C:/Windows/Fonts/arialbd.ttf','DejaVuSans-Bold.ttf']):
            try:return ImageFont.truetype(path,int(n))
            except OSError:pass
        return ImageFont.load_default(size=int(n))
    white=(244,243,228)
    navy=(13,58,98)
    green=(6,116,76)
    def age(im):
        return np.uint8(np.clip(np.asarray(im)*(1.+(.037*smoke+.022*dust)[:,:,None]),0,255))
    def runner(g,x,y,w,c):
        def p(a,b):return round(x+w*a/96),round(y+w*b/96)
        g.ellipse([p(48,9),p(64,25)],fill=c)
        g.polygon([p(36,24),p(54,27),p(66,47),p(81,47),p(81,56),p(62,56),p(52,42),p(45,53),p(61,62),p(50,87),p(40,84),p(48,67),p(35,60),p(29,77),p(9,77),p(9,68),p(24,66),p(29,49),p(41,34),p(32,34),p(19,46),p(13,40),p(27,25)],fill=c)
    # Four enamel signs share each cell. Each name carries its surveyed length.
    for cell in range(3):
        im=Image.new('RGB',(N,N),navy)
        for sub in range(4):
            i=cell*4+sub
            bg=navy if i<10 else green if i==10 else (194,75,14)
            plate=Image.new('RGB',(N,114),bg)
            g=ImageDraw.Draw(plate)
            g.rounded_rectangle((4,4,491,109),10,outline=white,width=3)
            if i<10:
                g.rounded_rectangle((13,13,100,101),4,fill=white)
                g.ellipse((23,24,90,90),fill=navy)
                g.rectangle((23,55,90,89),fill=navy)
                for s in (-1,1):
                    g.polygon([(57+s*24,89),(57+s*15,89),(57+s*3,56),(57+s*6,56)],fill=white)
                title=NAMES[i]
                size=48
                while g.textlength(title,font=font(size))>361:size-=1
                g.text((293,42),title,font=font(size),anchor='mm',fill=white)
                length=spans[i]['b']-spans[i]['a']
                g.text((295,85),'GALLERIA    ·    '+str(length)+' m',font=font(25),anchor='mm',fill=white)
            elif i==10:
                g.rectangle((31,14,115,98),outline=white,width=6)
                runner(g,32,14,84,white)
                g.text((242,56),'USCITA',font=font(48),anchor='mm',fill=white)
                g.polygon([(365,50),(434,50),(412,29),(428,22),(466,57),(428,92),(412,84),(434,65),(365,65)],fill=white)
            else:
                g.rounded_rectangle((21,16,104,97),7,fill=white)
                g.polygon([(37,30),(52,24),(62,42),(54,50),(70,66),(79,57),(94,69),(90,84),(78,87),(59,76),(42,56),(34,40)],fill=bg)
                g.text((290,57),'S O S',font=font(79),anchor='mm',fill=white)
            im.paste(plate,(0,sub*124+5))
        tile(12+cell,age(im),False)
    # Four square artwork panels, all drawn here. The exhaust fan blades
    # are set behind a second, physical guard and spun aluminum throat.
    im=Image.new('RGB',(N,N),(34,33,32))
    for k in range(4):
        cell=Image.new('RGB',(240,240),(34,33,32))
        g=ImageDraw.Draw(cell)
        def at(r,a):return (120+sin(a)*r,120-r*cos(a))
        def ring(r,col,width):g.ellipse((120-r,120-r,120+r,120+r),outline=col,width=width)
        if k==0:
            g.rectangle((6,6,233,233),fill=white)
            g.rectangle((13,13,226,76),fill=(181,30,18))
            g.text((120,45),'SOS',font=font(54),fill=white,anchor='mm')
            g.text((120,110),'112',font=font(43),fill=navy,anchor='mm')
            for n in range(5):g.line((40,146+n*10,198-(n%3)*26,146+n*10),fill=navy,width=4)
            g.rectangle((29,209,211,219),fill=(181,30,18))
        elif k==1:
            for i in range(13):
                a=tau*i/13+.1
                g.polygon([at(r,a+b) for r,b in [(18,.03),(116,.35),(115,.68),(34,.29)]],fill=(90,94,94))
                g.line((at(28,a+.067),at(116,a+.35)),fill=(151,149,139),width=4)
            for r in range(38,118,11):ring(r,(112,108,96),2)
            for i in range(16):g.line((at(19,i*tau/16),at(119,i*tau/16)),fill=(58,56,52),width=3)
            g.ellipse((91,91,149,149),fill=(105,106,98))
            ring(29,(171,162,140),3);ring(119,(149,148,136),6)
        elif k==2:
            gold=(210,169,88);dark=(66,76,71)
            g.ellipse((0,0,239,239),fill=dark)
            for j in range(32):
                a=j*tau/32
                g.polygon([at(39,a-.075),at(88,a),at(39,a+.075)],fill=gold)
                g.line((at(96,a),at(106,a)),fill=gold,width=3)
            for r in (116,109,91,37):ring(r,gold,4)
            g.text((120,118),'S',fill=gold,font=font(54,True),anchor='mm')
        else:
            for y in range(-256,512,87):
                g.polygon([(0,y),(240,y-110),(240,y-65),(0,y+45)],fill=(253,200,58))
            g.rectangle((4,4,235,235),outline=(57,51,43),width=7)
            for x in (18,222):
                for y in (18,222):g.ellipse((x-5,y-5,x+5,y+5),fill=(140,135,125))
        im.paste(cell,((k%2)*248+4,(k//2)*248+4))
    tile(15,age(im),False)
    SURFACE.parent.mkdir(exist_ok=True,parents=True)
    canvas.save(SURFACE,quality=89,method=5)
    print('Tunnel materials',SURFACE.stat().st_size,'bytes',flush=True)

if '--surface' in sys.argv:
    paint_surfaces()
    sys.exit(0)


import bpy
from mathutils import Vector, Matrix

# First twelve atlas cells are physical repeats in metres. The remaining
# four carry enamel signs and details. Higher material IDs are emitters.
REPEAT=np.asarray([4.32,3.54,2.4,2.14,2.84,1.932,2.432,2.4,5.6,4.7,3.41,1.14]+[1.]*20,'f')
MATERIALS={}
NOMINAL={}

def material(name,index,tint):
    c=tuple(bytes.fromhex(tint)) if isinstance(tint,str) else tuple(round(v*255) for v in tint)
    key=(index,*c)
    NOMINAL[key]=name
    return key

FORM=material('Board-marked concrete',0,'b0aa9f')
CEMENT=material('Retaining cut',0,'938c80')
WHITE=material('Quartz concrete',0,'d9d7d0')
GREY=material('Drain channels',0,'656569')
ASHLAR=material('Fitted sandstone',1,'99876c')
GRANITE=material('Split granite',1,'777570')
SAND=material('Golden tuff',1,'b79670')
BRICK=material('Fired clay',2,'a76241')
SILICA=material('Refractory brick',2,'9b8b76')
SOOT=material('Smoke-darkened brick',2,'684331')
MARBLE=material('Istrian stone',3,'d9ceba')
PALE=material('Pietra serena',3,'bbb29d')
DARK=material('Basalt',3,'63635e')
MORTAR=material('Lime mortar',3,'565452')
BRASS=material('Burnished brass',5,'c79d55')
ZINC=material('Galvanized sheet',5,'b4b1a9')
IRON=material('Forged anchors',5,'454346')
STEEL=material('Brushed aluminium',5,'898b8c')
BRIGHT=material('Stainless',5,'d6d5cf')
WIRE=material('Cable jacket',4,'292b2f')
SEAL=material('Neoprene',4,'191c21')
CREAM=material('Ivory enamel',4,'ede8d5')
ORANGE=material('Safety orange',4,'e0641b')
YELLOW=material('Traffic yellow',4,'f7c74d')
RED=material('Signal vermilion',4,'a92615')
GREEN=material('Emergency green',4,'146147')
RUBY=material('Rosso ferro',4,'81392a')
SILVER=material('Pearl silver',4,'cfd4d3')
PETROL=material('Oxidized bronze',4,'3e6e68')
BLUE=material('Cobalto',4,'30496d')
PAVING=material('Porphyry slabs',6,'817e76')
WALK=material('Service flags',6,'a09889')
TILE=material('Ivory porcelain',7,'e5e3d8')
LIME=material('Champagne glaze',7,'dfdac0')
ICE=material('Glacier glaze',7,'cbd4d3')
GRAY=material('Basalt glaze',7,'535b5c')
CROWN=material('Vault concrete',8,'85817e')
CARBON=material('Soot-stained lining',8,'5b5c5b')
TERRA=material('Raw umber stucco',9,'b3784d')
STUCCO=material('Salt-washed lime',9,'d0c6b0')
PLASTER=material('Lime render',9,'b8afa0')
ROCK=material('Fractured escarpment',10,'736f60')
SHALE=material('Shale and lichens',10,'616151')
GNEISS=material('Fresh rock',10,'8b8477')
LOUVRE=material('Vent louvres',11,'686b6b')
GRATE=material('Storm grates',11,'45484a')
SIGNS=[material('Galleria '+name,12+i,'ffffff') for i,name in enumerate(NAMES)]
EXIT=material('Uscita',22,'ffffff')
SOS=material('SOS',23,'ffffff')
CALL=material('112',24,'ffffff')
ROTOR=material('Axial fan grille',25,'ffffff')
SEAL_S=material('Sera • glazed seal',26,'ffffff')
STRIPES=material('Hazard enamel',27,'ffffff')
LAMPS=[material('Banks • '+name,28,m['hue']) for name,m in zip(NAMES,spans)]
ESCAPE=material('Exit glass',29,'66ffd3')
AMBER=material('Amber marker',29,'ffc35a')
DAY=material('Utility light',29,'ffeec3')
GLOW=material('Red reflector',30,'ff3114')
PEARL=material('Reflective crystal',30,'ffe8b1')
STATUS=material('Terminal LED',31,'8aff68')
BANDS=[material('Galleria '+name+' • route colour',7,color) for name,color in zip(NAMES,(
    '2e797f','a96732','2d5a8b','9e4735','32678d','576c50','27838c','a34426','2e5b91','385076'
))]

def atlas_uv(kind,uv):
    """The browser and Blender address these exact regions and gutters."""
    result=uv.astype('f').copy()
    repeat=kind<12
    result[repeat]=np.mod(result[repeat],1.)
    region=kind.astype(int)
    sign=(kind>=12)&(kind<24)
    region[sign]=12+(region[sign]-12)//4
    result[sign,1]=1.-(5.+(1.-result[sign,1])*114.+(kind[sign]%4)*124.)/N
    quad=(kind>=24)&(kind<28)
    region[quad]=15
    result[quad,0]=(4.+result[quad,0]*240.+(kind[quad]%2)*248.)/N
    result[quad,1]=1.-(4.+(1.-result[quad,1])*240.+((kind[quad]-24)//2)*248.)/N
    result=(result*N+MARGIN)/512
    result[:,0]=(result[:,0]+region%4)/4
    result[:,1]=(result[:,1]+(3-region//4))/4
    result[kind>=28]=.5
    return result

def make_materials():
    image=bpy.data.images.load(str(SURFACE))
    image.name='Gallerie • architectural finishes and enamel signs'
    image.colorspace_settings.name='Non-Color'
    image.pack()
    tree=bpy.data.node_groups.new('Gallerie • architectural relief','ShaderNodeTree')
    for key,kind in [('Colour','NodeSocketColor'),('Cell','NodeSocketVector'),('Depth','NodeSocketFloat')]:
        tree.interface.new_socket(name=key,in_out='INPUT',socket_type=kind)
    for key,kind in [('Colour','NodeSocketColor'),('Surface','NodeSocketVector')]:
        tree.interface.new_socket(name=key,in_out='OUTPUT',socket_type=kind)
    def node(code,x,y,op=None):
        n=tree.nodes.new(code)
        n.location=(x,y)
        if op:n.operation=op
        return n
    link=tree.links.new
    source=node('NodeGroupInput',-963,456)
    uv=node('ShaderNodeUVMap',-1490,52);uv.uv_map='Metres'
    fract=node('ShaderNodeVectorMath',-1280,52,'FRACTION')
    scale=node('ShaderNodeVectorMath',-1080,52,'SCALE')
    scale.inputs[3].default_value=N/2048.
    adjust=node('ShaderNodeVectorMath',-875,56,'ADD')
    sample=node('ShaderNodeTexImage',-672,52);sample.image=image
    split=node('ShaderNodeSeparateColor',-355,48)
    ao=node('ShaderNodeAttribute',-358,405);ao.attribute_name='Shelter'
    grain=node('ShaderNodeMath',-96,122,'MULTIPLY_ADD')
    grain.inputs[1].default_value=1.51
    grain.inputs[2].default_value=.245
    multiply=node('ShaderNodeMath',114,232,'MULTIPLY')
    tint=node('ShaderNodeVectorMath',337,292,'SCALE')
    relief=node('ShaderNodeBump',93,-81)
    relief.inputs['Strength'].default_value=.762
    output=node('NodeGroupOutput',587,182)
    link(uv.outputs[0],fract.inputs[0]);link(fract.outputs[0],scale.inputs[0])
    link(scale.outputs[0],adjust.inputs[0]);link(source.outputs['Cell'],adjust.inputs[1])
    link(adjust.outputs[0],sample.inputs['Vector']);link(sample.outputs['Color'],split.inputs[0])
    link(split.outputs[0],grain.inputs[0]);link(grain.outputs[0],multiply.inputs[0])
    link(ao.outputs['Fac'],multiply.inputs[1]);link(multiply.outputs[0],tint.inputs[3])
    link(source.outputs['Colour'],tint.inputs[0]);link(tint.outputs[0],output.inputs['Colour'])
    link(source.outputs['Depth'],relief.inputs['Distance']);link(split.outputs[1],relief.inputs['Height'])
    link(relief.outputs[0],output.inputs['Surface'])
    for key,name in NOMINAL.items():
        kind,*values=key
        rgb=tuple((v/255.)**2.2 for v in values)+(1.,)
        m=MATERIALS[key]=bpy.data.materials.new(name)
        m.diffuse_color=rgb
        m.metallic=.63 if kind in (4,5,11) else .0
        m.roughness=.341 if kind in (4,5,7) else .722
        if not m.node_tree:m.use_nodes=True
        nodes=m.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=rgb
        bs.inputs['Metallic'].default_value=m.metallic
        bs.inputs['Roughness'].default_value=m.roughness
        link=m.node_tree.links.new
        if kind<12:
            group=nodes.new('ShaderNodeGroup');group.node_tree=tree
            group.location=(-465,263);group.width=284
            group.inputs['Colour'].default_value=rgb
            group.inputs['Cell'].default_value=((kind%4)*.25+8/2048,(3-kind//4)*.25+8/2048,0.)
            group.inputs['Depth'].default_value=.024 if kind in (1,2,10) else .0017 if kind in (4,5,7) else .009
            link(group.outputs['Colour'],bs.inputs['Base Color'])
            link(group.outputs['Surface'],bs.inputs['Normal'])
        elif kind<28:
            uv=nodes.new('ShaderNodeUVMap');uv.uv_map='Surface';uv.location=(-795,251)
            plate=nodes.new('ShaderNodeTexImage');plate.image=image;plate.location=(-543,246)
            gamma=nodes.new('ShaderNodeGamma');gamma.inputs['Gamma'].default_value=2.2;gamma.location=(-209,217)
            link(uv.outputs[0],plate.inputs['Vector']);link(plate.outputs['Color'],gamma.inputs['Color'])
            link(gamma.outputs['Color'],bs.inputs['Base Color'])
            if kind in (22,23):
                link(gamma.outputs['Color'],bs.inputs['Emission Color'])
                bs.inputs['Emission Strength'].default_value=1.1
        else:
            bs.inputs['Emission Color'].default_value=rgb
            bs.inputs['Emission Strength'].default_value=5.1 if kind==28 else .88


UP=Vector((0.,0.,1.))
ACROSS=Vector((1.,0.,0.))
ALONG=Vector((0.,1.,0.))
UNIT=1024
UV_UNIT=1536
# Each asset is shaped in survey coordinates (metres across, metres into
# the bore, metres above the banked deck). This lets the expansion joints,
# service paths and both lighting trays turn with the road to the millimetre.
def arc(i,n):
    return cos(i*tau/n),sin(i*tau/n)

def warped(points,rows):
    x,t,h=np.asarray(points,'d').T
    t=t+16
    i=t.astype(int)
    row=rows[i]+(rows[i+1]-rows[i])*(t-i)[:,None]
    X,Y,Z,A,B=row.T
    return np.column_stack((X+x*np.cos(A),Y-x*np.sin(A),Z+h+x*B))

def delta(values):
    out=values.copy()
    out[1:]=np.diff(values,axis=0)
    return out

class Bore:
    def __init__(self,index,output):
        self.index=index
        self.title=NAMES[index]
        span=spans[index]
        self.a,self.b=span['a'],span['b']
        self.length=self.b-self.a
        self.rows=np.asarray(span['survey'],'d')
        self.terrain=np.asarray(span['terrain'],'d')
        self.mid=self.rows[self.length//2+16,:3]
        self.lamp=LAMPS[index]
        self.band=BANDS[index]
        self.style=profiles[index]
        self.group=bpy.data.collections.new(f'{index+1:02d} • {self.title} — {self.length} m')
        bpy.context.scene.collection.children.link(self.group)
        self.display=Vector(((index%5-2)*206,(.5-index//5)*480,0))
        self.objects=0
        self.parts=[]
        self.output=output
        self.count=0
        self.xyz=[]
        self.surface=[]
        self.faces=[]
        self.interp=[]
        self.raw=[]
        self.occlusion=[]
        self.role=None
        self.outside=False
        self.lights=[]
        self.rng=np.random.default_rng(95461+index)
        self.recesses=[]
    def section(self,role,outside=False):
        if self.faces:self.flush()
        self.role=role
        self.outside=outside
    def face(self,m,points,ao=1.,uv=None,detail=0,rounded=False):
        # detail 0 remains in the silhouette, 1 reaches the middle distance,
        # 2 is reserved for fastening plates, porcelain chips and corner trim.
        pts=tuple(points)
        if len(pts)<3:raise ValueError('face needs three corners')
        n=len(self.xyz)
        self.xyz.extend(pts)
        self.faces.append(range(n,n+len(pts)))
        self.surface.append((m,detail))
        self.interp.append(rounded)
        if uv is not None:
            assert len(uv)==len(pts)
            self.raw.append((n,uv))
        if isinstance(ao,(tuple,list,np.ndarray)):
            assert len(ao)==len(pts)
            self.occlusion.extend(ao)
        else:self.occlusion.extend([ao]*len(pts))
    def connect(self,start,end,m,ao=1.,detail=0,closed=True,rounded=False):
        n=len(start)
        assert n==len(end)
        for k in range(n if closed else n-1):
            j=(k+1)%n
            col=m[k] if isinstance(m,list) else m
            if col is None:continue
            occ=(ao[k],ao[j],ao[j],ao[k]) if isinstance(ao,(tuple,list)) else ao
            self.face(col,(start[k],start[j],end[j],end[k]),occ,detail=detail,rounded=rounded)
    def prism(self,points,offset,m,ao=1.,detail=0,front=True,back=True,mirror_seam=False):
        base=[Vector(p) for p in points]
        top=[p+Vector(offset) for p in base]
        edge=[None if a.x==b.x==0. else m for a,b in zip(base,base[1:]+base[:1])] if mirror_seam else m
        self.connect(base,top,edge,ao,detail)
        if front:self.face(m,base[::-1],ao,detail=detail)
        if back:self.face(m,top,ao,detail=detail)
    def box(self,x,t,h,w,d,z,m,ao=1.,detail=0,omit=''):
        # omit is an explicit face mask for grounded and flush-mounted parts:
        # l/r lateral, f/b along the road, d/u down and up.
        i,j=x-w*.5,x+w*.5
        a,b=t-d*.5,t+d*.5
        y,v=h-z*.5,h+z*.5
        p=((i,a,y),(j,a,y),(j,b,y),(i,b,y))
        q=((i,a,v),(j,a,v),(j,b,v),(i,b,v))
        if 'd' not in omit:self.face(m,p[::-1],ao,detail=detail)
        if 'u' not in omit:self.face(m,q,ao,detail=detail)
        for k,f in enumerate('frbl'):
            if f in omit:continue
            o=(k+1)%4
            self.face(m,(p[k],p[o],q[o],q[k]),ao,detail=detail)
    def panel(self,centre,horizontal,w,h,m,vertical=UP,ao=1.,detail=0):
        c=Vector(centre)
        x=Vector(horizontal)*(.5*w);y=Vector(vertical)*(.5*h)
        self.face(m,(c-x-y,c+x-y,c+x+y,c-x+y),ao,((0.,0.),(1.,0.),(1.,1.),(0.,1.)),detail)
    def lengthwise(self,start,end,profile,m,ao=1.,detail=0,closed=False):
        self.connect([(x,start,h) for x,h in profile],[(x,end,h) for x,h in profile],m,ao,detail,closed)
    def beam(self,p,q,width,height,m,ao=1.,detail=0,cap=True):
        base=Vector(p)
        d=Vector(q)-base
        x=d.cross(UP)
        if x.length_squared<1e-8:x=d.cross(ACROSS)
        x.normalize()
        y=d.normalized().cross(x)*(.5*height)
        x*=.5*width
        self.prism((base-x-y,base+x-y,base+x+y,base-x+y),d,m,ao,detail,cap,cap)
    def round_rod(self,p,q,r,m,n=6,detail=1,caps=False,ao=1.):
        a,b=Vector(p),Vector(q)
        d=(b-a).normalized()
        x=d.cross(UP)
        if x.length_squared<.01:x=d.cross(ACROSS)
        x.normalize()
        y=d.cross(x)
        vectors=[(x*cos(tau*i/n)+y*sin(tau*i/n))*r for i in range(n)]
        first=[a+point for point in vectors]
        last=[b+point for point in vectors]
        self.connect(first,last,m,ao,detail,rounded=True)
        if caps:
            self.face(m,first[::-1],ao,detail=detail)
            self.face(m,last,ao,detail=detail)
    def disc(self,x,t,z,r,m,n=20,facing=1,detail=1):
        outline=[arc(k,n) for k in range(n)]
        self.face(m,[(x+dx*r*facing,t,z+dy*r) for dx,dy in outline],
                  1.,[(.5+dx*.5,.5+dy*.5) for dx,dy in outline],detail)
    def shell(self,x,z,segments,n=20,detail=1):
        # Lathe around the centreline. Each section is t, radius, finish, AO.
        last=None
        for t,r,m,ao in segments:
            ring=[(x+r*cos(k*tau/n),t,z+r*sin(k*tau/n)) for k in range(n)]
            if last:self.connect(last,ring,m,ao,detail,rounded=True)
            last=ring
    def flush(self):
        if not self.faces:return
        label=f'{self.index+1:02d} • {self.role}'
        mesh=bpy.data.meshes.new(label)
        # Quantize the survey only once, then weld all shared profile rings.
        raw=(np.rint(np.asarray(self.xyz,'d')*UNIT)).astype('<i4')
        unique,remap=np.unique(raw,axis=0,return_inverse=True)
        remap=remap.reshape(-1)
        faces=[remap[f.start:f.stop].tolist() for f in self.faces]
        local=warped(unique/UNIT,self.rows)-self.mid
        mesh.from_pydata(local.tolist(),[],faces)
        assert not mesh.validate(verbose=True,clean_customdata=False),label
        obj=bpy.data.objects.new(label,mesh)
        self.group.objects.link(obj)
        self.objects+=1
        obj.location=self.display
        obj['road_start_m']=self.a;obj['road_end_m']=self.b
        obj['survey_origin_m']=tuple(self.mid)
        obj['service']=self.role
        mv,mp=len(mesh.loops),len(mesh.polygons)
        resources={m:i for i,m in enumerate(dict.fromkeys(m for m,_ in self.surface))}
        for mat in resources:mesh.materials.append(MATERIALS[mat])
        mesh.polygons.foreach_set('material_index',np.fromiter((resources[m] for m,_ in self.surface),np.int32,count=mp))
        mesh.polygons.foreach_set('use_smooth',np.asarray(self.interp,np.bool_))
        mesh.update()
        mesh.calc_loop_triangles()
        mt=len(mesh.loop_triangles)
        indices=np.empty(mt*3,np.int32)
        mesh.loop_triangles.foreach_get('loops',indices)
        loops=np.empty(mv,np.int32)
        mesh.loops.foreach_get('vertex_index',loops)
        assert np.array_equal(loops,remap),label
        lengths=np.fromiter((len(f) for f in self.faces),np.int32,count=mp)
        normal=np.empty(mv*3,np.float32)
        mesh.corner_normals.foreach_get('vector',normal)
        normal=normal.reshape(-1,3)
        rgba=np.repeat(np.asarray([m for m,_ in self.surface],np.uint8),lengths,axis=0)
        kind=rgba[:,0]
        # Metric projections are chosen on the unrolled bore, so a course of
        # wall tile stays horizontal as the road and lamp trays climb together.
        xyz=raw.astype('f')/UNIT
        corners=xyz[np.cumsum(lengths)-lengths]
        c1=xyz[np.cumsum(lengths)-lengths+1]
        c2=xyz[np.cumsum(lengths)-1]
        plane=np.argmax(np.abs(np.cross(c1-corners,c2-corners)),axis=1)
        plane=np.repeat(plane,lengths)
        x,t,h=xyz.T
        uv=np.column_stack((np.where(plane==0,t,x),np.where(plane==2,t,h)))/REPEAT[kind,None]
        uv[kind>=12]=.5
        for offset,coords in self.raw:
            uv[offset:offset+len(coords)]=coords
        shade=np.asarray(self.occlusion,np.float32)
        attr=mesh.attributes.new('Shelter','FLOAT','CORNER')
        attr.data.foreach_set('value',shade)
        mesh.uv_layers.new(name='Metres').data.foreach_set('uv',np.ascontiguousarray(uv.ravel()))
        atlas=atlas_uv(kind,uv)
        mesh.uv_layers.new(name='Surface').data.foreach_set('uv',np.ascontiguousarray(atlas.ravel()))
        mesh.uv_layers.active_index=1
        mesh.update()
        if self.role=='Survey surface':
            obj.hide_render=True
            obj['guide_only']=True
        else:
            assert np.isfinite(normal).all() and np.all(np.sum(normal*normal,axis=1)>.91),label
            # Keep the original metric UVs in Blender. For the game, shift
            # each polygon by a whole number of repeats to fit in two shorts.
            shift=np.floor(uv[np.cumsum(lengths)-lengths])
            uv-=np.repeat(shift,lengths,axis=0)*(kind<12)[:,None]
            coords=np.rint(uv*UV_UNIT)
            assert np.abs(coords).max()<32768,label
            directions=np.empty((mv,4),np.int8)
            directions[:,:3]=np.rint(normal[:,[0,2,1]]*127).astype(np.int8)
            directions[:,2]*=-1
            directions[:,3]=kind+(32 if self.outside else 0)
            tint=np.empty((mv,4),np.uint8)
            tint[:,:3]=rgba[:,1:]
            tint[:,3]=np.rint(np.clip(shade,0.,1.)*255.).astype('u1')
            poly=np.empty(mt,np.int32)
            mesh.loop_triangles.foreach_get('polygon_index',poly)
            levels=np.asarray([tier for _,tier in self.surface],np.uint8)
            self.parts.append((raw,directions,tint,coords.astype('<i2'),indices.reshape(-1,3),levels[poly]))
            self.count+=mt
        self.faces.clear();self.xyz.clear();self.surface.clear();self.interp.clear()
        self.raw.clear();self.occlusion.clear()


    def add_lights(self):
        # Real luminous area sources for lighting edits in the Blender file.
        # The game folds the same pairs into the bore's single opaque shader.
        light=bpy.data.lights.new(self.title+' • opal diffuser','AREA')
        light.shape='RECTANGLE';light.size=.284;light.size_y=2.26
        light.energy=184.
        light.color=tuple(v**1.8 for v in spans[self.index]['hue'])
        for x,t,h in self.lights:
            samples=warped([(x,t,h-.026),(x+1,t,h-.026),(x,t+.2,h-.026)],self.rows)-self.mid
            centre=Vector(samples[0])
            axis=(Vector(samples[1])-centre).normalized()
            ahead=(Vector(samples[2])-centre).normalized()
            normal=axis.cross(ahead).normalized()
            basis=Matrix((axis,normal.cross(axis),normal)).transposed()
            obj=bpy.data.objects.new(f'Light {self.a+t:05.0f} {"R" if x>0 else "L"}',light)
            self.group.objects.link(obj)
            obj.location=self.display+centre
            obj.rotation_euler=basis.to_euler()
            obj.hide_select=True
            obj.hide_set(True)
            obj['fixture_m']=self.a+t
    def pack(self):
        self.flush()
        self.add_lights()
        # A section is rendered by one draw. Lighting, safety furniture and
        # cladding are all part of the same stream. Detail levels are prefixes.
        p,n,c,uv=[np.concatenate(values) for values in list(zip(*self.parts))[:4]]
        indices=[];offset=0
        for xyz,_,_,_,tri,_ in self.parts:
            indices.append(tri+offset)
            offset+=len(xyz)
        indices=np.concatenate(indices)
        levels=np.concatenate([part[5] for part in self.parts])
        order=np.argsort(np.mean(p[:,1][indices],axis=1),kind='stable')
        vertex_count=0
        for block in np.array_split(order,ceil(len(indices)/9940)):
            local=np.sort(block)
            tiers=levels[local]
            low=int((tiers==0).sum())*3
            medium=int((tiers<=1).sum())*3
            pick=indices[local[np.argsort(tiers,kind='stable')]].ravel()
            vertices,redirect=np.unique(pick,return_inverse=True)
            # Corners with identical normals, survey, material and UV share
            # one GPU vertex. Hard edges retain separate corner attributes.
            keys=np.column_stack((p[vertices],n[vertices].view('<i4'),c[vertices].view('<i4'),uv[vertices].view('<i4')))
            _,first,mapping=np.unique(keys,axis=0,return_index=True,return_inverse=True)
            order_v=np.argsort(first)
            ids=vertices[first[order_v]]
            remap=np.argsort(order_v)[mapping.reshape(-1)[redirect.reshape(-1)]]
            palette,first,slots=np.unique(p[ids],axis=0,return_index=True,return_inverse=True)
            order_p=np.argsort(first)
            coords=palette[order_p]
            slot_ids=np.argsort(order_p)[slots.reshape(-1)]
            size=len(ids)
            assert size<65536 and len(coords)<65536
            buf=np.ascontiguousarray(delta(coords).astype('<i4')).view('u1').T
            parts=[
                struct.pack('<HHIIHHHH',self.a,self.b,size,len(remap),len(coords),low,medium,0),
                buf.tobytes(),n[ids].tobytes(),c[ids].tobytes(),uv[ids].tobytes(),
                delta(slot_ids).astype('<u2').tobytes(),delta(remap).astype('<u2').tobytes()
            ]
            if (size+len(remap))%2:parts.append(b'\0\0')
            self.output.append(b''.join(parts))
            vertex_count+=size
        print(f'{self.title:22} {self.count:6} tris {vertex_count:7} vertices  {len(self.lights):3} lights   {time.perf_counter()-MARK:4.1f}s',flush=True)
        self.parts.clear()


WIDTH=5.52
SPRING=2.92
NARCS=24
# Portal style, rise, face stone, trim, ceiling finish, wall facing, rib,
# main course elevation. Historic drives have a steeper vaulted profile.
profiles=[
    ('riva',4.68,ASHLAR,MARBLE,CROWN,TILE,PALE,1.12),
    ('bosco',4.93,ASHLAR,BRICK,SOOT,STUCCO,BRICK,1.02),
    ('valle',4.45,FORM,WHITE,CARBON,ICE,ZINC,1.32),
    ('luca',4.99,TERRA,MARBLE,SILICA,LIME,PALE,1.18),
    ('roccia',4.76,CEMENT,WHITE,CROWN,ICE,STEEL,1.05),
    ('rocca',4.91,GRANITE,PALE,CROWN,PLASTER,GRANITE,1.25),
    ('aquile',4.87,FORM,WHITE,CARBON,TILE,SILVER,1.15),
    ('ferro',4.59,ASHLAR,RUBY,CROWN,STUCCO,RUBY,1.08),
    ('faro',4.79,SAND,MARBLE,BRICK,LIME,PALE,1.26),
    ('stella',4.51,WHITE,BRASS,CARBON,TILE,SILVER,1.22)
]
def arc_point(c,angle,extra=.0):
    return (WIDTH+extra)*sin(angle),SPRING+(c.style[1]+extra)*cos(angle)
def vault(c,t,extra=.0,n=NARCS):
    return [(x,t,z) for x,z in (arc_point(c,pi*(k/n-.5),extra) for k in range(n+1))]
def ceiling(c,x):
    return SPRING+c.style[1]*sqrt(1.-(x/WIDTH)**2)

def lay_bore(c):
    style,_,_,trim,roof,wall,rib,stripe=c.style
    c.section('Vault • surveyed intrados')
    # A continuous smooth barrel with explicit arclength coordinates.
    # Joining the spring to the walls every two metres prevents sky slits.
    last=vault(c,0)
    acc=[.0]
    for a,b in zip(last,last[1:]):acc.append(acc[-1]+sqrt((a[0]-b[0])**2+(a[2]-b[2])**2))
    tile=REPEAT[roof[0]]
    ao=[.69+.302*sin(pi*k/NARCS)**.54 for k in range(NARCS+1)]
    for t in range(2,c.length+1,2):
        section=vault(c,t)
        for k in range(NARCS):
            uv=(((t-2)/tile,acc[k]/tile),(t/tile,acc[k]/tile),(t/tile,acc[k+1]/tile),((t-2)/tile,acc[k+1]/tile))
            c.face(roof,(last[k],section[k],section[k+1],last[k+1]),
                   (ao[k],ao[k],ao[k+1],ao[k+1]),uv,rounded=True)
        last=section
    c.section('Service walks • curbstones and drains')
    for s in (-1,1):
        previous=None
        for t in range(-4,c.length+5,2):
            # Match the nose of the existing kerb, then lift the service
            # path to its drainage lip just clear of passing tyres.
            q=min(1.,.25*min(t+4,c.length+4-t))
            outer=.124 if s>0 else .023
            h=.257*q+outer*(1.-q)
            side=[(4.35,-.087),(4.35,h-(.019+q*.018)),(4.394,h),(4.637,h+.006),
                  (5.446,h+.013),(5.548,h+.026)]
            points=[(x*s,t,y) for x,y in side]
            if previous:
                c.connect(previous,points,[CEMENT,PALE,FORM,WALK,GREY],
                          (.53,.926,1.,.984,.752,.481),closed=False)
            if t in (-4,c.length+4):
                c.face(CEMENT,points+[(5.548*s,t,-.2)],.83)
            previous=points
        if s>0:
            # The outgoing hard shoulder resumes one road segment after
            # the end of the apron. Hide this stitch in the embankment.
            c.lengthwise(c.length+4,c.length+6,[(4.35,-.061),(4.35,.105),(4.616,.124),(4.625,-.05)],[FORM,FORM,CEMENT],.9)
        for t in range(5,c.length-2,12):
            c.panel((4.91*s,t,.277),ACROSS,.463,.651,GRATE,ALONG,ao=.77,detail=1)
            for x in (-.242,.242):
                c.panel((4.91*s+x,t,.279),ACROSS,.022,.682,STEEL,ALONG,detail=2)
            for a in (-.334,.334):
                c.panel((4.91*s,t+a,.28),ACROSS,.502,.021,STEEL,ALONG,detail=2)
    c.section('Wall courses • ceramic route bands')
    bays=max(1,round(c.length/82))
    for j in range(bays):
        centre=8*int((j+.5)*c.length/bays/8+.5)
        c.recesses.extend(((centre-8,1),(centre+8,-1)))
    accent=.239 if style in ('valle','aquile','stella','faro') else .154
    for s in (-1,1):
        x=s*WIDTH
        tiles=wall[0]==7
        basal=GRAY if tiles else DARK
        # The secondary stripe is part of the lining, flush on both sides.
        # This keeps its edges stable under steep grazing views in bends.
        course=[(x,.232),(x,.548),(x,stripe),(x,stripe+accent),(x,stripe+accent+.078),
                (x,stripe+accent+.134),(x,2.718),(x,SPRING)]
        for t in range(0,c.length,2):
            if any(abs(t+1-d)<2 and k==s for d,k in c.recesses):continue
            u,v=(t,t+2) if s>0 else (t+2,t)
            c.lengthwise(u,v,course,[basal,wall,c.band,wall,c.band if tiles else BRASS,wall,PLASTER if tiles else CEMENT],
                         (.467,.91,.974,.998,.973,.983,.82,.59))
    c.section('Arch ribs • waterstops')
    spacing=12 if style in ('ferro','stella') else 16
    for t in range(8,c.length-3,spacing):
        if any(abs(t-d)<3 for d,_ in c.recesses):continue
        metal=rib[0] in (4,5)
        w=.147 if metal else .224
        h=.151 if metal else .095
        count=18 if metal else NARCS
        # The shoulder ribs meet a slightly proud foot that shields their
        # bearings. A recessed web and a lighter lower flange catch the wash.
        outer=vault(c,t-w,.025,count)
        inner=vault(c,t-w,-h,count)
        rear=vault(c,t+w,-h,count)
        c.connect(outer,inner,rib,.772,1,closed=False)
        c.connect(inner,rear,rib,1.,1,closed=False,rounded=True)
        c.connect(rear,vault(c,t+w,.025,count),rib,.687,1,closed=False)
        for s in (-1,1):
            c.box((WIDTH-h*.473)*s,t,2.818,h*1.52,w*2.56,.238,rib,.758,1)
            if metal:
                c.box((WIDTH-h*.82)*s,t,2.681,h*1.17,w*2.83,.061,STEEL,.83,2)
                for f in (-1,1):
                    q=(WIDTH-h*1.284)*s
                    c.round_rod((q,t+w*f,2.81),(q-.041*s,t+w*f,2.81),.026,BRIGHT,6,2,True)
            else:
                c.box((WIDTH-.049)*s,t,2.655,.178,w*2.81,.092,trim,.939,2)



def tray_lighting(c):
    c.section('Electrical trays • suspended opal fittings')
    for s in (-1,1):
        x=s*2.42
        # The aluminium spine is continuous. Both banks stay on the same
        # eight-metre phase shared by the road reflection and car paint.
        trunk=[(x-.104,6.657),(x-.104,6.526),(x+.104,6.526),(x+.104,6.657)]
        for t in range(0,c.length,4):
            c.lengthwise(t,t+4,trunk,[IRON,STEEL,IRON],.89,1)
        for t in range(4,c.length,8):
            c.lights.append((x,t,6.28))
            # The lit sidewalls retain a bright end at long grazing angles.
            # The rectangular diffuser is unbroken along the direction of travel.
            def lip(w,l,z):
                return [(x+dx*w,t+dt*l,z) for dx,dt in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            bottom=lip(.142,1.13,6.28)
            glass=lip(.164,1.145,6.347)
            bezel=lip(.216,1.199,6.364)
            main=lip(.179,1.163,6.539)
            c.panel((x,t,6.28),ACROSS,.284,2.26,c.lamp,ALONG)
            c.connect(bottom,glass,c.lamp,.845)
            c.connect(glass,bezel,SEAL,.67,1)
            c.connect(bezel,main,STEEL,.847,1)
            for k in (-1,1):
                at=t+k*.817
                # Suspended hangers with locking collars on both ends.
                height=ceiling(c,x)+.019
                c.round_rod((x,at,6.57),(x,at,height),.038,STEEL,5,1)
                c.box(x,at,6.589,.249,.127,.152,IRON,.78,2,'du')
                c.box(x,at,height-.08,.222,.179,.251,STEEL,.79,2,'u')
                c.box(x,at,6.373,.456,.039,.037,BRIGHT,.948,2,'u')
    c.section('Service conduits • directional delineators')
    for s in (-1,1):
        # Paired trunking follows the spring, with bare fasteners and dark
        # neoprene cuffs against the ceramic wall.
        x=5.294*s
        for t in range(0,c.length,4):
            c.lengthwise(t,t+4,[(x+.19*s,2.795),(x,2.795),(x,2.68),(x+.194*s,2.68)],
                          [IRON,STEEL,WIRE],.781,1)
            c.lengthwise(t,t+4,[(5.456*s,2.598),(5.382*s,2.621),(5.421*s,2.671)],
                          IRON,.857,2)
        for t in range(2,c.length,8):
            c.box(5.394*s,t,2.72,.294,.096,.289,IRON,.797,2)
            c.box(5.219*s,t,2.718,.056,.112,.156,ZINC,.876,2,'du')
            if any(abs(t-d)<2.79 and k==s for d,k in c.recesses):continue
            # A red reflector faces approaching traffic on the right, a
            # pale one on the left. The reverse side swaps the glass.
            c.box(5.426*s,t,.853,.227,.098,.207,IRON,.756,1,'r' if s>0 else 'l')
            c.box(5.405*s,t,.846,.193,.111,.169,STEEL,.901,1,'du')
            for k in (-1,1):
                m=GLOW if k*s<0 else PEARL
                c.panel((5.397*s,t+k*.06,.851),ACROSS,.134,.121,m)
            c.box(4.516*s,t,.288,.14,.164,.058,IRON,.738,2,'d')
            c.panel((4.516*s,t,.321),ACROSS,.091,.099,AMBER,ALONG,ao=.873,detail=1)
            for k in (-1,1):
                c.panel((4.516*s,t+k*.085,.298),ACROSS,.096,.038,AMBER,detail=2)

def axial_fans(c):
    c.section('Ventilation • axial fan pairs')
    count=max(1,int(c.length/102+.49))
    for j in range(count):
        t=int((j+.5)*c.length/(8*count)+.5)*8
        if t<15 or t>c.length-15:continue
        for side in (-1,1):
            x=.836*side
            z=6.492
            drum=RUBY if c.index==7 else ZINC
            c.shell(x,z,[(t-1.478,.463,drum,.83),(t+1.478,.463,drum,.948)],14,0)
            for end in (-1,1):
                def u(d):return t+end*d
                c.shell(x,z,[(u(1.379),.466,IRON,.841),(u(1.472),.481,IRON,.792),
                    (u(1.543),.511,STEEL,.923),(u(1.582),.496,BRIGHT,1.),
                    (u(1.581),.402,ZINC,.912),(u(1.319),.367,IRON,.576)],14,1)
                c.disc(x,u(1.344),z,.379,ROTOR,14,-end,0)
                c.shell(x,z,[(u(.907),.468,IRON,.72),(u(.987),.468,IRON,.691)],14,2)
                top=ceiling(c,x)
                c.box(x,u(.944),(z+.417+top)*.5,.161,.132,top-z-.36,STEEL,.687,1,'du')
                c.box(x,u(.944),z+.462,.327,.218,.088,IRON,.823,2)
                c.box(x,u(.944),top-.073,.51,.23,.197,IRON,.679,2,'u')
            c.box(x,t-.817,z-.515,.57,.292,.169,IRON,.741,1,'u')
            c.panel((x,t-.967,z-.518),ACROSS,.43,.089,YELLOW,detail=1)

def foreshortened_sign(c,x,t,z,sign,direction,reverse_arrow=False):
    # The text is readable from either direction. A split UV island allows
    # only the action arrow to reverse when looking back at a right-hand exit.
    w=1.008;h=.243
    for a,b in ([(0.,.713),(.713,1.)] if reverse_arrow else [(0.,1.)]):
        lo=x+w*(a-.5)*direction;hi=x+w*(b-.5)*direction
        v0=z-.5*h;v1=z+.5*h
        u,v=(b,a) if reverse_arrow and a>0 else (a,b)
        c.face(sign,[(lo,t,v0),(hi,t,v0),(hi,t,v1),(lo,t,v1)],1.,[(u,0.),(v,0.),(v,1.),(u,1.)])

def alcoves(c):
    c.section('Emergency recesses • doors, cabinets and signs')
    for t,s in c.recesses:
        right=s>0
        frame=GREEN if right else ORANGE
        pigment=ESCAPE if right else AMBER
        sign=EXIT if right else SOS
        inner=6.119*s
        front=5.52*s
        def lateral(x,y,z,w,h,m,ao=1.,detail=0):
            c.panel((x*s,y,z),-ALONG*s,w,h,m,ao=ao,detail=detail)
        def bound(x,y,h,w,length,z,m,ao=1.,detail=0):
            c.box(x*s,y,h,w,length,z,m,ao,detail,'r' if right else 'l')
        # Real opening in the lining, with a folded return on all four sides.
        lower=.278; upper=SPRING
        for station in (t-2,t+2):
            c.face(TILE,[(front,station,lower),(inner,station,lower),(inner,station,upper),(front,station,upper)],
                   (.892,.575,.541,.832))
        c.face(PAVING,[(front,t-2,lower),(inner,t-2,lower),(inner,t+2,lower),(front,t+2,lower)],
               (.78,.41,.41,.78))
        c.face(CEMENT,[(front,t-2,upper),(inner,t-2,upper),(inner,t+2,upper),(front,t+2,upper)],.623)
        for k in (-1,1):
            # Two pieces keep the back of the recess on the same survey
            # datum as the two-metre path strips.
            y=t+k*2
            c.face(TILE,[(inner,t,lower),(inner,y,lower),(inner,y,upper),(inner,t,upper)],.752)
            bound(5.508,y,1.453,.118,.24,2.381,frame,.974)
            bound(5.435,y,1.405,.074,.112,2.197,STEEL,.731,1)
            bound(5.408,y,1.552,.041,.046,1.851,pigment,.65,1)
            bound(5.469,y, .372,.234,.358,.204,IRON,.918,1)
        bound(5.484,t,2.52,.144,4.211,.215,frame,.881)
        bound(5.673,t,2.651,.436,3.892,.178,IRON,.671,1)
        bound(5.652,t,2.546,.266,2.271,.051,DAY,.91,1)
        # Cantilevered enamel box visible down the bore, away from the lane.
        q=t-1.751
        bound(4.962,q,2.377,.997,.133,.323,SEAL,.924)
        foreshortened_sign(c,4.962*s,q-.071,2.377,sign,1)
        foreshortened_sign(c,4.962*s,q+.071,2.377,sign,-1,right)
        bound(5.223,q,2.604,.117,.086,.165,STEEL,.871,1)
        # A recessed fire door on the escape side and a service shutter on
        # the opposite side. Both have a rubber stop, hinges and door closer.
        p=t-.443*s
        bound(6.068,p,1.36,.117,1.883,2.167,SEAL,.87)
        bound(5.995,p,1.361,.088,1.736,2.142,STEEL,.864,1)
        bound(5.953,p,1.336,.073,1.589,2.022,frame if right else IRON,.95)
        bound(5.909,p,.449,.047,1.568,.21,ZINC,.905,1)
        for k in (-1,1):
            bound(5.886,p+k*.649,1.207,.128,.097,.152,IRON,.857,2)
            for z in (.563,2.08):
                c.round_rod((5.922*s,p+k*.831,z-.116),(5.922*s,p+k*.831,z+.116),.046,BRIGHT,7,2,True)
        bound(5.814,p,1.214,.064,1.351,.09,BRIGHT,.939,1)
        bound(5.834,p+.264,2.204,.162,.489,.137,ZINC,.852,2)
        lateral(5.909,p,1.849,1.149,.287,EXIT if right else LOUVRE)
        # The control and call box has a vent, intercom grille, release
        # handle and illuminated status pilot. Its label faces the walkway.
        p=t+1.023*s
        bound(5.974,p,1.246,.317,.864,1.612,RED if not right else STEEL,.934)
        bound(5.792,p,1.23,.078,.791,1.514,SEAL,.942,1)
        bound(5.731,p,1.268,.079,.724,1.366,ORANGE,.906)
        lateral(5.679,p,1.616,.5,.5,CALL)
        lateral(5.681,p,.865,.5,.282,LOUVRE,.763,1)
        bound(5.625,p-.21*s,1.177,.098,.24,.164,IRON,.922,2)
        bound(5.559,p-.21*s,1.177,.088,.178,.13,RED,.975,2)
        lateral(5.683,p+.194*s,1.214,.083,.073,STATUS,1.,1)
        bound(5.732,p+.112*s,.536,.076,.541,.026,BRIGHT,.982,2)


def service_furniture(c):
    c.section('Inspection panels • conduits and curve markers')
    # The outer wall of tighter bends gets a short sequence of small
    # reflective chevrons. The geometry is angled into the sightline.
    for t in range(16,c.length-10,14):
        turn=(c.rows[t+21,3]-c.rows[t+11,3])*.1
        if abs(turn)<.00754:continue
        s=-1 if turn>0. else 1
        if any(abs(t-d)<5 and s==k for d,k in c.recesses):continue
        centre=Vector((s*5.122,t,1.959))
        axis=Vector((.878,.48*s,0.))
        normal=Vector((.48*s,-.878,0.))
        for z in (1.796,2.139):
            c.beam((s*5.546,t+.316,z),(s*5.101,t+.064,z),.052,.046,ZINC,.834,1)
        outline=[centre+u*axis+v*UP for u,v in ((-.274,-.32),(.274,-.32),(.274,.32),(-.274,.32))]
        c.prism(outline,normal*-.043,STEEL,.902,1)
        c.panel(centre+normal*.009,axis,.522,.619,SEAL,detail=1)
        arrow=[(-.166,-.265),(.003,-.265),(.184,0.),(.003,.265),(-.166,.265),(.015,0.)]
        c.face(AMBER,[centre+normal*.025-u*s*axis+v*UP for u,v in arrow],.971,detail=1)
    # Alternating fresh-air intakes and inspection cabinets. Each unit is
    # built into the lining with a header, jambs and a return at the sill.
    for j,t in enumerate(range(12,c.length-10,24)):
        s=1 if (j+c.index)%2 else -1
        if any(abs(t-d)<5 and k==s for d,k in c.recesses):continue
        if abs((c.rows[t+21,3]-c.rows[t+11,3])*.1)>.00714:continue
        mask='r' if s>0 else 'l'
        if j%3!=1:
            c.box(5.483*s,t,2.119,.136,1.731,.562,IRON,.882,1,mask)
            c.panel((5.403*s,t,2.119),-s*ALONG,1.606,.477,LOUVRE,ao=.836,detail=1)
            for k in (-1,1):
                c.box(5.389*s,t,2.119+k*.265,.153,1.801,.049,STEEL,.915,2,mask)
                c.box(5.379*s,t+k*.826,2.119,.077,.055,.486,ZINC,.891,2,mask)
            c.box(5.391*s,t,2.119,.054,.047,.46,STEEL,.816,2,mask)
        else:
            c.box(5.437*s,t,1.984,.197,.789,.803,SEAL,.893,1,mask)
            c.box(5.334*s,t,1.984,.066,.77,.768,STEEL,.94,1,mask)
            for k in (-1,1):
                c.round_rod((5.424*s,t+.189*k,2.353),(5.424*s,t+.189*k,2.753),.031,IRON,5,2)
                c.box(5.284*s,t+.336,1.984+.23*k,.092,.047,.118,IRON,.9,2,mask)
            c.box(5.259*s,t-.256,1.994,.081,.038,.193,IRON,.86,2,mask)
            c.panel((5.29*s,t,1.988),-s*ALONG,.153,.149,STRIPES,detail=2)
    if c.index not in (1,3,5,7,8):return
    c.section('Restored wall handrail')
    for s in (-1,1):
        m=BRASS if c.index in (3,8) else STEEL
        def rail(t):
            return [(5.353*s+.034*cos(k*tau/6),t,1.428+.034*sin(k*tau/6)) for k in range(6)]
        previous=None
        def end_cap(t):
            c.round_rod((5.353*s,t,1.428),(5.54*s,t,1.428),.038,m,6,1,True)
        for t in range(4,c.length-4,4):
            if any(abs(t+2-d)<=2 and k==s for d,k in c.recesses):
                if previous:end_cap(t)
                previous=None
                continue
            if previous is None:
                previous=rail(t)
                end_cap(t)
            ring=rail(t+4)
            c.connect(previous,ring,m,.921,detail=1,rounded=True)
            previous=ring
            c.box(5.429*s,t+2,1.353,.224,.056,.112,IRON,.863,2,'r' if s>0 else 'l')
        if previous:end_cap(c.length-4)

def crest_height(c):
    return [9.18,9.34,8.94,9.57,9.22,9.48,9.33,9.06,9.41,9.03][c.index]

def slope(c,t,x):
    """Exposed surface of the unmodified cut beyond the portal wings."""
    k=0 if x<0. else 1
    r=(t+16.)/2.
    j=int(r)
    samples=c.terrain[j,k]*(1.+j-r)+c.terrain[j+1,k]*(r-j)
    return float(np.interp(abs(x),cuts,samples))

def earth(c):
    c.section('Rock cut • overburden and scree',True)
    h=crest_height(c)
    lateral=[0.,1.62,3.396,4.611,5.632,6.927,8.35,9.43,11.02,13.43]
    xs=[-x for x in lateral[:0:-1]]+lateral
    middle=c.length//2
    steps=sorted(set([2,4,6,8,11,14,18,22,29,38]+list(range(46,middle+1,13))))
    ts=sorted(set(steps+[c.length-t for t in steps]+[middle]))
    last=None
    for t in ts:
        reach=min(t,c.length-t)-2
        f=min(1.,reach*.056)
        stage=np.sqrt(f)
        rise=9.6*stage+1.93*sin(t*.126+1.87*c.index)*stage+3.66*f
        ring=[]
        cover=[]
        for i,x in enumerate(xs):
            d=t+float(c.rng.uniform(-.731,.731))*min(1.,reach)
            u=x+float(c.rng.uniform(-.295,.295))*min(1.,reach)*(.0 if abs(x)>=8.35 else 1.)
            high=h-.46+rise+stage*(1.281*cos(u*1.24+t*.087)+1.15*sin(u*.514-t*.195))
            high+=min(1.,reach)*float(c.rng.uniform(-.873,.806))
            if abs(x)>=8.35:
                land=slope(c,d,x)-.22
                weight=(abs(x)-8.35)/(13.43-8.35)
                high=high*(1.-weight)+land*weight
                if reach<1. and abs(x)>8.35:high=min(high,h-.57)
            ring.append((u,d,high))
            cover.append(max(.54,.677+.333*stage+.061*sin(x*.93+t)))
        if last:
            for j in range(len(xs)-1):
                m=[ROCK,SHALE,ROCK,ROCK,GNEISS][int(c.rng.integers(5))]
                c.face(m,(last[j],last[j+1],ring[j+1],ring[j]),(before[j],before[j+1],cover[j+1],cover[j]),rounded=True)
        if reach<1.:
            # Close the sloping transition between the back of the facade
            # and the hillside even at the thinnest, seaward rock cuts.
            for j in range(len(xs)-1):
                if min(abs(xs[j]),abs(xs[j+1]))<8.35:continue
                a,b=ring[j],ring[j+1]
                end=lambda p:(p[0],p[1],min(p[2]-.5,slope(c,t,p[0])-.41))
                c.face(ROCK,(a,b,end(b),end(a)),.719)
        last=ring;before=cover
    for facing in (1,-1):
        endpoint=.0 if facing==1 else c.length
        # Irregular knuckles at the exposed face break up the silhouette.
        # All are sunk into the underlying cut, never perched on the facade.
        for j in range(31):
            x=float(c.rng.uniform(-8.22,8.22))
            y=float(c.rng.uniform(3.2,17.1))
            radius=float(c.rng.uniform(.66,2.139))
            z=h+1.92*sqrt(y-2)+.18*(y-2)
            profile=[]
            count=6
            angle=float(c.rng.uniform(0.,tau))
            for k in range(count):
                p=angle+k*tau/count
                m=radius*float(c.rng.uniform(.83,1.16))
                profile.append((x+m*cos(p),endpoint+facing*(y+m*.814*sin(p))))
            low=[(u,d,h-1.026) for u,d in profile]
            top=[(u+.191,d+.092*facing,z+float(c.rng.uniform(-.17,.77))*radius) for u,d in profile]
            m=[SHALE,ROCK,GNEISS][j%3]
            c.connect(low,top,m,.808,1)
            c.face(m,top,.983,detail=1)

class Mouth:
    def __init__(self,c,facing):
        self.c=c
        self.f=facing
        self.d=.0 if facing==1 else c.length
        self.top=crest_height(c)
        self.style,self.rise,self.base,self.trim,*_=c.style
        self.title='Entrance' if self.f==1 else 'Exit'
        self.width=8.574
        self.modern=self.style in ('valle','roccia','aquile','stella')
    def at(self,x,y=0.,h=0.):
        return (self.f*x,self.d+self.f*y,h)
    def box(self,x,y,h,w,length,z,m,ao=1.,detail=0,omit=''):
        if self.f<0:omit=omit.translate(str.maketrans('lrfb','rlbf'))
        self.c.box(*self.at(x,y,h),w,length,z,m,ao,detail,omit)
    def plate(self,m,coords,y,depth,ao=1.,detail=0,back=False):
        self.c.prism([self.at(x,y,h) for x,h in coords],(0,self.f*depth,0),m,ao,detail,True,back,self.style=='aquile')
    def beam(self,p,q,w,h,m,ao=1.,detail=0):
        self.c.beam(self.at(*p),self.at(*q),w,h,m,ao,detail)
    def bar(self,p,q,r,m,n=7,detail=1,caps=False):
        self.c.round_rod(self.at(*p),self.at(*q),r,m,n,detail,caps)
    def front(self,x,y,h,w,v,m,ao=1.,detail=0):
        self.c.panel(self.at(x,y,h),ACROSS*self.f,w,v,m,ao=ao,detail=detail)
    def disc(self,x,y,h,r,m,n=22,detail=1):
        self.c.disc(*self.at(x,y,h),r,m,n,self.f,detail)
    def arc_trim(self,pairs,n=NARCS):
        # A profile of folds, recesses and water drips swept around the bore.
        prev=None
        for extra,y,m,ao,detail in pairs:
            ring=[self.at(x,y,h) for x,h in (arc_point(self.c,pi*(k/n-.5),extra) for k in range(n+1))]
            if prev:self.c.connect(prev,ring,m,ao,detail,closed=False,rounded=True)
            prev=ring
    def shell(self):
        c=self.c
        c.section(self.title+' • face, returns and abutments',True)
        top=self.top
        w=self.width
        # Fill the spandrels above the same 24-facet barrel used inside.
        ring=vault(c,self.d)
        for a,b in zip(ring,ring[1:]):
            c.face(self.base,[a,b,(b[0],b[1],top),(a[0],a[1],top)],(.85,.85,.847,.847))
        for s in (-1,1):
            c.face(self.base,[self.at(x*s,0.,h) for x,h in [(WIDTH,-.67),(w,-.67),(w,top),(WIDTH,top)]],
                   (.595,.562,.832,.958))
            c.face(self.base,[self.at(w*s,y,h) for y,h in [(0.,-.67),(2.377,-.67),(2.377,top),(.0,top)]],.71)
            # Grounded wingwall and graded return. No free edge is visible
            # where the original road meets the wider, lowered rock trench.
            prior=None
            wing=self.base if not self.modern else CEMENT
            for y in (-14.,-12.,-10.,-8.,-6.,-4.,-2.,0.):
                q=(y+4)*.25
                h=1.918+(2.405 if q>=0 else .132)*q
                lip=5.172+.305*max(.0,q)+max(.0,-y-10.)*.228
                profile=[(lip,-.43),(lip,h-.184),(lip-.076,h-.168),(lip-.078,h-.055),
                        (lip,h),(6.362,h),(6.413,h-.17),(6.395,-.43)]
                line=[self.at(x*s,y,z) for x,z in profile]
                if prior:
                    c.connect(prior,line,[wing,self.trim,self.trim,self.trim,PALE,PALE,wing],
                              (.513,.876,.662,.971,1.,.945,.768,.621),closed=False)
                else:c.face(wing,line,.831)
                # The rock behind the wing must extend to the new shallow
                # trench in the hill strip, including at the clamped end rows.
                ts=self.d+self.f*y
                earth_row=[self.at(u*s,y,z) for u,z in [(6.33,h-.203),(7.19,slope(c,ts,7.19*s*self.f)-.082),
                                                     (8.35,slope(c,ts,8.35*s*self.f)-.134)]]
                if prior:c.connect(back,earth_row,SHALE,.733,closed=False)
                prior=line;back=earth_row
            self.box(5.108*s,-3.95,1.206,.315,.274,.523,self.trim,.923,1,'bd')
            self.front(5.104*s,-4.103,1.206,.281,.421,STRIPES,detail=1)
            for y in (-9.8,-6.69):
                self.box(5.148*s,y,.81,.132,.271,1.277,wing,.899,1,'d')
                self.box(5.068*s,y,1.101,.059,.175,.273,IRON,.86,2)
                self.box(5.036*s,y,1.101,.023,.102,.127,PEARL if s<0 else GLOW,.819,2)
            if s*self.f<0 or spans[c.index]['outboardRail'][self.f<0]:
                self.terminal(s)
        c.face(self.base,[self.at(x,y,top) for x,y in [(-w,0.),(w,0.),(w,2.377),(-w,2.377)]],.849)
        # Standard road enamel is mounted on the right wing at driver height.
        self.box(5.321,-3.239,2.719,1.874,.109,.483,STEEL,.847)
        self.front(5.321,-3.303,2.719,1.838,.443,SIGNS[c.index])
        for x in (4.883,5.759):
            self.bar((x,-3.168,.153),(x,-3.168,2.912),.049,ZINC,8,1,True)
            for h in (2.601,2.834):self.box(x,-3.141,h,.132,.163,.067,IRON,.79,2)
            self.box(x,-3.168,.264,.196,.181,.179,IRON,.837,2)



    def terminal(self,s):
        # Fold the profile of the road's guardrail away from the traffic
        # and bolt it to the wing. On the high side, only model it where
        # the same route survey actually places an approaching steel rail.
        c=self.c
        profile=[(.08,.451),(.006,.477),(-.008,.545),(.045,.601),(.046,.65),
                 (-.006,.711),(-.006,.774),(.065,.81),(.136,.801)]
        def fold(a,y):
            return [self.at(s*(4.68+.843*(1.-cos(a))+u*cos(a)),y+(.843-u)*sin(a),z) for u,z in profile]
        colors=[STEEL,ZINC,STEEL,IRON,STEEL,ZINC,BRIGHT,STEEL]
        start=-4. if self.f==1 else -6.
        elbow=-4. if self.f==1 else -4.121
        previous=fold(0.,start)
        if self.f<0:
            previous=fold(0.,elbow)
            c.connect(fold(0.,start),previous,colors,.978,closed=False)
        for k in range(1,7):
            ring=fold(k*pi/12.,elbow)
            c.connect(previous,ring,colors,.984,closed=False,rounded=True)
            previous=ring
        self.box(4.812*s,elbow,.443,.139,.129,.748,STEEL,.898,1,'d')
        self.box(4.812*s,elbow,.805,.184,.174,.059,ZINC,.962,1)
        self.box(5.151*s,elbow+.723,.634,.209,.211,.452,IRON,.798,1)
        for z in (.54,.748):
            self.bar((4.988*s,elbow+.723,z),(5.162*s,elbow+.723,z),.037,BRIGHT,6,2,True)

    def signal(self,x,z,finish=IRON,modern=False):
        # Recessed mouth beacons are assembled from turned caps, a housing
        # and a small lit lens. Across both bores the mounting bracket and
        # ceramic insulator remain visible below the lip.
        self.box(x,-.351,z,.281,.827,.62,finish,.783,1,'b')
        self.box(x,-.752,z,.343,.193,.724,IRON,.824,1)
        self.box(x,-.825,z,.294,.147,.632,finish,.888,1)
        self.box(x,-.892,z,.238,.053,.541,SEAL,.691,1)
        if modern:
            self.front(x,-.928,z,.113,.442,ESCAPE,.932)
            self.box(x,-.937,z+.238,.19,.092,.047,STEEL,.983,1)
        else:
            self.front(x,-.929,z,.183,.464,DAY,.869)
            for y in (-.11,.07):self.box(x,-.94,z+y,.207,.033,.031,finish,.836,2)
            self.box(x,-.906,z+.342,.412,.267,.083,finish,.927,1)
    def insignia(self,height,radius,y=-.614):
        # The valley's compass rose. Copper rings are actual geometry so
        # their silhouette and glints survive even when the dial is oblique.
        c=self.c
        c.shell(0.,height,[(self.at(0.,y+.628)[1],radius,IRON,.822),
                           (self.at(0.,y+.04)[1],radius,IRON,.823),
                           (self.at(0.,y)[1],radius*.967,BRASS,1.),
                           (self.at(0.,y)[1],radius*.867,BRASS,.964),
                           (self.at(0.,y+.067)[1],radius*.839,PETROL,.761)],22,1)
        self.disc(0.,y+.052,height,radius*.861,SEAL_S,22)
    def masonry(self):
        c=self.c
        style=self.style
        c.section(self.title+' • voussoirs, keys and pilasters',True)
        top=self.top
        blocks={'riva':25,'bosco':37,'luca':27,'rocca':21,'faro':29}[style]
        heritage=style in ('luca','faro')
        rock=style in ('riva','rocca')
        main=self.trim
        alternate=PALE if main!=PALE else MARBLE
        radius=.665 if heritage else .757
        # Recessed dark joints sit behind the individually projecting stones.
        self.arc_trim([(-.018,.027,main,.756,0),(-.035,-.159,main,.702,0),
                       (.045,-.239,main,.939,0),(.108,-.229,main,.987,0),
                       (.129,-.113,MORTAR,.598,1),(radius+.128,-.094,MORTAR,.547,0)])
        for k in range(blocks):
            key=k==blocks//2
            u=(k/blocks-.5)*pi+.0014
            v=((k+1)/blocks-.5)*pi-.0014
            ext=.198 if key else float(c.rng.uniform(-.019,.044))
            far=radius+ext
            inner=.043 if key else .136
            depth=-.412 if key else float(c.rng.uniform(-.308,-.238))
            mat=MARBLE if key else main
            if style=='rocca' and k%2==0:mat=DARK
            if style=='faro' and k%3==0:mat=SAND
            if rock and k%6==1:mat=alternate
            if style=='bosco' and k%7==3:mat=SILICA
            poly=[arc_point(c,a,r) for a,r in [(u,inner),(u,far),(v,far),(v,inner)]]
            self.plate(mat,poly,depth,-depth-.067,.978,1)
        self.arc_trim([(radius+.028,-.096,main,.772,1),(radius+.046,-.205,main,.893,1),
                       (radius+.125,-.205,alternate,.986,1),(radius+.158,-.043,main,.786,1),
                       (radius+.173,.018,main,.835,1)])
        for s in (-1,1):
            # Foundation stones turn into the barrel at the spring.
            self.box(5.865*s,-.113,1.411,.781,.321,3.126,main,.893,0,'b')
            for z,h,w,y,material in [
                (SPRING-.082,.246,1.129,-.198,alternate),
                (SPRING-.228,.087,.966,-.18,main),
                (SPRING+.072,.071,1.164,-.218,main)
            ]:self.box(5.954*s,y,z,w,.47,h,material,.972,1,'b')
            for k in range(5):
                self.box(5.88*s,-.319,.514+k*.452,.793,.134,.436,
                         alternate if style=='rocca' and k%2 else main,.899,1,'b')
            self.signal(5.898*s,4.259,BRASS if heritage else PETROL)
            # Stepped pilasters separating dressed stone and older masonry.
            x=6.881 if style!='luca' else 6.587
            w=.738 if heritage else .655
            mat=main if heritage else self.base
            self.box(s*x,-.23,top*.509,w,.518,top*.938,mat,.84,0,'b')
            if heritage:
                for k in (-1,0,1):
                    self.box(s*x+k*.184,-.497,5.63,.076,.068,4.413,PALE,.724,1,'b')
            else:
                for k in range(10):
                    self.box(s*x,-.471,3.485+k*.47,w+.036,.144,.432,
                             alternate if rock and k%2==1 else mat,.889,1,'b')
            for height,ww,y,z in [(3.23,w+.17,-.331,.147),(top-.856,w+.148,-.298,.122),
                                    (top-.627,w+.298,-.306,.274),(top-.406,w+.426,-.323,.117)]:
                self.box(s*x,y,height,ww,-2*y+.033,z,main,.967,1,'b')
            self.bar((s*6.342,-.59,.377),(s*6.342,-.59,top-.296),.071,PETROL if heritage else STEEL,9,1,True)
            for z in (2.92,4.996,7.263):
                self.box(s*6.342,-.446,z,.207,.484,.086,IRON,.923,2,'b')
            if style=='bosco':
                self.box(4.197*s,-.097,top-.94,1.601,.247,.671,IRON,.811,1,'b')
                self.front(4.197*s,-.24,top-.94,1.47,.529,LOUVRE,.879,1)
        # Layered cornice with a shadow gap and individual corbels.
        for z,y,b,m in [(top-.32,-.149,.172,main),(top-.199,-.256,.079,alternate),
                        (top-.085,-.366,.152,main),(top+.046,-.465,.117,PALE)]:
            self.box(0.,y,z,self.width*2+.18,-2.*y+.035,b,m,.971,1,'b')
        if style in ('luca','faro','riva'):
            for k in range(-13,14):
                if abs(k)<2:continue
                self.box(k*.504,-.276,top-.501,.185,.468,.282,main,.873,1,'b')
        if style=='luca':
            # Split pediment with stepped stone fascia and a bronze seal.
            self.plate(TERRA,[(-4.417,top-.039),(0.,top+1.246),(4.417,top-.039)],-.546,1.263,.937,0,True)
            for s in (-1,1):
                self.beam((0.,-.647,top+1.24),(4.72*s,-.647,top-.064),.437,.201,MARBLE,.976,1)
                self.beam((0.,-.646,top+1.068),(4.146*s,-.646,top-.085),.272,.13,PALE,.859,1)
            self.insignia(top+.274,.434,-.87)
        elif style=='rocca':
            for k in range(-4,5):
                w=1.109 if k==0 else .846
                high=.757 if k==0 else .534
                self.box(k*1.624,.058,top+high*.5,w,1.142,high,GRANITE,.948)
                self.box(k*1.624,.058,top+high,w+.091,1.291,.117,PALE,.961,1)
            self.insignia(top-.38,.411,-.859)
        elif style=='bosco':
            self.box(0.,-.026,top+.141,16.817,1.722,.182,BRICK,.968,1)
            self.box(0.,-.069,top+.237,16.714,1.848,.087,PETROL,.959,1)
            self.insignia(top-.621,.312,-.699)
        else:
            self.box(0.,-.337,top-.441,1.188,.694,1.191,MARBLE,.966,1,'b')
            self.insignia(top-.454,.436,-.893)
            if style=='faro':
                for s in (-1,1):
                    for k in range(11):
                        x=(k*.373+2.146)*s
                        h=top-.938
                        self.plate(self.c.band,[(x-.13,h),(x,h+.13),(x+.13,h),(x,h-.13)],-.088,.113,.972,1)



    def steel_arch(self):
        c=self.c
        c.section(self.title+' • riveted plate portal',True)
        top=self.top
        self.arc_trim([(-.016,.031,IRON,.816,0),(-.012,-.758,RUBY,.869,0),
                       (.172,-.754,RUBY,.984,0),(.183,-.513,RED,.739,1),
                       (.853,-.513,RUBY,.973,0),(.871,-.76,IRON,.768,1),
                       (1.011,-.76,RUBY,.932,0),(1.016,.028,RUBY,.807,0)])
        for k in range(1,24):
            a=pi*(k/24-.5)
            self.plate(RUBY,[arc_point(c,a+r,e) for r,e in [(-.011,.172),(.011,.172),(.011,.855),(-.011,.855)]],
                       -.78,.315,.972,1)
            for w in (.281,.766):
                for f in (-1,1):
                    x,z=arc_point(c,a+f*.025,w)
                    self.bar((x,-.512,z),(x,-.571,z),.039,STEEL,6,2,True)
        for s in (-1,1):
            self.box(5.995*s,-.239,1.375,1.017,.671,3.124,RUBY,.863,0,'b')
            for x in (5.599,6.37):
                self.box(x*s,-.486,1.433,.159,.581,3.18,RUBY,.967,1,'b')
            self.signal(5.711*s,4.433,RUBY)
            for x in (6.711,7.416):
                self.box(x*s,-.17,top*.5,.204,.836,top,RUBY,.937,1,'b')
            for k in range(4):
                z=3.92+k*1.287
                self.beam((6.711*s,-.42,z),(7.416*s,-.42,z+.814),.097,.109,RED,.936,1)
                self.beam((7.416*s,-.414,z),(6.711*s,-.414,z+.814),.124,.126,RUBY,.938,1)
                self.box(7.06*s,-.516,z,.846,.16,.164,RUBY,.891,1)
            self.box(5.112*s,-.094,top-.736,1.693,.26,.693,STEEL,.729,1,'b')
            self.front(5.112*s,-.238,top-.736,1.511,.571,LOUVRE,.817)
            self.box(5.112*s,-.269,top-.338,1.881,.563,.126,IRON,.927,1)
            self.bar((6.558*s,-.199,3.284),(6.558*s,-.199,top-.163),.116,STEEL)
        self.box(0.,-.267,top-.223,17.091,.623,.426,RUBY,.941)
        for z in (top,top-.436):
            self.box(0.,-.342,z,17.188,.828,.087,RUBY,.908,1)
        self.insignia(top-.38,.293,-.841)
    def contemporary(self):
        c=self.c
        c.section(self.title+' • precast shell and entrance collar',True)
        style=self.style
        high=style=='aquile'
        last=style=='stella'
        catch=style=='roccia'
        top=self.top
        metal=BRASS if last else STEEL
        feature=PETROL if high else BLUE
        finish=FORM if catch else WHITE
        main=WHITE if high else FORM
        projection=1.414 if last else 1.271 if high else .982
        # The dark joint recess sits behind the forward elliptical rain hood.
        # Reverse chamfers become narrow lines of sky in wet reflections.
        self.arc_trim([(-.01,.026,FORM,.792,0),(-.043,-.261,CEMENT,.747,0),
                       (.047,-.38,STEEL,.923,1),(.173,-.401,SEAL,.652,0),
                       (.188,-projection+.09,main,.831,0),(.266,-projection,finish,.982,0),
                       (.613,-projection,finish,.981,0),(.683,-projection+.097,metal,.968,1),
                       (.714,-.236,main,.794,0),(.832,-.117,CEMENT,.892,1),
                       (.944,.016,CEMENT,.809,0)])
        self.arc_trim([(.342,-projection+.01,metal,.92,1),(.345,-projection-.031,metal,.842,1),
                       (.398,-projection-.031,metal,.977,1),(.401,-projection+.008,metal,.844,1)])
        for s in (-1,1):
            self.box(5.882*s,-.197,1.427,.728,.431,3.126,main,.861,0,'b')
            self.box(5.943*s,-.48*projection,1.417,.522,projection+.039,3.168,finish,.959,0,'b')
            self.box(5.922*s,-projection-.031,1.622,.174,.14,2.528,IRON,.864,1)
            self.box(5.922*s,-projection-.108,1.742,.066,.029,1.926,ESCAPE if high else DAY,.754,1)
            self.box(5.932*s,-projection-.114,.721,.347,.071,.586,IRON,.834,1,'b')
            self.front(5.932*s,-projection-.158,.721,.33,.557,STRIPES,detail=1)
            self.signal(6.818*s,4.657,feature,True)
            foot=6.294
            crown=7.171
            if catch:foot=6.47;crown=6.717
            if last:foot=7.091;crown=6.499
            self.plate(finish,[(foot*s,.069),((foot+.596)*s,.069),((crown+.632)*s,top-.17),
                               (crown*s,top-.17)],-.724,.864,.943,0)
            self.plate(metal,[((foot+.038)*s,.264),((foot+.132)*s,.264),
                              ((crown+.139)*s,top-.413),((crown+.046)*s,top-.413)],-.776,.231,.947,1)
            for k in range(3):
                x=(5.066+k*.445)*s
                w=.374
                h=1.282+k*.301
                self.box(x,-.103,top-.608-.5*h,w+.041,.287,h,IRON,.894,1,'b')
                self.front(x,-.261,top-.608-.5*h,w-.039,h-.106,LOUVRE,.86,1)
            self.box(5.532*s,-.179,top-.478,1.726,.411,.113,STEEL,.861,1)
            for n in range(6):
                x=(2.978+.257*n)*s
                z=top-.94
                self.box(x,-.176,z,.132,.423,.765,main,.96,1,'b')
        if high:
            # Splayed precast wings with a folded brass bird on a slate reveal.
            for s in (-1,1):
                def wing(x,z):return (s*x,z+top)
                self.plate(WHITE,[wing(0.,-.293),wing(8.15,.443),wing(8.02,1.139),wing(0.,.267)],-1.071,2.353,.977,0,True)
                self.beam((0.,-1.169,top-.286),(8.242*s,-1.169,top+.443),.267,.149,ZINC,.963,1)
                self.beam((.937*s,-1.19,top+.289),(8.14*s,-1.19,top+1.106),.323,.127,WHITE,.936,1)
                self.beam((.846*s,-1.184,top-.102),(8.08*s,-1.184,top+.581),.072,.061,PETROL,1.,1)
            self.plate(IRON,[(-1.581,top+.483),(-.823,top-.627),(.823,top-.627),(1.581,top+.483)],
                       -1.267,1.397,.952)
            for s in (-1,1):
                self.plate(BRASS,[(0.,top-.449),(.647*s,top+.017),(1.271*s,top+.303),(.486*s,top+.207),(0.,top-.022)],
                           -1.399,.196,.966,1)
        elif last:
            self.box(0.,-.421,top-.129,16.79,1.4,.487,WHITE,.986)
            self.box(0.,-.696,top+.17,17.125,1.461,.181,BRASS,.961,1)
            self.insignia(top-.336,.493,-1.694)
            for k in range(8):
                a=tau*k/8
                centre=top-.336
                points=[(r*sin(a+b),centre+r*cos(a+b)) for r,b in [(.459,-.097),(.917,0),(.459,.097)]]
                self.plate(BRASS,points,-1.489,.298,.961,1)
        elif catch:
            self.box(0.,-.354,top-.274,17.284,1.781,.659,FORM,.936)
            self.box(0.,-.384,top+.064,17.629,1.949,.168,PALE,.974,1)
            # Galvanized rockfall catcher. Rods follow the roof rake.
            for k in range(-5,6):
                self.beam((1.528*k,-.236,top),(1.528*k,.263,top+1.613),.094,.097,IRON,.979,1)
                self.box(1.528*k,-.217,top+.229,.194,.269,.487,STEEL,.912,1)
            for k in range(1,6):
                self.bar((-7.685,-.23+k*.099,top+.174+k*.268),(7.685,-.23+k*.099,top+.174+k*.268),.026,STEEL,5,1,True)
            for k in range(-45,46):
                self.bar((.166*k,-.091,top+.438),(.166*k,.259,top+1.562),.008,IRON,4,2)
            self.insignia(top-.318,.337,-1.518)
        else:
            self.box(0.,-.539,top-.296,17.387,1.526,.611,WHITE,.964)
            self.box(0.,-.649,top+.063,17.472,1.776,.124,STEEL,.93,1)
            self.box(0.,-1.333,top-.201,17.121,.072,.118,BLUE,.947,1)
            self.insignia(top-.296,.368,-1.555)

    def build(self):
        self.shell()
        if self.modern:self.contemporary()
        elif self.style=='ferro':self.steel_arch()
        else:self.masonry()



def road_guide(c):
    c.section('Survey surface')
    for t in range(-10,c.length+10,2):
        for a,b in zip((-4.351,0.),(0.,4.351)):
            c.face(GREY,[(x,y,-.00117*x*x) for x,y in [(a,t),(b,t),(b,t+2),(a,t+2)]])
        for x in (-3.937,.0,3.937):
            if x or t%8<3:
                c.face(CREAM,[(u,y,.007-.00117*u*u) for u,y in [(x-.059,t),(x+.059,t),(x+.059,t+2),(x-.059,t+2)]])

def audit():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    assert len(scene.collection.children)==len(spans)
    images=[im for im in bpy.data.images if im.name.startswith('Gallerie')]
    assert len(images)==1 and images[0].packed_file and images[0].packed_file.size==SURFACE.stat().st_size
    total=0;lights=0;meshes=0
    by_span={}
    for collection in scene.collection.children:
        i=int(collection.name[:2])-1
        a,b=spans[i]['a'],spans[i]['b']
        count=0;guide=0;lamps=0
        for obj in collection.objects:
            if obj.type=='LIGHT':
                assert obj.data.type=='AREA' and obj['fixture_m']%8==4
                lamps+=1
                continue
            assert obj['road_start_m']==a and obj['road_end_m']==b,obj.name
            mesh=obj.data
            meshes+=1
            assert not mesh.validate(verbose=True,clean_customdata=False),obj.name
            assert 'Metres' in mesh.uv_layers and 'Surface' in mesh.uv_layers,obj.name
            shade=mesh.attributes.get('Shelter')
            assert shade and len(shade.data)==len(mesh.loops),obj.name
            if obj.get('guide_only'):
                assert obj.hide_render
                guide+=1
                continue
            mesh.calc_loop_triangles()
            count+=len(mesh.loop_triangles)
        assert guide==1 and lamps*4==b-a and count>0,collection.name
        by_span[(a,b)]=count
        total+=count;lights+=lamps
    for mat in bpy.data.materials:
        if mat.node_tree:assert all(link.is_valid for link in mat.node_tree.links),mat.name
    stream=gzip.decompress(MODEL.read_bytes())
    version,count=struct.unpack_from('<4sI',stream)
    assert version==b'GAL1'
    offset=8
    for _ in range(count):
        a,b,n,indices,slots,low,medium,_=struct.unpack_from('<HHIIHHHH',stream,offset)
        assert 0<low<=medium<=indices and low%3==medium%3==indices%3==0
        by_span[(a,b)]-=indices//3
        offset+=20+12*slots+14*n+2*indices
        if offset%4:offset+=2
    assert offset==len(stream)
    assert all(v==0 for v in by_span.values()),by_span
    print(f'Checked {len(spans)} tunnels, {meshes} meshes, {lights} area sources and {total:,} exported triangles.',flush=True)

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='GHAT • Gallerie del Bhor Sandhya'
    scene.unit_settings.system='METRIC'
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.world=bpy.data.worlds.new('Alpine dusk')
    scene.world.color=(.146,.174,.209)
    make_materials()
    output=[]
    probe='--probe' in sys.argv
    selection=range(len(spans))
    if probe:
        selection=[int(v) for v in sys.argv[sys.argv.index('--probe')+1:]] or [0,6]
    for i in selection:
        c=Bore(i,output)
        lay_bore(c)
        tray_lighting(c)
        axial_fans(c)
        alcoves(c)
        service_furniture(c)
        earth(c)
        Mouth(c,1).build()
        Mouth(c,-1).build()
        road_guide(c)
        c.pack()
    payload=struct.pack('<4sI',b'GAL1',len(output))+b''.join(output)
    payload=gzip.compress(payload,compresslevel=5,mtime=0)
    print(f'{len(output)} mesh sections, {len(payload)/1e6:.2f} MB',flush=True)
    if probe:
        (ROOT/'temp').mkdir(exist_ok=True)
        (ROOT/'temp'/'tunnel-probe.bin').write_bytes(payload)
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
            view.lens=51
            bore=spans[0]
            rows=np.asarray(bore['survey'],'d')
            pivot=rows[(bore['b']-bore['a'])//2+16,:3]
            view.region_3d.view_distance=31.6
            view.region_3d.view_location=Vector(rows[16,:3]-pivot)+Vector((-412.,240.,4.36))
            view.region_3d.view_rotation=Vector((.496,.94,-.108)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE),compress=True)
    MODEL.parent.mkdir(exist_ok=True,parents=True)
    MODEL.write_bytes(payload)
    print(f'Ready in {time.perf_counter()-MARK:.2f}s',flush=True)

if __name__=='__main__':
    if '--audit' in sys.argv:audit()
    else:build()
