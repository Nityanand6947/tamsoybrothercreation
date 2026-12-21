"""Viaggio / Italian road traffic. Geometry only, distances in metres.

From the project directory:
    blender -b --factory-startup --threads 1 --python-exit-code 1 --python art/viaggio.py

The default build creates Viaggio.blend with poseable linked wheels and
the three game-ready STR1 packets. Add "-- dry" to verify topology, counts
and packaging without writing any files. "-- 4 dry" isolates the crossover.
"-- dry survey" checks trim seating and lamp exposure. "-- validate" reopens
the finished source to verify the posed packets and steering clearances.
Blender axes are X across, +Y forward and Z up. The exporter maps Y to -Z.
"""
import os
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import sys
import struct
from collections import Counter
from pathlib import Path
from math import pi,tau,sin,cos,sqrt
import bpy
import bmesh
import numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
ARGS=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
DRY='dry' in ARGS
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
SCENE=bpy.context.scene
SCENE.name='Viaggio · Carrozzeria'
SCENE.unit_settings.system='METRIC'

# Same nineteen STR1 surface tags as the Tejas workshop and motor.js.
BODY,GLASS,BLACK,DARK,SILVER,CHROME,RUBBER,RED,STOP,TAIL,LAMP,ENAMEL,BLUE,AMBER,WEAVE,ALLOY,BRAKE,STEEL,TRIM=range(19)
FINISH=[
    ('Coach enamel',(.13,.25,.32),.75,.22),
    ('Privacy glass',(.016,.038,.057),.65,.10),
    ('Black lacquer',(.01,.012,.017),.5,.23),
    ('Shadow',(.003,.004,.006),.05,.72),
    ('Satin aluminium',(.39,.443,.49),.93,.245),
    ('Brightwork',(.76,.80,.83),1,.13),
    ('Vulcanite',(.012,.012,.016),.1,.64),
    ('Ruby lens',(.36,.008,.004),.16,.19),
    ('Brake filament',(.98,.011,.002),.13,.14),
    ('Tail filament',(.95,.021,.005),.1,.17),
    ('Lamp',(.8,.87,1.),.18,.15),
    ('Registration',(.78,.78,.74),.05,.41),
    ('Country band',(.005,.042,.32),.12,.3),
    ('Amber',(.96,.24,.01),.31,.19),
    ('Composite',(.047,.048,.053),.42,.37),
    ('Gunmetal',(.08,.091,.114),.86,.26),
    ('Caliper',(.64,.013,.008),.41,.33),
    ('Brushed steel',(.197,.19,.175),.8,.33),
    ('Graphite moulding',(.038,.041,.046),.23,.43)]
NAMES=('Livia Turismo','Rocca Q4','Borgo Furgone')
PAINTS=((.047,.167,.25),(.299,.08,.034),(.54,.51,.404))
HEADERS=((.842,.352,.340,1.338,-1.202,2.274),
         (.885,.364,.352,1.453,-1.317,2.36),
         (.823,.334,.322,1.313,-1.177,2.208))
material_cache={}

def finishes(i):
    out=[]
    for slot,(name,color,metallic,roughness) in enumerate(FINISH):
        if slot==BODY:name=NAMES[i];color=PAINTS[i]
        key='%02d · %s'%(slot,name)
        if key not in material_cache:
            mat=bpy.data.materials.new(key)
            mat['STR1 finish']=slot
            mat.diffuse_color=(*color,1.)
            mat.metallic=metallic
            mat.roughness=roughness
            if mat.node_tree is None:mat.use_nodes=True
            bsdf=mat.node_tree.nodes.get('Principled BSDF')
            bsdf.inputs['Base Color'].default_value=(*color,1)
            bsdf.inputs['Metallic'].default_value=metallic
            bsdf.inputs['Roughness'].default_value=roughness
            if slot in (BODY,GLASS,RED,BLACK):
                bsdf.inputs['Coat Weight'].default_value=.65
                bsdf.inputs['Coat Roughness'].default_value=.11
            if slot in (STOP,TAIL,LAMP):
                bsdf.inputs['Emission Color'].default_value=(*color,1.)
                bsdf.inputs['Emission Strength'].default_value=.3 if slot==STOP else 1.65
            material_cache[key]=mat
        out.append(material_cache[key])
    return out


def clamp(t,a=0,b=1):return min(b,max(a,t))
def mix(a,b,t):return a+(b-a)*t
def smooth(a,b,t):
    t=clamp((t-a)/(b-a))
    return t*t*(3-2*t)
def seq(a,b,n):return [mix(a,b,i/n) for i in range(n+1)]
def sign(x):return -1 if x<0 else 1
def cosine(n):return [tau*j/n for j in range(n)]

def curve(x,p):
    """Cubic profile through unequally spaced body sections."""
    if x<=p[0][0]:return p[0][1]
    if x>=p[-1][0]:return p[-1][1]
    for i,((a,u),(b,v)) in enumerate(zip(p,p[1:])):
        if x<=b:
            l,w=p[max(i-1,0)];r,k=p[min(len(p)-1,i+2)]
            t=(x-a)/(b-a)
            return mix(u,v,t*t*(3-2*t))+t*(1-t)*(b-a)*((1-t)*(v-w)/(b-l)-t*(k-u)/(r-a))

def collection(parent,name):
    c=bpy.data.collections.new(name)
    parent.children.link(c)
    return c

class Part:
    """Weld common panel edges before Blender computes split normals."""
    def __init__(self,name,stage=None):
        self.name=name
        self.stage=stage or batch
        self.lookup={}
        self.positions=[]
        self.faces=[]
        self.tags=[]

    def index(self,v):
        key=tuple(round(q,6) for q in v)
        if key not in self.lookup:
            self.lookup[key]=len(self.positions)
            self.positions.append(key)
        return self.lookup[key]

    def face(self,points,material,rev=False):
        face=tuple(dict.fromkeys(self.index(v) for v in points))
        if len(face)<3:return
        self.faces.append(face[::-1] if rev else face)
        self.tags.append(material)

    def skin(self,a,b,material,rev=False,loop=False):
        assert len(a)==len(b)
        for j in range(len(a)-1+loop):
            k=(j+1)%len(a)
            m=material[j] if isinstance(material,(tuple,list)) else material
            self.face([a[j],a[k],b[k],b[j]],m,rev)

    def build(self,smooth=True,closed=False,sharp=None):
        if not self.faces:return None
        m=bpy.data.meshes.new(self.name)
        m.from_pydata(self.positions,[],self.faces)
        slots=sorted(set(self.tags))
        for j in slots:m.materials.append(palette[j])
        for face,mid in zip(m.polygons,self.tags):
            face.material_index=slots.index(mid)
            face.use_smooth=smooth
        m.update()
        if closed:
            bm=bmesh.new()
            bm.from_mesh(m)
            loose=[e for e in bm.edges if not e.is_manifold]
            assert not loose, (self.name,len(loose),[[tuple(v.co) for v in e.verts] for e in loose[:3]])
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
            bm.normal_update()
            assert bm.calc_volume(signed=True)>0
            bm.to_mesh(m)
            bm.free()
        if sharp:m.set_sharp_from_angle(angle=sharp)
        m.update()
        ob=bpy.data.objects.new(self.name,m)
        self.stage.objects.link(ob)
        return ob


def rect(x,y,w,h,r=0,n=2):
    if not r:return [(x+s*w*.5,y+t*h*.5) for s,t in [(1,1),(-1,1),(-1,-1),(1,-1)]]
    r=min(r,h*.495,w*.495)
    out=[]
    for i,(s,t) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(n+1):
            a=pi*.5*(i+j/n)
            out.append((x+s*(w*.5-r)+r*cos(a),y+t*(h*.5-r)+r*sin(a)))
    return out

def oval(x,y,rx,ry,n=12,power=1):
    def f(t):return sign(t)*abs(t)**power
    return [(x+rx*f(cos(a)),y+ry*f(sin(a))) for a in cosine(n)]

def strip(part,plane,points,width,mat,d=.012,closed=False):
    """A mitred, surface-following ribbon for lamps, shut lines and seals."""
    paths=[]
    n=len(points)
    for i,xy in enumerate(points):
        b=Vector(xy)
        a=Vector(points[(i-1)%n if closed else max(i-1,0)])
        c=Vector(points[(i+1)%n if closed else min(i+1,n-1)])
        A=(b-a).normalized()
        B=(c-b).normalized()
        T=(A+B).normalized()
        w=width[i] if isinstance(width,list) else width
        N=Vector((-T.y,T.x))*(w*.5/max(.65,T.dot(A),T.dot(B)))
        paths.append([plane(*(b+k*N),d) for k in (-1,1)])
    for i in range(1-int(closed),n):
        part.skin(paths[i-1],paths[i],mat,rev=plane.reverse)

def flange(part,plane,outline,mat,d=.012,wall=None,pad=.005):
    """Flat insert with an optional moulded perimeter."""
    edge=[plane(x,y,d) for x,y in outline]
    part.face(edge,mat,rev=not plane.reverse)
    if wall is not None:
        foot=[plane(x,y,d-pad) for x,y in outline]
        part.skin(foot,edge,wall,rev=not plane.reverse,loop=True)

def sweep(part,plane,outline,mat,d=.014):
    """Curved faceted patch on the projection surface. Outline is convex."""
    m=len(outline)
    p=plane(sum(p[0] for p in outline)/m,sum(p[1] for p in outline)/m,d)
    pts=[plane(x,z,d) for x,z in outline]
    for i,q in enumerate(pts):
        part.face([p,pts[i-1],q],mat,rev=not plane.reverse)

def badge(part,plane,outline,inside,outside,d=.025,w=.008):
    sweep(part,plane,outline,inside,d)
    strip(part,plane,outline,w,outside,d+.003,True)

