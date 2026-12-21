"""GHAT / Segnali. Six families of die-formed reflective road signs.
Run with Blender 5.2 in background, using factory defaults and one thread.
Builds editable sheet metal, mounting clamps and posts, then exports local
meshes for use by the browser's synchronous road worker. No camera or render.
"""
from pathlib import Path
import bpy, json, math
from math import sin, cos, pi, tau, sqrt
from mathutils import Vector, Euler
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Segnali / Bhor Sandhya'
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='MILLIMETERS'
swatches=[
 ('00 · Retroreflective foil',(0.89,0.88,0.77),0,.365),
 ('01 · Folded zinc alloy',(0.245,0.271,0.301),.67,.312),
 ('02 · Silver hem',(0.51,0.521,0.531),.78,.212),
 ('03 · Back stamp',(0.13,0.149,0.171),.57,.428),
 ('04 · Clamps',(0.08,0.089,0.099),.85,.275),
 ('05 · Fastener caps',(0.322,0.352,0.382),.79,.215),
 ('06 · Gasket',(0.009,0.012,0.013),.1,.57)]
materials=[]
for name,rgb,m,r in swatches:
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*rgb,1)
    mat.metallic=m
    mat.roughness=r
    materials.append(mat)
def create(name,vs,faces,indices,soft=()):
    me=bpy.data.meshes.new(name)
    me.from_pydata(vs,[],faces)
    if me.validate(): raise ValueError(name)
    for m in materials:me.materials.append(m)
    for i,face in enumerate(me.polygons):
        face.material_index=indices if type(indices)==int else indices[i]
        face.use_smooth=i in soft
    o=bpy.data.objects.new(name,me)
    collection.objects.link(o)
    o.location.x=slot
    me.update()
    return o
def box(name,x,y,z,w,d,h,kind):
    vs=[(x+i*w/2,y+j*d/2,z+k*h/2) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    return create(name,vs,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],kind)
def cylinder(name,x,y,z,r,h,kind,n=10,head=False,ends=(True,True)):
    vs=[]
    for j in [-1,1]:
        for i in range(n):
            angle=tau*i/n
            a=r*cos(angle);b=r*sin(angle)
            vs.append((x+a,y+j*h/2,z-b) if head else (x+a,y+b,z+j*h/2))
    fs=[(i,(i+1)%n,n+(i+1)%n,i+n) for i in range(n)]
    if ends[0]:fs.append(tuple(reversed(range(n))))
    if ends[1]:fs.append(tuple(range(n,n*2)))
    return create(name,vs,fs,kind,range(n) if n>=8 else ())
def rounded(poly,r,n=4):
    # Poly is CCW in the XZ plane. Offset neighbouring edges to find each
    # centre, then sweep the arc around it. The aluminium follows the foil.
    out=[]
    for i,point in enumerate(poly):
        a,b,c=map(Vector,(poly[i-1],point,poly[(i+1)%len(poly)]))
        u=(a-b).normalized();v=(c-b).normalized()
        ctr=b+(u+v).normalized()*r/sin(u.angle(v)/2)
        start=math.atan2(u.x,-u.y)
        end=math.atan2(-v.x,v.y)
        diff=(end-start)%tau
        for j in range(n+1):
            t=start+diff*j/n
            out.append((ctr.x+r*cos(t),ctr.y+r*sin(t)))
    return out
def outline(shape,w,h,r,offset):
    x=w/2-offset
    y=h/2-offset
    if shape=='round':
        return [(x*cos(tau*i/48),y*sin(tau*i/48)) for i in range(48)]
    if shape=='triangle':
        # A true inward parallel is essential at the two bottom corners.
        x=w/2-sqrt(3)*offset
        return rounded([(-x,-y),(x,-y),(0,h/2-2*offset)],r-offset,6)
    return rounded([(-x,-y),(x,-y),(x,y),(-x,y)],r-offset,3)
def skin(name,edge,depth,kind,back=False):
    # A centre fan keeps triangles well conditioned in world space even
    # 24 km from the start. Give each side its own, perfectly flat normal.
    n=len(edge)
    faces=[(n,i,(i+1)%n) for i in range(n)]
    if back:faces=[f[::-1] for f in faces]
    return create(name,[(x,depth,z) for x,z in edge]+[(0,depth,0)],faces,kind)
def panel(shape,w,h,r):
    front=outline(shape,w,h,r,.004)
    sheet=skin('Foil / sealed face',front,0,0)
    uv=sheet.data.uv_layers.new(name='Screenprint')
    for loop in sheet.data.loops:
        x,_,z=sheet.data.vertices[loop.vertex_index].co
        uv.data[loop.index].uv=(x/w+.5,z/h+.5)
    vs=[];fs=[];mi=[]
    n=len(front)
    for ring,(offset,depth,m) in enumerate([(.004,0,0),(0,.003,2),(0,.018,2),(.003,.021,2),(.014,.021,1),(.018,.008,4)]):
        edge=outline(shape,w,h,r,offset)
        vs.extend((x,depth,z) for x,z in edge)
        if ring:
            for i in range(n):
                j=(i+1)%n
                k=(ring-1)*n
                fs.append((k+i,k+n+i,k+n+j,k+j))
                mi.append(m)
    create('Alloy / rolled perimeter',vs,fs,mi)
    skin('Alloy / backpan',edge,.008,3,True)
