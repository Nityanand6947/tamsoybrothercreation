"""Porto di Khopoli — boathouse, fishing fleet and island footway.

Run in background Blender with --threads 1 --factory-startup --python-exit-code 1.
Pure mesh construction and binary export. No imported assets, images, bakes,
previews, render jobs, or external dependencies. Local +Y points inland from
the quay. Sea level is Z = 0. The terrain survey uses east, north, elevation.
"""
from pathlib import Path
from math import *
from random import Random
from contextlib import contextmanager
import struct
import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
MODEL=ROOT/'public'/'models'/'porto.bin'
EAST,NORTH,ANGLE=112.,8525.,.452
PLAIN,TIMBER,STONE,COPPI,METAL,HULL,CANVAS,GLASS,LAMP,LEAF,FLAG,ROPE=range(12)
WHITE=(249,241,211)
IVORY=(228,215,181)
SAND=(201,181,143)
MARBLE=(230,220,199)
GNEISS=(131,126,112)
BLUEGREY=(132,150,155)
DARK=(43,42,38)
SOOT=(21,23,21)
OAK=(165,101,57)
PLANK=(167,131,84)
TEAK=(107,67,48)
RED=(219,54,31)
RUST=(168,63,38)
TILE=(196,92,55)
AMBER=(223,159,61)
GOLD=(248,195,99)
BRASS=(185,136,68)
ALLOY=(169,169,152)
ENAMEL=(31,89,109)
GREEN=(40,100,81)
NAVY=(28,45,57)
GLAZE=(74,103,112)
SEA=(42,124,122)
SHADOW=(48,43,37)
PINE=(53,78,43)
HEMP=(203,180,131)

def shade(c,f):
    return tuple(min(255,max(0,round(v*f))) for v in c)
def rotate(x,y,a):
    return x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)
def local(x,y):
    return rotate(x-EAST,y-NORTH,-ANGLE)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
if hasattr(bpy.context.preferences.filepaths,'file_preview_type'):
    bpy.context.preferences.filepaths.file_preview_type='NONE'
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene['Authored']='art/porto.py'
scene['Coordinates']='Local +Y faces inland from the quay. The waterline is at 0 m.'
scene['Survey origin']=f'E {EAST:g}   N {NORTH:g}   Z 0   yaw {ANGLE:g} rad'
FOLDERS={}
def folder(name):
    if name not in FOLDERS:
        coll=bpy.data.collections.new(name)
        scene.collection.children.link(coll)
        FOLDERS[name]=coll
    return FOLDERS[name]

