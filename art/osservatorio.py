"""Osservatorio delle Aquile, an original mountain telescope and stone belvedere.
Run in Blender background with --threads 1 --factory-startup --python-exit-code 1.
Geometry export only. Local +X is the road side of the observatory, +Y runs
along the survey tangent. The camera approaches from -Y on the viaduct.
"""
import bpy
import numpy as np
from math import *
from mathutils import Vector
from contextlib import contextmanager
from pathlib import Path
import struct

EAST,NORTH,LEVEL,ANGLE=109.25130545,17297.05876867,307.68697979,-.31723096785
EQUATOR,BASE,PITCH,SLOT=10.414,.310,.481,1.876
RADIUS=6.68
ROOT=Path(__file__).resolve().parents[1]
MODEL=ROOT/'public'/'models'/'osservatorio.bin'
PLASTER,STONE,COPPER,IRON,GLASS,ZINC,OBJECTIVE,BRASS,ROOF,LAMP,TIMBER,SHADOW=range(12)
CREAM=(244,226,180)
PEARL=(244,238,222)
LIME=(222,211,182)
PLINTH=(134,128,112)
GRANITE=(117,119,111)
TAUPE=(151,142,124)
ONYX=(30,36,39)
SHADE=(58,52,43)
NIGHT=(21,38,57)
SMOKE=(59,92,109)
LAPIS=(56,104,141)
JADE=(53,104,95)
DARK=(43,67,65)
PATINA=(83,135,125)
BRONZE=(155,89,54)
GOLD=(235,175,82)
COPPI=(183,86,57)
CARMINE=(223,80,54)
AMBER=(249,195,89)
OAK=(128,78,50)
TEAK=(87,57,38)
SILVER=(193,202,202)
ALU=(227,233,229)
WHITE=(250,247,233)
def tint(rgb,s):return tuple(max(0,min(255,round(a*s))) for a in rgb)
def rotate(x,y,a):return x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)

bpy.ops.wm.read_factory_settings(use_empty=True)
pref=bpy.context.preferences.filepaths
pref.save_version=0
if hasattr(pref,'file_preview_type'):pref.file_preview_type='NONE'
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene['Site']='Bhor Ghat, 18 234 m, left setback 20.4 m'
scene['Origin']=(EAST,NORTH,LEVEL,ANGLE)
scene['Model source']='art/osservatorio.py'
scene.frame_start=1;scene.frame_end=720
collections={}
def folder(name):
    if name not in collections:
        c=bpy.data.collections.new(name)
        scene.collection.children.link(c)
        collections[name]=c
    return collections[name]

# Real joint hierarchy in the editable master file. The runtime keeps these
# four rigid parts in a single draw and applies the same pivots on the GPU.
ARM='05   /   Motori'
def axis(name,parent=None):
    slot=bpy.data.objects.new(name,None)
    slot.empty_display_type='ARROWS'
    slot.empty_display_size=.6
    folder(ARM).objects.link(slot)
    if parent:slot.parent=parent
    return slot
dome=axis('Azimuth bearing')
dome.location.z=EQUATOR
lens=axis('Optical axis • altitude',dome)
left=axis('West shutter',dome)
right=axis('East shutter',dome)
parents=[None,dome,lens,left,right]
def pose(t):
    # All four moves pass through the export pose at t=0.
    dome.rotation_euler.z=BASE+.292*sin(t*tau/30)
    lens.rotation_euler.x=pi*.5-PITCH-.174*sin(t*tau/15)
    left.location.x=.176*(1.-cos(t*tau/15))
    right.location.x=-left.location.x
pose(0)
bpy.context.view_layer.update()
def animate():
    for frame in range(1,722,6):
        pose((frame-1)/24)
        dome.keyframe_insert('rotation_euler',index=2,frame=frame)
        lens.keyframe_insert('rotation_euler',index=0,frame=frame)
        left.keyframe_insert('location',index=0,frame=frame)
        right.keyframe_insert('location',index=0,frame=frame)
    # Check the evaluated Blender transforms against the analytical pivots.
    for frame in [1,91,181,451,541,721]:
        scene.frame_set(frame)
        t=(frame-1)/24
        az=BASE+.292*sin(t*tau/30)
        angle=PITCH+.174*sin(t*tau/15)
        depth=cos(angle)*9.21
        target=Vector((sin(az)*depth,-cos(az)*depth,EQUATOR+sin(angle)*9.21))
        actual=lens.matrix_world@Vector((0,0,9.21))
        assert (target-actual).length<.00005
        assert abs(left.location.x-.176*(1.-cos(t*tau/15)))<.00002
        assert abs(right.location.x+left.location.x)<.00002
    scene.frame_set(1)
    assert all(o.type in ('MESH','EMPTY') for o in scene.objects)

def surface(name,rough,metal,coat=0.,light=0.):
    # Retain material slots in the editable master. The batch packs a
    # surface index at each vertex so the browser needs just one material.
    mat=bpy.data.materials.new('Aquile • '+name)
    if mat.node_tree is None:mat.use_nodes=True
    nodes=mat.node_tree.nodes
    paint=nodes.new('ShaderNodeVertexColor')
    paint.layer_name='Pigment'
    paint.location=(-401,316)
    inputs=nodes.get('Principled BSDF').inputs
    mat.node_tree.links.new(paint.outputs['Color'],inputs['Base Color'])
    inputs['Roughness'].default_value=rough
    inputs['Metallic'].default_value=metal
    if coat:inputs['Coat Weight'].default_value=coat
    if light:
        mat.node_tree.links.new(paint.outputs['Color'],inputs['Emission Color'])
        inputs['Emission Strength'].default_value=light
    return mat