def block(part,loc,size,mat):
    V=[tuple(loc[j]+v[j]*size[j]*.5 for j in range(3)) for v in
       ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
    a,b=V[:4],V[4:]
    part.skin(a,b,mat,loop=True)
    part.face(a,mat,True);part.face(b,mat)
    

class Stamp:
    """One continuous pressing over real wheel wells, roof pillars and glass.

    The sill follows a circular tool around each axle, returning inwards
    through dark liners to a closed floor. Above the waist, the roof and
    windows share vertices with the A, B and rear pillars. The nose and
    tail are wrapped in plan and the same return is applied to their caps.
    """
    def __init__(self,i):
        self.i=i
        self.hub,self.wr,self.wf,rear,front,tail=HEADERS[i]
        self.axes=((-rear,self.wr),(-front,self.wf))
        self.low=-tail+.048
        self.high=(2.24,2.305,2.215)[i]-.045
        self.width=(.994,1.04,.955)[i]
        self.sill=(.173,.206,.188)[i]
        self.gap=(.057,.087,.066)[i]
        self.roof=(1.473,1.647,1.742)[i]
        self.r0,self.r1,self.f1,self.f0=(
          (-2.116,-1.654,.146,.956),
          (-2.224,-1.736,.233,1.106),
          (-2.141,-2.015,.516,.978))[i]
        self.side_slope=(.197,.176,.093)[i]
        self.shoulder=(.074,.089,.056)[i]
        self.round=(.081,.087,.055)[i]
        self.crown=(.042,.057,.044)[i]
        self.pillars=(
            (-1.84,-1.753,-1.303,-1.24,-1.163,-1.127,-.456,-.405,-.314,-.273,.714,.811),
            (-1.96,-1.878,-1.411,-1.337,-1.249,-1.21,-.439,-.396,-.314,-.271,.852,.953),
            (-2.046,-1.979,-1.724,-1.459,-1.115,-.786,-.563,-.408,-.309,-.275,.756,.865))[i]
        self.rise=(
            [(self.low,1.004),(self.r0,1.039),(-1.715,1.053),(-1.25,1.036),(-.433,.988),
             (.316,.979),(.956,.968),(1.344,.935),(1.789,.867),(2.07,.805),(self.high,.748)],
            [(self.low,1.114),(self.r0,1.131),(-1.937,1.14),(-1.392,1.115),(-.686,1.085),
             (.489,1.057),(1.106,1.063),(1.557,1.021),(1.964,.969),(2.155,.949),(self.high,.884)],
            [(self.low,1.017),(self.r0,1.038),(-1.761,1.033),(-.342,1.02),(.978,1.018),
             (1.305,.999),(1.721,.947),(2.085,.915),(self.high,.867)])[i]
        self.sweep=(
            [(self.low,.905),(-2.086,.95),(-1.705,.98),(-1.333,.986),(-.95,.972),
             (-.371,.952),(.418,.948),(.945,.965),(1.302,.976),(1.704,.961),(1.948,.934),(self.high,.87)],
            [(self.low,.966),(-2.042,.996),(-1.48,1.012),(-1.116,1.009),(-.586,.994),(.67,.996),
             (1.306,1.012),(1.807,1.001),(2.127,.968),(self.high,.928)],
            [(self.low,.893),(-2.065,.924),(-1.371,.944),(-.966,.937),(-.391,.927),(.451,.927),
             (1.303,.94),(1.83,.928),(2.068,.904),(self.high,.864)])[i]
        self.side_steps=(0.,.042,.104,.321,.61,.785,.927,1.)
        self.window_steps=(0.,.051,.078,.304,.626,.853,.913,.945,1.)
        self.deck_steps=(-1.,-.962,-.919,-.782,-.656,-.36,0.,.36,.656,.782,.919,.962,1.)
        self.stations=self.knots()
        self.make()

    def knots(self):
        points=[self.low,self.high,self.f0,self.f1,self.r0,self.r1,*self.pillars]
        for y,r in self.axes:
            a=r+self.gap
            points.extend((y-a-.064,y-a-.018,y+a+.018,y+a+.064))
            points.extend(y+a*cos(t) for t in seq(0,pi,14))
        extra=[p[0] for p in self.sweep+self.rise]+[self.high-.063,self.low+.061]
        for a,b,n in ((self.r0,self.r1,6 if self.i!=2 else 4),(self.f0,self.f1,8),
                      (self.f0,self.high,5),(self.r1,self.f1,7)):
            extra.extend(seq(a,b,n))
        # Keep the window boundaries and the vertical arch returns. Omit
        # only very close redundant samples from the softer body profiles.
        for e in extra:
            if min(abs(y-e) for y in points)>.054:points.append(e)
        # At a screen foot the aperture tends to zero height. Replace very
        # near arch samples to avoid sub-grid triangles in that transition.
        feet=(self.f0,self.r0)
        return sorted(set(round(q,7) for q in points if q in feet or min(abs(q-b) for b in feet)>.006))

    def rise_at(self,y):
        t=clamp(min((y-self.r0)/(self.r1-self.r0),(self.f0-y)/(self.f0-self.f1)))
        return 1.125*t-.125*t**9
    
    def rail(self,y):
        return self.roof-self.crown-(.027,.023,.013)[self.i]*((y+.707)/1.47)**2

    def floor(self,y):
        for a,r in self.axes:
            d=abs(a-y)
            R=r+self.gap
            if d<R+.000001:return r+sqrt(max(0.,R*R-d*d))
            if d<R+.018:return mix(r,self.sill,(d-R)/.018)
        return self.sill

    def outer(self,y,h):
        # The shoulder crease and door hollow stay approximately horizontal
        # even where the press tightens above the wheel.
        d=curve(y,self.rise)-self.round
        radius=min(sqrt((y-a)**2+max(0.,h-r)**2)-r-self.gap for a,r in self.axes)
        flare=smooth(.137,.012,radius)
        t=clamp((h-self.sill)/(d-self.sill))
        recess=(.018,.011,.005)[self.i]*sin(t*pi)**2
        width=curve(y,self.sweep)-recess-.012*t**9
        rocker=(.054,.051,.035)[self.i]*smooth(.3,0.,t)
        return min(self.width,width+(.008,.028,.011)[self.i]*flare-rocker*(1-.86*flare))
    
    def warp(self,x,y,z):
        s=sign(y)
        r=abs(x)/self.width
        bow=(.136,.122,.066)[self.i]*r**3+.046*r**8
        edge=(self.high-y if y>0 else y-self.low)
        taper=.036*smooth(.344,self.sill,z)+.029*smooth(.616,.959,z)
        return (x,y-s*(bow+taper)*smooth(.392,0.,edge),z)
    
    def door(self,s,y):
        base=self.floor(y)
        d=curve(y,self.rise)
        top=d-self.round
        row=[]
        for t in self.side_steps:
            z=mix(base,top,t)
            row.append(self.warp(s*self.outer(y,z),y,z))
        edge=abs(row[-1][0])
        for th in (pi*.19,pi*.36,pi*.5):
            x=edge-self.shoulder*(1-cos(th))
            row.append(self.warp(s*x,y,top+self.round*sin(th)))
        return row

    def capline(self,y):return self.outer(y,curve(y,self.rise)-self.round)-self.shoulder

    def cab(self,s,y,v):
        d=curve(y,self.rise)
        f=self.rise_at(y)
        z=d+(self.rail(y)-d)*v*f
        slope=self.side_slope+.013*smooth(.694,1.,v)
        taper=(slope*v-.012*sin(pi*v))*f
        # Van bodyside pressing, relieved inside its rectangular bead.
        cargo=(.018*smooth(-.394,-.578,y)*smooth(-2.05,-1.93,y)
               *smooth(.078,.3,v)*smooth(.915,.735,v)) if self.i==2 else 0
        x=self.capline(y)-taper-cargo*f
        skew=(.069,.05,.014)[self.i]*smooth(.97,.364,abs(y))*v*f
        return self.warp(s*x,y-skew,z)

    def roofline(self,y,u):
        edge,yp,z=self.cab(1,y,1.)
        q=abs(u)
        crown=(1-q**2.5)
        f=self.rise_at(y)
        crease=smooth(.5,.71,q)*smooth(.855,.776,q)
        bonnet=smooth(self.f0-.04,self.f0+.2,y)*smooth(self.high,self.high-.195,y)
        crown*=mix(.019,self.crown,f)
        crown+=(.019,.026,.008)[self.i]*bonnet*crease
        arch=sin(pi*f)*(.056 if y>0 else (-.016 if self.i==2 else -.041))*(1.-q*q)
        # Re-evaluate the plan curvature at every station across each cap.
        bias=self.warp(edge,y,z)[1]-yp
        x,yp,zp=self.warp(u*edge,y,z+crown)
        return x,yp-bias+arch,zp

    def side_finish(self,y,j,z):
        if j==0 and self.i==1:return TRIM
        if j==1 and self.i==1:return ALLOY if z<.252 else TRIM
        if j==0 and z<.236:return BLACK if self.i==0 else TRIM
        return BODY

    def glass_finish(self,y,j):
        a,b,c,d,e,f,g,h,i,k,l,m=self.pillars
        if not (a<y<m) or (self.i==2 and y<i):return BODY
        if j in (0,7):return BODY
        if j==1:return SILVER if self.i!=1 else BLACK
        if j==6:return BLACK
        window=((self.i!=2 and (b<y<c or f<y<g)) or k<y<l)
        if window:return GLASS
        if self.i==2 or (d<y<e and self.i==1):return BODY
        return BLACK

    def canopy_finish(self,y,u):
        for a,b in ((self.r0,self.r1),(self.f1,self.f0)):
            if a<y<b:
                if self.i==2 and y<0:return BODY
                if u>.966:return BODY
                if u>.925:return BLACK
                return GLASS
        if self.i==0 and -1.159<y<.059 and u<.862:return GLASS if u<.77 else BLACK
        return BODY

    def cap(self,part,y):
        side=self.door(1,y)
        n=self.deck_steps
        last=None
        d=curve(y,self.rise)
        for i,(w,_,z) in enumerate(side):
            row=[]
            for u in n:
                h=z+(1.-abs(u)**2.5)*.019*smooth(d-self.round,d,z)
                row.append(self.warp(u*w,y,h))
            if last:
                if i==1:
                    for a,b in ((0,4),(4,8),(8,12)):
                        part.face([last[a],last[b],*row[a:b+1][::-1]],TRIM)
                else:part.skin(last,row,BODY)
            last=row

    def make(self):
        part=Part('01 · Monocoque')
        previous=None
        for y in self.stations:
            right=self.door(1,y)
            sides=[[(-x,b,c) for x,b,c in right],right]
            cab=[[self.cab(s,y,v) for v in self.window_steps] for s in (-1,1)]
            roof=[self.roofline(y,u) for u in self.deck_steps]
            under=[]
            w,_,z=right[0]
            for u in (-1.,-.656,.656,1.):
                # The central tray stays below the car. Two vertical return
                # walls close the wheel wells behind the rotating rims.
                if abs(u)==.656:
                    # Additional inboard depth for the steered front wheels.
                    room=smooth(.392,.692,y)*smooth(self.high,1.836,y)
                    x=w*u*(1-.225*room)
                    for h in ((z,self.sill) if u<0 else (self.sill,z)):
                        under.append(self.warp(x,y,h))
                else:under.append(self.warp(w*u,y,z if abs(u)>.656 else self.sill))
            if previous:
                py,old,upper,deck,floor=previous
                centre=(y+py)*.5
                for j in (0,1):
                    tags=[self.side_finish(centre,k,right[k][2]) for k in range(len(right)-1)]
                    part.skin(old[j],sides[j],tags)
                    part.skin(upper[j],cab[j],[self.glass_finish(centre,k) for k in range(len(cab[j])-1)])
                part.skin(deck,roof,[self.canopy_finish(centre,abs(.5*(a+b)))
                                    for a,b in zip(self.deck_steps,self.deck_steps[1:])])
                part.skin(floor,under,DARK)
            previous=(y,sides,cab,roof,under)
        self.cap(part,self.low);self.cap(part,self.high)
        self.shell=part.build(closed=True,sharp=.844)
        self.skin=BVHTree.FromObject(self.shell,bpy.context.evaluated_depsgraph_get())


class Surface:
    """Fit trim to the actual triangulated body. All distances in metres."""
    def __init__(self,body,axis,s=1,fixed=None):
        self.body=body
        self.axis=axis
        self.s=s
        self.fixed=fixed
        self.reverse=(s<0 if axis==1 else s>0)
        self.ray=Vector([0.,0.,0.])
        self.ray[axis]=-s
        self.cache={}

    def __call__(self,u,v,d=0.):
        q=[u,v]
        if self.fixed is not None:t=self.fixed
        else:
            key=(u,v)
            t=self.cache.get(key)
            if t is None:
                o=[u,v]
                o.insert(self.axis,self.s*3.)
                p,_,_,_=self.body.skin.ray_cast(o,self.ray)
                if p is None or self.s*p[self.axis]<(.61 if self.axis==0 else .03):
                    raise ValueError(('outside panel',NAMES[self.body.i],self.axis,self.s,u,v,p))
                t=p[self.axis]
                self.cache[key]=t
        q.insert(self.axis,t+self.s*d)
        return tuple(q)

def beam(part,a,b,width,height,material):
    a=Vector(a);b=Vector(b)
    length=(b-a).normalized()
    x=length.cross(Vector((0,0,1)))
    if x.length<.05:x=length.cross(Vector((0,1,0)))
    x.normalize()
    z=length.cross(x).normalized()
    def ring(p):
        return [p+x*i*width*.5+z*j*height*.5 for i,j in [(1,1),(-1,1),(-1,-1),(1,-1)]]
    q,r=ring(a),ring(b)
    part.skin(q,r,material,loop=True)
    part.face(q,material,True);part.face(r,material)

def perimeter(part,plane,points,d,material):
    """Tie an insert back into the stamped panel on all four sides."""
    inner=[plane(x,z,-.002) for x,z in points]
    outer=[plane(x,z,d) for x,z in points]
    part.skin(inner,outer,material,rev=not plane.reverse,loop=True)

def panel(part,plane,sections,mat,d,n=10):
    """Loft a grille, chin plate or diffuser across a convex bumper."""
    rails=[[(w*u,z+k*u*u) for u in seq(-1,1,n)] for w,z,k in sections]
    old=None
    for j,profile in enumerate(rails):
        row=[plane(x,z,d) for x,z in profile]
        if old:part.skin(old,row,mat[j-1] if isinstance(mat,list) else mat,rev=not plane.reverse)
        old=row
    outline=rails[0]+[q[-1] for q in rails[1:-1]]+rails[-1][::-1]+[q[0] for q in rails[-2:0:-1]]
    perimeter(part,plane,outline,d,TRIM if isinstance(mat,list) else mat)

def horizontal(part,plane,w,z,k,width,mat,d,n=10):
    strip(part,plane,[(w*u,z+k*u*u) for u in seq(-1,1,n)],width,mat,d)

# The registration type is a custom single-line alphabet, embossed directly
# into the packet. Its country bands also anchor the moving registration in
# the damage solver.
GLYPHS={
 'L':('06 00 40',),'V':('06 03 20 43 46',),
 'A':('00 04 26 44 40','02 42'),'I':('20 26',),
 'O':('01 05 16 36 45 41 30 10 01',),'C':('45 36 16 05 01 10 30 41',),
 'S':('46 16 05 04 13 33 42 41 30 00',),
 'G':('45 36 16 05 01 10 40 43 23',),
 'R':('00 06 36 45 44 33 03','23 40'),
 'Q':('21 40','01 05 16 36 45 42 31 11 01'),
 'P':('00 06 36 45 44 33 03',),
 'B':('00 06 36 45 44 33 03','33 42 41 30 00'),
 'F':('00 06 46','03 33'),'E':('40 00 06 46','03 33'),
 '0':('01 05 16 36 45 41 30 10 01',),
 '1':('04 26 20','00 40'),'2':('05 16 36 45 44 00 40',),
 '3':('06 36 45 44 33 13','33 42 41 30 00'),
 '4':('40 46 02 42',),'5':('46 06 03 33 42 41 30 00',),
 '7':('06 46 20',),
 '8':('13 04 05 16 36 45 44 33 13 02 01 10 30 41 42 33',)
}
def registration(body,face):
    rear=face.s<0
    w,h=(.524,.118) if rear else (.392,.095)
    z=(.428,.457,.475)[body.i] if rear else (.389,.426,.398)[body.i]
    plate=Surface(body,1,face.s,face(0,z)[1])
    part=Part(('41 · Rear' if rear else '42 · Front')+' registration')
    flange(part,plate,rect(0,z,w+.032,h+.029,.013,1),BLACK,.032,TRIM,.04)
    flange(part,plate,rect(0,z,w,h,.006,1),ENAMEL,.036,STEEL,.005)
    for s in (-1,1):
        a,b=((.034,BLUE) if rear else (.019,SILVER))
        x=s*(w/2-a/2-.002)
        flange(part,plate,rect(x,z,a,h-.004),b,.038)
        if rear:
            flange(part,plate,oval(x,z+.022,.009,.009,6),AMBER,.04)
            strip(part,plate,[(x-.005,z-.021),(x+.005,z-.021)],.012,ENAMEL,.04)
            flange(part,plate,rect(.172*s,z+h*.5+.019,.072,.022,.005,1),BLACK,.038,TRIM,.032)
    text=('LV731SG','RQ825LP','BF084VE')[body.i]
    for j,c in enumerate(text):
        x=(j-3)*w*.106+(-.021*w if j<2 else .021*w if j>4 else 0)
        for trail in GLYPHS[c]:
            glyph=[(x+(int(v[0])-2)*w*.017,z+(int(v[1])-3)*h*.107) for v in trail.split()]
            # Looking back at the nose reverses the local horizontal axis.
            if not rear:glyph=[(-u,v) for u,v in glyph]
            strip(part,plate,glyph,.009 if rear else .007,DARK,.039)
    part.build(False)

def shield(part,plane,x,z,r,d):
    contour=[(x+r*a,z+r*b) for a,b in [(0,1),(-.882,.61),(-.762,-.244),(0,-1),(.762,-.244),(.882,.61)]]
    badge(part,plane,contour,BLACK,CHROME,d,.008)
    strip(part,plane,[(x-r*.507,z+.378*r),(x,z-.526*r),(x+r*.493,z+.378*r)],.012,SILVER,d+.006)

def mirrors(body,s,side):
    truck=body.i==2
    part=Part('12 · '+('Left' if s<0 else 'Right')+' mirror')
    y=(.662,.753,.677)[body.i]
    z=(1.092,1.175,1.156)[body.i]
    x=s*(body.width+.017)
    a=side(y,z-.074,.0)
    beam(part,a,(x-s*.048,y-.024,z-.024),.048,.033,BLACK)
    block(part,a,(.078,.124,.065),TRIM)
    w,h=(.089,.087) if truck else (.103,.061)
    outline=oval(0,0,w,h,10,.525 if truck else .724)
    old=None
    for j,(t,k) in enumerate([(-.038,.888),(-.036,1.),(.016,1.),(.058,.743),(.079,.311)]):
        row=[(x+u*k,y+t,z+v*k-.099*s*u) for u,v in outline]
        if old:
            mats=[BLACK if j==1 else (STEEL if truck else BODY)
                  if z1>=0. else (BLACK if truck else TRIM) for _,z1 in outline]
            part.skin(old,row,mats,loop=True)
        else:part.face(row,GLASS)
        old=row
    part.face(old,BLACK if truck else BODY,True)
    if not truck:
        beam(part,(x+s*w*.87,y+.003,z-.012),(x+s*w*.598,y+.064,z-.007),.012,.011,AMBER)
    part.build(sharp=.731)

def doors(body,s,side):
    i=body.i
    estate=i==0
    van=i==2
    high=i==1
    part=Part('11 · '+('Left' if s<0 else 'Right')+' closures')
    sill=body.sill
    def seam(points):
        strip(part,side,points,.009,DARK,.008)
    def waist(y):return curve(y,body.rise)
    # The outer shut line sweeps around the leading lip of the rear arch.
    rear,r=body.axes[0]
    a=r+body.gap+.066
    y0=(.723,.776,.694)[i]
    b=(-.362,-.361,-.31)[i]
    z0=sill+.102
    lower=[(y0,waist(y0)-.014),(y0+.005,.825),(y0-.016,.632),
           (y0-.041,.403),(y0-.072,z0+.026),(y0-.135,z0),(b,z0)]
    if not van:
        lower+=[(rear+a+.066,z0),(rear+a+.013,z0+.04)]
        lower+=[(rear+a*cos(t),r+a*sin(t)) for t in seq(.017,1.206,6)]
        lower+=[(rear+.137,waist(rear)-.09),(rear+.098,waist(rear)-.014)]
    seam(lower)
    seam([(b-.025,waist(b)-.014),(b-.026,.875),(b-.02,.72),(b-.008,.536),(b,.38),(b,z0)])
    for y in ([-.138] if van else [-.147,-.984]):
        z=waist(y)-(.159 if van else .121)
        flange(part,side,rect(y,z,.198,.039,.017,1),BLACK,.011)
        flange(part,side,rect(y+.003,z+.007,.175,.023,.009,1),
               CHROME if van or estate else BODY,.028,STEEL,.021)
        if high:flange(part,side,rect(y-.042,z+.008,.026,.008),BLACK,.031)
    band=[(y,waist(y)+.007) for y in seq(body.pillars[0]+.041 if not van else -.305,y0+.077,23)]
    strip(part,side,band,.022,BLACK,.011)
    strip(part,side,band,.01,SILVER if not high else ALLOY,.015)
    foot=[(y,sill+.081) for y in seq(-.804,.693,9)]
    strip(part,side,foot,.067,TRIM,.009)
    strip(part,side,foot,.024,SILVER if high else ALLOY,.015)
    if high:
        for j in range(3):
            y=.521-j*.05
            strip(part,side,[(y,.48),(y+.068,.559)],.026,ALLOY,.012)
    if van:
        # The blind quarter has a pair of swages and a sliding cargo door.
        for z in (1.107,1.559):
            strip(part,side,[(y,z) for y in seq(-1.874,-.589,9)],.012,TRIM,.012)
        for h in (.791,.817):
            path=[(y,h) for y in seq(-1.916,.691,23)]
            strip(part,side,path,.022,STEEL if h>.8 else TRIM,.012)
        flange(part,side,rect(-.551,.93,.143,.044,.008,1),BLACK,.024,STEEL,.018)
        seam([(-.483,z) for z in (.329,.525,.751,.967,1.023,1.147,1.286,1.449,1.555,1.648)])
        seam([(-1.788,.774),(-1.793,.932),(-1.793,1.025),(-1.793,1.143),(-1.793,1.341),
              (-1.793,1.574),(-1.793,1.648)])
    part.build(False)
    mirrors(body,s,side)
def detail(body):
    for s in (-1,1):
        doors(body,s,Surface(body,0,s))
        registration(body,Surface(body,1,s))
    (livia,rocca,borgo)[body.i](body,Surface(body,1,1),Surface(body,1,-1))
    identity(body,Surface(body,1,-1))
    for s in (-1,1):mouldings(body,s,Surface(body,0,s))
    roof(body)
    glass_seals(body)
    fittings(body)
    brakes(body)



def ribbon(part,face,s,cols,mat,d,edge=None):
    """Band cut between paired lower and upper styling rails."""
    sections=[]
    for x,z,w in cols[::s]:
        sections.append([face(s*x,z,d),face(s*x,w,d)])
    for a,b in zip(sections,sections[1:]):
        part.skin(a,b,mat,rev=face.reverse)
    if edge is None:return
    top=[(s*x,w) for x,z,w in cols]
    bottom=[(s*x,z) for x,z,w in cols]
    perimeter(part,face,(bottom+top[::-1])[::s],d,edge)
    strip(part,face,bottom+top[::-1],.011,edge,d+.003,True)

def optics(part,face,x,z,rx,rz,profile,depth,n=12,power=.812):
    last=None
    for r,material,t in profile:
        circle=oval(x,z,rx*r,rz*r,n,power)
        row=[face(u,v,t+depth) for u,v in circle]
        if last:part.skin(last,row,material,loop=True,rev=not face.reverse)
        last=row
    sweep(part,face,circle,LAMP,t+depth)

def cartridge(part,face,x,z,r,depth,w=1.):
    optics(part,face,x,z,w*r,r,((1.263,BLACK,-.014),(1.24,BLACK,0),(1.05,SILVER,.003),
           (.844,GLASS,.007),(.682,SILVER,.009)),depth)

def pipe(part,face,s,x,z,rx,rz,square=False):
    # The silencer has a polished rolled edge and a matte bore.
    y=face(x*s,z)[1]
    power=.481 if square else 1.
    rings=[]
    for scale,d in ((1.01,-.028),(1.027,.034),(.982,.041),(.862,.041),(.813,.034),(.804,.014)):
        row=[(u,y-d,v) for u,v in oval(x*s,z,rx*scale,rz*scale,14,power)]
        rings.append(row)
    for a,b,mat in zip(rings,rings[1:],(STEEL,SILVER,CHROME,STEEL,BLACK)):
        part.skin(a,b,mat,loop=True)
    part.face(rings[-1],DARK)

def livia(body,nose,tail):
    grille=Part('20 · Livia air intakes')
    panel(grille,nose,[(.75,.185,.008),(.833,.206,.014),(.772,.232,.005)],
          [BLACK,ALLOY],.023,18)
    panel(grille,nose,[(.521,.235,.004),(.485,.345,.015),(.407,.462,.009)],DARK,.018)
    horizontal(grille,nose,.521,.234,.006,.014,STEEL,.022)
    for j in range(5):
        horizontal(grille,nose,.49-j*.016,.264+j*.041,.007,.012,ALLOY,.021)
    panel(grille,nose,[(.277,.524,.033),(.407,.58,.041),(.436,.65,.022)],BLACK,.021)
    for j in range(3):
        horizontal(grille,nose,.337+.033*j,.561+j*.032,.035,.01,STEEL,.024)
    horizontal(grille,nose,.435,.651,.033,.011,CHROME,.024)
    shield(grille,nose,0,.604,.084,.034)
    for s in (-1,1):
        def line(points,w,m,d=.03):strip(grille,nose,[(s*x,z) for x,z in points],w,m,d)
        ribbon(grille,nose,s,[(.515,.292,.411),(.612,.261,.464),(.753,.268,.481),(.808,.315,.453),
                               (.837,.37,.45)],DARK,.021,ALLOY)
        for k in range(3):
            y=.316+.047*k
            line([(.545-.003*k,y),(.68,y+.009),(.788+.014*k,y+.03)],.021,STEEL)
        line([(.452,.444),(.559,.49),(.698,.503),(.798,.491)],.014,SILVER)
    grille.build(False)
    lights=Part('21 · Livia projector and day blades')
    for s in (-1,1):
        def line(points,w,m,d):strip(lights,nose,[(s*x,z) for x,z in points],w,m,d)
        shape=[(.372,.612,.655),(.453,.577,.669),(.565,.572,.678),(.681,.582,.696),
               (.773,.591,.712),(.832,.623,.707),(.862,.651,.686)]
        ribbon(lights,nose,s,shape,GLASS,.024,BLACK)
        cartridge(lights,nose,.505*s,.623,.034,.031,1.235)
        line([(.389,.641),(.47,.658),(.577,.666),(.686,.682),(.78,.694),(.831,.684)],
             .014,LAMP,.036)
        for k in range(3):
            x=.618+.055*k
            line([(x+.014,.671+k*.007),(x+.006,.61+.01*k),(x-.012,.602+k*.008)],
                 .017,LAMP if k==0 else SILVER,.037)
        line([(.796,.653),(.833,.671)],.016,AMBER,.04)
    lights.build()
    hatch=Part('30 · Livia liftgate and matrix lights')
    panel(hatch,tail,[(.437,.737,.027),(.756,.782,.067),(.752,.854,.036)],BLACK,.016,24)
    horizontal(hatch,tail,.468,.843,.02,.006,RED,.021)
    for s in (-1,1):
        def line(points,w,m,d=.031):strip(hatch,tail,[(s*x,z) for x,z in points],w,m,d)
        ribbon(hatch,tail,s,[(.291,.765,.832),(.463,.757,.855),(.652,.773,.884),
                            (.78,.806,.926),(.866,.84,.922),(.877,.884,.914)],RED,.023,BLACK)
        line([(.274,.822),(.468,.839),(.648,.866),(.774,.896),(.85,.902)],
             [.009,.014,.017,.021,.014],TAIL)
        line([(.392,.781),(.522,.783),(.647,.799),(.764,.83),(.839,.866)],.018,STOP)
        line([(.31,.79),(.406,.803),(.477,.807)],.013,LAMP)
        for k in range(5):
            x=.584+.047*k
            line([(x,.797+.008*k),(x+.026,.829+.013*k)],.012,RED if k==0 else STOP)
        line([(.787,.858),(.851,.89)],.009,AMBER)
        line([(.61,.752),(.584,.677),(.506,.59),(.383,.574),(.272,.59)],.009,DARK,.011)
        line([(.321,.386),(.465,.414),(.631,.441),(.73,.489),(.773,.598),(.775,.751)],.008,DARK,.011)
    shield(hatch,tail,0,.804,.062,.032)
    horizontal(hatch,tail,.233,.596,.008,.014,CHROME,.021)
    hatch.build()
    bumper=Part('31 · Livia valance')
    panel(bumper,tail,[(.729,.19,.015),(.805,.259,.017),(.793,.328,.04)],TRIM,.024,20)
    horizontal(bumper,tail,.752,.331,.033,.013,SILVER,.029)
    for s in (-1,1):
        pipe(bumper,tail,s,.609,.269,.092,.049,True)
        strip(bumper,tail,[(s*x,z) for x,z in ((.524,.46),(.65,.471),(.784,.498))],.025,RED,.023)
        for j in range(3):
            x=s*(.143+.116*j)
            flange(bumper,tail,rect(x,.247,.015,.101),ALLOY,.039,STEEL,.014)
    bumper.build(sharp=.691)

def rocca(body,nose,tail):
    grille=Part('20 · Rocca slotted mask')
    panel(grille,nose,[(.428,.418,.025),(.568,.516,.046),(.609,.676,.038),
                      (.591,.796,.038),(.514,.848,-.005)],BLACK,.02,16)
    for s in (-1,1):
        def line(points,w,m,d=.031):strip(grille,nose,[(s*x,z) for x,z in points],w,m,d)
        line([(0,.423),(.416,.444),(.57,.553),(.604,.721),(.588,.832),(.515,.844),(0,.848)],
             .023,SILVER)
        for k in range(6):
            x=.076+.086*k
            line([(x-.03,.46+.023*max(0,k-2)),(x,.578),(x+.028,.815)],.043,ALLOY,.028)
            line([(x-.017,.461+.023*max(0,k-2)),(x+.012,.58),(x+.04,.812)],.008,STEEL,.033)
    shield(grille,nose,0,.658,.102,.041)
    grille.build(False)
    lights=Part('21 · Rocca two-storey optics')
    for s in (-1,1):
        def line(points,w,m,d=.036):strip(lights,nose,[(s*x,z) for x,z in points],w,m,d)
        ribbon(lights,nose,s,[(.619,.787,.838),(.725,.751,.854),(.853,.755,.869),
                             (.924,.772,.855)],GLASS,.027,TRIM)
        line([(.64,.817),(.754,.823),(.847,.832),(.899,.837)],.022,LAMP)
        line([(.733,.794),(.813,.791),(.873,.796)],.009,SILVER)
        line([(.899,.837),(.903,.791)],.021,AMBER)
        ribbon(lights,nose,s,[(.621,.451,.668),(.684,.41,.731),(.801,.401,.716),
                              (.888,.445,.703)],BLACK,.023,TRIM)
        line([(.651,.659),(.689,.692),(.786,.682),(.85,.67),(.841,.556),(.807,.491)],
             .026,ALLOY)
        for k in range(2):
            cartridge(lights,nose,.742*s,.61-.107*k,.041,.034,1.42)
        line([(.658,.433),(.753,.431),(.815,.445)],.023,SILVER)
    lights.build()
    chin=Part('22 · Rocca lower shield')
    panel(chin,nose,[(.793,.217,.024),(.936,.294,.026),(.907,.377,.021),(.778,.406,.011)],
          [TRIM,ALLOY,TRIM],.026,22)
    panel(chin,nose,[(.534,.219,.018),(.637,.282,.054),(.563,.329,.015)],[STEEL,SILVER],.036)
    for s in (-1,1):
        for j in range(4):
            x=(.076+.116*j)*s
            flange(chin,nose,rect(x,.279,.079,.041,.014,1),TRIM,.039)
        stripe=[(.65,.329),(.746,.348),(.872,.354)]
        strip(chin,nose,[(x*s,z) for x,z in stripe],.032,LAMP,.04)
    chin.build(False)
    hatch=Part('30 · Rocca tailgate optics')
    panel(hatch,tail,[(.647,.808,.007),(.703,.872,.02),(.594,.983,-.015)],BLACK,.014,16)
    shield(hatch,tail,0,.898,.075,.024)
    for s in (-1,1):
        def line(points,w,m,d=.031):strip(hatch,tail,[(s*x,z) for x,z in points],w,m,d)
        ribbon(hatch,tail,s,[(.418,.86,.968),(.666,.859,.99),(.718,.747,1.025),
                             (.785,.678,1.041),(.891,.728,1.003)],RED,.025,TRIM)
        line([(.434,.938),(.626,.952),(.742,.977),(.821,.98),(.849,.931),(.835,.763)],
             [.014,.026,.034,.039,.037,.023],TAIL,.038)
        line([(.77,.798),(.753,.904),(.703,.917),(.519,.908)],.021,STOP,.039)
        line([(.746,.744),(.781,.725),(.847,.776)],.016,LAMP,.037)
        line([(.678,.865),(.602,.876),(.509,.875)],.011,AMBER,.038)
        line([(.669,.856),(.653,.719),(.634,.617),(.595,.542),(.499,.515),(.327,.513)],.01,DARK,.01)
        line([(.255,.682),(.395,.676),(.563,.686)],.011,SILVER,.016)
    horizontal(hatch,tail,.206,.635,.003,.03,BLACK,.019)
    hatch.build()
    lower=Part('31 · Rocca rear protection')
    panel(lower,tail,[(.771,.221,.028),(.877,.307,.029),(.9,.396,.075),(.815,.427,.094)],
            [BLACK,TRIM,ALLOY],.023,22)
    panel(lower,tail,[(.524,.236,.012),(.654,.29,.066),(.557,.363,.016)],[STEEL,SILVER],.034)
    for s in (-1,1):
        for j in range(4):
            x=(.076+.136*j)*s
            flange(lower,tail,rect(x,.304,.094,.049,.016,1),TRIM,.039)
        lamp=[(s*x,z) for x,z in ((.659,.553),(.73,.561),(.817,.587))]
        strip(lower,tail,lamp,.054,BLACK,.018)
        strip(lower,tail,lamp,.029,RED,.028)
    lower.build(False)

def borgo(body,nose,tail):
    grille=Part('20 · Borgo radiator')
    panel(grille,nose,[(.522,.527,.008),(.552,.636,.001),(.54,.787,-.006)],BLACK,.018,12)
    for j in range(7):
        horizontal(grille,nose,.528,.549+.036*j,.002,.013,CHROME,.025)
    for s in (-1,1):
        path=[(0,.521),(.507,.526),(.544,.541),(.552,.654),(.535,.785),(.32,.793),(0,.796)]
        strip(grille,nose,[(x*s,z) for x,z in path],.018,CHROME,.031)
        for x in (.191,.373):
            strip(grille,nose,[(s*x,.536),(s*x,.777)],.011,STEEL,.021)
    shield(grille,nose,0,.649,.071,.036)
    grille.build()
    lights=Part('21 · Borgo sealed beams')
    for s in (-1,1):
        x,z=.701*s,.676
        optics(lights,nose,x,z,1.,1.,((.14,BLACK,-.002),(.139,BLACK,.018),(.132,BLACK,.026),
               (.114,CHROME,.032),(.104,STEEL,.037),(.091,ENAMEL,.041)),0,24,1.)
        for j in range(-2,3):
            t=.025*j
            strip(lights,nose,[(x+t,z-.068),(x+t,z+.068)],.004,SILVER,.044)
        flange(lights,nose,rect(x,.485,.196,.061,.018,1),CHROME,.026,STEEL,.023)
        flange(lights,nose,rect(x,.485,.18,.049,.014,1),AMBER,.031)
    lights.build()
    for rear,face in enumerate((nose,tail)):
        part=Part(('22 · Front','32 · Rear')[rear]+' rolled bumper')
        panel(part,face,[(.779,.307,.004),(.859,.331,.005),(.863,.415,.004),
                         (.815,.432,.004)],[STEEL,TRIM,SILVER],.031,18)
        horizontal(part,face,.853,.369,.004,.03,BLACK,.036,16)
        for s in (-1,1):
            flange(part,face,rect(.442*s,.371,.073,.133,.013,1),RUBBER,.048,BLACK,.032)
            if rear:
                flange(part,face,rect(.681*s,.505,.124,.038,.009,1),RED,.014)
            else:
                for k in range(3):
                    strip(part,face,[(s*.111,.216+.022*k),(s*.356,.218+.022*k)],.014,DARK,.017)
        part.build(sharp=.72)
    rear=Part('30 · Borgo combination lamps')
    for s in (-1,1):
        x=.812*s
        flange(rear,tail,rect(x,.784,.137,.338,.023),BLACK,.024,TRIM,.028)
        for z,h,m in ((.888,.087,AMBER),(.783,.116,RED),(.682,.071,LAMP)):
            flange(rear,tail,rect(x,z,.112,h,.012,1),m,.031,STEEL,.006)
        for j in range(3):
            strip(rear,tail,[(x-.051,.749+j*.033),(x+.051,.749+j*.033)],.023,
                  STOP if j<2 else TAIL,.035)
        flange(rear,tail,rect(x,.692,.106,.007),SILVER,.034)
    pipe(rear,tail,-1,.576,.261,.047,.047)
    rear.build(sharp=.77)
    cargo=Part('31 · Borgo split rear doors')
    for s in (-1,1):
        def line(points,w,m,d=.016):strip(cargo,tail,[(s*x,z) for x,z in points],w,m,d)
        line([(.025,.627),(.586,.629),(.652,.648),(.681,.717),(.681,.945),(.671,1.021),
              (.67,1.159),(.662,1.447),(.647,1.593),(.601,1.627),(.026,1.645)],.013,DARK)
        for z in (.83,1.487):
            flange(cargo,tail,rect(s*.67,z,.129,.056,.011,1),STEEL,.029,ALLOY,.023)
            flange(cargo,tail,rect(s*.67,z,.026,.064),TRIM,.035)
        contour=rect(s*.322,1.319,.526,.492,.053,3)
        badge(cargo,tail,contour,GLASS,BLACK,.022,.035)
        line([(.144,1.103),(.289,1.141),(.477,1.171)],.019,BLACK,.047)
        line([(.213,1.103),(.294,1.107),(.412,1.112),(.536,1.127)],.015,TRIM,.052)
        if s>0:
            flange(cargo,tail,rect(.139,.845,.168,.045,.009,1),CHROME,.033,BLACK,.033)
        else:shield(cargo,tail,-.307,.867,.068,.017)
    strip(cargo,tail,[(0,z) for z in seq(.626,1.644,17)],.019,BLACK,.026)
    cargo.build(False)



def identity(body,tail):
    i=body.i
    part=Part('34 · Tailgate lettering')
    x,z,w,h=((0,.674,.324,.039),(0,.737,.364,.041),(.361,.854,.181,.036))[i]
    text=('LIVIA','ROCCA','BORGO')[i]
    for j,c in enumerate(text):
        for trail in GLYPHS[c]:
            glyph=[(x+(j-2)*w*.2+(int(v[0])-2)*w*.03,z+(int(v[1])-3)*h/6) for v in trail.split()]
            strip(part,tail,glyph,.006 if i!=2 else .0045,CHROME,.019)
    if i==1:
        for j,c in enumerate('Q4'):
            for trail in GLYPHS[c]:
                glyph=[(.537+j*.059+(int(v[0])-2)*.011,.615+(int(v[1])-3)*.008)
                       for v in trail.split()]
                strip(part,tail,glyph,.009,CHROME if not j else RED,.021)
    if i==2:
        strip(part,tail,[(-.207,1.656),(0,1.66),(.207,1.656)],.031,BLACK,.019)
        strip(part,tail,[(-.185,1.656),(0,1.66),(.185,1.656)],.016,STOP,.024)
    part.build(False)

def wiper(top,part,x,y,w,slope,d=.028):
    arm=[(x-w*.44,y-.012),(x-w*.19,y+.027),(x+.029,y+.024)]
    strip(part,top,arm,.029,BLACK,d)
    strip(part,top,arm,.012,ALLOY,d+.005)
    flange(part,top,oval(x-w*.44,y-.012,.028,.022,8),TRIM,d+.002)
    line=[(x+w*u,y+.019+u*slope+.02*u*u) for u in seq(-.5,.5,6)]
    strip(part,top,line,.022,TRIM,d+.011)
    strip(part,top,line,.011,BLACK,d+.017)

def roof(body):
    i=body.i
    top=Surface(body,2)
    part=Part('13 · Cowling and washer jets')
    for s in (-1,1):
        rail=[(s*mix(.651,.48,t),mix(body.f0+.025,body.high-.129,t)) for t in seq(0,1,16)]
        strip(part,top,rail,.009,DARK,.006)
        pad=top(.361*s,body.f0+.108)
        block(part,pad,(.057,.032,.018),BLACK)
    cowl=[(u*.664,body.f0-.029+.042*(1-u*u)) for u in seq(-1,1,13)]
    strip(part,top,cowl,.052,BLACK,.009)
    for x in (-.332,.277):wiper(top,part,x,body.f0-.077,.605,-.037)
    part.build(False)

    rails=Part('14 · Roof rails and coach mouldings')
    if i==2:
        # Rounded longitudinal stiffening flutes on the delivery van.
        for s in (-1,1):
            for j in range(3):
                x=s*(.099+.217*j)
                old=None
                for y in seq(body.r1+.075,body.f1-.118,10):
                    width=.042
                    rise=.015*smooth(body.r1+.074,body.r1+.209,y)*smooth(body.f1-.116,body.f1-.255,y)
                    row=[top(x+width*u,y,d*rise+.001) for u,d in ((-1,-.08),(-.49,1),(.49,1),(1,-.08))]
                    if old:rails.skin(old,row,BODY)
                    old=row
            strip(rails,top,[(.738*s,y) for y in seq(-2.024,.457,21)],.024,SILVER,.012)
    else:
        for s in (-1,1):
            x=s*(.599 if i==0 else .645)
            old=None
            for y in seq(body.r1+.03,body.f1-.045,14):
                rise=(.031 if i==0 else .078)*smooth(body.r1,body.r1+.195,y)*smooth(body.f1,body.f1-.232,y)
                h=top(x,y)[2]+rise
                low=h-.038 if i==1 else top(x,y)[2]-.016
                row=[(x-.027,y,low),(x-.027,y,h-.012),(x-.018,y,h),(x+.018,y,h),
                     (x+.027,y,h-.012),(x+.027,y,low)]
                if old:rails.skin(old,row,[BLACK,SILVER,SILVER,STEEL,BLACK,TRIM],loop=True)
                if old is None:rails.face(row,BLACK,True)
                old=row
            rails.face(old,BLACK)
            if i==1:
                for y in (-1.432,-.75,-.022):
                    block(rails,top(x,y,.021),(.085,.116,.087),TRIM)
        if i==1:
            for y in (-1.307,-.169):
                z=top(.645,y,.089)[2]
                block(rails,(0,y,z),(1.428,.079,.03),STEEL)
                for s in (-1,1):block(rails,(s*.665,y,z-.011),(.109,.119,.059),TRIM)
        # Recessed navigation aerial on the glasshouse centre line.
        y=body.r1+.139
        start=top(0,y,-.002)
        block(rails,start,(.078,.149,.025),BLACK)
        beam(rails,top(0,y-.036,.006),top(0,y+.024,.064),.041,.033,BODY)
    rails.build(sharp=.76)
    if i==2:return

    lip=Part('15 · Hatch aero lip')
    r=body.r1
    old=None
    for u in seq(-1,1,24):
        x=u*(.684 if i==0 else .747)
        z=top(x,r-.004)[2]+.021
        aft=r-.195+.036*u*u
        row=[(x,r+.086,z-.045),(x,r+.026,z-.008),(x,aft+.016,z+.018),
             (x,aft,z+.007),(x,aft+.01,z-.022),(x,r+.002,z-.063)]
        if old:lip.skin(old,row,[BODY,BODY,BODY,BLACK,TRIM,BLACK],loop=True)
        else:lip.face(row,BODY,True)
        old=row
    lip.face(old,BODY)
    lens=Surface(body,1,-1,r-.195)
    z=top(0,r-.004)[2]+.015
    flange(lip,lens,rect(0,z,.458,.027,.009,1),RED,.006,BLACK,.023)
    flange(lip,lens,rect(0,z,.427,.014),STOP,.008)
    lip.build(sharp=.65)
    screen=Part('16 · Hatch glass wiper and demister')
    for t in seq(.215,.756,7):
        ledge=mix(body.r0,body.r1,t)
        strip(screen,top,[(x,ledge-.02*(1-x*x)) for x in seq(-.541,.541,12)],.003,ALLOY,.004)
    wiper(top,screen,.14,body.r0+.061,.657,.025,.037)
    screen.build(False)

def mouldings(body,s,side):
    i=body.i
    lip=Part('17 · Arch reveals and side markers')
    for y,r in body.axes:
        R=r+body.gap
        width=(.023,.053,.024)[i]
        a=R+.021+width*.5
        points=[(y+a,body.sill+.081)]
        points.extend((y+a*cos(t),r+a*sin(t)) for t in seq(.0,pi,18))
        points.append((y-a,body.sill+.081))
        strip(lip,side,points,width,TRIM if i==1 else BODY,.011)
        inner=[(y+(R+.014)*cos(t),r+(R+.014)*sin(t)) for t in seq(0,pi,18)]
        strip(lip,side,inner,.011,BLACK,.011)
    front=body.axes[1][0]
    x,z=(front+.516,.642) if i!=1 else (front+.547,.727)
    flange(lip,side,rect(x,z,.107,.041,.016,1),BLACK,.011)
    flange(lip,side,rect(x,z,.088,.024,.01,1),AMBER,.016)
    if s==1:
        filler=(-1.566,.879) if i!=1 else (-1.683,.949)
        outline=rect(*filler,.199,.143,.029) if i!=2 else oval(*filler,.067,.067,14)
        strip(lip,side,outline,.008,BLACK,.009,True)
        if i==2:
            flange(lip,side,oval(*filler,.048,.048,12),STEEL,.013,TRIM,.008)
    if i==2:
        for j in range(4):
            y=.789+.052*j
            strip(lip,side,[(y,.803),(y+.056,.906)],.023,BLACK,.011)
    lip.build(False)

def wheel(body):
    i=body.i
    tyre=Part('60 · Radial and drop-centre rim')
    w=(.126,.139,.111)[i]
    r=body.wr
    bead=(.235,.243,.188)[i]
    n=24
    angles=cosine(n)
    def ring(x,rad):
        return [(x,rad*cos(a),rad*sin(a)) for a in angles]
    # Profile from the inside of the barrel to the shoulder and outer bead.
    section=[(-w*.86,bead,BLACK),(-w,.89*r,RUBBER),(-w*.79,.988*r,RUBBER),
             (-w*.617,r,RUBBER),(w*.618,r,RUBBER),(w*.853,r*.978,RUBBER),
             (w,r*.896,RUBBER),(w*.966,bead+.009,RUBBER),(w*.978,bead-.004,SILVER),
             (w*.917,bead-.019,ALLOY),(w*.494,bead-.021,BLACK)]
    old=None
    for x,radius,mat in section:
        row=ring(x,radius)
        if old:tyre.skin(old,row,mat,loop=True)
        else:tyre.face(row,TRIM,True)
        old=row
    tyre.face(old,DARK)
    tyre.build(sharp=.955)
    rim=Part('61 · '+('Turbina','Alpino','Lamiera')[i])
    def local(angle,offset,rad,tangent):
        return offset,rad*cos(angle)-tangent*sin(angle),rad*sin(angle)+tangent*cos(angle)
    if i!=2:
        rotor=Part('62 · Vented rotor')
        rotor.face(ring(w*.534,bead-.053),STEEL)
        rotor.face(ring(w*.561,.087),ALLOY)
        rotor.build(False)
        for a in cosine(5 if i==0 else 6):
            def fork(rad,u,rise):return local(a,rise*w,rad,u)
            if i==0:
                rim.face([fork(.032,-.023,.894),fork(.128,-.016,.944),fork(.148,.03,.928),fork(.034,.026,.895)],STEEL)
                for s in (-1,1):
                    edge=[fork(.097,.002+s*.016,.936),fork(bead-.003,.039+s*.06,.974),
                          fork(bead-.003,.039+s*.084,.974),fork(.114,.003+s*.03,.939)]
                    rim.face(edge,SILVER,s<0)
                    rim.face([edge[1],edge[2],fork(bead-.003,.039+s*.084,.709),fork(bead-.003,.039+s*.06,.709)],
                             ALLOY,s<0)
            else:
                points=[(.031,-.032,.892),(.139,-.043,.938),(bead-.01,-.065,.97),
                        (bead-.01,.065,.97),(.139,.041,.938),(.031,.032,.892)]
                rim.face([fork(*t) for t in points],ALLOY)
                for s in (-1,1):
                    rim.face([fork(.061,s*.021,.91),fork(.14,s*.024,.956),
                              fork(bead-.009,s*.039,.984),fork(bead-.009,s*.061,.984),
                              fork(.14,s*.04,.956)],SILVER,s<0)
        rim.skin(ring(.081,.059),ring(w*.972,.053),STEEL,loop=True)
        rim.face(ring(w*.972,.053),BLACK)
        for a in cosine(5 if i==0 else 6):
            rim.face([local(a,w*.983,y,z) for y,z in oval(.041,0,.0078,.0078,6)],SILVER)
        rim.face([(w*.986,*v) for v in [(0,.02),(-.021,.009),(0,-.021),(.021,.009)]],SILVER)
    else:
        rim.skin(ring(w*.77,bead-.016),ring(w*.902,.102),STEEL,loop=True)
        for a in cosine(12):
            rim.face([local(a,w*.897,y,z) for y,z in oval(.137,0,.017,.024,7)],BLACK)
        rim.skin(ring(.097,.104),ring(.112,.084),CHROME,loop=True)
        rim.face(ring(.112,.084),SILVER)
        for a in cosine(4):
            rim.face([local(a,.113,y,z) for y,z in oval(.061,0,.009,.009,6)],ALLOY)
        rim.face([(w*1.019,y,z) for y,z in oval(0,0,.032,.032,10)],BLACK)
    rim.build(False)

def brakes(body):
    part=Part('18 · Wheel carriers')
    w=(.126,.139,.111)[body.i]
    dist=(.166,.177,.14)[body.i]
    for y,r in body.axes:
        for s in (-1,1):
            x=s*(body.hub+w*.658)
            q=-.729 if y>0 else .701
            u=y+q*dist
            v=r+.637*dist
            beam(part,(x,u-.04,v+.054*sign(q)),(x,u+.04,v-.054*sign(q)),.022,.052,
                 BRAKE if body.i==0 else STEEL)
    part.build(False)



def glass_seals(body):
    """Weather strips over the common roof and door-glass boundaries."""
    i=body.i
    top=Surface(body,2)
    stripwork=Part('19 · Bonded glazing')
    for back in (False,True):
        if i==2 and back:continue
        for y in ((body.r0+.019,body.r1-.012) if back else (body.f0-.007,body.f1+.014)):
            line=[body.roofline(y,u)[:2] for u in seq(-.959,.959,16)]
            strip(stripwork,top,line,.024 if back else .021,BLACK,.011)
    for s in (-1,1):
        side=Surface(body,0,s)
        a,b=body.pillars[-3 if i==2 else 1],body.pillars[-2]
        sections=sorted({*seq(a,b,13),*[y for y in body.stations if a+.046<y<b-.045]})
        marks=[]
        for y in sections:
            if marks and abs(y-marks[-1])<.042:continue
            marks.append(y)
        line=[body.cab(s,y,.918)[1:] for y in marks]
        strip(stripwork,side,line,.009 if i!=2 else .014,STEEL if i==1 else SILVER,.009)
        # Seal the front edge of the opening, returning to the upper trim.
        end=[body.cab(s,b,v)[1:] for v in (.146,.388,.718,.918)]
        strip(stripwork,side,end,.017,BLACK,.009)
        if i!=2:
            q=[body.cab(s,a,v)[1:] for v in (.089,.302,.657,.918)]
            strip(stripwork,side,q,.016,BLACK,.011)
    stripwork.build(False)

def fittings(body):
    i=body.i
    front=Surface(body,1,1)
    rear=Surface(body,1,-1)
    top=Surface(body,2)
    part=Part('35 · Rear trim')
    quarter=Part('36 · '+('Returning light guides' if i!=2 else 'Cargo panel tracks'))
    inlet=Part('23 · '+('Lower grille' if i==0 else 'Tow caps' if i==1 else 'Bonnet vents'))
    if i!=2:
        for s in (-1,1):
            # Flush parking transducers with a dark flexible ring.
            for x in (.347,.692):
                z=(.488 if x<.45 else .546) if i==0 else (.466 if x<.45 else .52)
                depth=.021 if i==0 else .031
                sweep(part,rear,oval(s*x,z,.018,.018,8),BLACK,depth)
                sweep(part,rear,oval(s*x,z,.013,.013,8),BODY,depth+.003)
            # Wrap the rear lens into the quarter panel.
            side=Surface(body,0,s)
            y=body.low
            zz=.844 if i==0 else .958
            line=[(y+.219,zz),(y+.307,zz+.024),(y+.415,zz+.045)]
            strip(quarter,side,line,[.061,.042,.016],RED,.014)
            strip(quarter,side,line,[.016,.01,.004],TAIL,.018)
        z=.559 if i==0 else .59
        flange(part,rear,rect(0,z,.119,.057,.014,1),BLACK,.032,TRIM,.031)
        sweep(part,rear,oval(0,z,.023,.023,10),STEEL,.035)
        sweep(part,rear,oval(0,z,.016,.016,10),GLASS,.038)
        if i==0:
            # Vertical air guides behind the horizontal bumper ribs.
            for s in (-1,1):
                for k in range(6):
                    x=s*(.038+.072*k)
                    strip(inlet,front,[(x*1.14,.239),(x*1.082,.311),(x,.458)],.009,ALLOY,.02)
                for k in range(4):
                    x=s*(.574+.051*k)
                    strip(inlet,front,[(x,.292),(x,.372),(x,.436)],.011,ALLOY,.026)
        else:
            for s in (-1,1):
                x=.72*s
                flange(part,rear,rect(x,.362,.149,.061,.021,1),BLACK,.037,ALLOY,.023)
                flange(part,rear,rect(x,.362,.11,.033,.011,1),STEEL,.04)
                # Recessed front recovery point caps in the black cladding.
                flange(inlet,front,rect(.712*s,.289,.083,.061,.015,1),TRIM,.032)
    else:
        for s in (-1,1):
            # A wide sliding-door guide, rubber door stops and deep fender
            # beads give the unglazed side panels a practical load bay.
            side=Surface(body,0,s)
            edge=[(-1.854,1.173),(-1.786,1.117),(-.725,1.117),(-.604,1.169),
                  (-.604,1.453),(-.696,1.511),(-1.768,1.511),(-1.854,1.448)]
            refined=[]
            for j,(x,z) in enumerate(edge):
                a,b=edge[(j+1)%len(edge)]
                steps=max(1,int(max(abs(x-a),abs(z-b))/.11))
                refined.extend((mix(x,a,k/steps),mix(z,b,k/steps)) for k in range(steps))
            strip(quarter,side,refined,.013,STEEL,.009,True)
            track=[(y,.983) for y in seq(-1.969,-.523,16)]
            strip(quarter,side,track,.038,BLACK,.014)
            strip(quarter,side,track,.016,STEEL,.018)
            for x in (-1.953,-.621):flange(quarter,side,rect(x,.983,.069,.061,.01,1),TRIM,.026,STEEL,.021)
            for z in (.792,1.437):
                flange(quarter,side,rect(-1.888,z,.048,.077,.011,1),RUBBER,.017,BLACK,.012)
            # Short factory signature in polished aluminium by the door jamb.
            for j in range(3):
                x=.445+j*.043
                strip(quarter,side,[(x,.881),(x+.046,.938)],.021,CHROME,.014)
            pipe_mark=[(s*x,z) for x,z in ((.49,.602),(.658,.609),(.771,.607))]
            strip(part,rear,pipe_mark,.012,SILVER,.012)
            for k in range(4):
                x=s*(.102+k*.098)
                vent=[(x+.032*u,1.086+.004*u*u) for u in seq(-1,1,4)]
                strip(inlet,top,vent,.033,BLACK,.011)
                strip(inlet,top,vent,.009,STEEL,.015)
    part.build(sharp=.76)
    quarter.build(sharp=.76)
    inlet.build(sharp=.76)


def corner_data(group):
    """Split only where material or custom normal differs, in Blender space."""
    positions=[];normals=[];tags=[];ids=[]
    for obj in group.objects:
        m=obj.data
        m.calc_loop_triangles()
        n=len(m.vertices);k=len(m.loops);t=len(m.loop_triangles)
        xyz=np.empty(n*3,np.float32)
        m.vertices.foreach_get('co',xyz)
        verts=np.empty(k,np.int32)
        m.loops.foreach_get('vertex_index',verts)
        loops=np.empty(t*3,np.int32)
        m.loop_triangles.foreach_get('loops',loops)
        norm=np.empty(k*3,np.float32)
        m.corner_normals.foreach_get('vector',norm)
        face=np.empty(t,np.int32)
        m.loop_triangles.foreach_get('polygon_index',face)
        mid=np.empty(len(m.polygons),np.int32)
        m.polygons.foreach_get('material_index',mid)
        converter=np.asarray([m['STR1 finish'] for m in m.materials])
        positions.append(xyz.reshape(-1,3)[verts[loops]])
        normals.append(norm.reshape(-1,3)[loops])
        tags.append(converter[mid[face]].repeat(3))
        ids.extend([int(obj.name[:2])]*t)
    return np.vstack(positions),np.vstack(normals),np.hstack(tags),np.asarray(ids)

def cavity(vertices,normal,faces,tags):
    """Local vertex exposure only. The existing shader reads it in finish.y."""
    tree=BVHTree.FromPolygons(vertices.tolist(),faces.tolist(),all_triangles=True)
    total=22
    dirs=[]
    for k in range(total):
        h=(k+.5)*2/total-1
        a=2.39996323*k
        dirs.append(Vector((cos(a)*sqrt(1-h*h),sin(a)*sqrt(1-h*h),h)))
    values=[]
    for xyz,n,mid in zip(vertices.tolist(),normal.tolist(),tags.tolist()):
        broad=mid in (BODY,GLASS)
        base=Vector(xyz)+Vector(n)*.00165
        q=Vector(n);blocked=0
        for direction in dirs:
            dp=direction.dot(q)
            if dp<=0:continue
            reach=tree.ray_cast(base,direction,.331)[3]
            if reach is None:continue
            factor=smooth(.001,.036,reach) if broad else .965
            blocked+=dp*factor*(1.-reach/.331)
        light=max(1-3.85*blocked/total,.52 if broad else .128)
        values.append(light)
    # Stabilise neighbouring normals on smooth panels, preserving hard edges.
    values=np.asarray(values)
    a=faces.ravel()
    b=np.roll(faces,1,axis=1).ravel()
    m=np.maximum(0,(normal[a]*normal[b]).sum(axis=1))**6
    left,right,weight=np.r_[a,b],np.r_[b,a],np.r_[m,m]
    count=np.bincount(left,weights=weight,minlength=len(values))
    strength=np.where(tags==BODY,.725,np.where(tags==GLASS,.46,.136))
    strength[count<.004]=0.
    for _ in range(2):
        neighbours=np.bincount(left,weights=values[right]*weight,minlength=len(values))
        values+=strength*(neighbours/np.maximum(count,.00001)-values)
    return np.rint(255*values).astype(np.int16)

def audit(xyz,tags,codes):
    """Measure exposed lamp area and trim seating by querying geometric surfaces."""
    faces=np.arange(len(xyz)).reshape(-1,3)
    tree=BVHTree.FromPolygons(xyz.tolist(),faces.tolist(),all_triangles=True)
    tri=xyz[faces]
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    counts=Counter()
    for i,(tag,code,normal,point) in enumerate(zip(tags[::3].tolist(),codes.tolist(),normals.tolist(),tri.mean(axis=1).tolist())):
        if code==23 and point[2]>.93:axis=2;s=1
        elif code in (20,21,22,23,42):axis=1;s=1
        elif code in (30,31,32,34,35,41):axis=1;s=-1
        elif code in (11,17,36):axis=0;s=sign(point[0])
        elif code in (13,14,16):axis=2;s=1
        elif code==15:axis=1;s=-1
        else:continue
        origin=point[:];origin[axis]=s*3.
        direction=[0.,0.,0.];direction[axis]=-s
        hit=tree.ray_cast(origin,direction)[0]
        if hit is None:continue
        exposed=(hit[axis]-point[axis])*s<.0005
        signed=normal[axis]*s*5000
        area=abs(signed)
        if area<.0001:continue
        group=(code,tag) if tag in (STOP,TAIL,LAMP) else (code,-1)
        counts[group,0]+=area
        if exposed:
            counts[group,1]+=area
            if signed<0:counts[group,2]+=area
    for group in sorted({k[0] for k in counts}):
        a,b,c=(counts[group,t] for t in range(3))
        print('%s/%s cm2 %5.1f/%5.1f shown, %3.1f wrong'%(group[0],group[1],b,a,c),flush=True)

def packet(group):
    xyz,norm,mat,codes=corner_data(group)
    assert np.isfinite(xyz).all() and np.isfinite(norm).all()
    if 'survey' in ARGS and codes.min()==1:audit(xyz,mat,codes)
    # Quantise only once. The existing decoder reads 8 signed shorts and a
    # 32-bit index per corner, then scales positions by one twelfth mm.
    packed=np.zeros((len(xyz),8),dtype='<i2')
    packed[:,:3]=np.rint(xyz*12000)
    packed[:,3:6]=np.rint(norm*32000)
    packed[:,6]=mat
    tri=packed[:,:3].astype(np.float64).reshape(-1,3,3)
    area=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    m=packed[:,3:6].astype(np.float64).reshape(-1,3,3)
    bad=np.any((m*m).sum(axis=2)<31000**2,axis=1)
    nonzero=np.any(area!=0,axis=1)
    flip=(area*m.sum(axis=1)).sum(axis=1)<0
    if np.any(~nonzero|bad|flip):
        print('Degenerate',Counter(codes[~nonzero].tolist()),'flipped',Counter(codes[flip].tolist()),
              'bad normals',Counter(codes[bad].tolist()),flush=True)
        if 'survey' in ARGS:
            for j in np.nonzero(~nonzero|bad|flip)[0][:4]:print(codes[j],tri[j].tolist())
    assert np.all(nonzero) and not np.any(bad|flip)
    kept=packed
    vertices,order,inv=np.unique(kept,axis=0,return_index=True,return_inverse=True)
    permute=np.argsort(order)
    vertices=vertices[permute].copy()
    mapping=np.empty(len(permute),dtype='<u4')
    mapping[permute]=np.arange(len(permute))
    indices=mapping[inv.reshape(-1)]
    if not DRY or 'shade' in ARGS:
        vertices[:,7]=cavity(vertices[:,:3]/12000,vertices[:,3:6]/32000,
                             indices.reshape(-1,3),vertices[:,6])
    else:vertices[:,7]=255
    # The Y-up runtime keeps positive Z pointing at the tail.
    vertices[:,[1,2,4,5]]=vertices[:,[2,1,5,4]]
    vertices[:,[2,5]]*=-1
    data=struct.pack('<II',len(vertices),len(indices))+vertices.tobytes()+indices.tobytes()
    print(group.name,len(vertices),'vertices',len(indices)//3,'triangles',
          'extents',xyz.min(axis=0).round(4),xyz.max(axis=0).round(4),flush=True)
    return data,len(indices)//3

def pivot(name,parent,group,position,size):
    obj=bpy.data.objects.new(name,None)
    obj.empty_display_type='PLAIN_AXES'
    obj.empty_display_size=size
    obj.parent=parent
    obj.location=position
    group.objects.link(obj)
    return obj

def assembly(body,root,pressings,wheels):
    prefix=NAMES[body.i]+'  /  '
    base=pivot(root.name,None,root,((body.i-1)*3.42,0.,0.),.65)
    base['Game model']=str(body.i+3)+'-lite.car'
    base['Wheelbase (m)']=body.axes[1][0]-body.axes[0][0]
    base['Traffic chassis']=body.i
    sprung=pivot(prefix+'Sprung body',base,pressings,(0,0,.54),.31)
    for ob in pressings.objects:
        if ob==sprung:continue
        ob.parent=sprung
        ob.location=-sprung.location
    rim=list(wheels.objects)
    for y,r in body.axes:
        for s in (-1,1):
            name=prefix+('Rear ' if y<0 else 'Front ')+('left' if s<0 else 'right')
            master=y<0 and s>0
            c=wheels if master else collection(root,name)
            if master:c.name=name
            joint=pivot(name+' · Knuckle',base,c,(s*body.hub,y,r),.27)
            roll=pivot(name+' · Spin',joint,c,(0,0,0),.18)
            mat=Matrix.Rotation(pi if s<0 else 0.,4,'Z')@Matrix.Diagonal((1,r/body.wr,r/body.wr,1))
            for ob in rim:
                v=ob if master else ob.copy()
                if not master:c.objects.link(v)
                v.parent=roll
                v.matrix_basis=mat

def build(index):
    global palette,batch
    root=collection(SCENE.collection,'Viaggio '+NAMES[index])
    root.color_tag=('COLOR_05','COLOR_02','COLOR_03')[index]
    palette=finishes(index)
    batch=pressings=collection(root,NAMES[index]+'  /  Body')
    body=Stamp(index)
    detail(body)
    batch=wheels=collection(root,NAMES[index]+'  /  Wheel')
    wheel(body)
    shell,n=packet(pressings)
    rim,t=packet(wheels)
    header=struct.pack('<4s6f',b'STR1',*HEADERS[index])
    assert header==(ROOT/'public'/'models'/f'{index}-lite.car').read_bytes()[:28]
    data=header+shell+rim
    print(NAMES[index],n+4*t,'triangles including wheels,',len(data),'bytes',flush=True)
    if not DRY:
        assert n+4*t<=16000
        assert max(v.co.z for ob in pressings.objects for v in ob.data.vertices)<=1.8
        assembly(body,root,pressings,wheels)
    return data

def workshop():
    guide=bpy.data.texts.new('Viaggio · Scene guide')
    guide.write("""VIAGGIO   /   CARROZZERIA

Livia Turismo   /   A long-roof sports estate with a glazed roof.
Rocca Q4        /   A high-clearance alpine crossover with a cargo rack.
Borgo Furgone   /   A vintage delivery van with split rear doors.

The model origins are in metres. Forward is +Y. Each empty at the root of
a vehicle moves that entire car. Pitch and roll the sprung body separately.
Turn a wheel knuckle about Z to steer. Turn the spin pivot about X to roll.
The four wheels share the matching wheel mesh.

The numeric finish prefixes correspond to STR1 surface tags. The game adds
lighting, paint colour and road damage. To rebuild the traffic packets, edit
art/viaggio.py and run the Blender command given at the top of the script.
""")
    guide.use_fake_user=True
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        view=area.spaces.active
        view.region_3d.view_distance=9.4
        view.region_3d.view_location=(0,0,.854)
        view.region_3d.view_rotation=Matrix.Rotation(.284,3,'Z').to_quaternion()@Matrix.Rotation(1.201,3,'X').to_quaternion()
        view.clip_start=.016
        view.clip_end=160
        view.shading.type='SOLID'
        view.shading.color_type='MATERIAL'
        view.overlay.show_overlays=False
    SCENE.render.threads_mode='FIXED'
    SCENE.render.threads=1
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'Viaggio.blend'),compress=True)

