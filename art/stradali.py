"""Ghat — Attrezzature ghatli. Original steel road furniture.
Blender 5.2, factory startup and one thread. All dimensions in metres.
The cross-section is shared with the long deformable girders in road.js.
Local +X is on the outside of the road, +Y points up the road, +Z is up.
Disjoint pieces remain individually editable. No rendering or textures.
"""
from pathlib import Path
import math, json, bpy
from math import sin, cos, pi, tau
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Attrezzature / Sera'
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='MILLIMETERS'
swatches=[
 ('Steel • rolled lip',[.308,.308,.32],.79,0),
 ('Steel • top face',[.436,.438,.433],.87,0),
 ('Steel • deep channel',[.178,.177,.167],.73,0),
 ('Steel • back pressing',[.117,.128,.136],.56,0),
 ('Gasket • bituminous',[.032,.034,.033],.132,0),
 ('Delineator • ivory',[.74,.725,.678],.39,0),
 ('Delineator • charcoal',[.04,.04,.038],.34,0),
 ('Lens • ruby',[.81,.045,.02],2.08,.385),
 ('Lens • ivory',[.932,.874,.718],2.09,.436),
 ('Sleeve • oxidised',[.22,.216,.19],.24,0),
 ('HDG • polished',[.594,.59,.56],.86,0),
 ('Iron • casting',[.166,.152,.135],.59,0),
 ('Iron • slot',[.033,.032,.03],.26,0),
 ('Iron • bevels',[.321,.29,.232],.78,0),
 ('Timber • end grain',[.298,.188,.128],-1,0),
 ('Road • anti-skid',[.264,.241,.205],.285,0),
 ('Spline • rubber',[.061,.06,.053],.05,0),
]
palette=[]
for name,rgb,spec,glow in swatches:
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*rgb,1)
    mat.metallic=min(1,max(0,spec if spec<1 else .27))
    mat.roughness=1-.74*mat.metallic
    palette.append(mat)
beam_profile=[[.121,.452],[.052,.451],[.006,.477],[-.008,.537],[-.003,.551],[.046,.602],[.046,.643],[-.007,.706],[-.009,.754],[.0,.771],[.056,.806],[.107,.806],[.136,.792]]
kits={}
def start(key,title,x):
    global block,bin_,collection,origin
    collection=bpy.data.collections.new(title)
    sc.collection.children.link(collection)
    origin=x
    block=kits[key]={'v':[],'i':[],'d':[]}
    bin_={}
def object_(name,vertices,faces,colours,detail=False,soft=()):
    m=bpy.data.meshes.new(name)
    m.from_pydata(vertices,[],faces)
    if m.validate():raise ValueError(name)
    if type(colours)==int:colours=[colours]*len(faces)
    assert len(colours)==len(faces)
    for k in palette:m.materials.append(k)
    for i,face in enumerate(m.polygons):
        face.material_index=colours[i]
        face.use_smooth=i in soft
    m.update()
    obj=bpy.data.objects.new(name,m)
    collection.objects.link(obj)
    obj.location=(origin,0,0)
    out=block['d' if detail else 'i']
    m.calc_loop_triangles()
    for tri in m.loop_triangles:
        poly=m.polygons[tri.polygon_index]
        ids=[]
        for i in tri.vertices:
            v=m.vertices[i].co
            p=tuple(round(c*10000) for c in v)+(poly.material_index,)
            # Face splits survive normal recomputation after a crash. Smooth
            # corners of the curved steel share a vertex in the same roll.
            key=(p,0 if poly.use_smooth else tuple(round(c*1000) for c in poly.normal))
            if key not in bin_:
                bin_[key]=len(block['v'])//4
                block['v']+=list(p)
            ids.append(bin_[key])
        if len(set(ids))!=3:raise ArithmeticError(name)
        out+=ids
    return obj