def mount(width,z,xs):
    # A folded rail is bonded to the unpierced back. Only the two pins
    # pass through the removable saddle, leaving the printed foil intact.
    for x in xs:
        section=[(.007,-.021),(.013,-.028),(.034,-.028),(.041,-.021),
                 (.041,.021),(.034,.028),(.013,.028),(.007,.021)]
        vs=[(x+s*width*.5,d,z+dz) for s in (-1,1) for d,dz in section]
        fs=[(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)]
        fs.extend([tuple(reversed(range(8))),tuple(range(8,16))])
        create('Clamp / folded rail',vs,fs,[1]*8+[4,4])
        box('Clamp / saddle',x,.054,z,.131,.028,.057,4)
        box('Clamp / tie plate',x,.139,z,.126,.014,.043,5)
        for side in (-1,1):
            u=x+.048*side
            cylinder('Clamp / shank',u,.106,z,.006,.087,4,4,True,(False,False))
            cylinder('Clamp / hex nut',u,.151,z,.01,.011,2,6,True,(False,True))
def export(name,w,h,r=0):
    # Separate the distant silhouette from the fittings. Store tenths of a mm,
    # including exact control for the two cut ends of the telescoping posts.
    xyz=[];idx=[];detail=[];keys={}
    for o in collection.objects:
        me=o.data
        me.calc_loop_triangles()
        target=idx if o.name.startswith(('Foil /','Alloy / backpan','Post / telescoping')) else detail
        for f in me.loop_triangles:
            for v_id in f.vertices:
                v=me.vertices[v_id].co
                key=tuple(round(q*10000) for q in (v.x,v.z,v.y))+(f.material_index,)
                if key not in keys:
                    keys[key]=len(keys)
                    xyz.extend(key)
                target.append(keys[key])
    assert len(xyz)==len(keys)*4
    data[name]=dict(w=w,h=h,r=r,v=xyz,i=idx+detail,far=len(idx))
    print(name,len(keys),'positions',(len(idx)+len(detail))//3,'triangles,',len(idx)//3,'far')
data={}
for slot,name,w,h,shape,r in [
    (-4.65,'chevron',.654,.802,'rect',.039),
    (-3.55,'warning',1.064,1.064*sqrt(3)/2,'triangle',.059),
    (-2.41,'speed',.712,.712,'round',.356),
    (-1.41,'distance',.818,.299,'rect',.042),
    (-.33,'tunnel',.872,.926,'rect',.054),
    (1.81,'direction',2.815,.864,'rect',.064)]:
    collection=bpy.data.collections.new('Lamina / '+name)
    sc.collection.children.link(collection)
    panel(shape,w,h,r)
    mounts=[-.88,.88] if w>2 else [0]
    # The upper rail on a triangle has less than half the available width
    # of the lower one, including allowance for an oblique approach.
    clamps=[(0,.439)] if name=='distance' else [(-.242,.566),(.105,.207)] if name=='warning' else [
        (s*.225,min(w*.537,.815)) for s in [-1,1]]
    for q,width in clamps:mount(width,h*q,mounts)
    export(name,w,h,r)
slot=4.2
collection=bpy.data.collections.new('Sostegno / single galvanized post')
sc.collection.children.link(collection)
cylinder('Post / telescoping tube',0,.1,-.5,.035,1,1,10,ends=(False,True))
cylinder('Post / gasket',0,.1,-.009,.037,.018,6,8,ends=(True,False))
cylinder('Post / cap',0,.1,.002,.038,.006,2,8,ends=(False,True))
export('post',.07,1)
slot=4.62
collection=bpy.data.collections.new('Sostegno / foot')
sc.collection.children.link(collection)
cylinder('Foot / skirt',0,.1,.028,.058,.19,3,ends=(False,False))
cylinder('Foot / ring',0,.1,.131,.061,.019,2,8)
cylinder('Foot / collar',0,.1,.154,.044,.03,4,8,ends=(False,True))
cylinder('Foot / through-pin',0,.1,.067,.011,.141,5,6,True)
export('base',.122,.169)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.file_preview_type='NONE'
for screen in bpy.data.screens:
    for area in screen.areas:
        for view in area.spaces:
            if view.type=='FILE_BROWSER' and view.params:view.params.directory=b'//'
            if view.type!='VIEW_3D':continue
            view.region_3d.view_distance=8.2
            view.region_3d.view_location=(0,0,-.17)
            view.region_3d.view_rotation=Euler((1.37,0,pi-.16),'XYZ').to_quaternion()
            view.shading.color_type='MATERIAL'
            view.shading.show_cavity=True
            view.overlay.show_overlays=False
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art/Segnali.blend'),compress=True)
(ROOT/'src/sign-kits.js').write_text('// Generated from art/Segnali.blend by art/segni.py. Local integer units = 0.1 mm.\nexport const kits='+json.dumps(data,separators=(',',':'))+'\n',encoding='utf8',newline='\n')