def main():
    variants=sorted({int(a)-3 for a in ARGS if a.isdigit()}) or [0,1,2]
    if any(i not in range(3) for i in variants):raise ValueError('Valid variant IDs are 3, 4 and 5.')
    packets={i:build(i) for i in variants}
    if not DRY:
        if len(variants)==3:workshop()
        for i,data in packets.items():
            (ROOT/'public'/'models'/f'{i+3}-lite.car').write_bytes(data)



def steering_clearance(name,skin,hub,axle,scale,wheel,triangles):
    """Minimum distance between the swept tread and the closed wheel house."""
    points=wheel*np.asarray((1.,scale,scale))
    r=points[:,2].max()
    clearance=10.
    for side in (-1,1):
        centre=(side*hub,axle,r)
        assert skin.ray_cast(centre,(side,0,0))[0] is None
        for angle in (-.494,-.247,0.,.247,.494):
            turned=(points*np.asarray((side,side,1)))@np.asarray(Matrix.Rotation(angle,3,'Z')).T+centre
            track=BVHTree.FromPolygons(turned.tolist(),triangles,all_triangles=True)
            crossings=skin.overlap(track)
            assert not crossings,(name,side,angle,crossings[:3])
            for point in turned:
                gap=skin.find_nearest(point)[3]
                clearance=min(clearance,gap)
    assert clearance>.005,clearance
    print(name,'minimum front wheel clearance',round(1000*clearance,1),'mm')