finishes=[
    surface('Limewash',.834,0.),surface('Local granite',.789,0.),
    surface('Verdigris',.429,.46),surface('Ironwork',.354,.64),
    surface('Window glass',.122,.41,.69),surface('Zinc',.327,.455,.18),
    surface('Blue optical coating',.055,.44,.912),surface('Brass',.264,.795),
    surface('Terracotta',.694,0.),surface('Lantern',.267,.067,.4,1.81),
    surface('Stained timber',.516,.03),surface('Arch recess',.955,0.)]
DATA=[]
BASEMENT='01   /   Belvedere'
STATION='02   /   Osservatorio'
DOME='03   /   Cupola'
TUBE='04   /   Telescopio'

class Kit:
    def __init__(self,id,where=STATION,rig=0):
        self.id,self.where,self.rig=id,where,rig
        self.points=[];self.faces=[];self.kind=[];self.colors=[];self.custom=[]
        self.frame=0.,0.,0.,0.
    def p(self,v):
        x,y,z,a=self.frame
        u,w=rotate(v[0],v[1],a)
        return x+u,y+w,z+v[2]
    @contextmanager
    def at(self,x=0.,y=0.,z=0.,a=0.):
        old=self.frame
        self.frame=(*self.p((x,y,z)),old[3]+a)
        try:yield
        finally:self.frame=old
    def face(self,points,c,t=PLASTER,ao=None,norm=None):
        k,v=len(points),len(self.points)
        self.faces.append(range(v,v+k))
        self.points.extend(map(self.p,points))
        self.colors.extend([c]*k if ao is None else [tint(c,f) for f in ao[:k]])
        self.kind.extend([t]*k)
        if norm is None:self.custom.extend([(0.,0.,0.)]*k)
        else:
            for x,y,z in norm:self.custom.append((*rotate(x,y,self.frame[3]),z))
    def front(self,x,y,z,w,h,c,t=PLASTER,ao=None):
        a,b=x-w*.5,x+w*.5
        self.face([(a,y,z),(b,y,z),(b,y,z+h),(a,y,z+h)],c,t,ao)
    def box(self,x,y,z,w,d,h,c,t=PLASTER,sides='frlbt',ao=(.762,.762,1.,1.)):
        a,b=x-w*.5,x+w*.5;l,r=y-d*.5,y+d*.5;k=z+h
        if 'f' in sides:self.front(x,l,z,w,h,c,t,ao)
        if 'r' in sides:self.face([(b,l,z),(b,r,z),(b,r,k),(b,l,k)],c,t,ao)
        if 'b' in sides:self.face([(b,r,z),(a,r,z),(a,r,k),(b,r,k)],c,t,ao)
        if 'l' in sides:self.face([(a,r,z),(a,l,z),(a,l,k),(a,r,k)],c,t,ao)
        if 't' in sides:self.face([(a,l,k),(b,l,k),(b,r,k),(a,r,k)],c,t)
        if 'u' in sides:self.face([(a,r,z),(b,r,z),(b,l,z),(a,l,z)],tint(c,.704),t)
    def rod(self,p,q,r,c,t=IRON,k=4,r2=None):
        a,b=Vector(p),Vector(q)
        axis=(b-a).normalized()
        up=Vector((0,0,1)) if abs(axis.z)<.87 else Vector((1,0,0))
        left=axis.cross(up).normalized()
        down=axis.cross(left)
        def f(i):
            ang=tau*(i+.5)/k
            return left*cos(ang)+down*sin(ang)
        v=r2 if r2 is not None else r
        for i in range(k):
            l,n=f(i),f(i+1)
            self.face([a+l*r,a+n*r,b+n*v,b+l*v],c,t)
    def lathe(self,profile,c,t=IRON,k=24,smooth=True,offset=0):
        # A revolving cross section about local +Z, in (radius, height).
        def p(j,ring):
            r,z=ring
            return (r*cos(tau*j/k+offset),r*sin(tau*j/k+offset),z)
        for a,b in zip(profile,profile[1:]):
            ca,cb=a[:2],b[:2]
            slope=cb[1]-ca[1],ca[0]-cb[0]
            m=hypot(*slope)
            def n(j):return p(j,(slope[0]/m,slope[1]/m))
            for i in range(k):
                q=[p(i,ca),p(i+1,ca),p(i+1,cb),p(i,cb)]
                normals=[n(i),n(i+1),n(i+1),n(i)] if smooth else None
                if cb[0]==0:
                    q.pop()
                    if smooth:normals.pop()
                if ca[0]==0:
                    q.pop(0)
                    if smooth:normals.pop(0)
                ao=a[2] if len(a)>2 else 1.
                bo=b[2] if len(b)>2 else 1.
                self.face(q,c,t,(ao,ao,bo,bo),normals)
    def save(self):
        n=len(self.points)
        assert n==len(self.kind)==len(self.colors)==len(self.custom)
        mesh=bpy.data.meshes.new(self.id)
        mesh.from_pydata(self.points,[],self.faces);mesh.update()
        obj=bpy.data.objects.new(self.id,mesh)
        folder(self.where).objects.link(obj)
        if self.rig:obj.parent=parents[self.rig]
        obj['Joint index']=self.rig
        slots={key:i for i,key in enumerate(sorted(set(self.kind)))}
        for key in slots:mesh.materials.append(finishes[key])
        groups=np.array([slots[self.kind[face[0]]] for face in self.faces],np.int32)
        mesh.polygons.foreach_set('material_index',groups)
        rgb=np.asarray(self.colors,np.float32)
        color=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
        rgba=np.ones((n,4),np.float32)
        rgba[:,:3]=np.power(rgb/255.,2.2)
        color.data.foreach_set('color',rgba.ravel())
        mesh.attributes.new('_surface','INT','POINT').data.foreach_set('value',np.asarray(self.kind,np.int32))
        mesh.calc_loop_triangles()
        xyz=np.empty(n*3,np.float32);normal=np.empty(n*3,np.float32)
        mesh.vertices.foreach_get('co',xyz)
        mesh.vertices.foreach_get('normal',normal)
        inds=np.empty(len(mesh.loop_triangles)*3,np.int32)
        mesh.loop_triangles.foreach_get('vertices',inds)
        custom=np.asarray(self.custom,np.float32)
        normal=normal.reshape(-1,3)
        mask=(custom**2).sum(axis=1)>.0001
        normal[mask]=custom[mask]
        if mask.any():
            mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
            mesh.normals_split_custom_set_from_vertices(normal.tolist())
        if self.rig:
            mat=np.array(parents[self.rig].matrix_world)
            xyz=xyz.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
            normal=normal@mat[:3,:3].T
        else:xyz=xyz.reshape(-1,3)
        assert np.isfinite(xyz).all() and np.max(np.abs(xyz))<127.98
        assert np.min(np.linalg.norm(normal,axis=1))>.93
        fmt=np.dtype([('p','<i2',3),('n','i1',3),('t','u1'),('rgb','u1',3),('rig','u1')])
        vertices=np.zeros(n,dtype=fmt)
        vertices['p']=np.rint(xyz*256)
        vertices['n']=np.rint(normal*127)
        vertices['t']=self.kind
        vertices['rgb']=rgb
        vertices['rig']=self.rig
        DATA.append((vertices,inds))
        print(self.id,n,'vertices',len(inds)//3,'triangles')

def pack():
    vertices=[];indices=[];total=0
    for v,i in DATA:
        vertices.append(v);indices.append(i+total);total+=len(v)
    assert total<65536
    idx=np.concatenate(indices).astype('<u2')
    header=struct.pack('<4sII8f',b'OBS1',total,len(idx),EAST,NORTH,LEVEL,ANGLE,EQUATOR,BASE,PITCH,SLOT)
    MODEL.write_bytes(header+b''.join(v.tobytes() for v in vertices)+idx.tobytes())
    print('Single batch:',total,'vertices',len(idx)//3,'triangles',MODEL.stat().st_size,'bytes')

# ----- The opening dome -----------------------------------------------------
# The slit has truly parallel sides. Rather than trimming a longitude wedge,
# these arcs run over the dome from the foreground to the far spring line.
NARC=20
STOP=13
def roof_point(x,beta,r):
    a=sqrt(max(0.,r*r-x*x))
    return (x,-a*cos(beta),a*sin(beta))
def sector(g,x1,x2,r,c,t,start=0,end=NARC):
    def p(i,x):return roof_point(x,i*pi/NARC,r)
    for i in range(start,end):
        pts=[p(i,x1),p(i,x2),p(i+1,x2),p(i+1,x1)]
        if abs(x1)==r:pts.pop()
        if abs(x2)==r:pts.pop(2)
        normals=[tuple(a/r for a in v) for v in pts]
        g.face(pts,c,t,[(.879+.121*min(1,v[2]*.94)) for v in pts],normals)
def rim(g,x,r1,r2,c,t,start=0,end=STOP):
    for i in range(start,end):
        a,b=i*pi/NARC,(i+1)*pi/NARC
        g.face([roof_point(x,a,r1),roof_point(x,a,r2),roof_point(x,b,r2),
                roof_point(x,b,r1)],c,t,(.47,1.,1.,.47))

def cover():
    g=Kit('Cupola • standing seam zinc',DOME,1)
    start=asin(SLOT/RADIUS)
    for s in (-1,1):
        for i in range(10):
            a=start+(.5*pi-start)*i/10
            b=start+(.5*pi-start)*(i+1)/10
            x1=RADIUS*sin(a);x2=RADIUS*sin(b) if i<9 else RADIUS
            sector(g,*sorted((s*x1,s*x2)),RADIUS,tint(ALU,.966+.034*((i*7)%4)/3),ZINC)
            if i not in (0,9):
                # Folded metal joints running over the crown.
                sector(g,s*x1-.028,s*x1+.028,RADIUS+.025,SILVER,ZINC)
        rim(g,s*SLOT,RADIUS-.287,RADIUS+.105,ONYX,IRON)
        sector(g,s*SLOT-.073,s*SLOT+.073,RADIUS+.124,PATINA,COPPER,0,STOP)
        sector(g,s*SLOT-.177,s*SLOT+.177,RADIUS+.152,LIME,ZINC,STOP,NARC)
        for i in range(6):
            # The shutter drive rolls over narrow guide shoes.
            beta=(i+.244)*pi*STOP/NARC/6
            p=roof_point(3.43*s,beta,RADIUS+.083)
            g.rod((p[0]-.155,p[1],p[2]),(p[0]+.155,p[1],p[2]),.24,ONYX,IRON,5)
    for i in range(4):
        sector(g,SLOT*(.5*i-1.),SLOT*(.5*i-.5),RADIUS,ALU,ZINC,STOP,NARC)
    beta=STOP*pi/NARC
    for i in range(8):
        x1=SLOT*(i*.25-1);x2=x1+SLOT*.25
        g.face([roof_point(x1,beta,RADIUS-.311),roof_point(x2,beta,RADIUS-.311),
                roof_point(x2,beta,RADIUS+.183),roof_point(x1,beta,RADIUS+.183)],DARK,IRON)
    # A rotating skirt above the roller track.
    g.lathe([(6.43,-.293),(6.801,-.223),(6.792,.124),(6.636,.27)],SILVER,ZINC,40)
    g.lathe([(6.828,-.214),(6.828,-.098)],CARMINE,COPPER,40)
    g.save()
    for s in (-1,1):
        g=Kit('Portello • '+('ovest' if s<0 else 'est'),DOME,3 if s<0 else 4)
        r=RADIUS+.41
        for i in range(3):
            a,b=SLOT+i*.568,SLOT+(i+1)*.568
            sector(g,*sorted((s*a,s*b)),r,tint(BRONZE,.984+.064*i) if i==0 else PEARL,
                   COPPER if i==0 else ZINC,0,STOP)
        for u in (SLOT,SLOT+1.704):
            x=s*u
            rim(g,x,r-.166,r+.054,ONYX,IRON)
            sector(g,x-.047,x+.047,r+.057,SILVER,IRON,0,STOP)
        for i in range(5):
            beta=i*pi*STOP/NARC/5+.037
            a=roof_point(s*(SLOT-.016),beta,r+.043);b=roof_point(s*(SLOT+1.729),beta,r+.043)
            g.rod(a,b,.064,SILVER,IRON,4)
        g.save()

def telescope():
    g=Kit('Rifrattore • brass objective cell',TUBE,2)
    # A hollow baffle over a recessed blue doublet. The outer objective
    # cell and its felt gasket are separate from the concentric glass.
    g.lathe([(.648,-2.681),(.914,-2.189),(.921,2.31),(.812,3.257),
             (.786,5.721),(.826,7.613),(.974,8.084),(.984,8.951)],WHITE,ZINC,18)
    g.lathe([(.991,8.486),(1.046,8.528),(1.044,9.156),(1.111,9.214),
             (1.107,9.491),(.942,9.505)],GOLD,BRASS,20)
    g.lathe([(.944,9.503),(.901,9.466),(.902,9.16),(.821,9.123)],ONYX,IRON,20)
    g.lathe([(.823,9.125),(.647,9.167),(.321,9.195),(0,9.21)],LAPIS,OBJECTIVE,20)
    for z,r,c in [(-1.781,.985,DARK),(1.693,.984,DARK),(5.192,.877,BRONZE),
                  (7.221,.875,DARK),(8.092,1.015,DARK)]:
        g.lathe([(r,z),(r,z+.221)],c,IRON,16)
    for i in range(6):
        with g.at(a=tau*i/6):
            g.rod((0,.894,2.015),(0,.885,7.32),.041,SILVER,IRON)
            g.rod((0,.87,7.322),(0,1.008,8.172),.051,GOLD,BRASS)
    # Offset finder, held by two split collars.
    with g.at(y=-1.108):
        for z in [4.67,6.53]:g.rod((0,.528,z),(0,0,z),.075,DARK,IRON)
        g.lathe([(.123,3.52),(.15,6.815),(.221,7.08),(.221,7.401)],ALU,ZINC,8)
        g.lathe([(.229,7.39),(.229,7.565),(.176,7.58)],GOLD,BRASS,8)
        g.lathe([(.18,7.543),(0,7.553)],LAPIS,OBJECTIVE,8)
    g.rod((-1.21,0,0),(1.21,0,0),.446,ONYX,IRON,7)
    g.save()

# ----- The circular drum and stonework --------------------------------------
def arc(g,y,z,inner,outer,c,t=STONE,k=10,peak=1.,fill=None):
    def p(i,r,d=0):return (r*cos(pi*i/k),y+d,z+peak*r*sin(pi*i/k))
    for j in range(k):
        a,b=p(j,inner),p(j+1,inner)
        g.face([a,p(j,outer),p(j+1,outer),b],tint(c,.96 if j%2 else 1.),t)
        if fill:
            g.face([p(j,inner,.047),p(j+1,inner,.047),(0,y+.047,z)],fill,SHADOW if fill==SHADE else GLASS)
def disk(g,y,z,r,inner,c,t=BRASS,k=16):
    def p(i,d):return (d*cos(tau*i/k),y,z+d*sin(tau*i/k))
    for i in range(k):
        q=[p(i,inner),p(i,r),p(i+1,r),p(i+1,inner)]
        if not inner:q.pop()
        g.face(q,c,t)

def drum():
    g=Kit('Tamburo • Pietra e intonaco')
    # Sixteen flat bays keep the arched casements flush to the plaster.
    R=6.081/cos(pi/16)
    g.lathe([(R,1.016,.656),(R,3.54),(R,6.821,.81)],CREAM,PLASTER,16,False,pi/16)
    g.lathe([(6.475,.017,.462),(6.453,.411,.787),(6.253,.51),(6.248,1.188,.765)],
            TAUPE,STONE,32)
    g.lathe([(6.369,1.154),(6.37,1.391),(6.081,1.453)],PEARL,STONE,32)
    # A cantilevered corbel table carries the service balcony.
    g.lathe([(6.084,6.534),(6.387,6.61),(6.392,6.816),(6.644,6.871),
             (6.723,7.36,.512),(7.536,7.52,.667),(7.547,7.816),(6.2,7.816)],LIME,STONE,32)
    g.lathe([(7.571,7.673),(7.58,7.774)],PATINA,COPPER,32)
    g.lathe([(6.344,7.735,.581),(6.373,8.971,.884),(6.363,9.485,.612)],
            TAUPE,STONE,32)
    g.lathe([(6.364,9.018),(6.665,9.152),(6.682,9.61),(6.5,9.724)],PEARL,STONE,40)
    g.lathe([(6.463,9.586,.816),(6.432,10.327,.57),(0,10.275,.415)],ONYX,IRON,40)
    g.lathe([(6.706,9.349),(6.706,9.426)],BRONZE,COPPER,40)
    for i in range(16):
        with g.at(a=tau*(i+.5)/16):
            g.box(0,-6.184,1.359,.264,.216,5.282,LIME,STONE,'frl',(.837,.837,.94,.94))
            g.box(0,-6.245,6.179,.483,.247,.328,PEARL,STONE,'frl')
            g.rod((0,-6.615,6.963),(0,-7.344,7.55),.171,TAUPE,STONE)
            g.box(0,-6.365,8.268,.816,.09,.421,ONYX,IRON,'frlt')
            g.front(0,-6.416,8.427,.812,.049,SILVER,IRON)
    g.save()

def balcony():
    g=Kit('Ballatoio • railings and maintenance ladder')
    def edge(r,a,z):return r*sin(a),-r*cos(a),z
    for i in range(40):
        a,b=tau*i/40,tau*(i+1)/40
        g.rod(edge(7.418,a,7.804),edge(7.418,a,8.926),.054,DARK,IRON)
        g.rod(edge(7.418,a,8.894),edge(7.418,b,8.894),.064,PATINA,COPPER)
        g.rod(edge(7.418,a,8.353),edge(7.418,b,8.353),.043,DARK,IRON,3)
        if i not in (0,1,2,3,4,39):
            mid=(a+b)*.5
            g.rod(edge(7.394,a,7.931),edge(7.401,mid,8.336),.034,DARK,IRON,3)
            g.rod(edge(7.401,mid,8.336),edge(7.394,b,7.931),.034,DARK,IRON,3)
    with g.at(a=-1.228):
        for side in (-1,1):
            x=.373*side
            g.rod((x,-7.648,.098),(x,-7.648,8.891),.052,PATINA,COPPER)
            for z in [1.315,3.842,6.802]:
                g.rod((x,-7.648,z),(x,-6.089,z),.054,DARK,IRON)
        for i in range(23):
            z=.396+i*.325
            g.rod((-.384,-7.648,z),(.384,-7.648,z),.042,SILVER,IRON,3)
    g.save()

def casement(g,ornate=True):
    lo=1.862 if ornate else 1.17
    top=4.66 if ornate else 3.344
    h=top-lo
    g.front(0,-.021,lo,1.601,h,SHADE,SHADOW)
    g.front(0,-.053,lo+.091,1.193,h-.091,SMOKE,GLASS,(.715,.715,1.,1.))
    for side in (-1,1):
        g.box(.714*side,-.125,lo-.003,.156,.226,h+.012,PEARL,STONE,'frl')
        g.front(.928*side,-.051,lo,.261,h,JADE,TIMBER)
        for z in [lo+.48,top-.429]:
            g.front(.929*side,-.065,z,.251,.091,DARK,IRON)
    g.front(0,-.091,lo,.058,h,LIME)
    for z in [lo+h*.458,top-.081]:g.front(0,-.091,z,1.258,.071,LIME)
    g.box(0,-.116,lo-.181,1.802,.401,.203,LIME,STONE,'frlt')
    if ornate:
        arc(g,-.233,top,.641,.797,PEARL,STONE,8,1.,SMOKE)
        g.box(0,-.182,top+.584,.217,.21,.289,LIME,STONE,'frlt')
        g.rod((0,-.238,top),(0,-.238,top+.639),.036,LIME,STONE)
    else:g.box(0,-.149,top-.019,1.782,.327,.218,LIME,STONE,'frlt')

def entrance():
    g=Kit('Portale • bronze compass and fanlight')
    for i in [0,*range(7,16)]:
        with g.at(a=tau*i/16):
            with g.at(y=-6.082):casement(g)
    # The portal faces the viaduct, one bay east of the survey tangent.
    g.frame=(0.,0.,0.,pi/8)
    with g.at(y=-6.014):
        # The plinth and the perimeter stone course pass behind the oak doors.
        g.box(0,-.284,1.079,3.492,.738,4.189,TAUPE,STONE,'frlt')
        g.box(0,-.428,1.102,3.175,.638,4.152,LIME,STONE,'frl')
        g.front(0,-.778,1.213,2.273,2.851,TEAK,TIMBER)
        arc(g,-.837,4.058,1.135,1.389,PEARL,STONE,10,.713,SMOKE)
        for i in range(1,6):
            a=pi*i/6
            g.rod((0,-.844,4.06),(1.132*cos(a),-.844,4.058+.793*sin(a)),.034,GOLD,BRASS,3)
        for side in (-1,1):
            x=side*1.351
            g.box(x,-.728,1.12,.335,.415,2.933,PEARL,STONE,'frl')
            for z in [1.146,3.781]:g.box(x,-.745,z,.459,.492,.239,LIME,STONE,'frlt')
            for z,h in [(1.409,.635),(2.221,1.613)]:
                g.front(.541*side,-.796,z,.794,h,OAK,TIMBER)
            g.rod((side*.131,-.827,2.286),(side*.131,-.827,2.807),.044,GOLD,BRASS)
            # Bracket lanterns on the gate piers.
            g.rod((x,-.889,2.618),(x,-1.34,2.861),.053,DARK,IRON)
            g.rod((x,-.894,3.456),(x,-1.34,3.461),.05,DARK,IRON)
            with g.at(x=x,y=-1.342,z=2.803):
                g.lathe([(.056,-.043),(.176,.021)],BRONZE,COPPER,6)
                g.lathe([(.169,.019),(.209,.459)],AMBER,LAMP,6)
                g.lathe([(.257,.446),(.119,.611),(0,.741)],PATINA,COPPER,6)
                for s in (-1,1):
                    g.rod((.134*s,-.072,.022),(.168*s,-.08,.46),.023,DARK,IRON,3)
        for j in range(6):
            g.box(0,-1.082-(5-j)*.426,.078,4.492-.143*j,.469,.189*(j+1),LIME,STONE,'frlt')
        g.box(0,-.782,1.081,2.401,.314,.142,LIME,STONE,'ft')
        # A compass rose set into the keystone above the entrance.
        g.rod((0,-.041,5.589),(0,-.821,5.589),.724,TAUPE,STONE,20,.831)
        disk(g,-.826,5.589,.854,0,PEARL,STONE,24)
        disk(g,-.842,5.589,.756,0,NIGHT,IRON,24)
        disk(g,-.848,5.589,.725,.685,GOLD,BRASS,24)
        def ray(a,r,y):return r*cos(a),y,5.589+r*sin(a)
        for i in range(16):
            a=tau*i/16
            r=.621 if i%4==0 else .568
            g.face([ray(a-.027,r,-.862),ray(a-.021,.686,-.862),
                    ray(a+.021,.686,-.862),ray(a+.027,r,-.862)],GOLD,BRASS)
        for i in range(8):
            a=tau*i/8
            tip=ray(a,.654 if i%2==0 else .474,-.88)
            for s in (-1,1):
                g.face([ray(a,0,-.952),ray(a+s*pi*.125,.173,-.873),tip],GOLD if s<0 else BRONZE,BRASS)
        disk(g,-.96,5.589,.108,0,WHITE,BRASS,8)
    g.save()

# Raised letters, drafted directly as strokes at the scale of the enamel
# plates. Each letter sits in its own tangent plane on the curved handrail.
def inscription():
    g=Kit('Insegna • curved enamel and brass')
    # Coordinates are a five by five grid, read left to right from the top.
    letters={
        'O':['bdjtxvpfb'],
        'S':['edbflntxvu'],
        'E':['eauy','kn'],
        'R':['uabdjnk','my'],
        'V':['afwje'],
        'A':['ukcoy','ko'],
        'T':['ae','cw'],
        'I':['cw']}
    label='OSSERVATORIO'
    for i,letter in enumerate(label):
        with g.at(a=pi/8+(i-5.5)*.084):
            g.box(0,-7.479,7.862,.64,.141,.957,NIGHT,IRON,'frltu')
            for z in [7.869,8.739]:g.front(0,-7.556,z,.639,.069,GOLD,BRASS)
            def point(s):
                j=ord(s)-97
                return ((j%5-2)*.092,8.347+(2-j//5)*.133)
            for path in letters[letter]:
                for first,last in zip(path,path[1:]):
                    x,z=point(first);u,w=point(last)
                    d=.032/hypot(u-x,w-z)
                    a=(u-x)*d;b=(w-z)*d
                    g.face([(x-a+b,-7.569,z-b-a),(u+a+b,-7.569,w+b-a),
                            (u+a-b,-7.569,w+b+a),(x-a-b,-7.569,z-b+a)],WHITE,PLASTER)
    g.save()

def carriage():
    g=Kit('Carro • bearing races, motors and altitude fork',DOME,1)
    # Roller assemblies bridge the copper race and the slotted outer shell.
    for i in range(24):
        with g.at(a=i*tau/24):
            g.box(0,-6.431,-.687,.532,.379,.451,DARK,IRON,'frl')
            g.box(0,-6.637,-.625,.316,.093,.203,BRONZE,COPPER,'frlt')
            g.rod((0,-6.641,-.512),(0,-6.712,-.512),.077,SILVER,IRON,5)
    for s in (-1,1):
        # The fork is stationary in azimuth relative to the moving slit.
        g.box(s*1.614,-.037,-.158,.546,1.523,1.754,PATINA,COPPER)
        g.rod((s*1.611,-.246,1.374),(s*1.238,-.028,.116),.273,BRONZE,COPPER,5)
        g.rod((s*1.319,0,0),(s*1.83,0,0),.619,DARK,IRON,9)
        for j in [1,4,7,10]:
            beta=pi*(j+.41)/NARC
            a=roof_point(s*1.887,beta,RADIUS+.092)
            b=roof_point(s*3.761,beta,RADIUS+.068)
            g.rod(a,b,.092,SILVER,IRON)
    g.save()

def services():
    # Equipment cabinets and a louvred door on the verge side of the lab.
    g=Kit('Officina • maintenance hatch',STATION)
    with g.at(11.636,.171,0,pi*.5):
        g.box(0,-.141,.089,2.089,.27,3.664,PLINTH,STONE,'frlt')
        g.front(0,-.288,.191,1.73,3.209,JADE,TIMBER)
        for s in (-1,1):
            g.front(s*.444,-.303,.348,.694,2.837,DARK,TIMBER)
            for i in range(8):
                g.front(s*.444,-.316,1.637+i*.19,.641,.121,JADE,TIMBER)
            g.rod((s*.106,-.339,1.318),(s*.106,-.339,1.811),.032,GOLD,BRASS)
        g.box(0,-.197,3.741,2.31,.421,.18,LIME,STONE)
        g.box(-1.875,-.177,.172,1.044,.437,1.041,DARK,IRON)
        g.box(-1.875,-.194,1.179,1.116,.467,.167,PATINA,COPPER)
        g.front(-1.875,-.407,.33,.769,.611,PATINA,COPPER)
        g.front(-1.875,-.419,.624,.437,.116,PEARL)
    g.save()

def station():
    g=Kit('Anemometro • meteorology mast',STATION)
    # Ridge mast, wind cups and a tiny red obstruction lamp.
    with g.at(8.041,-1.147,6.732):
        g.rod((0,0,-.331),(0,0,4.578),.093,SILVER,IRON,6,.053)
        for s in (-1,1):
            g.rod((0,0,2.964),(0,s*2.844,-.073),.027,ONYX,IRON,3)
            g.rod((0,0,2.964),(s*2.503,0,-1.621),.027,ONYX,IRON,3)
        g.lathe([(.121,4.518),(.138,4.724),(0,4.824)],CARMINE,LAMP,7)
        g.lathe([(.134,3.669),(.136,4.052)],ONYX,IRON,6)
        for i in range(3):
            with g.at(a=i*tau/3+.228):
                g.rod((0,0,3.877),(1.134,0,3.877),.044,DARK,IRON)
                g.rod((1.123,-.183,3.874),(1.123,.133,3.874),.227,PATINA,COPPER,6,.092)
        g.rod((-.832,0,3.129),(.837,0,3.129),.048,SILVER,IRON)
        g.box(.739,0,2.963,.417,.289,.302,PEARL,LAMP)
    g.save()

# ----- Alpine laboratory, meridian instrument and retaining walls -----------
def laboratory():
    g=Kit('Laboratorio • shuttered east wing')
    with g.at(x=8.037,y=1.451):
        w,d=3.588,5.271
        g.box(0,0,.071,w*2,d*2,4.274,CREAM,PLASTER,'frlb',(.637,.637,.94,.94))
        g.box(0,0,.041,w*2+.166,d*2+.143,.672,PLINTH,STONE,'frlb')
        g.box(0,0,4.101,w*2+.316,d*2+.338,.295,LIME,STONE,'frlb')
        for side in (-1,1):
            with g.at(y=d*side,a=pi if side>0 else 0):
                for x in [-2.167,0.,2.167]:
                    with g.at(x=x):casement(g,False)
            g.face([(-w,d*side,4.281),(w,d*side,4.281),(0,d*side,6.476)],LIME)
            q=[(side*4.033,-5.922,4.188),(side*4.033,5.922,4.188),
               (0,5.922,6.687),(0,-5.922,6.687)]
            g.face(q if side>0 else q[::-1],COPPI,ROOF)
            for y in [-5.91,5.91]:
                g.rod((side*4.039,y,4.101),(0,y,6.619),.138,TEAK,TIMBER)
                g.rod((side*4.039,y,4.246),(0,y,6.762),.082,LIME,STONE)
            g.rod((side*4.011,-5.989,4.148),(side*4.011,5.982,4.148),.139,PATINA,COPPER)
        g.rod((0,-6.021,6.724),(0,6.047,6.724),.168,LIME,STONE,5)
        with g.at(x=w,a=pi*.5):
            for x in [-3.84,1.28,3.84]:
                with g.at(x=x):casement(g,False)
            for s in (-1,1):
                g.rod((4.992*s,-.171,.119),(4.992*s,-.171,3.944),.098,BRONZE,COPPER)
                g.rod((4.992*s,-.171,3.944),(4.992*s,-.411,4.139),.098,BRONZE,COPPER)
        with g.at(y=-5.32):
            disk(g,-.017,5.223,.614,0,PEARL,STONE)
            disk(g,-.037,5.223,.479,0,DARK,IRON)
            for i in range(-2,3):
                g.front(0,-.074,5.223+i*.166-.028,.937-.084*abs(i),.064,JADE,TIMBER)
        with g.at(x=1.784,y=2.68,z=4.681):
            g.box(0,0,0,.994,.877,2.966,PLINTH,STONE)
            g.box(0,0,2.913,1.119,1.006,.161,LIME,STONE)
            g.box(0,0,3.051,.844,.729,.293,ONYX,SHADOW)
            g.box(0,0,3.327,1.278,1.119,.174,COPPI,ROOF)
    g.save()

def armillary():
    g=Kit('Sfera armillare • meridians',BASEMENT)
    with g.at(x=-5.664,y=-7.486):
        g.box(0,0,.058,1.676,1.651,.363,PLINTH,STONE)
        g.box(0,0,.417,1.321,1.298,.981,TAUPE,STONE)
        g.box(0,0,1.373,1.516,1.509,.238,LIME,STONE)
        g.lathe([(.563,1.603),(.364,1.856),(.142,2.061)],BRONZE,BRASS,8)
        r=1.161
        for ring in range(3):
            def p(t):
                x,y=cos(t)*r,sin(t)*r
                if ring==0:return (x,0,y+3.173)
                if ring==1:return (0,x,y+3.173)
                return (x*.865,y,x*.501+3.173)
            for j in range(20):
                g.rod(p(tau*j/20),p(tau*(j+1)/20),.057 if ring==2 else .044,
                      PATINA if ring==1 else GOLD,BRASS,3)
        g.lathe([(.07,2.893),(.244,3.03),(.278,3.149),(.194,3.396),(0,3.469)],GOLD,BRASS,8)
        g.rod((-.811,0,4.572),(.811,0,1.774),.058,BRONZE,BRASS,5)
    g.save()

def lantern(g,x,y,h):
    with g.at(x,y):
        g.box(0,0,.061,.477,.452,.617,TAUPE,STONE)
        g.rod((0,0,.603),(0,0,h),.113,ONYX,IRON,5,.071)
        g.lathe([(.091,h-.22),(.276,h-.031)],DARK,IRON,5)
        g.lathe([(.231,h-.048),(.321,h+.582)],AMBER,LAMP,5)
        g.lathe([(.398,h+.561),(.166,h+.862),(0,h+.925)],PATINA,COPPER,5)
        for side in (-1,1):
            g.rod((side*.196,-.125,h-.047),(side*.236,-.168,h+.584),.031,ONYX,IRON,3)

def terrace():
    # The belvedere sits on a steep shoulder. Footings deepen toward the
    # edge of the cliff and an apron meets the existing verge on the east.
    g=Kit('Belvedere • retaining arches and apron',BASEMENT)
    q=[(-4.463,-11.634),(6.379,-11.634),(12.391,-7.545),(12.391,8.589),
       (8.468,10.946),(-5.347,10.946),(-9.827,5.772),(-9.827,-6.228)]
    def floor(x):return -44 if x< -7 else -26 if x<1 else -14
    g.face([(x,y,.081) for x,y in q],TAUPE,STONE)
    for i,((x,y),(u,v)) in enumerate(zip(q,q[1:]+q[:1])):
        g.face([(x,y,floor(x)),(u,v,floor(u)),(u,v,-5.641),(x,y,-5.641)],GRANITE,STONE,
               (.581,.619,.836,.792))
        length=hypot(u-x,v-y)
        with g.at((x+u)/2,(y+v)/2,0,atan2(v-y,u-x)):
            g.front(0,0,-5.643,length,5.652,PLINTH,STONE,(.748,.763,.851,.823))
            g.box(0,.026,-.355,length+.131,.495,.443,LIME,STONE,'frlt')
            g.box(0,-.014,-.696,length+.149,.402,.388,TAUPE,STONE,'frl')
            if i==2:continue
            k=round(length/3.52)
            for j in range(k):
                mid=(j+.5)*length/k-length*.5
                with g.at(x=mid):
                    z=-2.847
                    r=.369*length/k
                    g.front(0,-.038,-5.573,2*r,5.58+z,SHADE,SHADOW,(.41,.454,.602,.623))
                    arc(g,-.082,z,r,r+.321,TAUPE,STONE,7,.872,SHADE)
                    for s in (-1,1):g.front((r+.155)*s,-.074,-5.591,.331,5.61+z,TAUPE,STONE)
            g.box(0,.103,.069,length+.105,.343,.211,LIME,STONE,'frlt')
            for z,c in [(.604,DARK),(1.095,PATINA)]:
                g.rod((-length*.5,.087,z),(length*.5,.087,z),.064,c,IRON)
            spans=ceil(length/1.981)
            for j in range(spans):
                cx=j*length/spans-length*.5
                if j==0:
                    g.box(cx+.08,.086,.129,.451,.463,1.015,LIME,STONE)
                    g.box(cx+.08,.086,1.109,.534,.514,.116,PEARL,STONE)
                else:g.rod((cx,.087,.234),(cx,.087,1.141),.063,DARK,IRON)
    g.box(13.187,-4.126,-3.817,3.064,4.349,3.876,PLINTH,STONE)
    g.box(13.254,-4.126,-.176,3.119,4.383,.284,LIME,STONE)
    g.box(12.534,-4.113,.081,.217,4.136,.067,TAUPE,STONE)
    for x,y,h in [(-8.99,-5.654,2.921),(4.779,-10.751,2.912),
                  (11.629,-6.932,3.171),(11.844,7.987,3.093),(-5.075,10.339,2.879)]:
        lantern(g,x,y,h)
    g.save()

def build():
    terrace();armillary();drum();balcony();entrance();laboratory()
    cover();telescope();carriage();station();services();inscription()
    pack()
    animate()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'Osservatorio.blend'),compress=True)

if __name__=='__main__':build()