material=bpy.data.materials.new('Khopoli • hand-painted surfaces')
if material.node_tree is None:material.use_nodes=True
nodes=material.node_tree.nodes
tint=nodes.new('ShaderNodeVertexColor')
tint.layer_name='Pigment'
tint.location=(-414,327)
material.node_tree.links.new(tint.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
DATA=[]
class Kit:
    def __init__(self,id,where='01   /   Cantieri',pos=(0,0,0),yaw=0.,vessel=0):
        self.id,self.where,self.pos,self.yaw=id,where,pos,yaw
        self.vessel=vessel
        self.points=[];self.faces=[];self.colors=[]
        self.kind=[];self.phase=[];self.weight=[];self.arms=[]
        self.frame=0.,0.,0.,0.
        self.attach=None
    def p(self,v):
        x,y,z,a=self.frame
        u,w=rotate(v[0],v[1],a)
        return x+u,y+w,z+v[2]
    def world(self,v):
        x,y=rotate(v[0],v[1],self.yaw)
        return self.pos[0]+x,self.pos[1]+y,self.pos[2]+v[2]
    @contextmanager
    def at(self,x=0.,y=0.,z=0.,a=0.):
        old=self.frame
        self.frame=(*self.p((x,y,z)),old[3]+a)
        try:yield
        finally:self.frame=old
    def face(self,points,c,t=PLAIN,ao=None,weight=None):
        k=len(points);v=len(self.points)
        self.faces.append(range(v,v+k))
        q=list(map(self.p,points))
        self.points.extend(q)
        self.colors.extend([c]*k if ao is None else [shade(c,f) for f in ao[:k]])
        self.kind.extend([t]*k)
        if self.attach is not None:
            phase,arm=self.attach
            self.arms.extend([arm]*k)
        else:
            phase=self.vessel
            self.arms.extend([rotate(p[0],p[1],self.yaw) for p in q] if phase else [(0,0)]*k)
        self.phase.extend([phase]*k)
        self.weight.extend(weight[:k] if weight is not None else ([1.]*k if phase else [0.]*k))
    def front(self,x,y,z,w,h,c,t=PLAIN,ao=None):
        a,b=x-w*.5,x+w*.5
        self.face([(a,y,z),(b,y,z),(b,y,z+h),(a,y,z+h)],c,t,ao)
    def box(self,x,y,z,w,d,h,c,t=PLAIN,sides='frlbt',ao=(.72,.72,1.,1.)):
        a,b=x-w*.5,x+w*.5;l,r=y-d*.5,y+d*.5;k=z+h
        if 'f' in sides:self.front(x,l,z,w,h,c,t,ao)
        if 'r' in sides:self.face([(b,l,z),(b,r,z),(b,r,k),(b,l,k)],c,t,ao)
        if 'b' in sides:self.face([(b,r,z),(a,r,z),(a,r,k),(b,r,k)],c,t,ao)
        if 'l' in sides:self.face([(a,r,z),(a,l,z),(a,l,k),(a,r,k)],c,t,ao)
        if 't' in sides:self.face([(a,l,k),(b,l,k),(b,r,k),(a,r,k)],c,t)
        if 'u' in sides:self.face([(a,r,z),(b,r,z),(b,l,z),(a,l,z)],shade(c,.72),t)
    def rod(self,p,q,r,c,t=METAL,k=4,r2=None,flex=None):
        a,b=Vector(p),Vector(q)
        axis=(b-a).normalized()
        up=Vector((0,0,1)) if abs(axis.z)<.87 else Vector((1,0,0))
        left=axis.cross(up).normalized()
        down=axis.cross(left)
        def f(i):
            ang=tau*(i+.5)/k
            return left*cos(ang)+down*sin(ang)
        v=r2 if r2 is not None else r
        weight=None if flex is None else [flex[0],flex[0],flex[1],flex[1]]
        for i in range(k):
            l,n=f(i),f(i+1)
            self.face([a+l*r,a+n*r,b+n*v,b+l*v],c,t,weight=weight)
    def lathe(self,x,y,profile,c,t=METAL,k=7):
        def p(j,ring):
            r,z=ring
            return (x+r*cos(tau*j/k),y+r*sin(tau*j/k),z)
        for a,b in zip(profile,profile[1:]):
            for i in range(k):
                q=[p(i,a),p(i+1,a),p(i+1,b),p(i,b)]
                if b[0]==0:q.pop()
                if a[0]==0:q.pop(0)
                self.face(q,c,t)
    def span(self,p,q,r,c,sag=.17,k=5,anchor=False):
        a,b=Vector(p),Vector(q)
        previous=a
        for i in range(1,k+1):
            t=i/k
            v=a.lerp(b,t)
            v.z-=4.*sag*t*(1.-t)
            self.rod(previous,v,r,c,ROPE,3,flex=(1.-(i-1)/k,1.-t) if anchor else None)
            previous=v
    def save(self):
        points=np.asarray(self.points,np.float32)
        n=len(points)
        assert n==len(self.kind)==len(self.colors)==len(self.weight)==len(self.arms)==len(self.phase)
        mesh=bpy.data.meshes.new(self.id)
        mesh.from_pydata(points.tolist(),[],self.faces);mesh.update()
        obj=bpy.data.objects.new(self.id,mesh)
        folder(self.where).objects.link(obj)
        obj.location=self.pos;obj.rotation_euler.z=self.yaw
        obj['Boat index']=self.vessel
        mesh.materials.append(material)
        rgb=np.asarray(self.colors,np.float32)
        color=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
        rgba=np.ones((n,4),np.float32)
        rgba[:,:3]=np.power(rgb/255.,2.2)
        color.data.foreach_set('color',rgba.ravel())
        mesh.attributes.new('_surface','INT','POINT').data.foreach_set('value',np.asarray(self.kind,np.int32))
        mesh.attributes.new('_vessel','INT','POINT').data.foreach_set('value',np.asarray(self.phase,np.int32))
        mesh.attributes.new('_flex','FLOAT','POINT').data.foreach_set('value',np.asarray(self.weight,np.float32))
        mesh.calc_loop_triangles()
        xyz=np.empty(n*3,np.float32);normal=np.empty(n*3,np.float32)
        mesh.vertices.foreach_get('co',xyz)
        mesh.vertices.foreach_get('normal',normal)
        inds=np.empty(len(mesh.loop_triangles)*3,np.int32)
        mesh.loop_triangles.foreach_get('vertices',inds)
        a=self.yaw
        R=np.array([(cos(a),sin(a),0),(-sin(a),cos(a),0),(0,0,1)])
        xyz=xyz.reshape(-1,3)@R+self.pos
        normal=normal.reshape(-1,3)@R
        assert np.isfinite(xyz).all() and np.max(np.abs(xyz))<127.98
        assert np.max(np.abs(self.arms))<127.98
        fmt=np.dtype([('p','<i2',3),('n','i1',3),('t','u1'),('rgb','u1',3),('id','u1'),('w','u1'),('reserved','u1'),('arm','<i2',2)])
        vertices=np.zeros(n,dtype=fmt)
        vertices['p']=np.rint(xyz*256)
        vertices['n']=np.rint(normal*127)
        vertices['t']=self.kind
        vertices['rgb']=rgb
        vertices['id']=self.phase
        vertices['w']=np.rint(np.asarray(self.weight)*255)
        vertices['arm']=np.rint(np.asarray(self.arms)*256)
        DATA.append((vertices,inds))
        print(self.id,n,'vertices',len(inds)//3,'triangles')

def pack():
    vertices=[];indices=[];total=0
    for v,i in DATA:
        vertices.append(v);indices.append(i+total);total+=len(v)
    assert total<65536
    idx=np.concatenate(indices).astype('<u2')
    header=struct.pack('<4sIIfffI',b'PRT1',total,len(idx),EAST,NORTH,ANGLE,8)
    MODEL.write_bytes(header+b''.join(v.tobytes() for v in vertices)+idx.tobytes())
    print('Single batch:',total,'vertices',len(idx)//3,'triangles',MODEL.stat().st_size,'bytes')

# ----- The rocky island and its approach ------------------------------------
def slab(g,points,base,top,c,t=STONE):
    for (x,y),(u,v) in zip(points,points[1:]+points[:1]):
        g.face([(x,y,base),(u,v,base),(u,v,top),(x,y,top)],c,t,(.422,.422,.914,.914))
    g.face([(x,y,top) for x,y in points],c,t)

def evergreen(g,x,y,h,seed):
    rng=Random(seed);u=rng.uniform
    g.rod((x,y,1.11),(x,y,4.92),.18,TEAK,TIMBER,5,.092)
    r=h*u(.068,.102)
    tilt=u(-.035,.035)
    rows=[]
    for j,(t,w) in enumerate([(0,.37),(.15,.915),(.38,1.),(.618,.873),(.844,.56),(.973,.149),(1.,0)]):
        row=[]
        for i in range(8):
            a=tau*i/8+j*.293
            R=w*r*u(.835,1.158)
            row.append((x+cos(a)*R+t*h*tilt,y+sin(a)*R,2.184+t*h+u(-.161,.161)*w))
        if rows:
            for i in range(8):
                k=(i+1)%8
                q=[rows[i],rows[k],row[k],row[i]]
                if w==0:q.pop()
                g.face(q,shade(PINE,u(.691,1.121)),LEAF,(.705,.759,1.,1.053))
        rows=row

def island():
    g=Kit('Banchina • cut-stone quay')
    # A recessed apron below the arched slips. The causeway starts at the
    # right corner, where the island's bedrock leans toward the near bank.
    q=[(-28,3),(-24,0),(-7.12,0),(-7.12,5.75),(7.12,5.75),(7.12,0),(24,0),
       (30,6),(26,16),(15,19),(-14,19),(-26,12)]
    slab(g,q,-1.301,1.226,GNEISS)
    for (x,y),(u,v) in zip(q,q[1:]+q[:1]):
        length=hypot(u-x,v-y)
        with g.at((x+u)/2,(y+v)/2,1.097,atan2(v-y,u-x)):
            g.box(0,0,0,length+.192,.383,.226,MARBLE,STONE,'frlt')
            for i in range(ceil(length/4)):
                p=(i+.5)*length/ceil(length/4)-length*.5
                g.box(p,.052,-1.474,.461,.588,1.468,SAND,STONE,'frl')
    # Rough breakwater blocks. The exposed and dipped faces vary separately.
    rng=Random(81);u=rng.uniform
    for i in range(36):
        a=(-.281+3.69*i/35)
        x=28.21*cos(a);y=10.14+9.84*sin(a)
        r=u(1.071,2.611)
        h=u(.851,1.671)
        with g.at(x,y,0,u(0,tau)):
            g.lathe(0,0,[(r+.24,-.91),(r,.29),(r*.773,h*.86),(r*.356,h),(0,h)],
                    shade(GNEISS,u(.673,1.075)),STONE,5)
    for x,y,h in [(-23.3,7.44,9.01),(-16.1,13.43,13.31),(-12.97,13.91,10.42),
                  (16.322,14.379,8.76),(22.294,11.114,11.21)]:
        evergreen(g,x,y,h,round(h*100))
    g.save()

def causeway():
    # The east landing was surveyed against the same barycentric ground
    # triangles used by the road. It reaches the bank just before d=8912.
    g=Kit('Passerella • timber bridge')
    p=(23.42,3.911)
    q=local(193.964,8490.036)
    length=hypot(q[0]-p[0],q[1]-p[1])
    a=atan2(q[1]-p[1],q[0]-p[0])
    with g.at(*p,0,a):
        g.box(length*.5,0,.922,length,3.266,.326,PLANK,TIMBER,'frlbtu')
        # Open spans, cross-braced cap beams and rubbed iron on oak rails.
        k=14
        for sign in (-1,1):
            y=1.485*sign
            g.box(.5*length,y,.663,length,.264,.321,TEAK,TIMBER)
            for i in range(1,k):
                x=length*i/k
                g.rod((x,y,-.643),(x,y,2.429),.168,TEAK,TIMBER,5,.124)
                g.rod((x,y,2.138),(x,y,2.412),.139,IVORY,METAL)
                if i%2:
                    g.rod((x-1.752,y,.791),(x,y,-.278),.083,TEAK,TIMBER)
                    g.rod((x,y,-.278),(x+1.752,y,.791),.083,TEAK,TIMBER)
            for z,c in [(1.638,GNEISS),(2.226,IVORY)]:
                g.rod((0,y,z),(length-.693,y,z),.066,c)
        for i in range(1,k):
            x=length*i/k
            g.box(x,0,.589,.413,3.729,.326,TEAK,TIMBER)
            if i%3==1:
                g.rod((x,-1.485,2.199),(x,-1.485,3.874),.061,ENAMEL)
                g.box(x,-1.485,3.797,.28,.284,.421,GOLD,LAMP)
                g.box(x,-1.485,4.21,.434,.424,.109,ENAMEL,METAL)
        g.box(length-2.283,0,-1.05,4.654,4.117,2.341,GNEISS,STONE)
        g.box(length-2.283,0,1.185,4.656,4.189,.23,IVORY,STONE)
    g.save()

# ----- Khopoli boatyard ----------------------------------------------------
def pitched(g,x,y,w,d,z,rise,c=TILE):
    # Ridge runs toward the quay. Brick corbels and end rafters stay visible.
    half=w*.5
    for sign in (-1,1):
        a=sign*half
        p=[(x+a,y-d*.5,z),(x+a,y+d*.5,z),(x,y+d*.5,z+rise),(x,y-d*.5,z+rise)]
        if sign==-1:p.reverse()
        g.face(p,c,COPPI)
        g.rod((x+a,y-d*.5,z-.116),(x+a,y+d*.5,z-.116),.146,TEAK,TIMBER)
        g.rod((x+a,y-d*.5,z-.074),(x,y-d*.5,z+rise-.073),.149,TEAK,TIMBER)
        g.rod((x+a,y-d*.5,z+.019),(x,y-d*.5,z+rise+.056),.096,shade(c,1.11),COPPI)
    g.rod((x,y-d*.5-.064,z+rise),(x,y+d*.5+.064,z+rise),.153,c,COPPI,6)

def badge(g,x,y,z,r):
    # Round vent in the boathouse gable, with a projecting stone border.
    for i in range(12):
        def p(j,scale,dist=0):
            return (x+cos(j*tau/12)*scale,y+dist,z+sin(j*tau/12)*scale)
        g.face([p(i,r),p(i,1.228*r),p(i+1,1.228*r),p(i+1,r)],WHITE,STONE)
        g.face([(x,y+.027,z),p(i,r,.027),p(i+1,r,.027)],DARK)
    g.rod((x-r,y-.012,z),(x+r,y-.012,z),.041,IVORY)
    g.rod((x,y-.012,z-r),(x,y-.012,z+r),.041,IVORY)

def sheds():
    g=Kit('Cantiere • double vaulted slips')
    clay=(237,185,119)
    # The launches run uphill on brass slip rails into the two dark vaults.
    for x in (-7.161,0,7.161):
        g.box(x,5.869,-.831,.927,5.68,6.672,SAND,STONE)
        g.box(x,3.294,-.103,1.179,.786,1.442,IVORY,STONE)
        g.box(x,3.364,2.813,1.185,.884,.223,MARBLE,STONE)
    for j,x in enumerate((-3.581,3.581)):
        with g.at(x,2.993):
            r=3.119
            g.front(0,2.489,-.36,6.441,6.409,SOOT)
            for i in range(11):
                a=i*pi/11;b=(i+1)*pi/11
                def p(t,r0,z=0):return (r0*cos(t),z,2.959+sin(t)*r0*.746)
                def lift(v):return (v[0],v[1],6.468)
                g.face([p(a,r),p(a,r+.395),p(b,r+.395),p(b,r)],shade(IVORY,1.-(i%4)*.039),STONE)
                g.face([p(b,r,.093),p(a,r,.093),lift(p(a,r,.093)),lift(p(b,r,.093))],clay,PLAIN,(.753,.794,1.,1.))
                g.face([p(a,r),p(b,r),p(b,r,2.54),p(a,r,2.54)],GNEISS,STONE,(.73,.744,.201,.233))
            for s in (-1,1):
                g.front(s*3.351,.128,3.033,.477,3.438,clay)
                g.rod((s*1.619,-1.37,-.071),(s*1.619,2.512,.702),.053,ALLOY)
                g.box(s*2.749,.338,2.811,.316,.329,.51,GOLD,LAMP)
            g.face([(-3.588,.139,6.419),(3.588,.139,6.419),(0,.139,8.506)],clay)
            g.face([(-3.588,10.43,6.39),(0,10.43,8.506),(3.588,10.43,6.39)],clay)
            g.box(0,.122,6.278,7.156,.267,.218,IVORY,STONE,'ft')
            badge(g,0,.021,7.105,.451)
            pitched(g,0,5.137,7.929,11.623,6.327,2.316,shade(TILE,1.+.069*j))
    g.box(0,9.52,1.214,15.224,7.817,5.181,clay,PLAIN,'frlb')
    for s in (-1,1):
        g.box(7.478*s,4.511,1.215,.218,3.388,5.28,clay,PLAIN,'rl')
        g.box(7.612*s,8.544,1.215,.094,9.221,.75,SAND,STONE,'rl')
    g.save()

def shutter_window(g,x,z,w,h):
    g.front(x,-.041,z,w,h,GLAZE,GLASS)
    for side in (-1,1):
        g.front(x+side*.743*w,-.069,z,.432*w,h,GREEN,TIMBER)
        g.box(x+side*.501*w,-.088,z,.122,.152,h,WHITE,STONE,'frl')
    g.box(x,-.092,z-.114,w+.429,.383,.133,MARBLE,STONE,'frlt')
    g.box(x,-.053,z+h,w+.462,.286,.167,MARBLE,STONE,'frl')
    g.front(x,-.083,z,.058,h,IVORY)

def office():
    g=Kit('Dogana • shutters and striped loggia')
    terracotta=(226,147,94)
    with g.at(13.612,6.725,1.259):
        g.box(0,0,0,10.417,8.443,7.036,terracotta,PLAIN,'frlb',(.624,.624,.84,.84))
        g.box(0,0,.029,10.606,8.536,.736,SAND,STONE,'frlb')
        g.box(0,0,3.329,10.612,8.617,.193,IVORY,STONE)
        g.box(0,0,6.816,10.766,8.732,.267,IVORY,STONE)
        for x in (-4.886,4.886):
            g.box(x,-4.203,.049,.374,.274,6.878,IVORY,STONE,'frl')
        with g.at(y=-4.231):
            for x in (-3.031,0,3.031):
                shutter_window(g,x,4.062,1.245,1.998)
                g.front(x,-.164,.041,1.934,2.897,GREEN,TIMBER)
                g.front(x,-.186,1.172,1.538,1.462,GLAZE,GLASS)
            for i in range(15):
                a=-4.75+i*.634;b=a+.636
                c=WHITE if i%2==0 else ENAMEL
                g.face([(a,-2.173,2.63),(b,-2.173,2.63),(b,0,3.293),(a,0,3.293)],c,CANVAS)
                g.front((a+b)*.5,-2.174,2.39,b-a,.24,c,CANVAS)
            for x in (-4.614,4.614):
                g.rod((x,-2.014,0),(x,-2.014,2.716),.062,IVORY)
        with g.at(5.226,0,a=pi*.5):
            for x in [-1.767,1.767]:
                shutter_window(g,x,4.13,1.243,1.878)
                shutter_window(g,x,.91,1.243,1.882)
        with g.at(a=pi*.5):
            pitched(g,0,0,9.585,11.635,7.046,2.3)
            for s in (-1,1):
                g.face([(-4.232,s*5.243,7.021),(4.232,s*5.243,7.021),(0,s*5.243,9.276)],IVORY)
        g.box(2.545,2.318,7.567,.976,.93,2.678,GNEISS,STONE)
        g.box(2.545,2.318,10.229,1.181,1.117,.263,TILE,COPPI)
    g.save()

# ----- Yard hardware and floating pontoons ---------------------------------
def pennant(g,x,y,z,w,h,c=RED,full=False):
    for i in range(5):
        a,b=i*.2,(i+1)*.2
        v=lambda t,q:(x+w*t,y+sin(t*6.124)*.123*t,z-h*(.128*t+q*(1. if full else 1.-t*.893)))
        tint=c if not full else [GREEN,GREEN,WHITE,RED,RED][i]
        g.face([v(a,1),v(b,1),v(b,0),v(a,0)],tint,FLAG,weight=[a,b,b,a])

def lifering(g,x,y,z,r):
    for i in range(12):
        def p(j,rad,dy=0):return (x+cos(tau*j/12)*rad,y+dy,z+sin(tau*j/12)*rad)
        c=WHITE if i%3==0 else RED
        g.face([p(i,.6*r),p(i,r),p(i+1,r),p(i+1,.6*r)],c,CANVAS)
        g.face([p(i,r),p(i,r,r*.261),p(i+1,r,r*.261),p(i+1,r)],shade(c,.77),CANVAS)

def bollard(g,x,y,z):
    g.box(x,y,z,.287,.28,.266,ENAMEL,METAL)
    g.box(x,y,z+.237,.426,.338,.11,WHITE,METAL)
    return (x,y,z+.251)

def pontoon():
    g=Kit('Pontili • oak floats and gangways')
    # Two narrow landing fingers support a longer outer mooring arm.
    g.box(-10.314,-10.318,.311,44.021,1.74,.407,PLANK,TIMBER)
    for s in (-1,1):
        g.box(-10.315,-10.318+.878*s,.503,44.047,.083,.141,WHITE,TIMBER)
    for i in range(12):
        x=-31.68+i*3.896
        for sign in (-1,1):
            y=-10.318+.643*sign
            g.rod((x,y,-.624),(x,y,1.081),.127,TEAK,TIMBER,5)
            g.lathe(x,y,[(.143,.919),(.143,1.121),(0,1.121)],IVORY,METAL,5)
    for u in (-24.38,-8.32):
        with g.at(u,-9.455):
            g.face([(-.928,0,.718),(.928,0,.718),(.928,9.643,1.336),(-.928,9.643,1.336)],PLANK,TIMBER)
            for s in (-1,1):
                x=s*.911
                g.rod((x,0,.648),(x,9.724,1.24),.176,TEAK,TIMBER)
                g.rod((x,0,1.548),(x,9.724,2.218),.055,ALLOY)
                for i in range(4):
                    y=i*3.194
                    g.rod((x,y,-.643),(x,y,1.641+.064*y),.096,GNEISS,TIMBER)
    # Small service jetty and a pair of tall striped mooring piles.
    g.box(10.03,-4.747,.562,1.727,9.81,.357,PLANK,TIMBER)
    for i in range(4):g.box(10.03,-i*.321,.728,1.717,.345,.581-i*.126,SAND,STONE)
    for x,y in [(-32.173,-10.195),(11.41,-10.47),(23.16,.33),(-25.107,1.26)]:
        g.rod((x,y,-.904),(x,y,3.456),.183,ENAMEL,TIMBER,6)
        for z in [1.681,2.538]:g.rod((x,y,z),(x,y,z+.425),.201,WHITE,TIMBER,6)
        g.lathe(x,y,[(.238,3.395),(0,3.782)],RED,METAL,6)
    g.save()

def equipment():
    g=Kit('Attrezzature • derrick, signal pole and market')
    # A traditional two-legged boat hoist. The rope hangs clear of the cabin.
    with g.at(-20.62,2.071,1.23):
        g.box(0,0,.018,2.79,1.721,.794,GNEISS,STONE)
        for side in (-1,1):
            g.rod((side*1.034,0,.693),(side*.184,0,7.815),.174,AMBER,METAL)
            g.rod((side*1.034,0,1.293),(side*.147,0,3.674),.063,TEAK,METAL)
        g.rod((-.526,.084,7.77),(5.344,-2.998,8.514),.229,AMBER)
        g.rod((.011,0,3.53),(4.16,-2.333,8.365),.122,AMBER)
        g.rod((0,0,7.559),(0,0,9.782),.079,DARK)
        g.span((0,0,9.727),(5.344,-2.998,8.524),.046,SOOT,.049,3)
        g.rod((5.277,-2.972,8.561),(5.277,-2.972,5.977),.031,SHADOW)
        g.box(5.277,-2.972,5.761,.246,.243,.384,RED,METAL)
        pennant(g,0,0,9.719,1.744,.679)
        g.box(0,-.565,1.337,1.679,.618,1.442,SEA,METAL)
        lifering(g,0,-.981,2.112,.483)
    with g.at(-11.98,3.44,1.23):
        for x in (-2.85,2.85):
            for y in (-1.566,1.566):g.rod((x,y,0),(x,y,3.28),.091,WHITE)
        for i in range(11):
            a=-3.289+i*.598;b=a+.601
            c=WHITE if i%2 else RUST
            for sign in (-1,1):
                g.face([(a,1.917*sign,3.048),(b,1.917*sign,3.048),(b,0,4.145),(a,0,4.145)],c,CANVAS)
            g.front((a+b)*.5,-1.917,2.739,b-a,.318,c,CANVAS)
        rng=Random(513)
        for i in range(13):
            x=-2.3+i%5*1.08;y=-1.118+i//5*.97
            g.box(x,y,0,.987,.774,rng.uniform(.49,1.53),rng.choice([AMBER,SEA,OAK,GNEISS,WHITE]),TIMBER)
    g.rod((22.116,2.19,1.07),(22.116,2.19,12.914),.119,ALLOY,METAL,5,.059)
    pennant(g,22.189,2.19,12.63,3.485,2.004,full=True)
    for x in [-26.018,-6.955,7.583,20.781]:
        y=2.833 if x> -25 else 4.918
        g.rod((x,y,1.18),(x,y,5.792),.089,ENAMEL)
        g.lathe(x,y,[(.193,5.57),(.261,6.192)],GOLD,LAMP,5)
        g.lathe(x,y,[(.342,6.188),(0,6.547)],GREEN,METAL,5)
    g.save()

# ----- Hull lofts, coachwork and motion rig --------------------------------
def loft(g,L,B,F,paint,accent,open_cockpit=False):
    # A raked bow, pronounced flare above the chine and a full transom.
    # Rings run along X from stern to stem. The rolled edge is an actual
    # pair of strips to preserve the bright gunwale at a grazing angle.
    frames=[(-.5,.736,1.011),(-.433,.912,.953),(-.279,.994,.917),(-.106,1.,.891),
            (.079,.995,.912),(.23,.897,.983),(.361,.692,1.066),(.439,.414,1.189),(.488,.162,1.278),(.5,.012,1.356)]
    profile=[(-.612,.41),(-.038,.773),(.126,.863),(.674,1.),(.759,1.012),(.903,1.031),(.972,1.034),(1.,.973)]
    slots=[NAVY,accent,paint,accent,paint,IVORY,ALLOY]
    def p(i,k,s):
        x,w,h=frames[i];z,r=profile[k]
        blunt=.023*max(0.,x*2)**4*(1.-z)
        return (L*(x-blunt),s*B*.5*w*r,F*h*z)
    def inner(i,s):
        a,b,h=p(i,-1,s)
        return a,b*.801,h-.046
    for s in (-1,1):
        for i in range(len(frames)-1):
            for k,c in enumerate(slots):
                q=[p(i,k,s),p(i+1,k,s),p(i+1,k+1,s),p(i,k+1,s)]
                q=q if s==-1 else q[::-1]
                g.face(q,c,HULL if k<6 else METAL,(.754,.764,1.,1.) if k==2 and s==-1 else None)
            outer=[p(i,-1,s),p(i+1,-1,s),inner(i+1,s),inner(i,s)]
            g.face(outer if s==-1 else outer[::-1],OAK if open_cockpit else IVORY,TIMBER)
        # A low beading of rubbed stainless follows the sheer line.
        for i in range(0,len(frames)-1,2):
            end=min(i+2,len(frames)-1)
            g.rod(p(i,6,s),p(end,6,s),.032,ALLOY,METAL,3)
    for i in range(len(frames)-1):
        if open_cockpit and 2<=i<=4:continue
        g.face([inner(i,-1),inner(i+1,-1),inner(i+1,1),inner(i,1)],PLANK if not open_cockpit else OAK,TIMBER)
    for i in (0,len(frames)-1):
        for k,c in enumerate(slots):
            g.face([p(i,k,-1),p(i,k,1),p(i,k+1,1),p(i,k+1,-1)],c,HULL)
    if open_cockpit:
        q=[inner(i,-1) for i in range(2,6)]+[inner(i,1) for i in range(5,1,-1)]
        for a,b in zip(q,q[1:]+q[:1]):
            g.face([a,b,(*b[:2],F*.321),(*a[:2],F*.321)],TEAK,TIMBER,(.981,.932,.324,.337))
        g.face([(*a[:2],F*.32) for a in q],DARK,TIMBER)
    # Mooring cleats are deliberately inset so their lines meet the deck.
    for sign in (-1,1):
        for x,w,h in [(-.397,.419,.963),(.352,.302,1.059)]:
            g.box(x*L,sign*w*B,h*F-.023,.337,.108,.122,ALLOY,METAL,'frlt')
    return p

def runabout(g,L,B,F,paint,accent):
    p=loft(g,L,B,F,paint,accent,True)
    # Upholstered benches, pleated bolsters, dash, and low wraparound screen.
    for x in [-.229,.016]:
        g.box(x*L,0,F*.367,L*.105,B*.678,.257,IVORY,CANVAS)
        g.box((x-.036)*L,0,F*.568,.212,B*.654,.595,WHITE,CANVAS)
        g.box((x-.046)*L,0,F*.778,.135,B*.657,.086,accent,HULL)
        for y in (-.371,.371):
            g.rod(((x-.043)*L,y-.27,F*.589),((x-.043)*L,y+.27,F*.589),.084,WHITE,CANVAS)
    g.box(L*.169,0,F*.631,.263,B*.69,.272,TEAK,TIMBER)
    g.rod((L*.166,B*.131,F*.791),(L*.112,B*.131,F*1.093),.048,ALLOY)
    g.rod((L*.112,B*.068,F*1.12),(L*.112,B*.218,F*1.12),.061,DARK)
    for sign in (-1,1):
        a=(L*.229,0,F*.923);b=(L*.182,sign*B*.405,F*.898);c=(L*-.028,sign*B*.397,F*.893)
        h=(L*.153,0,F*1.599);j=(L*.112,sign*B*.372,F*1.544)
        g.face([a,b,j,h],GLAZE,GLASS)
        g.face([b,c,j],GLAZE,GLASS)
        for u,w in [(h,j),(j,c),(a,h),(j,b)]:g.rod(u,w,.034,WHITE,METAL,3)
        g.box(-L*.32,sign*.59,F*.927,.277,.314,.087,ENAMEL,METAL,'ft')
        # A contrasting silk waterline sweeps into the foredeck.
        g.rod((L*.228,.188*sign,F*.973),(L*.48,.032*sign,F*1.283),.046,IVORY,HULL,3)
    g.box(L*.412,0,F*1.151,.222,.177,.128,ALLOY,METAL)
    g.rod((-L*.441,-.46,F*.988),(-L*.489,-.46,F*1.784),.032,WHITE)
    pennant(g,-L*.489,-.46,F*1.767,.771,.312,accent)

def fishing(g,L,B,F,paint,accent,cabin,net=False):
    p=loft(g,L,B,F,paint,accent)
    # A shelter with a narrow, sloped bridge ahead of the cargo well.
    x=.102*L;w=B*.716;d=L*.241
    g.box(x,0,F*.714,d,w,1.343,cabin,HULL)
    g.box(x,0,F+.826,d+.151,w+.131,.146,accent,METAL)
    g.box(x,0,F+.932,d,w,1.059,GLAZE,GLASS)
    for s in (-1,1):
        for j in [-1,0,1]:
            g.box(x+d*j*.482,s*w*.492,F+.93,.106,.114,1.01,WHITE)
        g.box(x+s*d*.511,0,F+.89,.109,.104,1.112,WHITE)
        g.box(x,s*(w*.5+.032),F+.286,d*.731,.047,.372,accent,HULL,'frlb')
    g.box(x,0,F+1.949,d+.443,w+.378,.196,cabin,HULL,'frlbtu')
    g.box(x,0,F+2.123,d+.528,w+.437,.109,accent,METAL)
    lifering(g,x,-w*.5-.109,F+.473,.446)
    # Brass guardrails round the open bow, with rubber bottle fenders aft.
    for sign in (-1,1):
        prior=None
        for i in [5,6,7,9]:
            a=p(i,6,sign)
            b=(a[0],a[1],a[2]+.638)
            g.rod(a,b,.055,WHITE,METAL,3)
            if prior:g.rod(prior,b,.057,WHITE,METAL,3)
            prior=b
        for i in (1,3,5):
            a=p(i,6,sign)
            x0,y0,z0=a
            g.rod(a,(x0,y0+.198*sign,z0-.304),.036,HEMP,ROPE,3)
            g.lathe(x0,y0+.198*sign,[(.063,z0-.882),(.144,z0-.759),(.144,z0-.411),(.047,z0-.286)],
                    IVORY if i!=3 else RED,HULL,5)
    # Flying bridge lamp, aerial, kingpost and the swinging cargo derrick.
    top=F+2.178
    g.rod((x,0,top),(x,0,top+1.215),.081,WHITE)
    g.box(x,0,top+.849,.729,.263,.204,ALLOY,METAL)
    g.box(x,0,top+1.174,.191,.191,.181,GOLD,LAMP)
    h=F+(.588 if net else .492)*L
    mx=-.091*L
    g.rod((mx,0,.811*F),(mx,0,h),.126,AMBER,METAL,5,.059)
    g.rod((mx,-1.55,h-1.583),(mx,1.55,h-1.583),.068,ALLOY)
    g.rod((mx,0,F+1.082),(-.425*L,-.109,h*.618),.122,AMBER,METAL,4,.083)
    g.span((mx,0,h-.712),(-.425*L,-.109,h*.618),.038,DARK,.056,3)
    g.span((mx,0,h-.44),(.449*L,0,F*1.231),.033,HEMP,.297,4)
    for s in (-1,1):
        g.span((mx,s*1.354,h-1.583),(-.126*L,s*B*.461,F*.889),.036,TEAK,.261,3)
    pennant(g,mx,0,h-.06,1.983,.783,accent)
    if net:
        # Wooden lobster pots and folded nets in the after well.
        for j in range(6):
            cx=L*(-.396+.097*(j%3));cy=(j//3-.5)*.972
            g.box(cx,cy,F*.903,1.029,.882,.722,TEAK,TIMBER)
            g.box(cx,cy,F*.903+.475,1.068,.921,.135,HEMP,ROPE)
        g.box(-L*.287,0,F*.905+.71,2.214,1.398,.388,SEA,CANVAS)
    else:
        g.box(-L*.318,0,F*.942,2.238,1.883,.564,BLUEGREY,METAL)
        g.box(-L*.318,0,F*.942+.531,2.464,2.063,.099,IVORY,METAL)

def tender(g,L,B,F,paint,accent):
    loft(g,L,B,F,paint,accent)
    g.box(-.034*L,0,F*.879,.49*L,B*.679,.87,WHITE,HULL)
    g.box(-.034*L,0,F*.879+.842,.481*L,B*.64,.951,GLAZE,GLASS)
    g.box(-.034*L,0,F*.879+1.779,.562*L,B*.762,.147,accent,CANVAS)
    for sign in (-1,1):
        for i in range(4):
            x=L*(-.261+i*.152)
            g.rod((x,sign*.321*B,F+.712),(x,sign*.321*B,F+1.78),.053,WHITE)
        g.rod((L*.271,sign*.328*B,F*.98),(L*.455,sign*.128*B,F*1.812),.046,ALLOY)
    g.rod((-.181*L,0,F+1.844),(-.223*L,0,F+3.475),.047,ALLOY)
    pennant(g,-.223*L,0,F+3.438,.863,.423,RED)
    lifering(g,-.064*L,-.354*B,F+.315,.327)

def moor(rope,boat,L,B,F,pier,side=1):
    for (x,y,z),(u,v,w) in zip(pier,[(-.397,.419,.963),(.352,.302,1.059)]):
        a=(u*L,v*B*side,w*F+.096)
        start=boat.world(a)
        end=bollard(rope,x,y,z)
        rope.attach=(boat.vessel,rotate(*a[:2],boat.yaw))
        rope.span(start,end,.043,HEMP,sag=min(.214,hypot(x-start[0],y-start[1])*.064),anchor=True)
        rope.attach=None

def fleet():
    rope=Kit('Ormeggi • bollards and mooring lines','03   /   Ormeggi')
    # Rows are centre, heading (toward the bow), length, beam, freeboard,
    # primary enamel, accent and the dock attachments.
    rows=[
        ('Oliva',-6.065,-13.106,.067,8.624,2.684,.966,OAK,SEA,[(-10.77,-11.01,.721),(-1.69,-11.01,.721)]),
        ('Arancio',4.438,-13.854,-.132,8.412,2.541,1.043,RUST,IVORY,[(.57,-11.01,.721),(9.08,-11.01,.721)]),
        ('Lucciola',-23.0,-14.52,.092,13.174,3.736,1.489,ENAMEL,RED,[(-30.21,-11.01,.721),(-16.043,-11.01,.721)]),
        ('Lario',-16.58,-2.984,-.116,11.152,3.282,1.28,RUST,AMBER,[(-22.77,.246,1.23),(-10.582,.246,1.23)]),
        ('Vaporetto',16.178,-3.66,-.418,9.321,2.794,1.159,IVORY,GREEN,[(11.14,.244,1.23),(21.687,.244,1.23)]),
        ('Remi',-31.35,-1.573,1.178,6.51,1.832,.704,SEA,AMBER,[(-28.398,-9.821,.719),(-27.26,3.039,1.23)])]
    for i,(name,x,y,a,L,B,F,paint,accent,pier) in enumerate(rows):
        g=Kit(name,'02   /   Flotta',(x,y,0),a,i+1)
        if i<2:runabout(g,L,B,F,paint,accent)
        elif i<4:fishing(g,L,B,F,paint,accent,IVORY if i==2 else WHITE,i==2)
        elif i==4:tender(g,L,B,F,paint,accent)
        else:
            loft(g,L,B,F,paint,accent,True)
            for x0 in (-1.259,.265,1.348):g.box(x0,0,.576,.397,1.33,.102,PLANK,TIMBER)
            for s in (-1,1):g.rod((-1.4,s*.673,.718),(1.541,s*.214,.889),.056,HEMP,TIMBER)
        moor(rope,g,L,B,F,pier,-1 if i==5 else 1)
        g.save()
    rope.save()
    for i,(x,y) in enumerate([(-38.94,-19.48),(-14.271,-23.714),(13.58,-22.12),(25.733,-10.387),(-36.039,6.33)]):
        g=Kit('Boa '+str(i+1),'03   /   Ormeggi',(x,y,0),0,7+i%2)
        g.lathe(0,0,[(.243,-.449),(.466,.036),(.445,.306),(.237,.663),(0,.663)],RED if i%2 else AMBER,HULL,7)
        g.lathe(0,0,[(.44,.347),(.328,.557)],WHITE,HULL,7)
        g.rod((0,0,.487),(0,0,1.111),.046,GNEISS)
        g.box(0,0,1.027,.179,.172,.143,GOLD,LAMP)
        g.save()

def build():
    island();causeway();sheds();office();pontoon();equipment();fleet()
    pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'Porto.blend'),compress=True)

if __name__=='__main__':build()