def ring(w,t,r=0,n=1):
    w/=2
    t/=2
    if r<=0:return [(-w,-t),(w,-t),(w,t),(-w,t)]
    r=min(r,w*.98,t*.98)
    points=[]
    for j,(sx,sy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
        for i in range(n+1):
            a=pi*.5*(j+i/n)
            points.append((sx*(w-r)+r*cos(a),sy*(t-r)+r*sin(a)))
    return points
def loft(name,center,sections,cols,axis='z',detail=False,finish=None,caps=3):
    vs=[];faces=[];mats=[]
    x,y,z=center
    for j,(depth,w,t,r) in enumerate(sections):
        loop=ring(w,t,r)
        n=len(loop)
        if j:assert n==last
        last=n
        for u,v in loop:
            if axis=='z':p=(x+u,y+v,z+depth)
            elif axis=='y':p=(x+u,y-depth,z+v)
            else:p=(x+depth,y+u,z+v)
            vs.append(p)
        if j:
            for i in range(n):
                b=(j-1)*n+i;c=(j-1)*n+(i+1)%n
                faces.append([b,c,c+n,b+n]);mats.append(cols[j-1])
    end=(len(sections)-1)*n
    if caps&1:faces.append(list(reversed(range(n))));mats.append(cols[0])
    if caps&2:faces.append(list(range(end,end+n)));mats.append(cols[-1] if finish is None else finish)
    object_(name,vs,faces,mats,detail)
def tablet(name,mid,size,color,r=0,axis='z',detail=False,caps=3):
    w,t,h=size
    if axis=='y':h,t=t,h
    if axis=='x':w,t,h=t,h,w
    loft(name,mid,[(-h/2,w,t,r),(h/2,w,t,r)],[color],axis,detail,caps=caps)
def stud(name,x,y,z,r,h,mat,axis='z',n=6):
    vs=[];fs=[]
    for d,rad in [(0,r),(h*.77,r),(h,r*.74)]:
        for i in range(n):
            a=tau*i/n
            u,v=rad*cos(a),rad*sin(a)
            if axis=='z':p=x+u,y+v,z+d
            elif axis=='y':p=x+u,y-d,z+v
            else:p=x-d,y-u,z+v
            vs.append(p)
    for j in [0,n]:
        for i in range(n):
            a=j+i;b=j+(i+1)%n
            fs.append([a,b,b+n,a+n])
    fs.append(list(range(2*n,3*n)))
    object_(name,vs,fs,mat,True)

def eye(name,back,z,width,height,red,detail):
    s=-1 if back>0 else 1
    s0=abs(back)
    g=s0+.005
    def sec(y,w,h,r):
        return (y*s,w,h,r)
    bezel=[sec(s0,width+.015,height+.014,.008),sec(g,width+.014,height+.012,.007),sec(g+.003,width+.006,height+.006,.006)]
    face=[sec(s0+.004,width,height,.005),sec(g+.006,width,height,.005),sec(g+.009,width-.005,height-.005,.005)]
    loft(name+' • seal',(0,0,z),bezel if s>0 else bezel[::-1],[4,2] if s>0 else [2,4],'y',True,caps=2 if s>0 else 1)
    loft(name+' • honeycomb',(0,0,z),face if s>0 else face[::-1],([7,7] if red else [8,8]),'y',detail,caps=2 if s>0 else 1)

start('bollard','01  Delineatore • 142 mm moulding',0)
loft('Cast socket',(0,0,0),[(-.243,.187,.178,.017),(.036,.187,.178,.017),(.052,.15,.142,.019)],[9,2],caps=2)
loft('Hollow marker • 4 mm wall',(0,0,0),[(.045,.139,.129,.015),(.684,.131,.114,.015),(.938,.13,.107,.015),(.956,.126,.106,.016),(.969,.113,.096,.018)],[5,6,5,5],caps=2)
tablet('Rubber foot',(0,0,.065),(.149,.141,.029),16,.013,detail=True,caps=2)
tablet('Embossed shoulder',(0,0,.681),(.134,.118,.008),3,.012,detail=True)
eye('Driver side',-.057,.817,.074,.146,True,False)
eye('Back plate',.057,.817,.041,.117,False,True)
for z in [.709,.924]: stud('Black rivet',0,-.055,z,.005,.0035,3,'y')
for x in [-.069,.069]:
    tablet('Mould relief',(x,0,.343),(.004,.036,.448),5,axis='x',detail=True)
start('cat','02  Catadiottro • asymmetric rail clamp',.47)
tablet('Galvanised tab',(0,0,.801),(.112,.094,.012),1,.006,caps=2)
loft('Rubber bracket',(0,0,0),[(.797,.104,.074,.012),(.825,.099,.071,.011),(.963,.096,.064,.012),(.979,.085,.057,.011)],[2,6,6],caps=2)
eye('Front',-.035,.897,.07,.111,True,False)
eye('Rear',.035,.897,.049,.093,False,True)
tablet('Rain lip',(0,0,.978),(.103,.078,.01),0,.005,detail=True)
start('terminal','03  Capocorda • fluted returning steel',.95)
# Bend the full W section around a die and press it flat at the far end.
# To keep the crease shader continuous, all twelve original faces are
# preserved at the join and distributed over nine radial stations.
for k in range(12):
    vs=[];faces=[]
    stations=[0,.16,.34,.52,.7,.87,1.04,1.24,1.49,1.78,2.1,2.5,2.93,pi]
    for j,a in enumerate(stations):
        for q in [k,k+1]:
            x,z=beam_profile[q]
            r=.204-x*(1-min(1,a/2.1)*.86)
            vs.append((.204-r*cos(a),r*sin(a),.629+(z-.629)*(1-.192*(a/pi)**1.36)))
        if j:faces.append([j*2-2,j*2-1,j*2+1,j*2])
    object_('Pressed flute %02d'%k,vs,faces,2 if k==5 else 1 if k==10 else 0,soft=range(len(faces)))
tablet('Folded return',(.398,-.063,.63),(.022,.137,.29),2,.008,'x',True)
loft('Closing bracket',(.229,-.1,.635),[(-.174,.036,.05,.006),(.174,.036,.05,.006)],[3],'x',True)
for z in [.516,.737]:
    stud('Button head',.129,.187,z,.016,.009,10,'y',8)
start('brace','04  IPE • terminal stanchion',1.64)
for s in [-1,1]:
    tablet('Folded flange',(.163,s*.05,.244),(.113,.012,1.069),2,detail=False)
tablet('Web',(.162,0,.244),(.018,.089,1.068),0)
tablet('Top shoe',(.124,0,.785),(.209,.124,.028),1,.009)
tablet('Shock block',(.094,0,.605),(.101,.089,.242),3,.005,axis='x',detail=True)
for z in [.525,.735]:stud('Clamp fastener',-.007,0,z,.018,.012,0,'x')
start('timber','05  Larice • end ferrule',2.22)
loft('End grain',(0,0,.457),[(-.048,.151,.166,.012),(.01,.151,.166,.012),(.021,.13,.144,.012)],[3,14],'y',finish=14)
tablet('Larch post',(.118,0,.204),(.14,.155,.829),14,.012)
tablet('Toe band',(.118,0,.092),(.155,.169,.125),3,.012,detail=True)
tablet('Zinc cap',(.118,0,.626),(.158,.176,.022),1,.01)
stud('Cap screw',-.078,0,.46,.017,.012,1,'x')
start('drain','06  Caditoia • drainage ironwork',2.8)
# Eight split slots between solid lands and a recessed centre spine.
loft('Rolled frame',(0,0,0),[(-.012,.285,.568,.021),(.009,.285,.568,.021),(.013,.273,.553,.017)],[11,13],caps=2)
tablet('Recessed tray',(0,0,.014),(.238,.519,.004),12,.014,detail=True,caps=2)
for i in range(-4,5):
    y=i*.057
    loft('Cast bridge %02d'%(i+5),(0,y,0),[(.014,.242,.029,.004),(.019,.24,.029,.004),(.021,.229,.023,.004)],[11,13],detail=True,finish=11,caps=2)
tablet('Centre spine',(0,0,.017),(.022,.52,.007),11,detail=True,caps=2)
for s in [-1,1]:stud('Retaining lug',s*.127,s*.224,.013,.008,.003,2,n=6)
start('button','07  Borchia • inset glass bead',3.3)
loft('Thermoplastic casing',(0,0,0),[(-.003,.137,.109,.016),(.006,.137,.109,.016),(.018,.113,.064,.014)],[4,15],caps=2)
tablet('Flush lens',(0,-.041,.014),(.067,.009,.009),8,.003,axis='y')
tablet('Rear blade',(0,.041,.014),(.067,.009,.009),8,.003,axis='y',detail=True)
for s in [-1,1]:tablet('Raised shoulder',(s*.047,0,.019),(.011,.063,.008),1,.003,detail=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art/Ghatli.blend'),compress=True)
for name,block in kits.items():
    print(name,len(block['v'])//4,'vertices',len(block['i'])//3,'base',len(block['d'])//3,'fine triangles')
text='// Blender export. Rebuild with art/ghatli.py. Coordinates in tenths of a millimetre.\n'
def emit(label,data):
    return 'export const '+label+'='+json.dumps(data,separators=(',',':'),ensure_ascii=False)+'\n'
text+=emit('beamProfile',beam_profile)+emit('metalTones',[[*rgb,spec,glow] for _,rgb,spec,glow in swatches])
text+=emit('roadHardware',kits)
(ROOT/'src/road-hardware.js').write_text(text,encoding='utf-8')
print('Baked',len(text),'characters •',len(bpy.data.objects),'editable components')