def validate():
    """Reopen the authored workshop, then compare its vertices to the STR1 files."""
    from mathutils.kdtree import KDTree
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'art'/'Viaggio.blend'),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    assert not bpy.data.libraries
    assert len(bpy.context.scene.collection.children)==3
    assert not bpy.data.cameras
    assert 'Viaggio · Scene guide' in bpy.data.texts
    def reference(buf,start):
        n,k=struct.unpack_from('<II',buf,start)
        v=np.frombuffer(buf,dtype='<i2',offset=start+8,count=n*8).reshape(n,8)
        return v[:,[0,2,1]]*np.array([1.,-1.,1.])/12000,start+8+n*16+k*4
    def compare(pristine,objects,base):
        points=[]
        for ob in objects:
            if ob.type!='MESH':continue
            local=base.matrix_world.inverted()@ob.matrix_world
            points.extend(local@v.co for v in ob.data.vertices)
        tree=KDTree(len(points))
        for i,p in enumerate(points):tree.insert(p,i)
        tree.balance()
        error=max(tree.find(v)[2] for v in pristine)
        assert error<.00008,error
        return round(error*1000,4)
    for i,name in enumerate(NAMES):
        group=bpy.data.collections['Viaggio '+name]
        base=bpy.data.objects[group.name]
        assert len(group.children)==5
        raw=(ROOT/'public'/'models'/base['Game model']).read_bytes()
        header=struct.unpack_from('<4s6f',raw)
        assert header[0]==b'STR1'
        _,x,r,rf,rear,front,tail=header
        body,offset=reference(raw,28)
        tyre,count=reference(raw,offset)
        triangles=np.frombuffer(raw,dtype='<u4',offset=offset+8+len(tyre)*16).reshape(-1,3).tolist()
        assert count==len(raw)
        errors=[]
        for sub in group.children:
            if sub.name.endswith('Body'):
                errors.append(compare(body,sub.objects,base))
                shell=next(ob for ob in sub.objects if ob.name.startswith('01'))
                m=shell.data
                m.calc_loop_triangles()
                tris=[tuple(t.vertices) for t in m.loop_triangles]
                skin=BVHTree.FromPolygons([v.co.copy() for v in m.vertices],tris,all_triangles=True)
                crossings=[(a,b) for a,b in skin.overlap(skin) if a<b and not set(tris[a]).intersection(tris[b])]
                assert not crossings,(name,'body intersections',crossings[:3])
                steering_clearance(name,skin,x,-front,rf/r,tyre,triangles)
            else:
                s=-1 if sub.name.endswith('left') else 1
                back='Rear' in sub.name
                h=r if back else rf
                rim=tyre*np.array([s,h/r*s,h/r])+np.array([x*s,-rear if back else -front,h])
                errors.append(compare(rim,sub.objects,base))
        print(name,len(group.all_objects),'objects, max errors in mm',errors,flush=True)
    print('All posed wheel and body coordinates match the game files.',flush=True)

if 'validate' in ARGS:validate()
else:main()
