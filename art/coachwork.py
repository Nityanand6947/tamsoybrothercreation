"""Build the three Tejas sports cars and their traffic variants in Blender.

Model space uses metres, X across, +Y forward and Z up. Blender 5.2 example
    blender -b --factory-startup --threads 2 --python-exit-code 1 --python art/coachwork.py

A full build writes art/Tejas.blend and public/models/{0,1,2}{,-lite}.car.
Use a trailing "-- 1" to export only the Garud, "body" or "low" to limit the
detail level, and "preview" to target temp/v*.car instead of the game.
"quick" skips the occlusion bake and always implies preview.
"scene" adds a temporary .blend when exporting a subset in preview mode.
"""
import math
import struct
import sys
from pathlib import Path
from math import sin, cos, pi, tau, sqrt, exp

import bpy
import mathutils
from mathutils import Vector, Matrix
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
fast = 'quick' in args
preview = 'preview' in args or fast
if 'body' in args and 'low' in args:
    raise ValueError('Specify at most one detail level, body or low.')
if 'scene' in args and not preview:
    raise ValueError('Use scene with preview to make a temporary Blender file.')

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.context.preferences.filepaths.save_version = 0
scene.unit_settings.system='METRIC'
scene.name='Tejas · Coachworks'

MODELS = ('Shakti 6S','Garud R','Baan 82')
LACQUER = ('Meteor grey','Vermilion','Lagoon green')
material_cache = {}
# Fixed shader slot order shared with motor.js and calipers.js.
MATS = [
    ('Lacquer', (.165,.20,.25), .84,.21),
    ('Smoked crystal', (.012,.026,.037), .65,.09),
    ('Satin black', (.008,.009,.012), .35,.34),
    ('Ceramic', (.002,.0025,.003), .15,.58),
    ('Billet', (.4,.42,.45), .92,.19),
    ('Chrome', (.72,.72,.72), 1,.12),
    ('Rubber', (.011,.011,.012), .08,.66),
    ('Red lens', (.22,.001,.004), .51,.22),
    ('Stop lamp', (1,.009,.002), .05,.16),
    ('Tail lamp', (1,.023,.005), .12,.2),
    ('Running lamp', (.84,.94,1), .15,.18),
    ('Registration enamel', (.78,.78,.74), .1,.38),
    ('Cobalt', (.004,.04,.32), .14,.31),
    ('Amber', (1,.34,.008), .32,.19),
    ('Carbon weave', (.024,.025,.026), .46,.29),
    ('Forged graphite', (.058,.065,.074), .87,.25),
    ('Callipers', (.65,.019,.008),.45,.31),
    ('Silencer', (.14,.14,.12), .8,.36),
    ('Accent', (.035,.034,.032),.7,.32),
]
PAINT,GLASS,PIANO,DARK,SILVER,CHROME,TIRE,RUBY,STOP,LED,WHITE,IVORY,BLUE,GOLD,CARBON,ALLOY,RED,STEEL,ACCENT=range(len(MATS))


def make_materials(i):
    mats=[]
    for mid,(name,rgb,metal,rough) in enumerate(MATS):
        if mid==PAINT:
            rgb=(rgb,(.49,.045,.009),(.075,.2,.17))[i]
            name=LACQUER[i]+' · '+MODELS[i]
        key=f'{mid:02d} · {name}'
        if key in material_cache:
            mats.append(material_cache[key])
            continue
        mat=material_cache[key]=bpy.data.materials.new(key)
        mat['STR1 finish']=mid
        mat.diffuse_color=(*rgb,1)
        mat.metallic=metal
        mat.roughness=rough
        if mat.node_tree is None:mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value=(*rgb,1)
        bsdf.inputs['Metallic'].default_value=metal
        bsdf.inputs['Roughness'].default_value=rough
        if mid in (PAINT,GLASS,PIANO,RUBY):
            bsdf.inputs['Coat Weight'].default_value=.65
            bsdf.inputs['Coat Roughness'].default_value=.115
        if mid in (LED,WHITE,STOP):
            bsdf.inputs['Emission Color'].default_value=(*rgb,1)
            bsdf.inputs['Emission Strength'].default_value=2.2 if mid!=STOP else .45
        mats.append(mat)
    return mats


def clamp(x,a=0,b=1):return min(b,max(a,x))
def mix(a,b,t):return a+(b-a)*t
def smooth(a,b,t):
    f=clamp((t-a)/(b-a))
    return f*f*(3-2*f)
def curve(x,keys):
    if x<=keys[0][0]:return keys[0][1]
    if x>=keys[-1][0]:return keys[-1][1]
    for i,((x0,y0),(x1,y1)) in enumerate(zip(keys,keys[1:])):
        if x>=x0 and x<=x1:
            xa,ya=keys[max(i-1,0)]; xb,yb=keys[min(i+2,len(keys)-1)]
            d=x1-x0;t=(x-x0)/d
            m0=(y1-ya)/(x1-xa)*d;m1=(yb-y0)/(xb-x0)*d
            return mix(y0,y1,t*t*(3-2*t)) + t*(1-t)*((1-t)*m0-t*m1)
def sign(x):return -1 if x<0 else 1
def seq(a,b,n):
    return [mix(a,b,i/n) for i in range(n+1)]


def mesh(name,verts,faces,mat,smooth=True,bevel=0):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    obj=bpy.data.objects.new(name,data)
    col.objects.link(obj)
    data.materials.append(mats[mat])
    for p in data.polygons:p.use_smooth=smooth
    if bevel and not lod:
        mod=obj.modifiers.new('Rolled edge','BEVEL')
        mod.width=bevel;mod.segments=3; mod.harden_normals=True
        mod.limit_method='ANGLE';mod.angle_limit=.46
        mod=obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
        mod.keep_sharp=True

    return obj


def N(n,l=1):
    return l if lod else n


def superp(a,s):
    return sign(a)*abs(a)**s


def curvepoints(points,n=3,loop=False):
    """Catmull-Rom interpolation for wire frames and cut lines."""
    ps=[Vector(p) for p in points]
    out=[]
    for i in range(len(ps)-(not loop)):
        a,b,c,d=[ps[(i+j)%len(ps) if loop else clamp(i+j,0,len(ps)-1)] for j in (-1,0,1,2)]
        lab=sqrt(max(.0000001,(a-b).length))
        lbc=sqrt(max(.0000001,(b-c).length))
        lcd=sqrt(max(.0000001,(c-d).length))
        m0=((b-a)*(lbc/lab)-(c-a)*(lbc/(lab+lbc))+(c-b))
        m1=((d-c)*(lbc/lcd)-(d-b)*(lbc/(lcd+lbc))+(c-b))
        for t in seq(0,1,n)[:-1]:
            out.append(tuple(mix(b,c,t*t*(3-2*t))+t*(1-t)*((1-t)*m0-t*m1)))
    if not loop:out.append(tuple(ps[-1]))
    return out


def grid(name,u,v,fn,mat,rev=False,smooth=True,closedU=False,closedV=False,normal=None):
    verts=[fn(x,y) for y in v for x in u]
    faces=[]
    n,m=len(u),len(v)
    for j in range(m-1+closedV):
        for i in range(n-1+closedU):
            k=(i+1)%n
            p,q=j*n,((j+1)%m)*n
            faces.append((p+i,p+k,q+k,q+i)[::(-1 if rev else 1)])
    ob=mesh(name,verts,faces,mat,smooth)
    if normal:
        normals=[normal(x,y) for y in v for x in u]
        ob.data.normals_split_custom_set_from_vertices(normals)
    return ob


def turned(name,angles,profile,point,mat,rev=False,first=False):
    """Sweep a capped part with one vertex per pole, avoiding tiny zero-area rings."""
    n=len(angles)
    verts=[]
    faces=[]
    prev=None
    for j,p in enumerate(profile):
        start=len(verts)
        if j==len(profile)-1 or (j==0 and first):
            row=[start]*n
            verts.append(point(angles[0],p))
        else:
            row=range(start,start+n)
            verts.extend(point(a,p) for a in angles)
        if prev is not None:
            for i in range(n):
                k=(i+1)%n
                a,b,c,d=prev[i],prev[k],row[k],row[i]
                face=(a,c,d) if a==b else (a,b,c) if c==d else (a,b,c,d)
                faces.append(face[::-1] if rev else face)
        prev=row
    return mesh(name,verts,faces,mat)


def rect(x,y,w,h,r=.008,n=5):
    """CCW radius corner rectangle."""
    r=min(r,h*.499,w*.499)
    pts=[]
    for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(n+1):
            t=(i+j/n)*pi/2
            pts.append((x+(w*.5-r)*a+r*cos(t),y+(h*.5-r)*b+r*sin(t)))
    return pts


def block(name,loc,dimensions,mat,bevel=0,angles=(0,0,0)):
    x,y,z=[d*.5 for d in dimensions]
    rot=mathutils.Euler(angles).to_matrix()
    verts=[rot@Vector((i*x,j*y,k*z))+Vector(loc) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
    faces=[(2,3,1,0),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    return mesh(name,verts,faces,mat,False,bevel)


def plate(name,coords,fn,mat,depth=.006,bevel=.001,rev=False):
    n=len(coords)
    verts=[fn(x,y,d) for d in (-depth,0) for x,y in coords]
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    if rev:faces=[f[::-1] for f in faces]
    return mesh(name,verts,faces,mat,False,bevel)


def ellipsoid(name,loc,rad,mat,n=20,v=10,ang=(0,0,0),s=1):
    rot=mathutils.Euler(ang).to_matrix()
    def point(a,b):
        x,y,z=superp(cos(a)*cos(b),s),superp(sin(a)*cos(b),s),superp(sin(b),s)
        return rot@Vector((x*rad[0],y*rad[1],z*rad[2]))+Vector(loc)
    return turned(name,seq(0,tau,N(n,8))[:-1],seq(-pi*.5,pi*.5,N(v,4)),point,mat,first=True)


def tube(name,pts,r,mat,sides=6,closed=False):
    """Parallel transport about centerline to keep small trim smooth."""
    if lod and not isinstance(r,list) and r<.006:return
    pts=[Vector(p) for p in pts]
    sides=N(sides,4)
    verts=[]; faces=[]; l=len(pts)
    prev=None
    for i,p in enumerate(pts):
        tangent=(pts[(i+1)%l if closed else min(l-1,i+1)]-pts[(i-1)%l if closed else max(0,i-1)]).normalized()
        if prev is None: prev=tangent.orthogonal()
        x=tangent.cross(prev).normalized()
        y=x.cross(tangent).normalized()
        prev=y
        rr=r[i] if isinstance(r,list) else r
        for k in range(sides):
            a=k*tau/sides
            verts.append(p+(x*cos(a)+y*sin(a))*rr)
        if i or closed:
            for k in range(sides):
                j=(i-1)%l*sides; t=i*sides;a=(k+1)%sides
                faces.append((j+k,t+k,t+a,j+a))
    if not closed:faces.extend([tuple(range(sides)),tuple(range(l*sides-1,l*sides-sides-1,-1))])
    return mesh(name,verts,faces,mat,True)


def lathe(name,origin,axis,profile,mat,n=48,yscale=1,square=1,rev=False):
    """Profile rows order from inner depth/outer radius to exterior depth/smaller radius."""
    x,y,z=origin
    def point(a,p):
        u,r=p
        v=r*superp(cos(a),square)
        w=r*superp(sin(a),square)*yscale
        if axis=='x':return x+u,y+v,z+w
        if axis=='y':return x+v,y-u,z+w
        return x+v,y+w,z+u
    angles=seq(0,tau,N(n,min(18,n)))[:-1]
    if profile[-1][1]<=.001:
        cap=[*profile[:-1],(profile[-1][0],0.)]
        return turned(name,angles,cap,point,mat,rev=rev)
    return grid(name,angles,profile,point,mat,closedU=True,rev=rev)


def merge(name,objs=None):
    """Batch same-finish details for convenient subassembly editing."""
    if not objs:return
    verts,faces=[],[]
    mat=mats.index(objs[0].data.materials[0])
    for ob in objs:
        assert ob.data.materials[0] == mats[mat] and not ob.modifiers
        m=ob.data
        count=len(verts)
        verts.extend(tuple(v.co) for v in m.vertices)
        faces.extend(tuple(count+i for i in p.vertices) for p in m.polygons)
        bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.meshes.remove(m)
    return mesh(name,verts,faces,mat)


def chassis(i):
    global car,wb,wr,wf,track,axles,tail,nose,hub,deckbase,coachSurface
    coachSurface=None
    car=i
    wr,wf=(.352,.364,.334)[i],(.340,.352,.322)[i]
    wb=(2.54,2.77,2.49)[i]
    axles=(-wb/2-.068,wb/2-.068)
    tail,nose=(-2.274,-2.36,-2.208)[i],(2.24,2.305,2.215)[i]
    track=(.993,1.036,.955)[i]
    hub=track-(.151 if i!=2 else .132)
    deckbase=(.147,.13,.164)[i]

# Separate longitudinal master sections retain the beltline of each coupe.
    global width,waist,hood,shoulder,roll
    width,waist,hood,shoulder,roll=profiles(i)


def profiles(i):
    if i==0:
        return (
            [(tail,.871),(-2.194,.919),(-2.04,.968),(-1.73,.989),(-1.39,.993),(-1.06,.987),(-.74,.966),(-.44,.934),(-.06,.92),(.42,.929),(.76,.957),(1.2,.976),(1.54,.966),(1.85,.939),(2.065,.889),(2.16,.85),(nose,.794)],
            [(tail,.806),(-2.02,.824),(-1.66,.84),(-1.36,.836),(-1.04,.811),(-.78,.785),(-.36,.757),(.15,.734),(.52,.744),(.9,.771),(1.22,.781),(1.47,.771),(1.67,.733),(1.9,.65),(2.075,.562),(nose,.464)],
            [(tail,.86),(-2.097,.916),(-1.76,.94),(-1.37,.918),(-1.1,.877),(-.52,.823),(.32,.805),(.84,.786),(1.285,.738),(1.72,.657),(1.967,.601),(nose,.543)],
            [(tail,.072),(-2.05,.104),(-1.45,.131),(-1.05,.125),(-.48,.088),(.19,.084),(.67,.091),(1.23,.106),(1.64,.117),(1.97,.112),(nose,.081)],
            [(tail,.194),(-2.08,.195),(-1.4,.221),(-.81,.202),(-.17,.142),(.5,.132),(1.2,.161),(1.54,.151),(1.97,.18),(nose,.178)],
        )
    if i==1:
        return (
            [(tail,.955),(-2.26,1.002),(-2.04,1.026),(-1.48,1.036),(-1.15,1.025),(-.72,.972),(-.34,.928),(.25,.911),(.72,.982),(1.28,1.026),(1.63,1.006),(1.92,.945),(2.156,.835),(nose,.715)],
            [(tail,.802),(-2.12,.84),(-1.54,.87),(-1.21,.837),(-.85,.78),(-.32,.706),(.26,.671),(.78,.718),(1.23,.801),(1.58,.776),(1.82,.645),(2.13,.478),(nose,.405)],
            [(tail,.884),(-2.072,.909),(-1.62,.933),(-1.06,.904),(-.6,.849),(.12,.799),(.87,.75),(1.4,.683),(1.88,.597),(2.16,.518),(nose,.476)],
            [(tail,.077),(-1.65,.105),(-1.02,.117),(-.55,.091),(.34,.1),(1.28,.096),(1.79,.119),(2.09,.088),(nose,.064)],
            [(tail,.135),(-1.42,.175),(-.68,.125),(.24,.09),(.85,.115),(1.42,.15),(2,.183),(nose,.156)],
        )
    return (
        [(tail,.894),(-2.091,.91),(-1.8,.922),(-1.39,.938),(-.942,.919),(-.69,.878),(.31,.864),(.88,.904),(1.22,.919),(1.63,.911),(2.008,.877),(nose,.805)],
        [(tail,.787),(-1.87,.809),(-1.32,.798),(-1.05,.785),(-.54,.746),(.32,.706),(.78,.716),(1.26,.747),(1.58,.699),(2.01,.549),(nose,.484)],
        [(tail,.85),(-2.06,.878),(-1.3,.892),(-.71,.834),(.25,.791),(.99,.756),(1.5,.695),(1.96,.586),(nose,.552)],
        [(tail,.069),(-1.32,.078),(-.68,.06),(.47,.062),(1.22,.04),(1.7,.062),(nose,.067)],
        [(tail,.107),(-1.34,.118),(-.79,.078),(.54,.075),(1.22,.119),(1.82,.092),(nose,.081)],
    )


def top(y,a):
    """Continuous broad pressing with independently crowned quarters.
    a=1 is the door belt, a=0 is the centre line.
    """
    W=curve(y,width); B=curve(y,waist); H=curve(y,hood)
    rx=curve(y,roll); rz=curve(y,shoulder)
    k=abs(a)
    if k<=.7:
        u=k/.7
        f=smooth((.39,.34,.53)[car],1,u)
        crown=(.030,.025,.014)[car]*u*u*(1-f)
        x=(W-rx)*u
        z=mix(H,B+rz,f)-crown
        # A soft character line separates the front wings from the bonnet.
        ridge=smooth(.83,1.28,y)*smooth(nose,2.045,y)
        z+=ridge*(.015,.026,.008)[car]*exp(-((u-.723)/(.093 if car==0 else .061))**2)
    else:
        t=(k-.7)/.3*pi*.5
        power=.692 if car==2 else 1.
        x=W-rx+rx*abs(sin(t))**power
        z=B+rz*abs(cos(t))**power
    return x*sign(a),z


def topheight(y,x):
    W=curve(y,width); rx=curve(y,roll)
    if abs(x)<=W-rx:return top(y,abs(x)/(W-rx)*.7)[1]
    p=.692 if car==2 else 1.
    return curve(y,waist)+curve(y,shoulder)*max(0,1-((abs(x)-W+rx)/rx)**(2/p))**(.5*p)


def archDistance(y,z):
    rear=y<-.07
    wheel=axles[0 if rear else 1]
    r=wr if rear else wf
    return math.hypot(y-wheel,max(0,z-r))-(r+.026)


def sideX(y,z):
    W=curve(y,width); B=curve(y,waist)
    t=max(0,B-z)
    # Convex door crown, an undercut above the sill and an unbroken lip on each arch.
    d=archDistance(y,z)
    field=smooth(axles[0]+.31,axles[0]+.65,y)*smooth(axles[1]-.31,axles[1]-.65,y)
    taper=smooth(0,.65,t)*(.113-.033*field)
    crease=(.021,.038,.010)[car]*smooth(.068,.32,t)*smooth(.58,.42,t)*field
    rocker=.023*smooth(.25,.14,z)*field
    if car==2:
        # Box-flared lips and a flatter door pressing on the 1982 shell.
        if lod:
            return W+.025*smooth(.143,.064,d)*smooth(.0,.081,t)-.029*smooth(.077,.236,t)*smooth(.012,.148,d)
        flare=.034*smooth(.114,.077,d)-.006*smooth(.012,-.003,d)
        relief=.033*smooth(.116,.191,t)+.013*smooth(.31,.57,t)
        return W+flare*smooth(0,.047,t)-relief*smooth(.031,.153,d)-.035*smooth(.214,.163,z)
    return W-(taper+crease-rocker)*smooth(.023,.203,d)+(.008,.011,.014)[car]*smooth(.055,.016,d)-.004*smooth(.008,-.002,d)


def base(y):
    return deckbase+(.036 if car!=2 else .021)*smooth(-1.67,tail,y)+.016*smooth(1.63,nose,y)


def lightRise(x):
    k=min(1,abs(x)/curve(tail,width))
    return (.032,.054,.013)[car]*(.78*k**2+.22*k**8)


def tailLine(z,x):
    p=z-lightRise(x)*smooth(.535,.65,z)
    if car==0:
        d=curve(p,[(.134,.107),(.214,.073),(.266,.055),(.298,.033),(.35,.008),(.422,-.004),(.496,.003),(.582,.021),(.619,.032),(.632,.038),(.647,.065),(.671,.071),(.748,.066),(.763,.056),(.784,.021),(.797,.018),(.827,.029),(.86,.053)])
        # Registration cove and the chamfer around each lower intake.
        d+=.038*smooth(.393,.287,abs(x))*smooth(.254,.319,p)*smooth(.509,.467,p)
        d+=.027*smooth(.564,.696,abs(x))*smooth(.248,.324,p)*smooth(.499,.421,p)
        rest=curve(z,[(.165,.098),(.315,.041),(.422,.019),(.746,.028),(.84,.043)])
        return mix(d,rest,smooth(.796,.883,abs(x)))
    if car==1:
        return curve(p,[(.12,.151),(.24,.12),(.335,.072),(.447,.049),(.538,.048),(.612,.069),(.633,.083),(.738,.081),(.765,.06),(.792,.017),(.83,.027),(.896,.041)])
    return curve(p,[(.14,.111),(.248,.085),(.406,.071),(.417,.047),(.461,.019),(.516,.023),(.541,.059),(.63,.078),(.754,.076),(.777,.039),(.823,.029),(.85,.041)])


def noseLine(z,x):
    if car==2:
        return curve(z,[(.128,.065),(.195,.058),(.231,.078),(.308,.079),(.361,.041),(.407,.022),(.458,.022),(.476,.04),(.517,.062),(.558,.091)])
    d=curve(z,[(.119,.043),(.176,.032),(.203,.051),(.26,.072),(.347,.072),(.387,.048),(.421,.022),(.45,.016),(.497,.031),(.553,.091)])
    d+=.017*smooth(.447,.668,abs(x))*smooth(.457,.312,z)
    outer=.041+.013*smooth(.283,.144,z)+.015*smooth(.39,.562,z)
    return mix(d,outer,smooth(.544,.781 if car==0 else .707,abs(x)))


def endInset(e,x,z):
    # e=-1 at rear, +1 at nose. q=1 lies on opposite ends of the wheelbase.
    y=tail if e<0 else nose
    q=clamp(abs(x)/sideX(y,z),0,1.04)
    if e<0:
        return tailLine(z,x)+(.082,.036,.027)[car]*q*q+(.067,.041,.018)[car]*q**8+(.052,.057,.03)[car]*q**16
    return noseLine(z,x)+(.123,.193,.112)[car]*q*q+(.075,.112,.053)[car]*q**8+.035*q**16


def project(x,y,z):
    """Wrap the side and top into both ends with tangent-continuous falloff."""
    def fade(t):
        # Linear constant rate in the centre preserves monotonicity on a short return.
        h=.159
        if t<0:return 1.
        if t<h:return 1.-t*t/(2*h*(1-h))
        if t<1-h:return 1.-(t-.5*h)/(1-h)
        if t<1:return (1.-t)**2/(2*h*(1-h))
        return 0.
    back=axles[0]-wr-.055
    front=axles[1]+wf+.055
    if y<back:
        q=x/sideX(y,z)
        y+=endInset(-1,q*sideX(tail,z),z)*fade((y-tail)/(back-tail))
    if y>front:
        q=x/sideX(y,z)
        y-=endInset(1,q*sideX(nose,z),z)*fade((nose-y)/(nose-front))
    return (x,y,z)


def onEnd(e,x,z,d=0):
    return x,(tail if e<0 else nose)+e*(d-endInset(e,x,z)),z


def againstSkin(base,d=0,axis=None):
    """Fit trim to the actual loft instead of its pre-fairing design points."""
    if coachSurface is not None:
        p,n,_,_=coachSurface.find_nearest(base,.046)
        if p is not None:return tuple(p+n*d)
    return tuple(Vector(base)+Vector(axis or (0,0,1))*d)


def onSide(s,y,z,d=0):
    x=sideX(y,z)
    if z>curve(y,waist):
        rx,rz=curve(y,roll),curve(y,shoulder)
        p=.692 if car==2 else 1.
        x=curve(y,width)-rx+rx*max(0,1-((z-curve(y,waist))/rz)**(2/p))**(.5*p)
    q=project(x*s,y,z)
    if lod and coachSurface is not None:
        p=coachSurface.ray_cast(Vector((s*1.22,q[1],z)),Vector((-s,0,0)),.56)[0]
        if p is not None and abs(p.x-q[0])<.097:return p.x+d*s,q[1],z
        return q[0]+s*d,q[1],z
    if coachSurface is not None:return againstSkin(q,d,(s,0,0))
    return q[0]+s*d,q[1],q[2]


def onTop(x,y,d=0):
    q=project(x,y,topheight(y,x))
    return q[0],q[1],q[2]+d

def bodyStations():
    """Teardrop wheel openings with undercut rolled returns."""
    ys=[]
    w=tail
    for axle,r in zip(axles,(wr,wf)):
        R=r+.026
        start=axle-R-.025
        run=seq(w,start,N(11 if w==tail else 24,4 if w==tail else 7))[:-1]
        if lod and car==2 and w!=tail:
            run=[run[0],w+.085]+run[1:]+[start-.087]
        for y in run:ys.append((y,base(y)))
        start2=axle+R+.025
        z1,z2=base(start),base(start2)
        arch=[(axle-R-.025*t*t,mix(r,z1,t)) for t in seq(1,0,N(6,1))[:-1]]
        arch+=[(axle+R*sin(a),r+R*cos(a)) for a in seq(-pi*.5,pi*.5,N(26,9))]
        arch+=[(axle+R+.025*t*t,mix(r,z2,t)) for t in seq(0,1,N(6,1))[1:-1]]
        ys+=arch;w=start2
    run=seq(w,nose,N(11,4))
    if lod and car==2:run.insert(1,w+.086)
    ys.extend((y,base(y)) for y in run)
    return ys


def capRows(e):
    if e<0:
        joining=(.757,.735,.71)[car]
        rows=[base(tail),.219,.255,.281,.306,.321,.375,.431,.466,.487,.511,.581,.623,.633,.644,.661,.713,.745]
        if car==2:rows+=[.525,.541,.558]
        if car==0:rows+=[.35,.405,.542,.598]
        if lod:
            rows=[base(tail),.28,.378,.51,.625,.65,.694]
            if car==2:rows+=[.543]
    else:
        joining=(.435,.381,.443)[car]
        rows=[base(nose),.18,.19,.203,.226,.251,.279,.312,.35,.37,.391,.406,.421]
        if lod:
            rows=[base(nose),.208,.299,.368]
            if car==2:rows+=[.415]
    rows=sorted(set(z for z in rows if z>=rows[0] and z<joining-.004))
    return rows+[joining],seq(0,1,N(7,3 if car==2 else 2))[1:]


def capShape(e,u,j,rows,upper):
    y=tail if e<0 else nose
    xt,zt=top(y,u)
    q=xt/curve(y,width)
    ref=rows[min(j,len(rows)-1)]
    z=ref+(lightRise(xt)*smooth(.535,.65,ref) if e<0 else 0)
    if j>=len(rows):z=mix(z,zt,upper[j-len(rows)])
    x=q*sideX(y,z)
    return onEnd(e,x,z)


def bodySkin(verts,faces):
    """Fair the stamped panels without relaxing the folds of either wheel arch.

    The loft rolls from a longitudinal grid to a transverse one around each
    bumper. Chord-length weighting stops clustered rows near a feature line from
    pulling the skin towards it. Displacements are limited at panel interfaces.
    """
    global coachSurface
    from mathutils.bvhtree import BVHTree
    name='00 · Coachwork  /  continuous skin'
    if lod:
        coachSurface=BVHTree.FromPolygons(verts,faces)
        return mesh(name,verts,faces,PAINT)
    original=np.asarray(verts,dtype=np.float64)
    quads=np.asarray(faces,dtype=np.int32)
    a=quads.ravel()
    b=np.roll(quads,-1,axis=1).ravel()
    def weighted(values,w):
        def total(data):
            return np.bincount(a,weights=data,minlength=len(original))
        den=total(w)
        return np.stack([total(u[b]*w) for u in values.T],axis=1)/np.maximum(den,1.e-10)[:,None]
    def ramp(x,start,end):
        t=np.clip((x-start)/(end-start),0.,1.)
        return t*t*(3.-2.*t)
    x,y,z=original.T
    f=ramp(y,1.63,2.032)
    r=ramp(y,-1.73,-2.05)
    corner=ramp(np.abs(x),.536,.807)*(r+f)
    strength=.125+.16*f+.11*r+.528*corner
    if car==2:strength*=.62+.23*corner
    degree=np.bincount(a,minlength=len(original))
    # Freeze all open boundaries, including the mating edge for the inner liner.
    ends=np.unique(np.sort(np.stack([a,b],axis=1),axis=1),axis=0,return_counts=True)
    strength[np.unique(ends[0][ends[1]==1])]=0.
    strength[degree<3]=0.
    limit=(.0018+.0016*f+.0011*r+.0097*corner)[:,None]
    if car==2:limit=(.0011+.0011*f+.0009*r+.0056*corner)[:,None]
    v=original.copy()
    for _ in range(7):
        d=np.linalg.norm(v[a]-v[b],axis=1)
        w=1./np.maximum(d,.0015)
        v+=strength[:,None]*(weighted(v,w)-v)
        offset=v-original
        distance=np.linalg.norm(offset,axis=1)[:,None]
        v=original+offset*np.minimum(1.,limit/np.maximum(distance,1.e-10))
    coachSurface=BVHTree.FromPolygons(v.tolist(),faces)
    obj=mesh(name,v.tolist(),faces,PAINT)
    normals=np.zeros((len(v),3),np.float32)
    obj.data.vertices.foreach_get('normal',normals.ravel())
    normals=normals.astype(np.float64)
    blend=np.minimum(.79,strength*1.25+.074)
    blend[strength==0]=0.
    for _ in range(3):
        agreement=np.maximum(0.,np.sum(normals[a]*normals[b],axis=1))
        w=agreement**3/np.maximum(d,.006)
        normals+=blend[:,None]*(weighted(normals,w)-normals)
        normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1.e-10)
    obj.data.normals_split_custom_set_from_vertices(normals.tolist())
    return obj


def shell():
    body=bodyStations()
    # Wider spacing in quiet areas, tighter bands through the fender rolls.
    half=seq(0,.7,N(21 if car==0 else 17,5))[:-1]+seq(.7,1,N(10 if car==0 else 9,3))
    U=[-x for x in half[:0:-1]]+half
    ring=N(16,6)
    verts=[];faces=[]
    caps=[]
    for e in (-1,1):
        rows,upper=capRows(e)
        levels=len(rows)+len(upper)
        cap=[[capShape(e,u,j,rows,upper) for u in U] for j in range(levels)]
        caps.append(cap)
    # Match the side row counts at the end faces by inserting exact extra points.
    levels=max(len(caps[0]),len(caps[1]),ring+1)
    for cap in caps:
        while len(cap)<levels:
            i=max(range(len(cap)-1),key=lambda j:cap[j+1][-1][2]-cap[j][-1][2])
            cap.insert(i+1,[tuple(mix(Vector(a),Vector(b),.5)) for a,b in zip(cap[i],cap[i+1])])
    sideLevels=levels-1
    for y,z0 in body:
        W=curve(y,width);B=curve(y,waist)
        side=[]
        for i in range(sideLevels):
            t=i/sideLevels
            # One extra row near the rolled lip.
            t=t*(.22+.78*t)
            if y<tail+.39:
                t=mix(t,(caps[0][i][-1][2]-base(tail))/(curve(tail,waist)-base(tail)),smooth(tail+.39,tail,y))
            if y>nose-.43:
                t=mix(t,(caps[1][i][-1][2]-base(nose))/(curve(nose,waist)-base(nose)),smooth(nose-.43,nose,y))
            z=mix(z0,B,t)
            side.append(project(sideX(y,z),y,z))
        surface=[project(x,y,z) for x,z in (top(y,u) for u in U)]
        if abs(y-tail)<1e-5 or abs(y-nose)<1e-5:
            cap=caps[int(y>0)]
            side=[q[-1] for q in cap[:-1]]
            surface=cap[-1]
        verts+=[(-x,y,z) for x,y,z in side]+surface+side[::-1]
    n=len(U)+2*sideLevels
    for j in range(len(body)-1):
        for i in range(n-1):
            t=j*n+i
            faces.append((t,t+1,t+n+1,t+n))
    # Weld the end perimeters for uninterrupted highlights at the corners.
    for e,cap in zip((-1,1),caps):
        indices=[]
        start=0 if e<0 else (len(body)-1)*n
        for j,row in enumerate(cap):
            if j==sideLevels:
                indices.append(list(range(start+sideLevels,start+sideLevels+len(U))))
                break
            ind=[start+j]+list(range(len(verts),len(verts)+len(U)-2))+[start+n-1-j]
            indices.append(ind)
            verts.extend(row[1:-1])
        for a,b in zip(indices,indices[1:]):
            for k in range(len(U)-1):
                faces.append((a[k],a[k+1],b[k+1],b[k])[::-e])
    bodySkin(verts,faces)

    # Rolled edge, liner and floor close the open arch.
    for s in (-1,1):
        def returnEdge(yz,t):
            y,z=yz;axle,r=(axles[0],wr) if y<-.07 else (axles[1],wf)
            radial=Vector((y-axle,max(0,z-r))).normalized()
            a=smooth(.04,0,archDistance(y,z))
            dy,dz=radial*a
            x0,y0,z0=project(s*sideX(y,z),y,z)
            return x0-s*t[0],y0-t[1]*dy,z0-t[1]*dz
        profile=[(0,0),(.012,.002)] if lod else [(0,0),(.004,.003),(.008,.0035),(.013,.003)]
        grid('01 · Arch  /  folded flange',body,profile,returnEdge,PAINT,rev=s>0)
        grid('01 · Arch  /  liner',body,[profile[-1],(.41,.002)],returnEdge,DARK,rev=s>0)
        def wall(yz,t):
            y,z=yz
            end=y+.21*(1.-clamp((y-tail)/.34))-.21*(1.-clamp((nose-y)/.34))
            return mix(Vector(returnEdge(yz,(.41,.002))),Vector((s*.48,end,.136)),t)
        grid('01 · Arch  /  rear wall',body,[0,1],wall,DARK,rev=s>0)
    if lod:
        block('01 · Venturi floor',(0,-.045,.14),(1.11,4.04,.065),DARK)
    else:
        undertray()


def undertray():
    """Enclosed and subdivided to crumple locally with the front and rear clips."""
    X=seq(-1.,1.,8);Y=seq(tail+.192,nose-.232,27)
    n,m=len(X),len(Y)
    verts=[];faces=[]
    for h in (0,1):
        for y in Y:
            t=max(smooth(axles[0]-.102,tail,y),smooth(axles[1]+.163,nose,y))
            for u in X:
                z=(.174 if h else .108+.01*u*u)+.021*t
                verts.append((u*(.555+.027*t),y,z))
        for j in range(m-1):
            for i in range(n-1):
                p=(h*m+j)*n+i
                faces.append((p,p+1,p+1+n,p+n)[::1 if h else -1])
    perim=rectangularBorder(list(range(n)),list(range(m)))
    rim=[y*n+x for x,y in perim]
    for a,b in zip(rim,rim[1:]+rim[:1]):
        faces.append((a,b,b+n*m,a+n*m))
    mesh('01 · Undertray  /  impact pan',verts,faces,DARK,False)


def glasshouseSections():
    # Height, upper rail distance from centre, plan-view crown of the windscreen,
    # tumblehome to the shoulder. These are independent from the side stampings.
    if car==0:
        return (
            [(-1.72,.903),(-1.55,.982),(-1.31,1.065),(-.98,1.175),(-.664,1.264),(-.405,1.304),(-.12,1.315),(.148,1.302),(.305,1.257),(.5,1.145),(.76,.966),(.968,.836),(1.132,.729)],
            [(-1.72,.638),(-1.41,.626),(-1.13,.596),(-.83,.571),(-.43,.583),(.16,.589),(.453,.623),(.737,.68),(1.132,.762)],
            [(-1.72,.087),(-.74,.039),(-.15,-.021),(.30,-.101),(.84,-.215),(1.132,-.286)],
            [(-1.72,.82),(-1.14,.86),(-.55,.857),(.11,.856),(.63,.843),(1.132,.803)],
            [(-1.565,-.565,.884),(.243,.977,.956)],(-1.19,.86))
    if car==1:
        return (
            [(-1.56,.886),(-1.37,.941),(-1.05,1.043),(-.552,1.201),(-.29,1.245),(.023,1.246),(.23,1.22),(.457,1.151),(.884,.927),(1.176,.767),(1.401,.672)],
            [(-1.56,.449),(-.66,.493),(-.34,.527),(.118,.544),(.49,.585),(.954,.673),(1.401,.76)],
            [(-1.56,.193),(-1.02,.119),(-.39,.039),(.301,-.138),(.85,-.246),(1.401,-.332)],
            [(-1.56,.836),(-1,.882),(-.54,.858),(.211,.834),(.68,.849),(1.401,.815)],
            [(-1.336,-.482,.831),(.215,1.124,.962)],(-1.019,.981))
    return (
        [(-1.347,.857),(-1.133,.957),(-.71,1.169),(-.556,1.226),(-.484,1.244),(-.346,1.254),(.127,1.246),(.198,1.235),(.277,1.204),(.84,.9),(1.218,.693)],
        [(-1.347,.565),(-.806,.551),(-.442,.567),(.197,.586),(.726,.661),(1.218,.723)],
        [(-1.347,.068),(-.663,.032),(.21,-.055),(.79,-.172),(1.218,-.223)],
        [(-1.347,.793),(-.666,.81),(.316,.805),(1.218,.77)],
        [(-1.159,-.53,.877),(.259,1.029,.964)],(-1.039,.931))


def cowlClearance(x,y,z):
    # The Garud's raked lower windshield continues beneath the front hood.
    # Roll that hidden edge back above the wheel liners at full steering lock.
    if car!=1 or y<.89 or abs(x)<.41:return z
    clearance=wf+.016+sqrt(max(0,(wf+.026)**2-(y-axles[1])**2))
    return max(z,min(clearance,topheight(y,abs(x))-.017))


def roof(s,u,d=0):
    # Signed u. A subtle pressed edge makes a crisp rain gutter.
    crown=(.035,.028,.014)[car]
    x=curve(s,rails)*u
    y=s+curve(s,rake)*u*u
    z=curve(s,rise)-crown*u*u-.008*u**6
    return x,y,cowlClearance(x,y,z)+d


def pillar(s,t,side,d=0):
    x,y,z=roof(s,1.)
    xb=curve(s,brow)
    yb=y+curve(s,rake)*(xb/max(x,.28)-1)*.52
    zb=topheight(yb,xb)-.008
    k=min(1.,max(.035,(z-zb)/.175))
    # A rounded roof rail quickly straightens into the lightly bowed side glass.
    r=min(.073,(xb-x)*.43)*k
    dx=1-(1-t)**9
    ramp=r*dx*(1-t)
    rx=mix(x,xb,t)+ramp
    ry=mix(y,yb,t)+ramp*2*curve(s,rake)/x
    rz=mix(z,zb,t)+min(.038*k,max(0,(z-zb)*.078))*dx*(1-t)
    return (side*(rx+d),ry,cowlClearance(rx,ry,rz)+d*.39)


def glasshouse():
    global rise,rails,rake,brow
    rise,rails,rake,brow,windows,(a,b)=glasshouseSections()
    axis=seq(rise[0][0],rise[-1][0],N(49,16))
    blend=seq(0,1,12) if not lod else [0,.096,.226,.572,.856,1.]
    def point(u,s):
        if abs(u)<=1:return roof(s,u)
        return pillar(s,abs(u)-1,sign(u))
    U=[-x-1 for x in blend[:0:-1]]+seq(-1,1,N(24,8))+[x+1 for x in blend[1:]]
    grid('10 · Canopy  /  crown, gutter and pillars',U,axis,point,PAINT)

    for wid,(start,end,half) in enumerate(windows):
        def wind(u,v,d):
            # Rounded, flush bonded edges. Cowl extends beyond the base of the panes.
            if car==0 and not wid:
                halfwidth=half-.045*(1-v)**9-.063*v**9-.007*(2*v-1)**2
                return roof(mix(start+.049*u*u+.058*abs(u)**10,
                                end-.034*u*u-.053*abs(u)**10,v),u*halfwidth,d)
            halfwidth=half-(1-v)**8*.025-v**8*.012
            c=min(.037,(end-start)*.042)*abs(u)**10
            foot=end-c
            if wid:foot+=(.048,.032,.006)[car]-(.146,.153,.045)[car]*u*u
            return roof(mix(start+c,foot,v),u*halfwidth,d)
        U=seq(-1,1,N(28 if car==0 else 22,6));V=seq(0,1,N(21 if car==0 else 17,4))
        grid('11 · Laminated '+('windshield' if wid else 'rear screen'),U,V,
             lambda u,v:wind(u,v,.005 if not lod else .007),GLASS)
        if lod:
            border=[(u,0) for u in U[:-1]]+[(1,v) for v in V[:-1]]
            border+=[(u,1) for u in U[:0:-1]]+[(-1,v) for v in V[:0:-1]]
            grid('11 · Glazing surround',border,[0.,1.],lambda uv,t:wind(uv[0]*(1-.049*t),mix(uv[1],.5,t*.061),.0095),PIANO,closedU=True)
            continue
        border=[(u,0) for u in U[:-1]]+[(1,v) for v in V[:-1]]
        border+=[(u,1) for u in U[:0:-1]]+[(-1,v) for v in V[:0:-1]]
        tube('11 · Bonded glazing seal',[wind(u,v,.004) for u,v in border],.0078,PIANO,6,True)
        # Black ceramic band under the edges of the windshield and rear glass.
        grid('11 · Inner frit',border,[0.,1.],
             lambda uv,t:wind(uv[0]*(1-.024*t),mix(uv[1],.5,t*(.076 if wid else .045)),.0062),
             PIANO,closedU=True)
        if wid:
            for x1,x2 in ((-.486,-.021),(-.052,.477)):
                def blade(u,t):
                    v,d=t
                    return wind(mix(x1,x2,u)/.692,.931+.025*sin(pi*u)+v,d)
                U=seq(0,1,16)
                grid('11 · Wiper  /  rubber blade',U,[(-.007,.008),(-.007,.014),(.006,.014),(.006,.008)],blade,DARK)
                grid('11 · Wiper  /  aero spine',U,[(-.005,.014),(-.004,.017),(.002,.018),(.004,.016)],blade,PIANO)
                pivot=wind(x1/.692,.997,.012)
                tube('11 · Wiper  /  arm',[pivot,blade(.347,(.023,.022)),blade(.491,(.003,.022))],.0057,PIANO,6)
                lathe('11 · Wiper  /  pivot',pivot,'z',[(-.012,.011),(.005,.011),(.007,.009),(.007,.0002)],PIANO,13)
                block('11 · Wiper  /  hinge',blade(.494,(.0,.021)),(.039,.015,.013),ALLOY,.003)
        elif car==0:
            # Fine defogger filaments below the gloss of the glass.
            for k in seq(.096,.912,9):
                grid('11 · Rear screen  /  heater',seq(-.939,.939,26),[-.0009,.0009],
                     lambda u,h:wind(u,k+h,.0067),PIANO)
            for s in (-1,1):
                grid('11 · Rear screen  /  busbar',[-.002,.002],seq(.082,.925,20),
                     lambda x,t:wind(s*.941+x,t,.0059),PIANO)
    if not lod and car!=2:
        for s in (-1,1):
            # Flush wind channels on either side of the roof panel.
            V=seq((-.589,-.47)[car],(.215,.164)[car],20)
            def channel(p,y):
                a=min(smooth(V[0]-.008,V[0]+.072,y),smooth(V[-1]+.008,V[-1]-.082,y))
                return roof(y,s*(.982+a*(p[0]-.982)),p[1])
            grid('11 · Roof channel',[(.976,.0008),(.98,.0024),(.985,.0019),(.988,.0005)],
                 V,channel,PIANO,rev=s<0)
    for side in (-1,1):
        def sideGlass(u,v,d=.005):
            # Round the four corners without reducing the interior glass height.
            s=mix(a+.039*abs(2*v-1)**5,b-.021*abs(2*v-1)**5,u)
            t0=(.125,.17,.11)[car]+.295*(1-u)**6+.17*u**7
            t1=(.857,.854,.892)[car]-.161*(1-u)**5-.064*u**7
            return pillar(s,mix(t0,t1,v),side,d)
        U=seq(0,1,N(34,12));V=seq(0,1,N(7,4))
        grid('12 · Door and fixed quarter light',U,V,
             lambda u,v:sideGlass(u,v,.005 if not lod else .011),GLASS,rev=side>0)
        if lod:
            border=[(u,0) for u in U[:-1]]+[(1,v) for v in V[:-1]]
            border+=[(u,1) for u in U[:0:-1]]+[(0,v) for v in V[:0:-1]]
            grid('12 · Window surround',border,[0.,1.],lambda uv,t:sideGlass(uv[0],uv[1],mix(-.015,.011,t)),PIANO,closedU=True)
            q=(.34,.311,.284)[car]
            grid('12 · Quarter divider',[-.021,.021],V,
                 lambda w,v:sideGlass(q+w-.044*(1-v),v,.021),PIANO,rev=side>0)
            continue
        border=[(u,0) for u in U[:-1]]+[(1,v) for v in V[:-1]]
        border+=[(u,1) for u in U[:0:-1]]+[(0,v) for v in V[:0:-1]]
        tube('12 · Door glass seal',[sideGlass(u,v,.005) for u,v in border],.0078,PIANO,6,True)
        grid('12 · Door glass brightwork',U,[.965,1.01],
             lambda u,v:sideGlass(u,v,.013),SILVER if car!=1 else ALLOY,rev=side>0)
        q=(.34,.311,.284)[car]
        grid('12 · Rear quarter divider',[-.013,.013],V,
             lambda w,v:sideGlass(q+w-.044*(1-v),v,.009),PIANO,rev=side>0)
        tube('12 · Quarter bead',[sideGlass(q+.013-.044*(1-v),v,.011) for v in V],.0035,ALLOY,5)


# Machine lettering is drawn from centre lines by hand. Keep glyphs as geometry so
# that the raised enamel catches the light on the rear casting.
GLYPHS={
    'V':(((0,1),(.41,.03),(.49,0),(.56,.03),(1,1)),),
    'E':(((1,1),(0,1),(0,0),(1,0)),((0,.49),(.82,.49))),
    'R':(((0,0),(0,1),(.79,1),(.94,.96),(1,.88),(1,.63),(.97,.57),(.89,.51),(.77,.49),(0,.49)),((.51,.49),(1,0))),
    'O':(((.29,1),(.14,.985),(.045,.94),(0,.85),(0,.15),(.045,.06),(.14,.015),(.29,0),(.71,0),(.86,.015),(.955,.06),(1,.15),(1,.85),(.955,.94),(.86,.985),(.71,1),(.29,1)),),
    'N':(((0,0),(0,1),(.07,1),(.94,0),(1,0),(1,1)),),
    'A':(((0,0),(.435,.975),(.5,1),(.565,.975),(1,0)),((.17,.348),(.83,.348))),
    'C':(((1,.745),(1,.855),(.943,.938),(.82,.985),(.73,1),(.27,1),(.128,.978),(.042,.91),(0,.79),(0,.21),(.042,.09),(.128,.022),(.27,0),(.73,0),(.82,.015),(.943,.062),(1,.145),(1,.255)),),
    'F':(((0,0),(0,1),(1,1)),((0,.49),(.82,.49))),
    'S':(((.98,.792),(.974,.862),(.904,.938),(.79,.992),(.65,1),(.246,1),(.129,.975),(.038,.906),(0,.79),(0,.71),(.045,.626),(.14,.562),(.28,.531),(.728,.462),(.88,.431),(.963,.368),(1,.294),(1,.194),(.952,.099),(.872,.039),(.756,0),(.213,0),(.096,.054),(.026,.135),(.02,.208)),),
    'T':(((0,1),(1,1)),((.5,1),(.5,0))),
    'L':(((0,1),(0,0),(1,0)),),
    'I':(((.5,1),(.5,0)),),
    'U':(((0,1),(0,.215),(.035,.112),(.158,.033),(.345,0),(.654,0),(.842,.033),(.965,.112),(1,.215),(1,1)),),
    'B':(((0,0),(0,1),(.749,1),(.888,.965),(.953,.89),(.953,.64),(.885,.558),(.767,.51),(0,.51)),((.772,.511),(.899,.478),(1,.381),(1,.117),(.93,.04),(.777,0),(0,0))),
    'G':(((1,.752),(1,.855),(.943,.938),(.82,.985),(.73,1),(.27,1),(.128,.978),(.042,.91),(0,.79),(0,.21),(.042,.09),(.128,.022),(.27,0),(.73,0),(.82,.015),(.943,.062),(1,.145),(1,.45),(.592,.45)),),
    'P':(((0,0),(0,1),(.771,1),(.906,.956),(.992,.832),(1,.633),(.934,.528),(.807,.489),(0,.489)),),
    'K':(((0,0),(0,1)),((1,1),(.009,.459)),((.432,.688),(1,0))),
    # Added for the Indian plates and badges. Same convention as the rest:
    # stroke centre lines in a 0..1 box, given width later by `gauge`.
    'D':(((0,0),(0,1),(.52,1),(.78,.94),(.95,.78),(1,.52),(1,.48),(.95,.22),(.78,.06),(.52,0),(0,0)),),
    'H':(((0,0),(0,1)),((1,0),(1,1)),((0,.5),(1,.5))),
    'J':(((1,1),(1,.26),(.93,.12),(.76,.03),(.54,0),(.31,.03),(.12,.13),(.01,.3)),),
    'M':(((0,0),(0,1),(.5,.3),(1,1),(1,0)),),
    '4':(((.7,0),(.7,1),(0,.29),(1,.29)),),
    '9':(((.082,.147),(.173,.048),(.351,0),(.592,.002),(.79,.057),(.962,.179),(1,.346),(1,.763),(.962,.885),(.83,.968),(.641,1),(.35,1),(.19,.979),(.036,.898),(0,.789),(0,.661),(.071,.547),(.211,.483),(.438,.453),(.746,.471),(.916,.524),(1,.59)),),
    '0':(((.53,1),(.24,.982),(.062,.903),(0,.803),(0,.191),(.066,.081),(.259,.015),(.5,0),(.741,.015),(.934,.081),(1,.191),(1,.803),(.938,.903),(.76,.982),(.53,1)),),
    '1':(((.06,.848),(.54,1),(.6,1),(.6,0)),((.195,0),(1,0))),
    '2':(((0,.753),(0,.84),(.081,.931),(.243,.984),(.466,1),(.695,.994),(.901,.935),(.98,.86),(1,.719),(.94,.65),(.104,.25),(0,.15),(0,0),(1,0)),),
    '3':(((0,.864),(.078,.935),(.215,.993),(.71,1),(.865,.964),(.981,.893),(1,.76),(.968,.637),(.879,.561),(.728,.513),(.259,.5),(.697,.486),(.866,.443),(.962,.369),(1,.279),(.981,.136),(.858,.049),(.712,0),(.18,.005),(.066,.048),(0,.143)),),
    '5':(((1,1),(.057,1),(.02,.525),(.127,.563),(.366,.588),(.739,.581),(.9,.537),(.983,.447),(1,.268),(.983,.147),(.909,.062),(.745,.01),(.274,0),(.113,.041),(0,.145)),),
    '6':(((.918,.853),(.827,.952),(.649,1),(.408,.998),(.21,.943),(.038,.821),(0,.654),(0,.237),(.038,.115),(.17,.032),(.359,0),(.65,0),(.81,.021),(.964,.102),(1,.211),(1,.339),(.929,.453),(.789,.517),(.562,.547),(.254,.529),(.084,.476),(0,.41)),),
    '7':(((0,1),(1,1),(.992,.938),(.282,0)),),
    '8':(((.493,.51),(.16,.555),(.06,.617),(.016,.719),(.027,.856),(.122,.951),(.287,1),(.707,1),(.88,.951),(.976,.859),(.982,.715),(.934,.618),(.824,.551),(.59,.51),(.358,.494),(.133,.457),(.022,.365),(0,.243),(.024,.135),(.131,.041),(.281,0),(.73,0),(.882,.041),(.98,.147),(1,.285),(.958,.36),(.856,.45),(.731,.489),(.493,.51)),),
}


STAMP = {
    # Wider internal angles leave space for the stamped shoulder.
    'V':(((.014,.996),(.389,.052),(.611,.052),(.991,.996)),),
    '5':(((.946,.966),(.116,.966),(.081,.541),(.364,.591),(.662,.584),(.838,.529),
          (.944,.432),(.944,.164),(.843,.058),(.714,.021),(.268,.021),(.135,.076),(.046,.167)),),
    '1':(((.061,.841),(.552,.974),(.552,.043)),((.119,.043),(.982,.043))),
    '3':(((.019,.823),(.108,.933),(.282,.991),(.695,.991),(.873,.944),(.981,.846),
          (.981,.693),(.893,.601),(.695,.529),(.302,.529)),
         ((.681,.527),(.86,.481),(.979,.377),(.979,.157),(.857,.061),(.717,.015),
          (.265,.015),(.106,.066),(.018,.158))),
    '7':(((.009,.963),(.954,.963),(.218,.017)),),
}


def legend(name,text,fn,x,z,h,w,pitch,gauge,mat,slant=0,raised=False,stamped=False):
    """Mitred miniature lettering in the local x,z plane."""
    weights=[.54 if ch==' ' else 1 for ch in text]
    origin=x-.5*(sum(weights)-1)*pitch
    verts=[]; faces=[]
    for ch,k in zip(text,weights):
        glyph=STAMP.get(ch) if stamped else None
        for run in glyph or GLYPHS.get(ch,[]):
            pts=[Vector((origin+(a-.5)*w+slant*(b-.5)*h,z+(b-.5)*h)) for a,b in run]
            loop=run[0]==run[-1]
            if loop:pts.pop()
            profile=[(-1.,0.),(1.,0.)]
            if raised:profile=[(-1.16,-.003),(-.83,0),(.84,0),(1.17,-.003)]
            if stamped:profile=[(-1.1,-.002),(-.964,0),(.964,0),(1.1,-.002)]
            start=len(verts)
            shoulders=[]
            for i,p in enumerate(pts):
                prev=pts[(i-1)%len(pts)] if i or loop else 2*p-pts[1]
                nex=pts[(i+1)%len(pts)] if i<len(pts)-1 or loop else 2*p-pts[-2]
                incoming=(p-prev).normalized();outgoing=(nex-p).normalized()
                tangent=(incoming+outgoing).normalized()
                shoulders.append(Vector((-tangent.y,tangent.x))*(gauge*.5/max(.58,incoming.dot(tangent))))
            if raised or stamped:
                # The bevel on a die-cast letter must fit even its shortest arc.
                # Trim a mitre before the two shoulders can fold over each other.
                for i in range(len(pts)-1+loop):
                    j=(i+1)%len(pts)
                    delta=pts[j]-pts[i]
                    t=delta.normalized()
                    spread=1.17*(abs(shoulders[i].dot(t))+abs(shoulders[j].dot(t)))
                    if spread>.00001 and spread>delta.length-.00022:
                        shrink=max(.08,(delta.length-.00022)/spread)
                        shoulders[i]*=shrink
                        shoulders[j]*=shrink
            for p,df in zip(pts,shoulders):
                for r,d in profile:
                    verts.append(fn(*(p+r*df),d))
            n=len(profile)
            for i in range(len(pts)-1+loop):
                for j in range(n-1):
                    a=start+i*n+j;b=start+((i+1)%len(pts))*n+j
                    faces.append((a,b,b+1,a+1))
        origin+=pitch*k
    return mesh(name,verts,faces,mat,False)


def registration():
    z=(.389,.407,.344)[car]
    offset=(.013,.028,.046)[car]
    def pt(x,h,d=0):
        return x,tail+offset+.093*(h-z)-d,h
    if lod:
        block('20 · Plate surround',pt(0,z,-.012),(.543,.025,.139),PIANO)
        block('20 · Number plate',pt(0,z),(.51,.024,.115),IVORY)
        # An Indian plate is 500 x 120 mm, black on white, and the modern
        # HSRP carries a blue strip on the left reading IND -- so the side
        # pressings STAY. Taking them out broke eleven damage tests: the
        # plate is a breakaway assembly and damage-components.js finds it by
        # slot, so its part count is structural, not decoration.
        legend('20 · Registration',('MH 12 AB 1234','MH 01 CK 5678','MH 14 EN 7320')[car],lambda x,y,d:(x,tail+offset-.014,y),0,z-.002,.060,.030,.042,.0082,DARK)
        for side in (-1,1):
            block('20 · Country band',pt(.234*side,z,.014),(.039,.003,.114),BLUE if side<0 else IVORY)
        return
    plate('20 · Plate surround',rect(0,z,.551,.144,.012,4),pt,PIANO,.033,.004)
    plate('20 · Plate outer pressing',rect(0,z,.519,.116,.008,3),lambda x,y,d:pt(x,y,d+.004),ALLOY,.005,.0013)
    plate('20 · Reflective enamel',rect(0,z,.51,.109,.006,3),lambda x,y,d:pt(x,y,d+.006),IVORY,.003,.0008)
    for s in (-1,1):
        # Left strip blue for the IND band, right one in the plate's own
        # enamel so it reads as part of the white face.
        plate('20 · Plate country band',rect(.235*s,z,.038,.108,.004,3),lambda x,y,d:pt(x,y,d+.007),BLUE if s<0 else IVORY,.002,0)
        lathe('20 · Securing bolt',pt(s*.169,z+.046,.007),'y',[(0,.0045),(.0018,.004),(.002,.0005)],STEEL,8)
        lathe('20 · Star bolt head',pt(s*.169,z+.046,.0091),'y',[(0,.002),(.0002,.0002)],DARK,5)
    legend('20 · Registration',('MH 12 AB 1234','MH 01 CK 5678','MH 14 EN 7320')[car],
           lambda x,y,d:pt(x,y,.00825+d),0,z-.002,.060,.030,.042,.0080,DARK,stamped=True)
    legend('20 · Country','IND',lambda x,y,d:pt(x,y,.008+d),-.235,z-.030,.018,.008,.0105,.0028,IVORY)
    legend('20 · Province','MH',lambda x,y,d:pt(x,y,.008+d),.235,z-.022,.016,.009,.014,.0026,DARK)
    stars=[]
    for a in seq(0,tau,12)[:-1]:
        x,h=-.235+.011*cos(a),z+.025+.011*sin(a)
        star=[]
        for i in range(10):
            t=pi*.5+i*pi*.2
            r=.00234 if i%2==0 else .00093
            star.append(pt(x+r*cos(t),h+r*sin(t),.0077))
        star.append(pt(x,h,.0077))
        stars.append(mesh('20 · Star',star,[(10,j,(j+1)%10) for j in range(10)],GOLD,False))
    merge('20 · Rosette',stars)
    lathe('20 · Seal',pt(.235,z+.025,.0076),'y',[(0,.0115),(.0005,.0001)],GOLD,24)
    legend('20 · Year',('25','26','82')[car],lambda x,y,d:pt(x,y,.0089),
           .235,z+.025,.011,.0056,.008,.0016,DARK)
    if car!=1:
        for side in (-1,1):
            # Two cast pockets light the enamel from above. They are glazed
            # with a passive finish, distinct from the driven reversing lamps.
            def pocket(u,v,d):
                return pt(u+.149*side,z+.083+v,.011+(.018 if car==2 else 0)+d)
            edge=rect(0,0,.079,.023,.006,2)
            turned('20 · Plate lamp  /  recessed casting',edge,
                   [(1.,-.052),(1.,-.012),(.948,-.004),(.863,0.),(0.,0.)],
                   lambda p,q:pocket(p[0]*q[0],p[1]*q[0],q[1]),ALLOY if car==2 else PIANO)
            plate('20 · Plate lamp  /  silvered lens',rect(0.,-.003,.053,.005,.002,2),
                  lambda u,v,d:pocket(u,v,.0009+d),IVORY,.002,0)
            for x in (-.016,-.008,0.,.008,.016):
                grid('20 · Plate lamp  /  fluting',[x-.00084,x+.00084],[-.0057,-.0004],
                     lambda u,v:pocket(u,v,.0014),STEEL)
    lathe('20 · Reversing camera',onEnd(-1,0,z+.101,.003),'y',[(-.01,.012),(.007,.012),(.012,.008),(.012,.005)],PIANO,16)
    lathe('20 · Reversing camera  /  sapphire',onEnd(-1,0,z+.101,.003),'y',[(.012,.005),(.014,.0005)],GLASS,16)


def corsaLights():
    def lens(x,p,d=0):
        z=p+lightRise(x)
        inset=endInset(-1,x,.691+lightRise(x))-tailLine(.691+lightRise(x),x)
        relief=.006*smooth(.757,.853,abs(x))
        return x,tail+inset+.051-relief-d,z
    n=N(76,18)
    U=seq(-1,1,n)
    def pocket(u,v):
        x=.854*u*(1-.011*abs(2*v-1)**8)
        return x,mix(.635+.026*abs(u)**10,.766-.004*abs(u)**14,v)
    V=seq(0,1,N(7,3))
    grid('21 · Rear optical carrier',U,V,
         lambda u,v:lens(*pocket(u,v),.003 if not lod else .022),PIANO)
    if not lod:
        # A continuous black return removes light leaks at the corners of the lens.
        edge=rectangularBorder(U,V)
        def housing(uv,t):
            x,p=pocket(*uv)
            body=onEnd(-1,x,p+lightRise(x),-.018)
            face=lens(x,p,.003)
            return tuple(mix(Vector(body),Vector(face),t))
        grid('21 · Recess  /  return',edge,[0.,1.],housing,DARK,closedU=True)
        grid('21 · Recess  /  rolled flange',edge,
             [(0.,.002),(.005,.005),(.009,.005),(.019,.003)],
             lambda uv,p:lens(*pocket(uv[0]*(1.-.52*p[0]),mix(uv[1],.5,p[0]*2.8)),p[1]),ALLOY,closedU=True)
    def line(x):
        return .728+.005*x*x+.011*(abs(x)/.828)**7
    def ribbon(u,v,r,half,d):
        x=half*u
        return lens(x,line(x)+v*r*(1+.175*u*u),d+.0015*(1-v*v))
    if not lod:
        # Extruded optical guide, with separate red lens, brake bar, running LEDs
        # and a dark cut-off strip under the top edge.
        profile=[(-.021,.001),(-.019,.008),(-.016,.011),(-.012,.013),(.013,.013),(.017,.011),(.019,.006),(.02,.001)]
        def prism(u,q):
            h,d=q
            x=.839*u*(1-.008*abs(h/.021)**5)
            return lens(x,line(x)+h*(1+.103*u*u),d+.0008*(1.-u**4))
        grid('21 · Sculpted ruby lens',U,profile,prism,RUBY)
        for s in (-1,1):
            cap=[prism(s,t) for t in profile]
            mesh('21 · Light guide  /  end',cap,[tuple(range(len(cap)))[::-s]],RUBY,False)
        grid('21 · Ruby lens  /  stop rail',U,[-1.,1.],
             lambda u,v:lens(u*.826,line(u*.826)-.014+v*.0023,.0146),STOP)
        grid('21 · Ruby lens  /  cut-off',U,[-1.,1.],
             lambda u,v:lens(u*.831,line(u*.831)+.0178+v*.0019,.0124),RUBY)
        grid('21 · Optical carrier  /  edge',U,[-1.,1.],
             lambda u,v:lens(u*.835,.647+.021*u**10+.0015*v,.007),ALLOY)
    grid('21 · Continuous light blade',U,[-1.,1.] if lod else [-1.,-.8,.6,1.],
         lambda u,v:ribbon(u,v,.0088,.834,.016 if not lod else .03),LED)
    for s in (-1,1):
        def secondary(x,v,d=0):
            return lens(s*x,.678+.022*smooth(.556,.829,x)+.013*v,d)
        if lod:
            grid('21 · Lateral stop pocket',seq(.514,.826,4),[-1.,1.],
                 lambda x,v:secondary(x,v,.028),STOP,rev=s<0)
            continue
        def lateral(u,p):
            v,d=p
            x=.526+.294*u+.006*v
            return secondary(x,v*(1.-.39*abs(2*u-1)**18),d)
        section=[(-1.07,.006),(-.984,.009),(-.912,.0096),(.882,.0095),(.974,.009),(1.04,.006)]
        grid('21 · Lateral stop pocket',seq(0.,1.,26),section,lateral,RUBY,rev=s<0)
        grid('21 · Stop lens  /  light guide',seq(.018,.979,23),[(-.848,.0102),(-.656,.0102)],
             lateral,STOP,rev=s<0)
        for i in range(9):
            x0=.534+.032*i
            def cell(x,p):
                v,d=p
                return secondary(x+v*.006,v,d)
            grid('21 · Stop lens  /  cell',seq(x0,x0+.026,2),
                 [(-.802,.009),(-.64,.012),(.731,.012),(.863,.009)],cell,RUBY,rev=s<0)
            grid('21 · Stop lens  /  prism',[x0+.003,x0+.009],
                 [(-.723,.0124),(.818,.0124)],cell,STOP,rev=s<0)
            grid('21 · Stop lens  /  lower prism',[x0+.0045,x0+.025],
                 [(-.778,.0124),(-.594,.0124)],cell,STOP,rev=s<0)
        def reverse(x,v,d=0):
            p=.658+.014*smooth(.577,.799,x)
            return lens(x*s,p+.006*v,d)
        grid('21 · Reversing lamp  /  surround',seq(.577,.796,14),[-1.,1.],
             lambda x,v:reverse(x,v,.009),ALLOY,rev=s<0)
        grid('21 · Reversing lamp  /  guide',seq(.582,.791,15),[-.603,.603],
             lambda x,v:reverse(x,v,.0107),WHITE,rev=s<0)
        for x in seq(.59,.782,8):
            grid('21 · Reversing lamp  /  divider',[-.0009,.0009],[-.623,.623],
                 lambda q,v:reverse(x+q,v,.0117),PIANO,rev=s<0)
    if lod:
        legend('22 · Casting','TEJAS',lambda x,z,d:lens(x,z,.029+d),0,.678,.0255,.046,.099,.0068,IVORY)
        legend('22 · Designation',('SHAKTI','GARUD','BAAN')[car],lambda x,z,d:onEnd(-1,x,z,.016),-.054,.563,.027,.034,.047,.0062,ALLOY,.35)
        legend('22 · Displacement',('6S','R','82')[car],lambda x,z,d:onEnd(-1,x,z,.016),.118,.563,.033,.038,.046,.0074,IVORY,.39)
    else:
        legend('22 · Rear casting  /  Tejas','TEJAS',lambda x,z,d:lens(x,z,.009+d),0,.679,.0255,.046,.099,.0058,IVORY,raised=True)
        legend('22 · Type designation  /  Shakti',('SHAKTI','GARUD','BAAN')[car],lambda x,z,d:onEnd(-1,x,z,.005+d),-.054,.563,.027,.034,.047,.0052,ALLOY,.35,True)
        legend('22 · Type designation  /  6S',('6S','R','82')[car],lambda x,z,d:onEnd(-1,x,z,.005+d),.118,.563,.033,.038,.046,.0064,IVORY,.39,True)


def liftWing():
    # Short, road-biased active aerofoil. Higher angle, deeper chord on the R.
    trackWing=car==1
    half= .951 if trackWing else .848
    y0=(-2.044,-2.116)[car]
    topZ=(1.051,1.187)[car]
    if lod:
        profile=[(0,0),(.62,.018),(1,.025),(1,.001),(.42,-.017)]
    else:
        profile=[(0,.002),(.016,.009),(.049,.013),(.147,.017),(.315,.018),(.54,.015),
            (.72,.014),(.868,.018),(.963,.025),(.99,.026),(1,.021),(.995,.015),
            (.969,.012),(.879,.009),(.71,.001),(.49,-.011),(.291,-.017),
            (.168,-.018),(.068,-.015),(.023,-.01),(.004,-.004)]
    def wingPoint(u,pt):
        t,h=pt
        if trackWing:
            chord=.304+.018*u*u
            y=y0+(.5-t)*chord+.065*u*u
            return half*u,y,topZ+.020*u*u+h+.029*t
        chord=.273-.037*u*u-.148*u**12
        y=y0+(.5-t)*chord+.118*u*u
        roll=-.025*u*u-.037*u**10
        return half*u,y,topZ+roll+h*(1-.3*u**10)
    blade=grid('23 · Wing  /  hollow foil',seq(-1,1,N(36,9)),profile,wingPoint,CARBON if trackWing else PAINT,
               rev=True,closedV=True)
    for s in (-1,1):
        cap=[wingPoint(s,p) for p in profile]
        mesh('23 · Wing  /  tip',cap,[tuple(range(len(cap)))[::s]],CARBON if trackWing else PAINT,False)
        if trackWing:
            outline=[(-2.211,1.103),(-2.223,1.237),(-2.193,1.27),(-1.966,1.257),(-1.899,1.221),(-1.848,1.151),(-1.858,1.135),(-2.057,1.145)]
            plate('23 · Wing  /  end plate',outline,lambda y,z,d:(s*(half+.005+d),y,z),CARBON,.014,.004,rev=s>0)
            def stay(y,z,d):
                return s*(.435+d+.067*(1.17-z)),y,z
            outline=[(-2.169,.883),(-2.174,.955),(-2.101,1.151),(-2.095,1.194),(-1.954,1.194),(-1.943,1.161),(-2.046,1.144),(-2.113,.965),(-2.081,.918)]
            plate('23 · Wing  /  swan neck',outline,stay,CARBON,.026,.003,rev=s>0)
            outline=[(-2.058,.887),(-2.045,.944),(-1.968,1.162),(-1.915,1.168),(-1.993,.939),(-1.963,.891)]
            plate('23 · Wing  /  tie',outline,stay,CARBON,.024,.0025,rev=s>0)
            if not lod:
                def foot(x,y,d):
                    return s*.437+x,-2.066+y,.931+.096*y+d
                plate('23 · Wing  /  anchor',rect(0,0,.079,.244,.017,3),foot,PIANO,.045,.003)
                plate('23 · Wing  /  shoe',rect(0,0,.072,.237,.013,3),
                      lambda x,y,d:foot(x,y,d+.005),CARBON,.011,.002)
                for x in (-.023,.023):
                    for y in (-.096,.095):
                        lathe('23 · Wing  /  anchor stud',foot(x,y,.005),'z',
                              [(-.002,.0055),(.002,.0055),(.002,.0002)],STEEL,8)
                block('23 · Wing  /  cam plate',(s*.424,-2.034,1.174),(.046,.144,.042),ALLOY,.007)
                for y,z in ((-2.08,1.171),(-2.021,1.171),(-2.135,.972),(-2.03,.957)):
                    ellipsoid('23 · Wing  /  through pin',stay(y,z,.001),(.008,.009,.009),STEEL,8,4)
                for y,z in ((-2.163,1.226),(-2.013,1.208),(-1.926,1.192)):
                    ellipsoid('23 · Wing  /  tip rivet',(s*(half+.006),y,z),(.004,.006,.006),STEEL,8,4)
                for i in range(2):
                    y=-2.184+i*.051
                    plate('23 · Wing  /  racing slash',[(y,1.125),(y+.021,1.131),(y+.083,1.212),(y+.049,1.211)],
                          lambda y,z,d:(s*(half+.006+d),y,z),RED,.003,0,rev=s<0)
        else:
            local=wingPoint(.592,(.52,0.))[1]
            outline=[(-.09,.922),(-.081,.952),(-.045,1.035),(.064,1.041),(.067,1.021),(.018,.956),(.061,.928)]
            plate('23 · Wing  /  retractable stay',outline,lambda y,z,d:(s*(.524+d+(.94-z)*.11),local+y,z),
                  CARBON,.035,.005,rev=s>0)
            if not lod:
                def mount(x,t,d):
                    return s*.504+x,local+t,.944+.188*t+d
                plate('23 · Wing  /  base',rect(0,0,.079,.206,.018,3),mount,PIANO,.071,.003)
                plate('23 · Wing  /  shoe',rect(0,0,.067,.201,.014,3),lambda x,t,d:mount(x,t,d+.006),CARBON,.014,.002)
                block('23 · Wing  /  hinge',(s*.503,local,1.028),(.054,.128,.021),CARBON,.004)
                for x in (-.02,.02):
                    for y in (-.084,.078):
                        lathe('23 · Wing  /  captive stud',mount(x,y,.006),'z',
                              [(-.002,.006),(.002,.006),(.002,.0002)],STEEL,9)
                for v in (.23,.61):
                    pin=(s*.505,local-.055+.06*v,.965+.071*v)
                    lathe('23 · Wing  /  hinge pin',pin,'x',
                          [(-s*.022,.01),(s*.024,.01),(s*.025,.008),(s*.025,.0001)],STEEL,12,rev=s<0)
    if trackWing:
        if not lod:
            # A small upstand on the trailing edge carries the third stop lamp.
            def lip(u,p):
                t,h=p
                x,y,z=wingPoint(u,(1.,.021))
                return x,y+t,z+h
            U=seq(-.995,.995,41)
            section=[(.021,-.007),(.013,-.009),(.0,-.008),(-.003,-.002),(-.003,.016),
                     (-.001,.018),(.004,.018),(.006,.016),(.006,.005),(.017,.002)]
            grid('23 · Wing  /  Gurney flap',U,section,lip,CARBON)
            grid('23 · Wing  /  upstand edge',U,[(-.0032,.014),(-.0014,.0182),(.0038,.0182)],lip,ALLOY)
            grid('23 · Wing  /  stop housing',seq(-.245,.245,20),
                 [(-.002,-.008),(-.005,-.006),(-.006,.009),(-.003,.012)],lip,RUBY)
            grid('23 · Wing  /  stop blade',seq(-.228,.228,20),[(-.0064,-.004),(-.0067,.007)],lip,STOP)
        return
    if not lod:
        underside=[(.968,.011),(.879,.008),(.71,0.),(.49,-.012),(.291,-.018),(.168,-.019),(.068,-.016)]
        grid('23 · Wing  /  carbon lining',seq(-.968,.968,32),underside,wingPoint,CARBON,rev=True)
        grid('23 · Wing  /  trailing strip',seq(-.953,.953,32),[(1.002,.021),(.997,.015),(.979,.012)],
             wingPoint,ALLOY,rev=True)
    def lampBase(u,p):
        t,z=p
        x=.432*u*(1-.079*t)
        h=mix(.018,1.,smooth(1.,.566,abs(u)))
        return x,-2.176+.043*u*u+.159*t,.852+(z-.852)*h
    def lamp(u,v,d):
        return .25*u,-2.177+.020*u*u-d,.921+.0095*v*(1-.47*u**10)
    if lod:
        grid('23 · Wing  /  stop housing',seq(-1,1,8),[(0,.874),(0,.94),(.58,.942),(.97,.912)],lampBase,PIANO)
    if not lod:
        grid('23 · Wing  /  moulded high-stop fairing',seq(-1,1,29),
             [(.02,.833),(0,.901),(0,.922),(.03,.935),(.105,.943),(.37,.947),(.729,.939),(.958,.907),(1,.846)],lampBase,PIANO)
        grid('23 · Wing  /  stop housing lip',seq(-.817,.817,25),
             [(.025,.936),(.043,.939),(.064,.941)],lampBase,ALLOY)
        grid('23 · Wing  /  high brake lens',seq(-1.,1.,24),[-1.,-.64,0.,.65,1.],
             lambda u,v:lamp(u,v,.003+.002*(1-v*v)),RUBY)
        for u in seq(-.863,.863,17):
            grid('23 · Wing  /  stop divider',[-.003,.003],[-.74,.74],
                 lambda w,v:lamp(u+w,v,.007),RUBY)
    grid('23 · Wing  /  stop line',seq(-.916,.916,N(16,3)),[-.617,.617],lambda u,v:lamp(u,v,.006),STOP)


def chargeCooler():
    def point(u,v,d=0):
        y=mix(-1.967,-1.682,v)+.082*u*u+.013*abs(u)**10*(1-2*v)
        x=u*(.548-.025*v-.012*(2*v-1)**6)
        return onTop(x,y,d)
    U=seq(-1,1,N(25,6));V=seq(0,1,N(6,2))
    grid('24 · Heat exchanger  /  intake',U,V,lambda u,v:point(u,v,.005 if not lod else .012),DARK)
    if lod:
        for u in seq(-.9375,.9375,14):
            grid('24 · Heat exchanger  /  vane',[-.021,.021],V,
                 lambda a,b:point(u+a,b,.021),ALLOY)
        return
    edge=[(x,0) for x in U[:-1]]+[(1,y) for y in V[:-1]]
    edge+=[(x,1) for x in reversed(U[1:])]+[(-1,y) for y in reversed(V[1:])]
    tube('24 · Heat exchanger  /  inset seal',[point(u,v,.004) for u,v in edge],.006,PIANO,6,True)
    profile=[(-.01,.004),(-.008,.014),(-.005,.017),(.003,.017),(.007,.012),(.011,.005)]
    vanes=[]
    for u in seq(-.9375,.9375,24):
        if abs(u)<.04:continue
        def fin(t,v):
            x,d=t
            return point(u+x,mix(.061,.964,v),.003+(d-.001)*(.5+.5*sin(pi*v)**.36))
        vanes.append(grid('24 · Grille slat',profile,[0.,.04,.121,.432,.857,.94,1.],fin,ALLOY))
    merge('24 · Heat exchanger  /  guide vanes',vanes)
    grid('24 · Heat exchanger  /  spine',seq(-.046,.046,5),V,lambda u,v:point(u,v,.015-.005*(u/.046)**2),PIANO)
    for v in (.25,.5,.75):
        grid('24 · Heat exchanger  /  cross-member',U,[v-.018,v+.018],lambda u,v:point(u,v,.008),CARBON)
    outline=[]
    for s in (-1,1):
        keys=[(.51,-1.606),(.574,-1.619),(.596,-1.718),(.591,-1.872),(.615,-2.04),(.658,-2.169),(.645,-2.19),(.479,-2.209),(.241,-2.222),(0,-2.229)]
        outline.extend([againstSkin(onTop(s*x,y),.0012) for x,y in curvepoints(keys,4)][::(-1 if s>0 else 1)])
    tube('24 · Deck lid  /  shut line',outline[:len(outline)//2]+outline[len(outline)//2+1:],.0028,DARK,5)


def exhaustShakti():
    # Bright trapezoidal tips have a rolled rim, a dark inner bore, and twin silencers.
    U=seq(0,tau,N(36,12))[:-1]
    for s in (-1,1):
        def tip(x,h,d):
            X=s*(.544+x+.21*h)
            return X,tail-.011+.118*X*X-d,.207+h
        def wrap(a,t):
            scale,d=t
            return tip(superp(cos(a),.49)*.111*scale,superp(sin(a),.56)*.055*scale,d)
        grid('25 · Exhaust  /  stainless bezel',U,
             [(1.13,-.048),(1.095,-.014),(1.034,.001),(1.,.004),(.923,.004),(.879,-.003),(.859,-.013)] if not lod else [(1.12,-.036),(1,.002),(.85,.002)],
             wrap,SILVER,rev=s<0,closedU=True)
        turned('25 · Exhaust  /  throat',U,
               [(.883,-.003),(.877,-.031),(0.,-.034)] if not lod else [(.81,.001),(0.,-.014)],wrap,DARK,rev=s<0)
        if lod:continue
        # Insulating saddle between the polished tip and the stepped rear apron.
        grid('25 · Exhaust  /  heat shield',U,
             [(1.435,-.149),(1.397,-.121),(1.341,-.081),(1.281,-.042),(1.242,-.026),
              (1.202,-.022),(1.161,-.023),(1.127,-.029),(1.097,-.058)],
             wrap,CARBON,rev=s<0,closedU=True)
        grid('25 · Exhaust  /  inner bevel',U,[(1.202,-.0215),(1.187,-.021),(1.152,-.024)],wrap,ALLOY,rev=s<0,closedU=True)
        grid('25 · Exhaust  /  polished edge',U,[(1.026,.002),(.997,.0046),(.966,.0047)],wrap,CHROME,rev=s<0,closedU=True)
        for x in (-.045,.045):
            def pipe(a,t):
                r,d=t
                return tip(x+r*cos(a),r*sin(a),d)
            grid('25 · Silencer outlet',seq(0,tau,22)[:-1],
                 [(.045,-.032),(.044,-.021),(.041,-.019),(.039,-.021),(.038,-.033)],pipe,STEEL,closedU=True,rev=s<0)


def roadDiffuser():
    U=seq(-1,1,N(49,16))
    def point(u,v,d=0):
        a=abs(u)
        x=u*(.746+.044*v-.066*a**8)
        lower=.103+.017*smooth(.684,.3,a)+.067*a**8
        upper=.288+.036*smooth(.324,.58,a)-.089*a**6
        z=mix(lower,upper,v)
        X,y,_=onEnd(-1,x,max(z,.255),d)
        return X,y-.017-.024*sin(pi*v)+.023*(1-v)**8,z
    grid('26 · Diffuser  /  moulding',U,[0.,.09,.29,.56,.77,.914,1.] if not lod else [0.,.12,.8,1.],
         lambda u,v:point(u,v),PIANO)
    if lod:
        for v in (.35,.588,.813):
            grid('26 · Diffuser  /  vanes',seq(-.441,.441,6),[v-.036,v+.036],
                 lambda u,v:point(u,v,.018),ALLOY)
        for s in (-1,1):
            def duct(u,v,d):
                x=.649+.143*u-.037*(1-v)
                z=mix(.277+.01*u,.416+.048*u,v)
                return onEnd(-1,s*x,z,d)
            grid('26 · Corner vent',seq(0,1,3),seq(0,1,3),lambda u,v:duct(u,v,.023),DARK,rev=s<0)
            for i in (.177,.481):
                grid('26 · Vent guide',seq(0,1,3),[i,i+.083],lambda u,v:duct(u,v,.034),ALLOY,rev=s<0)
            grid('26 · Marker',seq(0,1,3),[1.04,1.14],lambda u,v:duct(u,v,.021),RUBY,rev=s<0)
    if not lod:
        grid('26 · Diffuser  /  bottom return',U,[0.,1.],
             lambda u,t:tuple(Vector(point(u,0))+Vector((0,.19*t,.017*t))),DARK,rev=True)
        grid('26 · Diffuser  /  centre duct',seq(-.443,.443,20),[.26,.42,.623,.765,.906],
             lambda u,v:point(u,v,.004),DARK)
        honeycomb('26 · Diffuser  /  mesh',17,3,
                  lambda u,v:point(.837*(u-.5),.265+.585*v,.007),ACCENT)
        for v in (.35,.588,.813):
            grid('26 · Diffuser  /  cooling vanes',seq(-.441,.441,19),
                 [(-.022,.008),(-.011,.013),(.015,.013),(.024,.009)],
                 lambda u,p:point(u,v+p[0],p[1]),ALLOY)
        def diffuserLip(u,p):
            dv,d=p
            X,Y,Z=point(.568*u,.043)
            return X,Y-d-.027*smooth(.718,.935,abs(u)),Z+dv+.014*u*u
        grid('26 · Diffuser  /  splitter',seq(-1,1,29),
             [(-.019,-.076),(-.019,.011),(-.015,.026),(-.006,.032),(.003,.029),(.009,.018),(.021,-.006)],diffuserLip,CARBON)
        grid('26 · Diffuser  /  edge',seq(-1,1,29),[(-.009,.032),(-.005,.033),(-.002,.032)],diffuserLip,ALLOY)
        for x in (-.331,-.232,-.114,.114,.232,.331):
            shape=[(-.019,.106),(-.036,.127),(-.033,.183),(.011,.245),(.175,.148),(.146,.11)]
            plate('26 · Diffuser  /  strake',shape,lambda y,z,d:(x+d,tail+y+.125*x*x+.045,z),CARBON,.012,.002,rev=True)
        for s in (-1,1):
            def outer(a,v,d):
                edge=.063*min(1,abs(2*v-1))**6
                a=mix(edge,1-edge,a)
                x=.649+.143*a-.037*(1-v)
                z=mix(.277+.01*a,.416+.048*a,v)
                return onEnd(-1,x*s,z,d)
            grid('26 · Rear corner  /  outlet',seq(0,1,9),seq(0,1,7),lambda a,v:outer(a,v,.013),DARK,rev=s<0)
            U=seq(0,1,10);V=seq(0,1,8)
            duct=[(u,0) for u in U[:-1]]+[(1,v) for v in V[:-1]]
            duct+=[(u,1) for u in U[:0:-1]]+[(0,v) for v in V[:0:-1]]
            grid('26 · Rear corner  /  rolled return',duct,[(-.134,.006),(-.081,.018),(-.014,.021),(.045,.012)],
                 lambda uv,p:outer(mix(uv[0],.5,p[0]),mix(uv[1],.5,p[0]),p[1]),PIANO,rev=s<0,closedU=True)
            honeycomb('26 · Rear corner  /  woven screen',6,5,
                      lambda u,v:outer(.074+.858*u,.078+.799*v,.0155),ACCENT,s<0)
            for i in (.171,.39,.61):
                grid('26 · Rear corner  /  gill',seq(0,1,8),[i,i+.033,i+.092],
                     lambda a,v:outer(a,v,.016+(.013 if v>i else .0)),ALLOY,rev=s<0)
            def marker(a,t,d):
                x=.61+.161*a
                z=.428+.048*a+.009*t*(.83+.28*a)
                return onEnd(-1,x*s,z,d)
            U=seq(-.014,1.014,16)
            def rim(a,t):
                return marker(a,t,.009+.003*(1.-.681*t*t))
            grid('26 · Rear corner  /  reflector seat',U,[-1.21,.0,1.21],rim,PIANO,rev=s<0)
            grid('26 · Rear corner  /  reflector return',rectangularBorder(U,[-1.21,.0,1.21]),[0.,1.],
                 lambda p,k:mix(Vector(rim(*p)),Vector(marker(*p,-.014)),k),PIANO,rev=s>0,closedU=True)
            grid('26 · Rear corner  /  reflector',seq(0,1,15),[-1.,-.65,.71,1.],
                 lambda a,t:marker(a,t,.011+.003*(1-t*t)),RUBY,rev=s<0)
            for x in seq(.056,.944,10):
                grid('26 · Rear corner  /  prism',[x-.009,x+.006],[-.746,-.021,.739],
                     lambda a,t:marker(a+.021*t,t,.0117+.003*(1.-t*t)),RUBY,rev=s<0)
    exhaustShakti()


def mirrors():
    # A two-part aerodynamic shell pinches down to the mounting arm.
    y0=(.426,.511,.346)[car]
    z0=(.966,.936,.948)[car]
    for s in (-1,1):
        cx=(.98,1.003,.951)[car]
        def shell(a,depth):
            d,k=depth
            X=superp(cos(a),(.76,.87,.61)[car])*.115*k
            Z=superp(sin(a),.78)*(.06,.053,.065)[car]*k
            return s*(cx+X),y0+d-X*.231,z0+Z+.086*X+.04*d
        if lod:
            U=seq(0,tau,9)[:-1]
            grid('13 · Door mirror',U,[(-.056,.961),(.011,1.),(.073,.695),(.098,.001)],
                 shell,PAINT,rev=s>0,closedU=True)
            grid('13 · Mirror surround',U,[(-.072,.801),(-.056,.961)],shell,PIANO,rev=s>0,closedU=True)
            grid('13 · Silvered glass',U,[(-.070,.005),(-.072,.801)],shell,CHROME,rev=s>0,closedU=True)
            tube('13 · Mirror arm',[(s*.813,y0+.018,z0-.087),(s*.958,y0-.014,z0-.033)],.026,PIANO)
            continue
        U=seq(0,tau,28)[:-1]
        profile=[(-.046,1),(-.024,.997),(.016,.978),(.041,.907),(.065,.771),(.086,.598),(.096,.371),(.103,.018)]
        grid('13 · Mirror  /  crown',seq(0,pi,14),profile,shell,PAINT,rev=s>0)
        grid('13 · Mirror  /  lower cap',seq(pi,tau,14),profile,shell,PIANO,rev=s>0)
        grid('13 · Mirror  /  surround',U,[(-.063,.84),(-.071,.864),(-.071,.92),(-.066,.955),(-.046,1.003)],shell,PIANO,rev=s>0,closedU=True)
        grid('13 · Mirror  /  silvered glass',U,[(-.068,.011),(-.067,.46),(-.065,.852)],shell,CHROME,rev=s>0,closedU=True)
        ledPath=[shell(-.087,p) for p in [(-.019,1.002),(.012,.98),(.041,.912),(.065,.778),(.086,.608),(.095,.387),(.102,.093)]]
        tube('13 · Mirror  /  repeater bezel',ledPath,.0054,DARK,5)
        tube('13 · Mirror  /  repeater',[tuple(Vector(p)+Vector((s*.0038,.0038,0))) for p in ledPath],.0023,IVORY,5)
        arm=[(s*.772,y0+.037,z0-.113),(s*.843,y0+.023,z0-.082),(s*.893,y0+.002,z0-.062),(s*(cx-.052),y0-.011,z0-.037)]
        tube('13 · Mirror  /  swept arm',arm,[.034,.024,.021,.029],PIANO,10)
        ellipsoid('13 · Mirror  /  foot',(s*.819,y0+.026,z0-.093),(.039,.071,.032),PIANO,16,7,ang=(0,-s*.426,.09))


def flanks():
    # Profiled sill skins are separate, like a replaceable painted rocker cover.
    rear=axles[0]+wr+.051
    front=axles[1]-wf-.051
    for s in (-1,1):
        def sill(t,v):
            x,z=v
            y=mix(rear+.005,front-.005,t)
            slope=.039*(1-t)**4+.021*t**4
            z+=slope*(.32+x*5)
            if car==1:z+=.026*(1-t)
            W=curve(y,width)
            X=W-.126+.055*abs(2*t-1)**3+.012*(1-t)+x
            return (s*min(W+.012,X),y,z)
        A=seq(0,1,N(24,7))
        profile=[(-.04,.135),(.106,.133),(.107,.183),(.03,.24)] if lod else [
            (-.08,.146),(.068,.135),(.109,.142),(.119,.151),(.118,.167),(.106,.189),(.081,.209),(.058,.219),(.015,.232),(-.029,.242)]
        grid('14 · Sill  /  lower panel',A,profile,sill,PAINT,rev=s<0)
        if lod:
            if car==2:
                grid('14 · Side duct',[-1.,0.,1.],[-1.,0.,1.],lambda u,v:onSide(s,-.746+.092*u+.012*v,.475+.141*v,.012),DARK,rev=s<0)
                for v in (.35,.419,.487,.555,.603):
                    grid('14 · Cooling vane',[-1.,1.],[-.008,.008],lambda u,t:onSide(s,-.748+.078*u,v+t,.023),STEEL,rev=s<0)
            else:
                def intake(u,v,d):
                    if car==0:
                        y=mix(-.901+.096*v,-.759+.162*v,u)-.012*sin(pi*v)
                        z=.324+.296*v-.056*u+.026*u*v
                    else:
                        y=mix(-.972+.058*v,-.569-.024*v,u)-.032*sin(pi*v)
                        z=.298+.395*v+.101*u+.013*sin(pi*u)
                    return onSide(s,y,z,d)
                U=seq(0,1,5);V=seq(0,1,7)
                grid('14 · Side duct',U,V,lambda u,v:intake(u,v,.019),DARK,rev=s<0)
                for k in ([.36] if not car else [.35,.58]):
                    grid('14 · Intake blade',[-.031,.041],V,
                         lambda u,v:intake(k+u+.131*v,v,.037),ALLOY,rev=s<0)
            yh=(-.316,-.259,-.373)[car]; zh=(.727,.651,.684)[car]
            grid('15 · Door handle',[-.091,.091],[-.016,.016],
                 lambda u,v:onSide(s,yh+u,zh+v,.016),SILVER if car==2 else PIANO,rev=s<0)
            continue
        grid('14 · Sill  /  carbon blade',A,
             [(.021,.139),(.068,.112),(.121,.112),(.139,.118),(.141,.126),(.134,.136),(.103,.144),(.034,.144)],sill,CARBON,rev=s<0)
        grid('14 · Sill  /  polished edge',A,[(.139,.121),(.143,.126),(.14,.133)],sill,
             ALLOY if car!=2 else SILVER,rev=s<0)
        def doorEdge(y,z):
            return onSide(s,y,z,.0027 if car==2 else .0018)
        cut=[(-.496,.793),(-.518,.706),(-.559,.612),(-.613,.482),(-.652,.34),(-.649,.278),
             (-.598,.249),(-.383,.242),(-.083,.243),(.27,.246),(.477,.254),
             (.565,.275),(.612,.342),(.632,.476),(.648,.609),(.662,.738)]
        if car==1:
            cut=[(-.427,.742),(-.436,.647),(-.488,.479),(-.505,.385),(-.412,.306),(.004,.25),(.316,.251),(.523,.275),(.626,.336),(.703,.669)]
        elif car==2:
            cut=[(-.52,.766),(-.581,.612),(-.607,.351),(-.593,.262),(-.52,.251),(.374,.251),(.498,.267),(.567,.342),(.592,.694)]
        # Sample long parts of the cut as well as tight curves to keep the seam
        # on the surface as the door pressing steps in behind the beltline.
        shape=curvepoints(cut,4)
        stepped=[]
        for a,b in zip(shape,shape[1:]):
            n=max(1,math.ceil(math.dist(a,b)/.023))
            stepped.extend((mix(a[0],b[0],t),mix(a[1],b[1],t)) for t in seq(0,1,n)[:-1])
        outline=[doorEdge(y,z) for y,z in stepped+[shape[-1]]]
        for idx,(y,z) in [(0,cut[0]),(-1,cut[-1])]:
            B=curve(y,waist);R=curve(y,roll);W=curve(y,width);H=curve(y,shoulder)
            phi=math.asin(clamp((z-B)/H))
            _,_,_,_,_,(start,stop)=glasshouseSections()
            u=(.34,.311,.284)[car] if idx==0 else .998
            t1=(.857,.854,.892)[car]-.161*(1-u)**5-.064*u**7
            station=mix(start+.039,stop-.021,u)
            xg,yg,zg=pillar(station,.976,1)
            xt=curve(station,brow)-.004
            arr=[]
            for v in seq(.125,1.,8-1):
                yp=mix(y,yg,v)
                r=curve(yp,roll);w=curve(yp,width)
                p=mix(phi,math.acos(clamp((xt-w+r)/r)),v)
                arr.append(onSide(s,yp,curve(yp,waist)+curve(yp,shoulder)*sin(p),.0014))
            arr.extend(pillar(station,v,s,.0024) for v in seq(.977,t1,6))
            if idx==0:outline=arr[::-1]+outline
            else:outline.extend(arr)
        tube('15 · Door  /  shut line',outline,.00265,DARK,5)
        # Flush handles are sculpted independently from the body to cast contact shade.
        yh=(-.316,-.259,-.373)[car]; zh=(.727,.651,.684)[car]
        def grip(u,p):
            v,d=p
            a=abs(u)**8
            return onSide(s,yh+.092*u,zh+.015*v*(1-.38*a)-.006*u,d*(1-.52*a))
        grid('15 · Door  /  grip pocket',seq(-1,1,16),[(-1,.002),(-.66,.004),(.75,.004),(1,.001)],grip,DARK,rev=s<0)
        grid('15 · Door  /  handle',seq(-.902,.894,14),[(-.515,.008),(-.232,.013),(.384,.014),(.748,.008)],grip,PAINT if car!=2 else SILVER,rev=s<0)
        # Side intake ahead of the rear tyre. A second blade feeds the upper radiator on R.
        def recess(u,v,d):
            roundness=.112*abs(2*v-1)**8
            v=mix(.046*min(1,abs(2*u-1))**9,1-.046*min(1,abs(2*u-1))**9,v)
            u=mix(roundness,1-roundness,u)
            if car==0:
                y=mix(-.901+.096*v,-.759+.162*v,u)-.012*sin(pi*v)
                z=.324+.296*v-.056*u+.026*u*v
            elif car==1:
                y=mix(-.972+.058*v,-.569-.024*v,u)-.032*sin(pi*v)
                z=.298+.395*v+.101*u+.013*sin(pi*u)
            else:
                y=mix(-.873+.075*v,-.664+.018*v,u)
                z=.341+.29*v
            return onSide(s,y,z,d)
        U=seq(0,1,8);V=seq(0,1,12)
        grid('16 · Side duct  /  shadow',U,V,lambda u,v:recess(u,v,.004),DARK,rev=s<0)
        border=[(u,0) for u in U[:-1]]+[(1,v) for v in V[:-1]]
        border+=[(u,1) for u in U[:0:-1]]+[(0,v) for v in V[:0:-1]]
        grid('16 · Side duct  /  reveal',border,[(-.095,0),(-.035,.007),(.015,.009),(.054,.005)],
             lambda uv,p:recess(mix(uv[0],.5,p[0]),mix(uv[1],.5,.57*p[0]),p[1]),PAINT,rev=s<0,closedU=True)
        grid('16 · Side duct  /  rolled lip',[-.118,-.043,.063,.17,.22],V,
             lambda u,v:recess(u,v,mix(.003,.022,sin((u+.118)/.338*pi)*sin(v*pi)**.38)),PAINT,rev=s<0)
        if car!=2:
            rim=.163 if car==0 else .222
            honeycomb('16 · Side duct  /  intake screen',6 if not car else 8,10 if not car else 9,
                      lambda u,v:recess(mix(rim,.907,u),.062+.872*v,.0064),ACCENT,s<0)
            for k in ([.36] if not car else [.35,.58]):
                lamina=[(-.049,.007),(-.029,.017),(-.008,.02),(.031,.017),(.054,.008)]
                grid('16 · Side duct  /  vane',lamina,seq(.019,.982,12),
                     lambda p,v:recess(k+p[0]+.131*v,v,p[1]),ALLOY,rev=s<0)
                grid('16 · Side duct  /  leading edge',[-.02,-.005],seq(.042,.969,11),
                     lambda u,v:recess(k+u+.131*v,v,.0203),STEEL,rev=s<0)
        else:
            for v in seq(.091,.904,8):
                def louvre(u,p):
                    rise=smooth(.178,.341,u)*smooth(.981,.798,u)
                    return recess(u,v+p[0],.0032+rise*p[1])
                grid('16 · Side duct  /  louvres',seq(.178,.981,9),
                     [(-.021,.006),(-.012,.013),(.01,.014),(.024,.005)],louvre,ALLOY,rev=s<0)
    if not lod:
        # Fill cap sits clear of the arch, on the passenger fender.
        y=(.831,-.978,.696)[car]
        z=(.651,.719,.638)[car]
        tube('15 · Fuel cap seal',[onSide(1,y+.061*cos(a),z+.056*sin(a),.002) for a in seq(0,tau,36)[:-1]],.00225,DARK,5,True)
        if car==2:
            tap=onSide(1,y+.042,z,.004)
            lathe('15 · Fuel lock',tap,'x',[(-.008,.009),(.002,.009),(.004,.006),(.004,.001)],STEEL,10)
            block('15 · Fuel lock  /  key',(tap[0]+.0045,tap[1],tap[2]),(.002,.002,.009),DARK)


def noseDetails():
    n=N(42,14)
    def intake(u,v,d=0):
        a=abs(u)
        x=(.44-.086*v-.015*(2*v-1)**6)*u
        z=.193+.199*v+.015*a*a+.023*a**10*(1-2*v)
        return onEnd(1,x,z,d)
    def well(label,fn,lo,hi,reverse):
        U=seq(lo,hi,N(20 if lo<0 else 9,7));V=seq(0,1,N(7,3))
        grid(label+'  /  aperture',U,V,lambda u,v:fn(u,v,.009 if not lod else .018),DARK,rev=reverse)
        if lod:return
        border=[(x,0) for x in U[:-1]]+[(hi,y) for y in V[:-1]]
        border+=[(x,1) for x in U[:0:-1]]+[(lo,y) for y in V[:0:-1]]
        grid(label+'  /  surround',border,
             [(-.037,.003),(-.012,.013),(.016,.017),(.03,.015),(.04,.007)],
             lambda uv,p:fn(mix(uv[0],(lo+hi)*.5,p[0]),mix(uv[1],.5,p[0]*2),p[1]),PIANO,
             rev=reverse,closedU=True)
    well('40 · Centre intake',intake,-1,1,True)
    if lod:
        for i in (.254,.475,.705):
            grid('40 · Intake  /  slats',seq(-.934,.934,8),[-.037,.037],lambda u,v:intake(u,i+v,.027),ALLOY,rev=True)
    if not lod:
        honeycomb('40 · Centre intake  /  mesh',22,5,
                  lambda u,v:intake(1.813*(u-.5),.062+.88*v,.012),ACCENT,True)
        for i in (.177,.38,.58,.784):
            grid('40 · Centre intake  /  guide vanes',seq(-.953,.953,23),[(-.043,.011),(-.014,.018),(.021,.017),(.034,.009)],
                 lambda u,p:intake(u,i+p[0],p[1]),ALLOY,rev=True)
        for t in (-.77,-.386,.386,.77):
            grid('40 · Centre intake  /  uprights',[(-.012,.012),(-.007,.019),(.007,.019),(.012,.012)],seq(.025,.979,7),
                 lambda p,v:intake(t+p[0]-.022*sign(t)*v,v,p[1]),PIANO,rev=True)
    for s in (-1,1):
        def brakeDuct(u,v,d=0):
            x=mix(.481-.072*v,.708+.049*v,u)
            x+=.023*(1-2*u)*abs(2*v-1)**7
            z=.198+.233*v+.031*u+.017*abs(2*u-1)**8*(1-2*v)
            return onEnd(1,s*x,z,d)
        well('41 · Brake duct',brakeDuct,0,1,s>0)
        if lod:
            grid('41 · Brake duct  /  knife',seq(.055,.939,5),[-1.,1.],lambda u,t:brakeDuct(u,.807+t*.04,.025),WHITE,rev=s>0)
            for t in (.242,.493):
                grid('41 · Brake duct  /  slat',seq(.055,.94,5),[-.047,.047],lambda u,v:brakeDuct(u,t+v,.026),ALLOY,rev=s>0)
            continue
        honeycomb('41 · Brake duct  /  mesh',7,5,
                  lambda u,v:brakeDuct(.049+.901*u,.065+.703*v,.012),ACCENT,s>0)
        for t in (.212,.39,.57):
            grid('41 · Brake duct  /  vane',seq(.035,.945,11),
                 [(-.037,.009),(-.029,.021),(.015,.021),(.043,.011)],
                 lambda u,q:brakeDuct(u,t+q[0],q[1]),ALLOY,rev=s>0)
        grid('41 · Brake duct  /  running lamp surround',seq(.051,.951,11),[(-.073,.011),(-.039,.019),(.054,.021),(.07,.013)],
             lambda u,q:brakeDuct(u,.807+q[0],q[1]),SILVER,rev=s>0)
        grid('41 · Brake duct  /  knife',seq(.068,.935,11),[-1.,1.],
             lambda u,v:brakeDuct(u,.819+.024*v,.022),WHITE,rev=s>0)
    def splitter(u,p):
        x=u*(.867+.021*u**8)
        y=nose-(.028+.205*u*u+.177*u**8+.098*u**16)+p[0]
        z=.115+.023*u*u+p[1]
        return x,y,z
    section=[(-.153,.014),(-.055,.0),(.016,0),(.03,.011),(.033,.023),(.027,.031),(-.008,.044),(-.018,.059),(-.126,.067)]
    grid('42 · Splitter',seq(-1,1,n),section if not lod else [section[0],section[2],section[4],section[-1]],splitter,CARBON,rev=True)
    if not lod:
        grid('42 · Splitter  /  scuff edge',seq(-1,1,n),[(.034,.017),(.035,.023)],splitter,ALLOY,rev=True)
        for s in (-1,1):
            # Flush enamel marker just ahead of the front wheel.
            def sideLamp(t,v,d):
                y=1.761+.076*t
                z=.522+.0115*v-.196*(y-1.761)
                return onSide(s,y,z,d)
            edge=rect(0.,0.,2.,2.,.26,3)
            grid('42 · Fender marker  /  weather seal',edge,
                 [(1.076,.0008),(1.028,.0022),(.975,.0034),(.85,.0028)],
                 lambda p,q:sideLamp(p[0]*q[0],p[1]*q[0],q[1]),PIANO,closedU=True,rev=s<0)
            turned('42 · Fender marker  /  amber lens',edge,
                   [(.951,.0026),(.917,.004),(.853,.0043),(0.,.005)],
                   lambda p,q:sideLamp(p[0]*q[0],p[1]*q[0],q[1]),GOLD,rev=s<0)
            for u in seq(-.741,.741,9):
                grid('42 · Fender marker  /  prism',[-.012,.011],[-.673,.687],
                     lambda a,v:sideLamp(u+a+.031*v,v,.0052),STEEL,rev=s<0)


def bonnet():
    if lod:return
    keys=[(.528,.866),(.526,1.033),(.483,1.345),(.45,1.74),(.417,1.954),(.38,2.079),(.336,2.112),(.202,2.145),(0,2.16)]
    outline=[againstSkin(onTop(s*x,y),.0012) for s in (-1,1) for x,y in curvepoints(keys,6)[::(-s)]]
    tube('43 · Bonnet  /  shut line',outline[:len(outline)//2]+outline[len(outline)//2+1:],.003,DARK,5)
    # A rigid enamel insert sits on its own tangent plane, preserving the
    # outline of the V even across the crown of the aluminium bonnet.
    def centre(t):
        return Vector(againstSkin(onTop(0.,2.037-t)))
    origin=centre(0)
    lateral=Vector((-1,0,0))
    longitudinal=(centre(.033)-centre(-.033)).normalized()
    normal=lateral.cross(longitudinal).normalized()
    def crest(x,y,d):
        return tuple(origin+lateral*x+longitudinal*y+normal*d)
    contour=curvepoints([(-.042,.036),(-.038,.047),(0,.049),(.038,.047),(.042,.036),
                         (.036,-.006),(.019,-.034),(0,-.045),(-.019,-.034),(-.036,-.006)],3,True)
    def frame(p,q):
        return crest(p[0]*q[0],p[1]*q[0],q[1])
    grid('43 · Crest  /  mounting gasket',contour,[(1.073,-.003),(1.041,.0015),(.943,.0028)],
         frame,PIANO,closedU=True,rev=True)
    grid('43 · Crest  /  silver edge',contour,[(1.017,.0018),(.988,.005),(.933,.0058),(.885,.004)],
         frame,SILVER,closedU=True,rev=True)
    turned('43 · Crest  /  enamel',contour,[(.908,.0042),(.796,.0055),(0.,.0067)],
           frame,PIANO,rev=True)
    legend('43 · Crest  /  monogram','T',lambda x,y,d:crest(x,y,.0091+d),
           0,.001,.04,.046,.048,.009,IVORY,raised=True)
    for i,finish in enumerate((STEEL,IVORY,RED)):
        grid('43 · Crest  /  band',[-.0093,.0093],[-.002,.002],
             lambda x,y:crest(x+.0193*(i-1),.033+y,.0069),finish)


def lampCartridge(label,s,centre,r,n,classic=False):
    """A forward-aimed optical stack, independent of the slope of its tray.

    Dimensions are multiples of the mounting radius. The skirt is cut into
    the underlying pressing along a backwards, downward ray. A 1982 cassette
    instead bolts directly onto its inclined pop-up mask.
    """
    toe,tilt=(.079,.21) if classic else (.075,.285)
    lens=Vector((s*toe,1.,tilt)).normalized()
    right=Vector((s,-toe,0.)).normalized()
    up=right.cross(lens)*s
    q=Vector(centre)+Vector((0,.026,0) if classic else (0,1.038*r,.205*r))
    A=seq(0,tau,N(n,10 if classic else 12))[:-1]
    def seat(a,k,d):
        return q+r*((cos(a)*right+sin(a)*up)*k+d*lens)
    skirt={}
    for a in A:
        start=seat(a,1.,0.)
        if classic:
            skirt[a]=start-lens*.0263
        else:
            ray=Vector((0,-.835,-1.)).normalized()
            point=coachSurface.ray_cast(start+ray*.0001,ray,.22)[0]
            skirt[a]=point+ray*.005 if point is not None else start+ray*.049
    def turn(a,p):
        return skirt[a] if p is None else seat(a,*p)
    def ring(name,profile,mat,points=A,fn=turn,smooth=True):
        return grid(label+'  /  '+name,points,profile,fn,mat,rev=s>0,closedU=True,smooth=smooth)
    if lod:
        ring('cup',[None,(1.,0.),(.826,.067)],PIANO)
        ring('polished surround',[(.826,.067),(.659,-.014)],SILVER)
        ring('lens',[(.659,-.014),(.521,.091),(.253,.19)],GLASS)
        turned(label+'  /  bulb',A,[(.253,.19),(0.,.216)],turn,WHITE,rev=s>0)
        return
    ring('weather boot',[None,(1.,-.094),(.994,.008),(.942,.052),(.902,.05)],PIANO)
    ring('rolled bezel',[(.963,.034),(.93,.083),(.884,.091),(.846,.065),(.834,.014)],
         CHROME if classic else SILVER)
    ring('shadow line',[(.856,.026),(.823,.073),(.794,.072),(.775,.047)],DARK)
    # Opposing scallops cast alternating narrow and broad reflections.
    # Split the normals at each facet rather than smoothing out the ridges.
    def flute(a,p):
        k,d=p
        return seat(a,k,d+.032*(1-cos(a*(n//2))))
    ring('parabolic facets',[(.813,.052),(.728,-.042),(.631,-.108),(.542,-.128)],
         CHROME,A,flute,False)
    ring('snoot',[(.576,-.116),(.563,.05),(.527,.077),(.481,.055)],ALLOY)
    ring('iris',[(.543,.064),(.52,.087),(.495,.086),(.471,.061)],SILVER)
    ring('collimating lens',[(.488,.068),(.429,.115),(.351,.155),(.233,.19),(.151,.201)],GLASS)
    turned(label+'  /  filament image',A,[(.151,.201),(.111,.209),(0.,.215)],turn,WHITE,rev=s>0)
    # Lower cutoff and the alternating, ground-out castellations in the
    # reflector. The back row breaks up the direct view into the housing.
    grid(label+'  /  dipped arc',seq(-2.51,-.61,12),[(.453,.108),(.426,.125)],turn,
         IVORY if classic else WHITE,rev=s>0)
    teeth=[];faces=[]
    for a in seq(0,tau,n//2)[:-1]:
        t=tau/n
        first=len(teeth)
        teeth.extend([seat(a+x*t,h,d) for x,h,d in
                      ((-.19,.944,.084),(.19,.944,.084),(.153,.882,.099),(-.153,.882,.099))])
        faces.append(tuple(range(first,first+4))[::-s])
    mesh(label+'  /  retaining teeth',teeth,faces,STEEL,False)


def corsaOptics():
    for s in (-1,1):
        def optics(u,v,d=0,lift=1.):
            x=.675+.135*u-.026*v
            y=1.938+.222*v-.018*u
            X,Y,Z=onTop(x*s,y)
            d+=lift*(.017-.013*v)
            return X,Y+.42*d,Z+d
        def radial(a,k):
            r,d=k[:2]
            return optics(superp(cos(a),.92)*r,superp(sin(a),.884)*r,d,*k[2:])
        U=seq(0,tau,N(46,16))[:-1]
        def ring(name,profile,mat):
            grid('44 · Headlamp  /  '+name,U,profile,radial,mat,rev=s<0,closedU=True)
        if lod:
            turned('44 · Headlamp',U,[(1.05,-.012,0.),(1.,.009),(.46,.018),(0.,.022)],radial,PIANO,rev=s<0)
        else:
            ring('painted socket',[(1.22,-.012,0.),(1.141,-.002,.13),(1.095,.001,.44),
                                    (1.054,.003,.87),(1.025,.004,1.),(.992,.002)],PAINT)
            ring('seal',[(1.039,.001),(1.026,.006),(1.005,.009),(.97,.008)],DARK)
            ring('trim',[(.99,.007),(.977,.01),(.952,.011),(.938,.009)],ALLOY)
            turned('44 · Headlamp  /  inner reflector',U,
                   [(.957,.009),(.887,.013),(.767,.014),(.51,.016),(.119,.017),(0.,.017)],radial,PIANO,rev=s<0)
            ring('cast lens edge',[(.943,.012),(.923,.014),(.905,.012)],CHROME)
            ring('inner shadow line',[(.683,.017),(.652,.023),(.612,.017)],ALLOY)
        # One cut C-shaped light pipe with three separate illuminated
        # sections. The two silver edges never share the emission finish.
        for start,end in ((-1.159,.563),(.647,1.43),(1.625,2.52)):
            arc=seq(start,end,round((end-start)*N(15,4)))
            if not lod:
                grid('44 · Headlamp  /  light guide',arc,
                     [(.904,.014),(.879,.023),(.717,.023),(.69,.016)],radial,ALLOY,rev=s<0)
                grid('44 · Headlamp  /  metallised edge',arc,[(.879,.0235),(.856,.0242)],radial,CHROME,rev=s<0)
                grid('44 · Headlamp  /  diffuser',arc,[(.766,.024),(.717,.0237)],radial,SILVER,rev=s<0)
            grid('44 · Headlamp  /  daylight blade',arc,
                 [(.845,.024),(.822,.026),(.785,.026),(.764,.024)] if not lod else [(.866,.027),(.759,.027)],
                 radial,WHITE,rev=s<0)
        lampCartridge('44 · Ellipsoid',s,optics(-.111,.153,.016),.056,32)
        # A high-beam matrix follows the shoulder above the main lens.
        for i in (-2,-1,0,1,2):
            def matrix(u,v,d):
                x=i*.174
                y=-.574+.016*i+.014*i*i
                return optics(x+u-.026*v,y+v,d)
            if lod:
                grid('44 · Headlamp  /  matrix chip',[-.055,.052],[-.079,.024],
                     lambda u,v:matrix(u,v,.029),WHITE,rev=s<0)
                continue
            def insert(p,r):
                x,y=p
                return matrix(x*r[0],y*r[0]-.028,r[1])
            square=rect(0,0,.151,.208,.032,2)
            grid('44 · Matrix  /  mask',square,[(1.,.014),(.95,.025),(.79,.026)],
                 insert,ALLOY,rev=s<0,closedU=True)
            grid('44 · Matrix  /  light well',square,[(.807,.026),(.625,.023),(.451,.021)],
                 insert,CHROME,rev=s<0,closedU=True,smooth=False)
            turned('44 · Matrix  /  diode',square,[(.496,.022),(.374,.025),(0.,.026)],insert,
                   WHITE,rev=s<0)
        if lod:continue
        arc=seq(2.831,3.717,12)
        grid('44 · Headlamp  /  cornering reflector',arc,[(.843,.016),(.802,.021),(.68,.021),(.63,.017)],radial,STEEL,rev=s<0)
        for t in (2.976,3.213,3.455):
            grid('44 · Headlamp  /  cornering chip',seq(t-.061,t+.061,3),[(.787,.022),(.689,.022)],radial,IVORY,rev=s<0)
        for t in seq(1.74,2.438,6):
            grid('44 · Headlamp  /  moulded prisms',[t-.017,t+.011],[(.76,.0248),(.721,.0242)],radial,STEEL,rev=s<0)


def bumperReturns():
    """Bridge the diffuser to the wheel opening, wrapping both shoulders."""
    e=tail
    depth=axles[0]-wr-.059
    U=seq(-1.,0.,N(11,3))[:-1]+seq(0.,1.,N(15,4))
    profile=[(.0,-.013),(.068,.005),(.215,.011),(.286,.013),(.443,.01),(.782,.007),(1.,-.01)]
    for s in (-1,1):
        def spats(t,pt):
            v,d=pt
            z0=mix(.101,.133,smooth(-.86,.884,t))
            z1=mix(.246,.173,smooth(-.63,.93,t))+.015*sin(pi*clamp(t))
            z=mix(z0,z1,v)
            y=mix(tail,depth,max(t,0.))
            q=mix(.751,1,min(t,0)+1.)
            x0=sideX(y,max(z,base(y)))
            x,dy,_=project(s*x0*q,y,max(z,base(y)))
            return x+s*d*smooth(-.85,.055,t),dy-d*smooth(.135,-.61,t),z
        grid('26 · Diffuser  /  return',U,profile if not lod else [profile[0],profile[3],profile[-1]],spats,CARBON,rev=s<0)
        if lod:continue
        grid('26 · Diffuser  /  return lip',U,[(.17,.012),(.243,.014),(.302,.014)],spats,ALLOY,rev=s<0)
        # Recessed parking sensors and the quarter-panel join.
        if car==1:
            endX=sideX(tail,.669)
            edge=[againstSkin(onEnd(-1,s*x,.669+.029*smooth(endX,.873,x)),.0014,(0,-1,0))
                  for x in seq(.859,endX,13)[:-1]]
            for t in seq(0,1,16):
                edge.append(onSide(s,mix(tail,axles[0]-.328,t),mix(.669,.586,t**1.4),.0014))
            tube('26 · Bumper  /  moulding line',edge,.0027,DARK,5)
            continue
        for x,z in ((.398,.431),(.729,.513)):
            def sensor(a,p):
                r,d=p
                return againstSkin(onEnd(-1,s*(x+r*cos(a)),z+r*sin(a)),d,(0,-1,0))
            grid('26 · Park sensor  /  seal',seq(0,tau,13)[:-1],[(.011,.002),(.008,.0025)],sensor,DARK,rev=s<0,closedU=True)
            turned('26 · Park sensor  /  face',seq(0,tau,13)[:-1],[(.008,.0025),(0.,.003)],sensor,PAINT,rev=s<0)
        endX=sideX(tail,.678)
        gap=[againstSkin(onEnd(-1,s*x,.678+.008*smooth(endX,.808,x)),.0014,(0,-1,0))
             for x in seq(.792,endX,11)[:-1]]
        for t in seq(0,1,24):
            y=mix(tail,axles[0]-.328,t)
            z=mix(.678,.543,t**1.5)
            gap.append(onSide(s,y,z,.0011))
        tube('26 · Bumper  /  parting line',gap,.0026,DARK,5)


def rectangularBorder(U,V):
    return ([(u,V[0]) for u in U[:-1]]+[(U[-1],v) for v in V[:-1]]
            +[(u,V[-1]) for u in U[:0:-1]]+[(U[0],v) for v in V[:0:-1]])


def band(name,path,fn,profile,mat,rev=False):
    """Sweep a stepped ribbon profile around a planar centre line."""
    pts=[Vector(p) for p in path]
    span=[]
    for i,p in enumerate(pts):
        tangent=(pts[min(len(pts)-1,i+1)]-pts[max(i-1,0)]).normalized()
        span.append((p,Vector((-tangent.y,tangent.x))))
    return grid(name,span,profile,lambda q,t:fn(*(q[0]+q[1]*t[0]),t[1]),mat,rev=rev)


def honeycomb(name,cols,rows,fn,mat,rev=False):
    """Open punched sheet, with alternating stagger and actual gaps between ribs."""
    if lod:return
    verts=[];faces=[]
    for j in range(rows):
        for i in range(cols-(j%2)):
            x,y=i+.5+.5*(j%2),j+.5
            first=len(verts)
            for k in range(6):
                a=(k+.5)*pi/3
                for factor in (1.,.832):
                    verts.append(fn((x+.578*factor*cos(a))/cols,(y+.654*factor*sin(a))/rows))
            for k in range(6):
                a=first+k*2
                b=first+((k+1)%6)*2
                faces.append((a,b,b+1,a+1)[::(-1 if rev else 1)])
    return mesh(name,verts,faces,mat,False)


def falcoTail():
    def ribbon(x,z,d=0):
        return onEnd(-1,x,z+lightRise(x),d)
    U=seq(-1.,1.,N(62,17))
    def carrier(u,v,d=0):
        p=abs(u)
        x=.936*u*(1-.017*(2*v-1)**8)
        return ribbon(x,mix(.617+.032*p**6,.77-.01*p**10,v),d)
    grid('51 · Garud  /  light bridge',U,[0.,.09,.22,.46,.74,.92,1.] if not lod else [0.,.26,.81,1.],
         lambda u,v:carrier(u,v,.013+.012*(1-v*v) if not lod else .029),PIANO)
    if not lod:
        def returnFace(uv,t):
            u,v=uv
            lip=carrier(u,v,.013+.012*(1-v*v))
            back=carrier(u,v,-.014)
            return tuple(mix(Vector(lip),Vector(back),t))
        border=rectangularBorder(U,[0.,.09,.22,.46,.74,.92,1.])
        grid('51 · Garud  /  carrier return',border,[0.,1.],returnFace,PIANO,closedU=True,rev=True)
        grid('51 · Garud  /  bridge edging',U,[0.,.032],lambda u,v:carrier(u,v,.027),ALLOY)
        grid('51 · Garud  /  upper seal',U,[.984,1.],lambda u,v:carrier(u,v,.016),DARK)
    for s in (-1,1):
        def lamp(x,z,d):
            return ribbon(x*s,z,d)
        keys=[(.286,.719),(.326,.684),(.348,.677),(.518,.682),(.712,.699),(.817,.713),(.844,.719),(.895,.742)]
        p=curvepoints(keys,4 if not lod else 1)
        if not lod:
            band('51 · Garud  /  blade surround',p,lamp,
                 [(-.024,.019),(-.021,.031),(-.018,.034),(.016,.034),(.021,.029),(.022,.019)],RUBY,s<0)
            band('51 · Garud  /  lower prism',p,lamp,[(-.022,.032),(-.019,.034),(-.01,.035)],RUBY,s<0)
        band('51 · Garud  /  light blade',p,lamp,[(-.008,.04),(.008,.04)] if not lod else [(-.011,.051),(.011,.051)],LED,s<0)
        if lod:
            band('51 · Garud  /  lower stop blade',p[1:-1],lamp,[(-.023,.051),(-.014,.051)],STOP,s<0)
            continue
        band('51 · Garud  /  lower stop blade',p[1:-1],lamp,[(-.0195,.036),(-.012,.036)],STOP,s<0)
        for i in range(9):
            x=.448+.042*i
            def reflector(t,k):
                xx=x+.023*t+.021*k
                return lamp(xx,.706+.085*(xx-.498)+k*.021,.032)
            grid('51 · Garud  /  tail prism',[0.,1.],[0.,1.],reflector,RUBY,rev=s<0)
        reverse=curvepoints([(.63,.644),(.694,.65),(.747,.655),(.819,.672)],4)
        band('51 · Garud  /  reverse bezel',reverse,lamp,
             [(-.009,.028),(-.006,.032),(.006,.032),(.009,.028)],ALLOY,s<0)
        band('51 · Garud  /  reverse lamp',reverse[1:-1],lamp,[(-.004,.034),(.003,.037)],WHITE,s<0)
        for x,z in reverse[2:-2:2]:
            grid('51 · Garud  /  prism break',[-.001,.001],[-.004,.003],
                 lambda u,v:lamp(x+u-.34*v,z+v,.0374),STEEL,rev=s<0)
    legend('52 · Garud  /  rear casting','VERONA',lambda x,z,d:ribbon(x,z,.034+d),0,.687,.025,.041,.087,.0056,IVORY,raised=not lod)
    if lod:
        legend('52 · Garud  /  type','FALCO',lambda x,z,d:onEnd(-1,x,z,.015),-.045,.549,.03,.042,.054,.006,IVORY,.39)
        legend('52 · Garud  /  R','R',lambda x,z,d:onEnd(-1,x,z,.015),.139,.551,.039,.055,.06,.008,RED,.44)
    if not lod:
        legend('52 · Garud  /  type','FALCO',lambda x,z,d:onEnd(-1,x,z,.007+d),-.045,.549,.03,.042,.054,.006,IVORY,.39,True)
        legend('52 · Garud  /  badge backing','R',lambda x,z,d:onEnd(-1,x,z,.006+d),.137,.549,.039,.055,.06,.012,PIANO,.44,True)
        legend('52 · Garud  /  R','R',lambda x,z,d:onEnd(-1,x,z,.009+d),.139,.551,.039,.055,.06,.0075,RED,.44,True)
        # Reverse camera and integrated plate lamps on a cast black bridge.
        grid('52 · Garud  /  cove',seq(-.298,.298,16),[.323,.492],lambda x,z:onEnd(-1,x,z,.007),PIANO)
        for s in (-1,1):
            def plateLamp(x,z,d):
                return onEnd(-1,s*.156+x,z,.017+d)
            plate('52 · Garud  /  plate lamp',rect(0,.499,.076,.022,.006,2),plateLamp,PIANO,.017,.0)
            grid('52 · Garud  /  plate lamp lens',[-.026,.026],[.494,.497],
                 lambda x,z:plateLamp(x,z,.001),IVORY)


def falcoExits():
    # Brake-heat vents sit beside high-mounted titanium exhaust outlets.
    for s in (-1,1):
        def point(u,v,d):
            pinch=.035*min(1,abs(2*v-1))**6
            x=mix(.682-.371*v,.818+.042*v,mix(pinch,1-pinch,u))
            z=mix(.247+.041*u,.583-.014*u,v)
            return onEnd(-1,s*x,z,d)
        U=seq(0,1,N(16,6));V=seq(0,1,N(10,4))
        grid('53 · Garud  /  brake heat outlet',U,V,lambda u,v:point(u,v,.012 if not lod else .025),DARK,rev=s<0)
        if lod:
            grid('53 · Garud  /  marker',[.548,.904],[.816,.871],
                 lambda u,v:point(u,v,.036),RUBY,rev=s<0)
            for k in (.589,.737):
                grid('53 · Garud  /  knife',[-.028,.027],seq(.039,.766,3),
                     lambda x,v:point(k+x-.045*v,v,.039),ALLOY,rev=s<0)
        if not lod:
            grid('53 · Garud  /  outlet surround',rectangularBorder(U,V),
                 [(-.048,-.001),(-.022,.013),(.015,.024),(.062,.025),(.074,.012)],
                 lambda uv,p:point(mix(uv[0],.5,p[0]*.71),mix(uv[1],.5,p[0]),p[1]),CARBON,rev=s<0,closedU=True)
            honeycomb('53 · Garud  /  punched screen',16,9,lambda u,v:point(.072+.848*u,.066+.84*v,.0155),ACCENT,s<0)
            grid('53 · Garud  /  return reflector',seq(.548,.901,13),[-1.,1.],
                 lambda u,v:point(u,.834+.024*v,.021),RUBY,rev=s<0)
            # Polished near-vertical inner knives stand off from the perforations.
            for k in (.589,.737):
                grid('53 · Garud  /  outlet knife',[-.023,.008,.024],seq(.039,.766,10),
                     lambda x,v:point(k+x-.045*v,v,.031 if x>.001 else .018),CARBON,rev=s<0)
        cx=.484*s
        o=(cx,tail-.004,.474)
        if not lod:
            lathe('54 · Garud  /  pipe flange',o,'y',[(-.068,.1),(-.033,.099),(-.017,.087),(-.013,.071),(-.039,.068)],CARBON,46)
            lathe('54 · Garud  /  heat sleeve',o,'y',[(-.025,.094),(-.021,.094),(-.018,.091),(-.016,.087)],ALLOY,44)
            lathe('54 · Garud  /  anti-chafe ring',o,'y',[(-.017,.086),(-.012,.084),(-.012,.08),(-.016,.079)],STEEL,44)
            for a in seq(0,tau,8)[:-1]:
                key=(cx+.082*cos(a),tail+.008,.474+.082*sin(a))
                lathe('54 · Garud  /  heat flange stud',key,'y',[(0.,.0038),(.0027,.0038),(.003,.0002)],SILVER,6)
            lathe('54 · Garud  /  heat shield',o,'y',[(-.042,.078),(-.004,.076),(.001,.074),(.003,.071),(.0,.067),(-.013,.066)],STEEL,52)
            lathe('54 · Garud  /  burnished lip',o,'y',[(0,.073),(.004,.072),(.004,.069),(.0,.067)],SILVER,52)
            lathe('54 · Garud  /  inner baffle',o,'y',[(-.015,.061),(-.007,.058),(-.006,.055),(-.015,.054)],ALLOY,36)
            lathe('54 · Garud  /  inner bore',o,'y',[(-.003,.067),(-.016,.063),(-.017,.001)],DARK,40)
        else:
            lathe('54 · Garud  /  titanium tip',o,'y',[(-.061,.088),(0,.075),(0,.062)],SILVER,14)
            lathe('54 · Garud  /  bore',o,'y',[(-.001,.062),(-.005,.001)],DARK,14)

    def aero(u,v,d=0):
        a=abs(u)
        x=.893*u*(1-.046*abs(2*v-1)**5)
        z0=.084+.08*a*a+.044*a**6
        z1=.304+.056*a*a+.126*exp(-((a-.512)/.168)**2)
        z=mix(z0,z1,v)
        X,y,_=onEnd(-1,x,max(z,.216),d)
        return X,y-.016-.032*sin(pi*v)+.002*a,z
    U=seq(-1,1,N(51,16))
    grid('55 · Garud  /  venturi plane',U,seq(0,1,N(9,4)),aero,CARBON)
    if lod:
        for s in (-1,1):
            for t in (.144,.341,.58,.762):
                grid('55 · Garud  /  splitter',[-.014,.014],seq(.0,.866,3),lambda a,v:aero(s*(t+a),v,.03),ALLOY,rev=s<0)
        block('55 · Garud  /  rain light',(0,tail+.046,.194),(.117,.012,.046),STOP)
        return
    grid('55 · Garud  /  venturi lip',U,[(0.,.003),(.043,.008),(.076,.005)],
         lambda u,p:aero(u,*p),ALLOY)
    for s in (-1,1):
        def tunnel(u,v,d=0):
            return aero(s*mix(.142+.035*v,.72-.118*v,u),mix(.103,.75,v),d)
        grid('55 · Garud  /  venturi throat',seq(0,1,18),seq(0,1,5),lambda u,v:tunnel(u,v,.011),DARK,rev=s<0)
        for t in (.144,.341,.58,.762):
            def strake(a,v):
                p=t+.016*a
                X,Y,Z=aero(s*p,v,.018)
                return X,Y-.022*(1-v),Z-.012*(1-v)**3
            grid('55 · Garud  /  splitter',[-.47,-.35,.35,.47],seq(0,.91,12),strake,CARBON,rev=s<0)
            for k in (-.47,.47):
                grid('55 · Garud  /  return',[0.,1.],seq(0,.91,12),lambda t,v:tuple(Vector(strake(k,v))+Vector((0,.198*t,.062*t))),PIANO,rev=(k*s)<0)
    def rain(x,z,d=0):
        return x,tail+.048+.34*x*x-d,z
    plate('55 · Garud  /  rain lamp',rect(0,.194,.154,.073,.012,4),rain,PIANO,.062,.007)
    for j in range(3):
        for i in range(7):
            x=(i-3)*.016
            plate('55 · Garud  /  rain lamp cell',rect(x,.194+(j-1)*.015,.013,.012,.002,1),lambda x,z,d:rain(x,z,d+.004),STOP,.004,0)


def falcoAero():
    # The buttresses are hollow on the underside, leaving the trailing intake visible.
    for s in (-1,1):
        centre=[(-2.083,.698),(-1.798,.72),(-1.493,.684),(-1.081,.612),(-.662,.562),(-.44,.496),(-.335,.432)]
        height=[(-2.083,.91),(-1.88,.97),(-1.52,1.043),(-1.192,1.109),(-.868,1.176),(-.62,1.199),(-.526,1.2),(-.421,1.186),(-.335,1.148)]
        upperWidth=[(-2.083,.052),(-1.72,.126),(-1.424,.107),(-.895,.068),(-.585,.049),(-.335,.019)]
        def spar(y,p):
            x,h=p
            W=curve(y,upperWidth)
            H=curve(y,height)
            return s*(curve(y,centre)+W*x),y,H+.081*h
        section=[(-.83,-1.3),(-1.,-.53),(-.92,-.27),(-.72,-.092),(-.45,-.01),
                 (.27,0.),(.512,-.063),(.784,-.262),(.932,-.495),(.965,-.861),(.381,-1.016),(-.56,-1.212)]
        if lod:section=[section[i] for i in (0,2,4,6,9,10)]
        grid('56 · Garud  /  flying buttress',seq(-2.083,-.335,N(31,8)),section,spar,PAINT,rev=s>0,closedV=True)
        if lod:continue
        grid('56 · Garud  /  inner carbon blade',seq(-1.803,-.86,16),[(-1.02,-.6),(-1.046,-1.67),(-.868,-1.558)],spar,CARBON,rev=s<0)
        def duct(u,v,d=0):
            inner=.735-.052*v
            edge=.889-.052*v-.026*abs(2*v-1)**5
            x=mix(inner,edge,u)
            y=mix(-1.867+.047*u,-1.17-.066*u,v)
            return againstSkin(onTop(x*s,y),d)
        U=seq(0,1,7);V=seq(0,1,14)
        grid('56 · Garud  /  shoulder intake',U,V,lambda u,v:duct(u,v,.007),DARK,rev=s<0)
        grid('56 · Garud  /  shoulder lip',rectangularBorder(U,V),
             [(-.144,-.001),(-.087,.008),(-.016,.01),(.052,.006)],
             lambda uv,p:duct(mix(uv[0],.5,p[0]),mix(uv[1],.5,p[0]*.317),p[1]),CARBON,rev=s<0,closedU=True)
        for t in seq(.087,.923,6):
            grid('56 · Garud  /  shoulder louvre',U,[(-.054,.004),(-.034,.018),(.002,.021),(.047,.014)],
                 lambda u,q:duct(u,t+q[0],q[1]),ALLOY,rev=s<0)
            grid('56 · Garud  /  louvre edge',U,[-.031,-.023],lambda u,v:duct(u,t+v,.0198),STEEL,rev=s<0)
        gap=[onTop(s*x,y,.002) for x,y in curvepoints([(.635,-1.676),(.558,-1.843),(.544,-1.978),(.504,-2.083),(.337,-2.138),(0.,-2.154)],4)]
        tube('56 · Garud  /  engine lid gap',gap,.0026,DARK,5)

    def plenum(x,y,d=0):
        # The deck spans both the top of the engine bay and the foot of the canopy.
        z=topheight(y,x)
        if y>=-1.566:
            t=y
            for _ in range(3): t=y-curve(t,rake)*(x/curve(t,rails))**2
            z=max(z,roof(t,x/curve(t,rails))[2]+.006)
        return x,y,z+d
    def topPanel(u,v,d=0):
        return plenum(u*mix(.505,.409,v),mix(-2.001+.092*u*u,-.851-.047*u*u,v),d)
    U=seq(-1,1,N(23,8));V=seq(0,1,N(27,7))
    grid('57 · Garud  /  intake plenum',U,V,lambda u,v:topPanel(u,v,.007 if not lod else .02),PIANO)
    if not lod:
        grid('57 · Garud  /  flange',rectangularBorder(U,V),
             [(-.022,.0),(-.012,.013),(.003,.017),(.016,.01)],
             lambda uv,p:topPanel(uv[0]*(1-p[0]),mix(uv[1],.5,p[0]),p[1]),ALLOY,closedU=True)
    for s in (-1,1):
        def camBox(u,v,d=0):
            return plenum(s*mix(.17,.335,u),mix(-1.801,-1.11,v),d)
        if lod:
            grid('57 · Garud  /  cam cover',[0.,1.],seq(0,1,6),lambda u,v:camBox(u,v,.041),RED,rev=s<0)
            grid('57 · Garud  /  cam panel',[.23,.864],seq(0,1,6),lambda u,v:camBox(u,v,.061),CARBON,rev=s<0)
            grid('57 · Garud  /  bank return',seq(.055,.327,3),[.012,.086],
                 lambda x,h:plenum(s*x,-1.826,h),ALLOY,rev=s<0)
            for j in range(5):
                y=-1.717+j*.134
                grid('57 · Garud  /  runner',seq(0,1,3),[-.039,.039],
                     lambda u,h:plenum(s*(.055+.144*u),y+h,.047+.061*sin(pi*u*.895)),ALLOY,rev=s<0)
                grid('57 · Garud  /  coil',[.417,.698],[-.046,.044],lambda a,h:camBox(a,.132+j*.187+h,.073),RED,rev=s<0)
            if s==1:
                grid('57 · Garud  /  spine',[-.079,.079],seq(-1.9,-1.03,7),
                     lambda x,y:plenum(x,y,.084),CARBON)
            continue
        U=seq(0,1,8);V=seq(0,1,19)
        grid('57 · Garud  /  cam cover',U,V,lambda u,v:camBox(u,v,.045+.015*sin(pi*u)*sin(pi*v)),CARBON,rev=s<0)
        grid('57 · Garud  /  cam casing',rectangularBorder(U,V),[.007,.036,.045],
             lambda uv,d:camBox(*uv,d),RED,closedU=True,rev=s<0)
        for t in (.15,.852):
            grid('57 · Garud  /  machined fin',[t-.017,t+.017],V,
                 lambda u,v:camBox(u,v,.046+.015*sin(pi*u)*sin(pi*v)),SILVER,rev=s<0)
        for j in range(5):
            y=-1.717+j*.134
            def stack(t):
                return plenum(s*(.055+.144*t),y+.012*sin(pi*t),.042+.055*sin(pi*t*.895))
            line=[stack(t) for t in seq(0,1,11)]
            tube('57 · Garud  /  induction runner',line,.034,ALLOY,11)
            tube('57 · Garud  /  runner ring',line[2:4],.036,SILVER,11)
            tube('57 · Garud  /  runner collar',line[8:],.0375,RED,10)
            tube('57 · Garud  /  band clamp',[stack(.741),stack(.794)],.0381,STEEL,10)
            def coil(x,z,d=0):
                return plenum(s*(.268+x),y+z,.068+d)
            plate('57 · Garud  /  coil cover',rect(0,0,.056,.079,.011,2),coil,RED,.031,.0,rev=s<0)
            X,Y,Z=coil(0,0)
            lathe('57 · Garud  /  ignition cap',(X,Y,Z),'z',[(-.008,.012),(.007,.013),(.011,.008),(.011,.001)],PIANO,9)
            # Ignition leads tuck under the outboard harness.
            tube('57 · Garud  /  lead',[coil(x,h,d) for x,h,d in
                 ((0,0,.002),(.013,-.009,.013),(.042,-.043,.005),(.072,-.051,-.041))],.0053,DARK,5)
            for x in (.191,.313):
                X,Y,Z=plenum(s*x,y,.062)
                lathe('57 · Garud  /  cam bolt',(X,Y,Z),'z',[(-.012,.009),(.0,.009),(.002,.004),(.002,.001)],STEEL,6)
        for i in range(6):
            grid('57 · Garud  /  cooling gills',seq(0,1,4),[(-.036,.013),(-.026,.028),(.023,.026),(.031,.018)],
                 lambda u,q:plenum(s*(.353+u*.064),-1.806+i*.117+.033*u+q[0],q[1]),ALLOY,rev=s<0)
        tube('57 · Garud  /  wiring loom',[plenum(s*.339,y,.021) for y in seq(-1.765,-1.126,12)],.009,PIANO,7)
        # Each bank cools through a recessed grille below its last cam lobe.
        def breather(u,v,d=0):
            return plenum(s*(.125+.209*u),-1.955+.135*v+.013*u,.014+d)
        U=seq(0,1,6);V=seq(0,1,4)
        grid('57 · Garud  /  heat relief',U,V,breather,DARK,rev=s<0)
        grid('57 · Garud  /  relief flange',rectangularBorder(U,V),
             [(-.137,-.009),(-.084,.005),(-.001,.006),(.031,.001)],
             lambda uv,p:breather(mix(uv[0],.5,p[0]*.714),mix(uv[1],.5,p[0]),p[1]),CARBON,rev=s<0,closedU=True)
        honeycomb('57 · Garud  /  relief mesh',8,4,lambda u,v:breather(.028+.944*u,.04+.91*v,.003),ALLOY,s<0)
    if not lod:
        # Closed intake bridge, sloped end plate and cast engine badge.
        def crest(u,v,d=0):
            w=.082+.011*(1-v)**3
            depth=.011+.082*smooth(0,.117,v)-.025*smooth(.84,1.,v)
            return plenum(w*u,-1.972+.992*v,d+depth*(1-.65*u**6))
        U=seq(-1.,1.,13);V=[0.,.019,.046,.078,.099,.117]+seq(.142,1.,24)
        grid('57 · Garud  /  intake bridge',U,V,crest,CARBON)
        for s in (-1,1):
            grid('57 · Garud  /  bridge return',V,[-.032,.0],lambda v,d:crest(s,v,d),PIANO,rev=s<0)
            grid('57 · Garud  /  nickel strip',[-.027,.028],V,lambda u,v:crest(s*(.68+u),v,.0023),SILVER,rev=s<0)
        def number(x,z,d):
            return crest(x/.093,.061+.647*z,.0065+d)
        legend('57 · Garud  /  engine plaque','V10',number,0,0,.038,.031,.036,.0065,IVORY,raised=True)
        legend('57 · Garud  /  trade mark','VERONA',lambda x,y,d:crest(y/.082,.504-x,.005+d),
               0,0,.046,.041,.067,.007,SILVER,raised=True)
        for i in range(3):
            grid('57 · Garud  /  cover chevron',[-.532,0.,.532],[0.,.016],
                 lambda x,t:crest(x,.138+i*.043+.031*abs(x/.548)+t,.0033),RED if i==0 else ALLOY)
        # Twin diagonal braces attach to reinforced bosses under the side spars.
        for s in (-1,1):
            socket=plenum(s*.397,-1.862,.012)
            lathe('57 · Garud  /  brace socket',socket,'z',[(-.012,.047),(.005,.047),(.014,.042),(.019,.032),(.016,.0002)],ALLOY,14)
            lathe('57 · Garud  /  pivot',socket,'z',[(.012,.022),(.041,.019),(.048,.011),(.048,.001)],STEEL,8)
            path=[(.401,-1.866,.043),(.393,-1.844,.056),(.324,-1.704,.104),
                  (.252,-1.56,.141),(.167,-1.386,.154),(.095,-1.225,.149),
                  (.061,-1.147,.134),(.042,-1.105,.074)]
            points=[plenum(s*x,y,d) for x,y,d in curvepoints(path,3)]
            tube('57 · Garud  /  torsion brace',points,.014,ALLOY,8)
            tube('57 · Garud  /  lower brace collar',points[3:5],.017,STEEL,9)
            tube('57 · Garud  /  upper brace collar',points[-4:-2],.017,STEEL,9)
    for j in range(4):
        t=-1.199+j*.099
        grid('57 · Garud  /  rear quarter slat',seq(-.398,.398,N(17,5)),
             [(-.031,.076),(.046,.067)] if lod else [(-.037,.053),(-.024,.071),(.024,.068),(.038,.062)],
             lambda x,p:plenum(x,t+p[0]+x*x*.184,p[1]),CARBON)


def falcoBow():
    # The race car has an underslung splitter and two separate side pods.
    def mouth(u,v,d=0):
        x=u*mix(.421,.293,v)*(1-.052*(2*v-1)**8)
        z=.144+.196*v+.019*u*u+.021*u**10*(1-2*v)
        return onEnd(1,x,z,d)
    U=seq(-1,1,N(23,7));V=seq(0,1,N(7,3))
    grid('58 · Garud  /  intake',U,V,lambda u,v:mouth(u,v,.013 if not lod else .023),DARK,rev=True)
    if not lod:
        grid('58 · Garud  /  intake surround',rectangularBorder(U,V),
             [(-.047,.001),(-.019,.025),(.011,.029),(.043,.024),(.066,.012)],
             lambda uv,p:mouth(uv[0]*(1-p[0]),mix(uv[1],.5,p[0]*2),p[1]),CARBON,rev=True,closedU=True)
        honeycomb('58 · Garud  /  centre mesh',24,6,lambda u,v:mouth(.913*(2*u-1),.101+.782*v,.016),ACCENT,True)
    for s in (-1,1):
        def pod(u,v,d=0):
            x=mix(.452-.124*v,.622+.076*v,u)
            x+=.028*(1-2*u)*abs(2*v-1)**8
            z=.151+.216*v+.051*u+.012*abs(2*u-1)**8*(1-2*v)
            return onEnd(1,x*s,z,d)
        U=seq(0,1,N(13,5));V=seq(0,1,N(10,4))
        grid('58 · Garud  /  side pod',U,V,lambda u,v:pod(u,v,.015 if not lod else .027),DARK,rev=s>0)
        if not lod:
            grid('58 · Garud  /  side surround',rectangularBorder(U,V),
                 [(-.044,.003),(-.018,.021),(.013,.029),(.049,.021),(.052,.012)],
                 lambda uv,p:pod(mix(uv[0],.5,p[0]*1.3),mix(uv[1],.5,p[0]),p[1]),PIANO,rev=s>0,closedU=True)
            honeycomb('58 · Garud  /  side mesh',9,7,lambda u,v:pod(.093+.817*u,.073+.858*v,.017),ACCENT,s>0)
        grid('58 · Garud  /  turning vane',U,[-.052,.007,.036],
             lambda u,t:pod(u,.51-.215*u+t,.039+.011*(t>.0)),CARBON,rev=s>0)
        grid('58 · Garud  /  blade',U,[-1.,1.],lambda u,t:pod(.059+.882*u,.794+.086*u+.024*t,.041),WHITE,rev=s>0)
        if not lod:
            # At the outer corners a curved carbon blade turns the flow past each wheel.
            def diveplane(u,v):
                y=1.858+.271*u-.022*v
                z=.224+.086*u-.047*v
                return onSide(s,y,z,.013+.052*v*sin(pi*u))
            grid('58 · Garud  /  dive plane',seq(0,1,13),[0.,.079,.718,1.],diveplane,CARBON,rev=s>0)
            tube('58 · Garud  /  dive plane edge',[diveplane(u,1) for u in seq(0,1,13)],.005,ALLOY,5)
    def splitter(u,p):
        x=.899*u
        y=nose-.009-.046*u*u-.334*u**4-.137*u**12+p[0]
        z=.082+.031*u*u+p[1]
        return x,y,z
    section=[(-.193,.04),(-.057,.001),(.012,.002),(.024,.012),(.021,.022),(.006,.026),(-.091,.033),(-.136,.069),(-.18,.083)]
    grid('58 · Garud  /  front splitter',seq(-1,1,N(55,16)),section if not lod else [section[i] for i in (0,2,4,8)],
         splitter,CARBON,rev=True)
    if not lod:
        grid('58 · Garud  /  leading edge',seq(-1,1,55),[(.023,.013),(.024,.019)],splitter,RED,rev=True)
        for k in (-.81,-.514,.514,.81):
            stays=[splitter(k,(-.051-t*.147,.021+t*.12)) for t in (0.,.09,.92,1.)]
            tube('58 · Garud  /  splitter stay',stays,[.011,.0065,.0065,.01],STEEL,8)
            ellipsoid('58 · Garud  /  stay seat',stays[1],(.015,.018,.009),ALLOY,10,5)


def falcoOptics():
    for s in (-1,1):
        # The dark tray follows the fender. Its two barrels point along
        # the car, with the longer-range module at the inboard end.
        def headlight(u,v,d=0):
            q=.875-.743*abs(2*u-1)**4
            x=.483+.388*u+.048*v*q
            y=2.139-.431*u+.133*v*q
            X,Y,Z=onTop(x*s,y)
            return X,Y+.294*d,Z+d
        U=seq(0,1,N(28,9));V=seq(-1,1,N(8,3))
        grid('59 · Garud  /  optical tray',U,V,lambda u,v:headlight(u,v,.009 if not lod else .013),PIANO,rev=s<0)
        if not lod:
            def edge(uv,p):
                return headlight(mix(uv[0],.5,p[0]*.39),uv[1]*(1-p[0]),p[1])
            grid('59 · Garud  /  weatherstrip',rectangularBorder(U,V),
                 [(-.041,-.005),(-.029,.006),(-.013,.011),(.009,.012),(.053,.009)],
                 edge,DARK,rev=s<0,closedU=True)
            grid('59 · Garud  /  brushed mask',rectangularBorder(U,V),
                 [(-.008,.0119),(.009,.013),(.045,.012),(.066,.009)],edge,STEEL,rev=s<0,closedU=True)
        for u,r,j in ((.282,.042,28),(.515,.036,24)):
            lampCartridge('59 · Garud bi-LED',s,headlight(u,-.162,.011),r,j)
        # Three obliquely cut depth steps fill the cornering reflector.
        for j in range(3):
            mid=.687+.074*j
            def vane(t,p):
                h,d=p
                v=-.274+t*(.491-.066*j)
                return headlight(mid-.022*t+h,v,d)
            A=seq(-1,1,N(6,1))
            if not lod:
                grid('59 · Garud  /  cornering cup',A,
                     [(-.037,.007),(-.023,.024),(.01,.023),(.03,.009)],vane,ALLOY,rev=s>0)
                grid('59 · Garud  /  silvered carrier',A,[(-.021,.022),(-.016,.025),(.007,.0235)],
                     vane,CHROME,rev=s>0,smooth=False)
            grid('59 · Garud  /  light fin',A,[(-.003,.025),(.011,.026)],vane,WHITE,rev=s>0)
        def brow(u,p):
            t,d=p
            v=.609-.955*u**13
            w=(.671+.336*sin(pi*u))*(1-.281*u)
            return headlight(u,v+t*w,d)
        U=seq(.021,.978,N(34,11))
        if not lod:
            grid('59 · Garud  /  scythe socket',U,[(-.182,.009),(-.133,.018),(.123,.018),(.158,.009)],brow,ALLOY,rev=s<0)
            grid('59 · Garud  /  scythe diffuser',U,[(-.132,.018),(-.104,.021),(.094,.021),(.123,.018)],
                 brow,SILVER,rev=s<0)
        grid('59 · Garud  /  scythe light',U,
             [(-.081,.023),(-.057,.024),(.056,.024),(.077,.023)] if not lod else [(-.126,.022),(.11,.022)],
             brow,WHITE,rev=s<0)
        if lod:
            def well(a,b,d):
                return onTop(s*mix(.112+.075*b,.337+.082*b,a),mix(1.291+.033*a,1.794-.152*a,b),d)
            grid('59 · Garud  /  hood slot',seq(0,1,3),seq(0,1,4),
                 lambda u,v:well(u,v,.018),DARK,rev=s<0)
            for v in (.166,.37,.599,.823):
                grid('59 · Garud  /  guide vane',seq(0,1,3),[v-.047,v+.047],
                     lambda a,b:well(a,b,.029),ALLOY,rev=s<0)
            continue
        # Ground-in extraction cuts read as small light bands at close range.
        for u in seq(.077,.927,24):
            grid('59 · Garud  /  facets',[u-.0022,u+.0022],[(-.126,.0221),(-.079,.0237)],brow,CHROME,rev=s<0)
        grid('59 · Garud  /  return blade',seq(.61,.936,14),[-1.,1.],
             lambda u,t:headlight(u,-.891+.524*smooth(.832,.961,u)+t*.03,.016),SILVER,rev=s<0)
        grid('59 · Garud  /  outer indicator',seq(.85,.91,6),[-1.,1.],
             lambda u,t:headlight(u,-.432+.612*(u-.85)+.121*t,.018),GOLD,rev=s<0)


        def vent(u,v,d=0):
            x=mix(.112+.075*v,.337+.082*v,u)-.014*sin(pi*v)
            y=mix(1.291+.033*u,1.794-.152*u,v)
            return onTop(x*s,y,d)
        U=seq(0,1,9);V=seq(0,1,14)
        grid('59 · Garud  /  hood extractor',U,V,lambda u,v:vent(u,v,.006),DARK,rev=s<0)
        grid('59 · Garud  /  extractor flange',rectangularBorder(U,V),
             [(-.113,.001),(-.069,.013),(.0,.015),(.041,.006)],
             lambda uv,p:vent(mix(uv[0],.5,p[0]),mix(uv[1],.5,p[0]*.33),p[1]),CARBON,rev=s<0,closedU=True)
        for v in seq(.11,.874,5):
            grid('59 · Garud  /  guide vane',U,[(-.037,.007),(-.021,.028),(.024,.027),(.046,.015)],
                 lambda u,p:vent(u,v+p[0],p[1]),CARBON,rev=s<0)
            grid('59 · Garud  /  guide vane trim',U,[-.021,-.016],lambda u,t:vent(u,v+t,.029),STEEL,rev=s<0)
        gap=[againstSkin(onTop(s*x,y),.002) for x,y in curvepoints([(.659,.752),(.623,.917),(.582,1.171),(.529,1.491),(.471,1.807),(.397,2.025),(.153,2.164),(0.,2.183)],5)]
        tube('59 · Garud  /  hood gap',gap,.0026,DARK,5)
    if not lod:
        def badge(x,y,d):
            return againstSkin(onTop(-x,2.035-y),d)
        path=[(-.044,.037),(-.038,.052),(.038,.052),(.044,.037),(.035,-.004),(.012,-.041),(0.,-.055),(-.012,-.041),(-.035,-.004)]
        grid('59 · Garud  /  shield rim',path,[(1.,.001),(.985,.005),(.913,.006),(.893,.005)],
             lambda p,q:badge(p[0]*q[0],p[1]*q[0],q[1]),SILVER,closedU=True,rev=True)
        grid('59 · Garud  /  shield',path,[(.908,.005),(.689,.007),(.013,.007)],
             lambda p,q:badge(p[0]*q[0],p[1]*q[0],q[1]),PIANO,closedU=True,rev=True)
        legend('59 · Garud  /  crest','T',lambda x,y,d:badge(x,y,.012+d),0,.008,.047,.044,.045,.009,IVORY,raised=True)


def classicTrim():
    # Stainless side glass mouldings and a continuous rubber rub strip.
    _,_,_,_,_,(start,stop)=glasshouseSections()
    def sideLight(u,v,s,d):
        q=mix(start+.039*abs(2*v-1)**5,stop-.021*abs(2*v-1)**5,u)
        top=.11+.295*(1-u)**6+.17*u**7
        bottom=.892-.161*(1-u)**5-.064*u**7
        return pillar(q,mix(top,bottom,v),s,d)
    def height(y):
        return .476-.023*y-.008*cos(1.43*y)
    intervals=[(tail,axles[0]-.318),(axles[0]+.321,-.845),(-.643,axles[1]-.331),(axles[1]+.331,nose)]
    # The rub strip joins both bumpers with a rolled quarter-circle return.
    # Shared sample pairs give a matched edge even on the simplified mesh.
    flank=[(-.026,-.002),(-.019,.011),(-.013,.014),(.011,.014),(.019,.011),(.024,-.002)]
    bumper=[(-.051,-.002),(-.041,.014),(-.032,.021),(.026,.021),(.032,.017),(.036,-.002)]
    profile=list(zip(flank,bumper)) if not lod else [((-.021,.014),(-.043,.026)),((.019,.014),(.035,.031))]
    bright=[((.008,.0144),(.019,.0215)),((.011,.0144),(.025,.0215))]
    for s in (-1,1):
        for i,(startY,endY) in enumerate(intervals):
            U=seq(startY,endY,N((20,7,33,23)[i],(8,2,13,9)[i]))
            def molding(y,p):
                t=max(smooth(tail+.192,tail,y),smooth(nose-.192,nose,y))
                z,d=(mix(a,b,t) for a,b in zip(*p))
                # Use the bumper datum through the entire rubber strip. The
                # painted panel is slightly crowned beneath the extrusion.
                h=height(y)+z
                x,q,r=project(s*sideX(y,h),y,h)
                return x+s*d,q,r
            grid('60 · Baan  /  rubbing strip',U,profile,molding,PIANO,rev=s<0)
            if not lod:
                grid('60 · Baan  /  fine line',U,bright,molding,SILVER,rev=s<0)
                for k,v in enumerate((startY,endY)):
                    if v==tail or v==nose:continue
                    cap=[molding(v,p) for p in profile]
                    mesh('60 · Baan  /  rubber stop',cap,[tuple(range(len(cap)))[::s*(1-2*k)]],PIANO,False)
        if lod:
            for t in (.26,.529,.815):
                grid('60 · Baan  /  quarter blind',seq(.025,.275,4),[-.055,.046],
                     lambda u,h:sideLight(u,t+h,s,.014),PIANO,rev=s>0)
            grid('60 · Baan  /  door strip',seq(-.552,.528,5),[.222,.235],lambda y,h:onSide(s,y,h,.012),GOLD,rev=s<0)
            continue
        for axle,r in zip(axles,(wr,wf)):
            arch=[onSide(s,axle+(r+.03)*sin(t),r+(r+.03)*cos(t),.0014) for t in seq(-pi*.5,pi*.5,29)]
            for k in seq(.941,.043,5):
                arch.insert(0,onSide(s,axle-r-.029-.022*(1-k)**2,mix(.171,r,k),.0014))
                arch.append(onSide(s,axle+r+.029+.022*(1-k)**2,mix(.171,r,k),.0014))
            tube('60 · Baan  /  arch welt',arch,.0045,PIANO,5)
            for a in seq(-pi*.47,pi*.47,7):
                y=axle+(r+.064)*sin(a)
                z=r+(r+.064)*cos(a)
                ellipsoid('60 · Baan  /  flare fastener',onSide(s,y,z,.002),(.003,.0056,.0056),STEEL,9,4)
        # Through the rear quarter panes, the dark fins read as vents from a distance.
        U=seq(.018,.285,15)
        for t in seq(.121,.857,4):
            grid('60 · Baan  /  quarter blind',U,[(-.048,.013),(.024,.022),(.071,.011)],
                 lambda u,p:sideLight(u,t+p[0],s,p[1]),PIANO,rev=s>0)
        for v in (0.,1.):
            tube('60 · Baan  /  window brightwork',[sideLight(u,v,s,.013) for u in seq(0,1,32)],.0037,SILVER,5)
        lock=onSide(s,-.462,.675,.001)
        lathe('60 · Baan  /  door lock',lock,'x',
              [(-s*.003,.012),(s*.004,.012),(s*.006,.01),(s*.006,.001)],SILVER,16,rev=s<0)
        block('60 · Baan  /  lock slot',(lock[0]+s*.0064,lock[1],lock[2]),(.001,.0024,.012),DARK)
        for z in (.221,.235):
            grid('60 · Baan  /  sill pinstripe',seq(-.558,.53,24),[-.0024,.0024],
                 lambda y,h:onSide(s,y,z+h,.003),GOLD,rev=s<0)
        legend('60 · Baan  /  turbo decal','TURBO',lambda x,z,d:onSide(s,x*s-.199,z,.0032),0,.323,.044,.059,.074,.0081,GOLD,.463)

    for e,y in ((-1,tail),(1,nose)):
        U=seq(-1,1,N(56,24))
        if lod:U=[mix(u,sin(u*pi*.5),.62) for u in U]
        def bumperFace(u,p):
            z,d=p[1]
            h=height(y)+z
            return onEnd(e,u*sideX(y,h),h,d*(1-.62*abs(u)**10))
        grid('60 · Baan  /  bumper',U,profile,bumperFace,PIANO,rev=e>0)
        if not lod:grid('60 · Baan  /  bumper cap',U,bright,bumperFace,SILVER,rev=e>0)
        for s in (-1,1):
            def corner(a,p):
                z,d=p[1]
                h=height(y)+z
                x,q,r=onEnd(e,s*sideX(y,h),h,.38*d*cos(a))
                return x+s*d*sin(a),q,r
            A=seq(0,pi*.5,N(6,1))
            grid('60 · Baan  /  bumper corner',A,profile,corner,PIANO,rev=e*s>0)
            if not lod:grid('60 · Baan  /  corner trim',A,bright,corner,SILVER,rev=e*s>0)


def straleTail():
    def rear(x,p,d):
        return onEnd(-1,x,p+lightRise(x),d)
    U=seq(-1,1,N(48,15))
    def grille(u,v,d):
        return rear(u*(.867-.018*(2*v-1)**10),.557+.207*v,d)
    grid('61 · Baan  /  rear grille',U,seq(0,1,N(8,3)),lambda u,v:grille(u,v,.011 if not lod else .022),DARK)
    if not lod:
        V=seq(0,1,8)
        grid('61 · Baan  /  grille reveal',rectangularBorder(U,V),
             [(-.017,.002),(-.009,.013),(.002,.021),(.009,.02),(.017,.01)],
             lambda uv,p:grille(uv[0]*(1-p[0]),mix(uv[1],.5,p[0]*2),p[1]),ALLOY,closedU=True)
        for i,z in enumerate(seq(.118,.875,8)):
            grid('61 · Baan  /  cooling ribs',U,[(-.019,.013),(.004,.019),(.017,.017)],
                 lambda u,p:grille(.982*u,z+p[0],p[1]),ACCENT)
        grid('61 · Baan  /  badge recess',seq(-.338,.338,18),[.606,.713],
             lambda x,z:rear(x,z,.023),PIANO)
    legend('61 · Baan  /  rear casting','VERONA',lambda x,z,d:rear(x,z,.031+d),0,.68,.028,.047,.096,.0062,IVORY,raised=not lod)
    if lod:
        for x in (-.714,-.286,.286,.714):
            block('61 · Baan  /  bumper guard',rear(x,.521,.027),(.061,.049,.12),DARK)
        for s in (-1,1):
            for z in (.312,.364,.416):
                grid('61 · Baan  /  rear slat',seq(.322,.631,4),[z-.009,z+.009],
                     lambda x,y:onEnd(-1,s*x,y,.033),ALLOY,rev=s<0)
    legend('61 · Baan  /  designation','STRALE',lambda x,z,d:rear(x,z,.031+d),-.047,.626,.024,.027,.039,.0046,SILVER,.26,not lod)
    legend('61 · Baan  /  badge','82',lambda x,z,d:rear(x,z,.031+d),.113,.626,.024,.027,.037,.005,GOLD,.26,not lod)
    for s in (-1,1):
        for k,c in enumerate((.486,.713)):
            z=.663+lightRise(c)
            o=(s*c,tail+.026+.043*c*c,z)
            if lod:
                lathe('62 · Baan  /  rear bezel',o,'y',[(-.044,.099),(0,.095),(.005,.086)],ALLOY,16)
                lathe('62 · Baan  /  tail light',o,'y',[(0,.089),(.012,.061)],LED,16)
                lathe('62 · Baan  /  stop',o,'y',[(.011,.062),(.016,.033)],STOP,16)
                lathe('62 · Baan  /  inserts',o,'y',[(.016,.035),(.021,.0001)],GOLD if k else WHITE,12)
                continue
            lathe('62 · Baan  /  lamp cup',o,'y',[(-.065,.104),(-.014,.104),(-.007,.102),(-.002,.097),(-.001,.089)],PIANO,42)
            lathe('62 · Baan  /  spun bezel',o,'y',[(-.006,.097),(0,.097),(.003,.094),(.003,.091),(-.003,.088)],SILVER,42)
            lathe('62 · Baan  /  prismatic lens',o,'y',[(-.004,.092),(.005,.089),(.011,.084),(.018,.071),(.024,.043),(.025,.009)],RUBY,44)
            lathe('62 · Baan  /  luminous ring',o,'y',[(.009,.085),(.013,.083),(.017,.077),(.019,.073)],LED,44)
            lathe('62 · Baan  /  brake reflector',o,'y',[(.018,.068),(.022,.063),(.025,.049),(.026,.037)],STOP,44)
            for r in (.07,.061,.048,.036):
                depth=.015+.158*(.091-r)
                lathe('62 · Baan  /  lens striation',o,'y',[(depth+.002,r+.001),(depth+.004,r-.0005)],RUBY,36)
            lathe('62 · Baan  /  insert bezel',o,'y',[(.023,.039),(.027,.037),(.029,.033)],ALLOY,32)
            lathe('62 · Baan  /  signal and reverse lens',o,'y',[(.028,.034),(.032,.028),(.034,.009),(.034,.0005)],GOLD if k else WHITE,32)
            for u in seq(-.024,.024,8):
                v=sqrt(.026**2-u*u)
                grid('62 · Baan  /  signal fluting',[(u-.001,.0336),(u,.0352),(u+.001,.0336)],[-v,v],
                     lambda p,q:(o[0]+p[0],o[1]-p[1],o[2]+q),GOLD if k else IVORY)
            # Fine radial prisms on the inner stop lens.
            lines=[];faces=[]
            for a in seq(0,tau,22)[:-1]:
                n=len(lines)
                for r in (.041,.067):
                    for da in (-.023,.023):
                        lines.append((o[0]+r*cos(a+da),o[1]-.028+.173*(r-.04),o[2]+r*sin(a+da)))
                faces.append((n,n+2,n+3,n+1))
            mesh('62 · Baan  /  radial optics',lines,faces,RUBY,False)
        if lod:
            grid('63 · Baan  /  bumper pad',seq(.316,.805,5),[.209,.405],lambda x,h:onEnd(-1,s*x,h,.029),PIANO,rev=s<0)
            grid('63 · Baan  /  reflector',[.691,.777],[.257,.357],lambda x,h:onEnd(-1,s*x,h,.041),RUBY,rev=s<0)
        else:
            def pad(x,h,d=0):
                # The bumper face rolls inward sharply at its top edge. Fit
                # each aperture back to the smoothed surface at constant Z.
                p=coachSurface.ray_cast(Vector((s*x,tail-.19,h)),Vector((0,1,0)),.412)[0]
                if p is not None:return s*x,p.y-d,h
                return onEnd(-1,s*x,h,d)
            U,V=seq(.316,.805,16),seq(.219,.371,7)+[.388,.398,.407,.412,.417]
            grid('63 · Baan  /  rear pad',U,V,lambda x,h:pad(x,h,.006),PIANO,rev=s<0)
            def rolled(uv,q):
                x,h=uv
                return pad(mix(x,.5605,q[0]),mix(h,.318,2.*q[0]),q[1])
            grid('63 · Baan  /  pad reveal',rectangularBorder(U,V),
                 [(-.018,-.003),(-.012,.003),(.0,.008),(.014,.007)],rolled,ALLOY,rev=s<0,closedU=True)
            for h in (.263,.302,.341,.38):
                grid('63 · Baan  /  valance slot',seq(.347,.666,13),[-.011,.012],
                     lambda x,d:pad(x,h+d,.0095),DARK,rev=s<0)
                grid('63 · Baan  /  slot flange',seq(.347,.666,13),
                     [(.003,.01),(.008,.015),(.013,.015),(.016,.006)],
                     lambda x,v:pad(x,h+v[0],v[1]),ALLOY,rev=s<0)
            def insert(p,q):
                return pad(.731+p[0]*q[0],.321+p[1]*q[0],q[1])
            edge=rect(0.,0.,.09,.104,.009,3)
            grid('63 · Baan  /  reflector surround',edge,[(1.063,.004),(1.019,.013),(.952,.014),(.884,.013)],
                 insert,ALLOY,rev=s<0,closedU=True)
            turned('63 · Baan  /  reflector',edge,[(.952,.013),(.891,.018),(.739,.019),(0.,.02)],
                   insert,RUBY,rev=s<0)
            for bar in seq(-.031,.031,7):
                grid('63 · Baan  /  reflector prism',[(bar-.003,.019),(bar,.021),(bar+.003,.019)],[-.039,.039],
                     lambda p,v:pad(.731+p[0],.321+v,p[1]),RUBY,rev=s<0)
            for x in (.294,.744):
                def rubberBumper(a,t):
                    z,d=t
                    return onEnd(-1,s*(x+.032*a),z,d-.006*a**8)
                guard=[(.419,-.013),(.421,.022),(.428,.039),(.438,.048),(.462,.05),
                       (.515,.05),(.535,.048),(.548,.035),(.552,.014),(.55,-.015)]
                grid('63 · Baan  /  bumper guard',seq(-1.,1.,8),guard,rubberBumper,TIRE,rev=s<0,closedV=True)
                grid('63 · Baan  /  bumper buffer',seq(-1.,1.,8),[(.473,.051),(.48,.052),(.509,.052),(.515,.051)],
                     rubberBumper,PIANO,rev=s<0)
                for k in (-1,1):
                    cap=[rubberBumper(k,t) for t in guard]
                    mesh('63 · Baan  /  bumper end',cap,[tuple(range(len(cap)))[::-s*k]],TIRE,False)
        for x in (.459,.577):
            centre=(s*x,tail+.017+.046*x*x,.195)
            lathe('64 · Baan  /  chrome tailpipe',centre,'y',
                 [(-.115,.054),(-.019,.055),(-.009,.052),(.005,.052),(.009,.049),(.009,.043),(.001,.04),(-.014,.04)]
                 if not lod else [(-.089,.054),(.009,.051),(.009,.042)],SILVER,32 if not lod else 10)
            lathe('64 · Baan  /  outlet bore',centre,'y',[(.003,.043),(-.006,.042),(-.028,.0001)] if not lod else [(0,.043),(0,.0001)],DARK,22 if not lod else 10)
    # A folded valance turns into the floor at each side of the paired outlets.
    U=seq(-1.,1.,N(64,14))
    def lower(u,pt):
        h,d=pt
        k=smooth(.386,.469,abs(u))*smooth(.856,.768,abs(u))
        return onEnd(-1,u*.802,h+.076*k*(1.-smooth(.122,.261,h)),d)
    apron=[(.157,-.177),(.133,-.118),(.121,-.055),(.12,-.009),(.123,.011),(.131,.021),
           (.16,.024),(.199,.023),(.238,.015),(.246,.009),(.248,-.011),(.204,-.158)]
    if lod:apron=[apron[i] for i in (0,4,8,11)]
    grid('65 · Baan  /  rear valance',U,apron,lower,PIANO,closedV=True)
    for s in (-1,1):
        cap=[lower(s,p) for p in apron]
        mesh('65 · Baan  /  valance cap',cap,[tuple(range(len(cap)))[::-s]],PIANO,False)
        if lod:continue
        for x in (.459,.577):
            centre=(s*x,tail+.046+.046*x*x,.195)
            lathe('64 · Baan  /  tailpipe mounting band',centre,'y',
                  [(-.017,.055),(-.012,.059),(-.006,.059),(.003,.056),(.008,.054)],STEEL,28)
            lathe('64 · Baan  /  tailpipe weld',centre,'y',
                  [(-.005,.059),(-.004,.06),(-.003,.059)],ALLOY,28)
        for t in (.432,.89):
            lathe('65 · Baan  /  valance fixing',lower(s*t,(.226,.022)),'y',[(0.,.007),(.005,.007),(.006,.001)],STEEL,8)
    if not lod:
        for h in (.151,.179,.207):
            grid('65 · Baan  /  vent',seq(-.362,.362,14),[(-.009,.025),(.007,.026)],lambda u,t:lower(u,(h+t[0],t[1])),DARK)
            grid('65 · Baan  /  blade',seq(-.371,.371,14),[(.006,.024),(.009,.028),(.014,.028)],lambda u,t:lower(u,(h+t[0],t[1])),ALLOY)


def straleDeck():
    # The rear louvres follow the slope of the glass, then step down to the
    # engine access panel. Leaving spaces between the blades keeps both visible.
    def backlight(u,y,d=0):
        w=mix(.532,.487,smooth(-1.35,-.65,y))
        r=roof(y,u*w/curve(y,rails))
        return r[0],r[1],max(r[2],topheight(r[1],r[0]))+d
    U=seq(-1.,1.,N(20,5))
    for y in seq(-1.24,-.56,7 if not lod else 4):
        def blade(u,p):
            t,z=p
            return backlight(u,y+t,z+.012*(1-u*u))
        profile=[(-.069,.029),(-.072,.048),(-.07,.053),(-.062,.056),
                 (.004,.024),(.011,.02),(.008,.015),(-.059,.045)]
        if lod:profile=[(-.112,.053),(-.115,.073),(.017,.014)]
        grid('66 · Baan  /  rear screen louvres',U,profile,blade,PIANO,closedV=not lod)
        if not lod:
            grid('66 · Baan  /  louvre edge',U,[(-.0725,.044),(-.0718,.051)],blade,ALLOY)
    if lod:
        for t in (-1.,1.):
            grid('66 · Baan  /  support rail',[(-.022,-.005),(-.018,.072),(.018,.072),(.022,-.005)],
                 seq(-1.338,-.525,8),lambda p,y:backlight(t+p[0],y,p[1]*smooth(-.492,-.632,y)),PIANO)
    else:
        V=seq(-1.321,-.528,27)
        for t in (-1.,0.,1.):
            grid('66 · Baan  /  support rail',
                 [(-.019,.001),(-.019,.036),(-.016,.043),(.016,.043),(.019,.036),(.019,.001)],
                 V,lambda p,y:backlight(t+p[0],y,p[1]),ALLOY)
            for y in (-1.229,-.642):
                lathe('66 · Baan  /  louvre stud',backlight(t,y,.043),'z',
                      [(0.,.006),(.003,.005),(.003,.0001)],STEEL,8)
    def cover(u,y,d=0):
        return onTop(u*(.553+.012*(y+1.6)),y,d)
    V=seq(-1.852,-1.33,N(16,3))
    grid('67 · Baan  /  air outlet',U,V,lambda u,y:cover(u,y,.006 if not lod else .011),DARK)
    for y in seq(-1.797,-1.353,6 if not lod else 3):
        q=[(-.056,.008),(-.047,.031),(-.044,.034),(.003,.025),(.011,.019),(.011,.01)] if not lod else [(-.073,.04),(.008,.02)]
        grid('67 · Baan  /  extractor blade',U,q,
             lambda u,p:cover(u,y+p[0],p[1]),PIANO)
    if not lod:
        for s in (-1.,1.):
            grid('67 · Baan  /  aperture trim',[(.996,0),(.996,.036),(1.003,.039),(1.024,.039),(1.03,.024),(1.036,.0)],
                 V,lambda p,y:cover(s*p[0],y,p[1]),PIANO,rev=s<0)
            outline=[(.578,-1.189),(.601,-1.319),(.615,-1.737),(.602,-1.85),(.527,-1.898),(0.,-1.904)]
            tube('67 · Baan  /  engine lid gap',[onTop(s*x,y,.0016) for x,y in curvepoints(outline,4)],.0026,DARK,5)
            for y in (-1.414,-1.752):
                lathe('67 · Baan  /  quarter turn fastener',onTop(s*.583,y,.003),'z',
                     [(-.006,.014),(.003,.014),(.004,.012),(.004,.0001)],SILVER,18)
                block('67 · Baan  /  fastener slot',onTop(s*.583,y,.007),(.018,.004,.001),DARK)
    # Upturned tail built into the deck pressing. A separately moulded rubber
    # strip follows the trailing edge from one end to the other.
    def spoiler(u,p):
        y,z=p
        t=abs(u)
        x=u*(.809+.083*clamp((.97-z)/.138)*.412)
        return x,y+.031*t*t+.052*t**12,z-.015*t*t-.014*t**14
    profile=[(-2.141,.804),(-2.169,.841),(-2.185,.87),(-2.198,.944),
             (-2.199,.956),(-2.193,.962),(-2.163,.962),(-2.142,.956),
             (-2.062,.915),(-1.991,.893),(-1.901,.88),(-1.875,.865),(-1.961,.834)]
    if lod:profile=[profile[i] for i in (0,2,4,6,9,11)]
    U=seq(-1.,1.,N(47,12))
    grid('68 · Baan  /  deck spoiler',U,profile,spoiler,PAINT,closedV=True)
    for s in (-1.,1.):
        cap=[spoiler(s,p) for p in profile]
        mesh('68 · Baan  /  spoiler cap',cap,[tuple(range(len(cap)))[::int(-s)]],PAINT,False)
    grid('68 · Baan  /  kicker',U,[(-2.204,.942),(-2.202,.965),(-2.193,.97),(-2.161,.969),(-2.151,.96),(-2.151,.951)] if not lod else [(-2.205,.944),(-2.203,.972),(-2.143,.969)],
         spoiler,PIANO)
    if lod:return
    grid('68 · Baan  /  trailing accent',U,[(-2.2047,.95),(-2.204,.954)],spoiler,ALLOY)
    grid('68 · Baan  /  lip seal',U,[(-2.17,.837),(-2.174,.841)],spoiler,DARK)


def stralePopup():
    for s in (-1,1):
        # The complete lamp pod is built around the hidden transverse hinge.
        # Its painted lid and black cheeks sit proud of the front fender.
        def mount(u,t,h=1.):
            x=.598+.012*(1-t)+.139*u
            y0=1.372-.009*u
            z0=topheight(y0,x)-.002
            z=mix(z0,mix(.607,.873,h)-.004*u*u,t)-.016*(1-h)*(1-t)
            y=mix(y0,1.828-.21*(z-.663)-.011*u,t)
            return s*x,y,z
        def face(u,z,d=0):
            return s*(.598+u),1.828-.21*(z-.663)-.011*u/.139+d,z
        U=seq(-1.,1.,N(9,3))
        V=seq(0.,1.,N(7,1))
        for t in (-1.,1.):
            grid('69 · Pop-up  /  taper cheek',V,[0.,1.],lambda v,h:mount(t,v,h),PIANO,rev=s*t<0)
        grid('69 · Pop-up  /  front mask',U,[0.,1.],lambda u,h:mount(u,1.,h),PIANO,rev=s>0)
        def cap(u,v):
            x,y,z=mount(u,v)
            return x,y+.022*v,z+.006+.006*v-.006*abs(u)**6
        grid('69 · Pop-up  /  cover',seq(-1.06,1.06,N(14,3)),V,cap,PAINT,rev=s<0)
        grid('69 · Pop-up  /  turned edge',seq(-1.06,1.06,N(14,3)),[0.,1.],
             lambda u,t:tuple(mix(a,b,t) for a,b in zip(cap(u,1.),mount(u,1.,.945))),PAINT,rev=s<0)
        z=.774
        def surround(p,r):
            u,v=p;scale,d=r
            return face(u*scale,z+v*scale,d)
        # One sealed cassette with separate dipped and long-range cups.
        edge=rect(0,0,.257,.153,.022,N(4,1))
        if lod:
            grid('69 · Pop-up  /  cassette',edge,[(1.,.006),(.943,.01)],surround,STEEL,closedU=True,rev=s>0)
        else:
            grid('69 · Pop-up  /  beam seal',edge,
                 [(1.031,-.003),(1.,.008),(.949,.012),(.903,.008)],surround,TIRE,closedU=True,rev=s>0)
            grid('69 · Pop-up  /  metal rim',edge,
                 [(.954,.011),(.942,.014),(.92,.015),(.896,.011)],surround,STEEL,closedU=True,rev=s>0)
            turned('69 · Pop-up  /  backing plate',edge,[(.918,.011),(.892,.008),(0.,.008)],surround,DARK,rev=s>0)
        lampCartridge('69 · Sealed beam',s,face(-.056,z),.052,28,True)
        lampCartridge('69 · Main beam',s,face(.060,z),.047,24,True)
        if lod:continue
        for signX in (-1.,1.):
            grid('69 · Pop-up  /  side hem',V,[0.,1.],
                lambda v,t:tuple(mix(a,b,t) for a,b in zip(mount(signX,v,.961),cap(1.06*signX,v))),PAINT,rev=signX*s<0)
            # Folded side louvers run parallel to the back edge of the
            # pivot bucket. They remain inside the shadow cast by the lid.
            def cheek(t,h,d):
                x,y,z=mount(signX,t,h)
                return x+signX*s*d,y,z
            for j in range(4):
                x=.504+.101*j
                def slit(h,k):
                    w,d=k
                    return cheek(x+w+.077*h,.498+.339*h,d)
                grid('69 · Pop-up  /  side vent',[-.497,.804],[(-.032,.001),(.031,.001)],slit,DARK,rev=s*signX>0)
                grid('69 · Pop-up  /  rolled vent',[-.528,.773,.827],
                     [(-.041,.001),(-.029,.006),(-.008,.006),(.002,.003)],slit,ALLOY,rev=s*signX>0)
            grid('69 · Pop-up  /  rim bead',V,[(.898,.001),(.928,.003),(.946,.001)],
                 lambda v,p:cheek(v,*p),ALLOY,rev=signX*s<0)
        corners=rect(.602,1.621,.314,.544,.019,3)
        aperture=[]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            n=max(1,math.ceil(math.dist(a,b)/.034))
            aperture.extend((mix(a[0],b[0],t),mix(a[1],b[1],t)) for t in seq(0,1,n)[:-1])
        tube('69 · Pop-up  /  hinge aperture',[onTop(s*x,y,.0018) for x,y in aperture],.0024,DARK,5,True)
        # Drain ribs, divider, masked aiming screws and two spring catches.
        for h in (.655,.669,.683):
            grid('69 · Pop-up  /  drain',[-.119,.119],[(-.005,.001),(-.001,.008),(.002,.008),(.003,.002)],
                 lambda u,p:face(u,h+p[0],p[1]),ALLOY,rev=s>0)
        for u in (-.127,.127):
            for h in (.699,.852):
                A=seq(0.,tau,9)[:-1]
                def screw(a,p):
                    r,d=p
                    return face(u+r*cos(a),h+r*sin(a),d)
                turned('69 · Pop-up  /  head adjuster',A,[(.0056,0),(.0056,.005),(.004,.006),(0.,.006)],screw,STEEL,rev=s>0)
                grid('69 · Pop-up  /  slotted recess',[-.0032,.0032],[-.00081,.00081],
                     lambda a,b:face(u+a,h+b+a*.5,.0063),DARK,rev=s>0)
        for h in (.72,.827):
            grid('69 · Pop-up  /  spring clip',[-.007,.007],
                 [(-.017,.009),(-.01,.016),(.009,.016),(.017,.009)],
                 lambda u,p:face(u+.006,h+p[0],p[1]),STEEL,rev=s>0)


def straleNose():
    def front(x,z,d=0):
        return onEnd(1,x,z,d)
    def intake(u,v,d=0):
        h=.209+.15*v
        return front(u*mix(.627,.718,v)*(1.-.023*abs(2*v-1)**6),h,d)
    U=seq(-1.,1.,N(42,12));V=seq(0.,1.,N(10,4))
    grid('70 · Baan  /  front grille',U,V,lambda u,v:intake(u,v,.008 if not lod else .018),DARK,rev=True)
    if lod:
        for t in (.202,.498,.794):
            grid('70 · Baan  /  grille ribs',seq(-.593,.593,6),[-.036,.036],lambda u,v:intake(u,t+v,.033),STEEL,rev=True)
    else:
        grid('70 · Baan  /  intake lip',rectangularBorder(U,V),
             [(-.041,0.),(-.028,.012),(-.003,.016),(.006,.013),(.017,.007)],
             lambda uv,p:intake(uv[0]*(1.-p[0]),mix(uv[1],.5,6*p[0]),p[1]),PIANO,closedU=True,rev=True)
        for t in seq(.082,.929,5):
            grid('70 · Baan  /  alloy crossbar',U,[(-.021,.009),(-.013,.023),(.002,.026),(.018,.021),(.026,.013)],
                 lambda u,p:intake(u*.602,t+p[0],p[1]),STEEL,rev=True)
        for x in (-.387,-.15,.15,.387):
            grid('70 · Baan  /  vertical',[-.006,.006],V,lambda u,v:front(x+u,.214+.142*v,.025),ALLOY,rev=True)
    for s in (-1,1):
        a,b=seq(-1.,1.,N(14,3)),seq(-1.,1.,N(7,2))
        def projector(u,v,d=0):
            return front(s*(.55+.103*u*(1-.09*v**8)),.284+.051*v,d)
        # A long shallow flood reflector with a slit filament and prisms,
        # not a second pair of broad white faces under the main beams.
        grid('71 · Baan  /  fog recess',a,b,lambda u,v:projector(u,v,.029),DARK,rev=s>0)
        if lod:
            grid('71 · Baan  /  fog reflector',a,[-.65,.62],lambda u,v:projector(u,v,.032),STEEL,rev=s>0)
            # Keep two matching intermediate posts. An unsupported chord
            # across the bumper radius would sink into the silvered dish.
            grid('71 · Baan  /  fog bulb',[-.633,*a[1:-1],.633],[-.182,.13],
                 lambda u,v:projector(u,v,.041),WHITE,rev=s>0)
        else:
            grid('71 · Baan  /  fog bezel',rectangularBorder(a,b),
                 [(1.121,.012),(1.095,.032),(1.048,.039),(.978,.04),(.91,.029)],
                 lambda uv,p:projector(uv[0]*p[0],uv[1]*p[0],p[1]),ALLOY,closedU=True,rev=s>0)
            for i in range(-4,5):
                def flute(u,v,d=0):
                    x=.182*i+.089*u
                    y=.762*v*(1.-.142*x**6)
                    depth=.031+.006*(y*y+x*x)+.002*abs(u)
                    return projector(x,y,depth+d)
                grid('71 · Baan  /  silvered parabola',[-1.,-.12,1.],[-1.,-.69,-.273,.249,.721,1.],
                     flute,CHROME if i%2 else STEEL,rev=s>0,smooth=False)
                grid('71 · Baan  /  glass flute',[-.967,-.798],[-.889,.889],
                     lambda u,v:flute(u,v,.00083),SILVER,rev=s>0)
            grid('71 · Baan  /  glare shield',a,[(-.255,.033),(-.143,.041),(.172,.041),(.277,.033)],
                 lambda u,p:projector(.703*u,p[0],p[1]),PIANO,rev=s>0)
            grid('71 · Baan  /  fog slit',a,[(-.117,.041),(-.073,.043),(.064,.043),(.113,.041)],
                 lambda u,p:projector(.644*u,p[0]*sqrt(1.002-.89*u*u),p[1]),WHITE,rev=s>0)
        def signal(u,v,d=0):
            z=.495+.026*v-.009*u
            return front(s*(.557+.159*u*(1.-.037*v**10)),z,d)
        grid('71 · Baan  /  corner light',a,b,lambda u,v:signal(u,v,.014),GOLD,rev=s>0)
        if lod:
            grid('71 · Baan  /  pilot',[-.951,.089],b,lambda u,v:signal(u,v,.021),STEEL,rev=s>0)
            grid('71 · Baan  /  pilot lens',[-.824,-.017],[-.25,.25],lambda u,v:signal(u,v,.025),IVORY,rev=s>0)
        else:
            grid('71 · Baan  /  pilot',seq(-.951,.089,8),[(-.895,.019),(-.65,.016),(-.273,.0156),
                 (.27,.0156),(.611,.017),(.892,.019)],lambda u,p:signal(u,p[0],p[1]),STEEL,rev=s>0,smooth=False)
            grid('71 · Baan  /  pilot lens',seq(-.889,-.018,8),[(-.186,.017),(.152,.018)],
                 lambda u,p:signal(u,p[0],p[1]),IVORY,rev=s>0)
            grid('71 · Baan  /  turn bezel',rectangularBorder(a,b),
                 [(-.031,0.),(-.024,.016),(.003,.019),(.018,.016),(.023,.011)],
                 lambda uv,p:signal(uv[0]*(1-p[0]),uv[1]*(1.-4.7*p[0]),p[1]),PIANO,closedU=True,rev=s>0)
            for u in seq(-.913,.93,21):
                grid('71 · Baan  /  signal prism',[(-.012,.018),(-.004,.021),(.013,.018)],[-.862,.844],
                     lambda p,v:signal(u+p[0],v,p[1]),SILVER if u<.089 else GOLD,rev=s>0,smooth=False)
            grid('71 · Baan  /  flank reflector',seq(1.626,1.797,12),[-1.,1.],
                 lambda y,v:onSide(s,y,.516+.011*v-.114*(y-1.715),.004),GOLD,rev=s<0)


    def apron(u,p):
        d,z=p
        x=.801*u
        return x,nose+d-.094*u*u-.073*u**6-.095*u**16,z+.017*u*u
    profile=[(-.015,.123),(.008,.127),(.012,.139),(-.019,.151),(-.052,.174),
             (-.058,.191),(-.058,.211),(-.065,.219),(-.088,.219),(-.171,.181),(-.14,.135)]
    if lod:profile=[profile[i] for i in (0,2,4,6,9)]
    grid('72 · Baan  /  air dam',U,profile,apron,PAINT,rev=True,closedV=True)
    grid('72 · Baan  /  rubbing lip',U,
         [(-.052,.119),(.009,.119),(.02,.124),(.022,.137),(.016,.145),(-.006,.148),(-.021,.141)]
         if not lod else [(.017,.117),(.018,.15),(-.022,.146)],apron,PIANO,rev=True)
    for s in (-1,1):
        mesh('72 · Baan  /  apron cap',[apron(s,p) for p in profile],[tuple(range(len(profile)))[::s]],PAINT,False)
    if lod:return
    # Composite hood with pressed vents and flush latch pins.
    outline=[(.45,.947),(.449,1.194),(.417,1.384),(.413,1.88),(.371,1.999),(.329,2.053),(0.,2.075)]
    for s in (-1.,1.):
        tube('73 · Baan  /  hood seam',[onTop(s*x,y,.0013) for x,y in curvepoints(outline,4)],.0024,DARK,5)
        for y in (1.958,1.13):
            o=onTop(s*.338,y,.0032)
            lathe('73 · Baan  /  pin well',o,'z',[(-.008,.022),(.004,.022),(.006,.019),(.006,.0001)],PIANO,18)
            lathe('73 · Baan  /  quarter turn',o,'z',[(.004,.016),(.008,.016),(.009,.012),(.009,.0001)],SILVER,18)
            tube('73 · Baan  /  latch wire',[(o[0]+u,o[1]+.006*cos(i/6*pi),o[2]+.01)
                  for i,u in enumerate(seq(-.012,.012,6))],.002,DARK,5)
        def duct(u,t,d=0):
            y=1.227+.341*t
            x=mix(.041,.312-.05*t,u)
            return onTop(s*x,y,d)
        a,b=seq(0,1,11),seq(0,1,10)
        grid('73 · Baan  /  oil cooler',a,b,lambda u,t:duct(u,t,.0031),DARK,rev=s<0)
        for t in seq(.124,.927,6):
            grid('73 · Baan  /  cooler slots',a,[(-.081,.002),(-.04,.012),(.009,.012),(.048,.007),(.057,.002)],
                 lambda u,p:duct(u,t+p[0],p[1]),PIANO,rev=s<0)
    crest=rect(0,0,.079,.095,.011,4)
    for k,d,mat in ((1.,.004,SILVER),(.91,.007,PIANO)):
        grid('73 · Baan  /  crest',crest,[1.,.5,.04],lambda p,w:onTop(p[0]*k*w,1.996+p[1]*k*w,d),mat,closedU=True)
    legend('73 · Baan  /  monogram','V',lambda x,y,d:onTop(-x,1.996-y,.01),0.,0.,.042,.045,.045,.008,GOLD)


def trim():
    glasshouse()
    flanks()
    mirrors()
    registration()
    if car==0:
        noseDetails()
        bonnet()
        corsaLights()
        corsaOptics()
        chargeCooler()
        liftWing()
        roadDiffuser()
        bumperReturns()
    elif car==1:
        falcoBow()
        falcoOptics()
        falcoAero()
        falcoTail()
        falcoExits()
        liftWing()
        bumperReturns()
    else:
        classicTrim()
        straleTail()
        straleDeck()
        stralePopup()
        straleNose()
    # Final STR1 island. The game slices off the four fixed calipers to move
    # them with their knuckles, independently of tyre spin or springs.
    brakeCalipers()


def brakeCalipers():
    if lod:
        if car!=2:
            for axle,r in zip(axles,(wr,wf)):
                for s in (-1,1):
                    y=axle+(.145 if axle<0 else -.145)
                    grid('32 · Caliper',[-.046,.044],[-.104,.104],lambda a,b:(s*(hub+.066),y+a,r+b),RED,rev=s<0)
        return
    # The disc and aluminium hat live on the rolling wheel instead.
    outline=[(.088,-.079),(.104,-.098),(.137,-.111),(.17,-.098),(.198,-.059),(.208,-.008),
             (.2,.052),(.169,.102),(.132,.109),(.104,.086),(.087,.054)]
    enamel=RED if car!=2 else ALLOY
    for axle,r in zip(axles,(wr,wf)):
        for side in (-1,1):
            k=r/.352*(.875 if car==2 else 1)
            handed=1 if axle<0 else -1
            def casting(y,z,d):
                return side*(hub+.057+d),axle+handed*y*k,r+z*k
            def billet(name,pts,centre,profile,finish):
                x0,z0=centre
                def shape(pt,p):
                    scale,d=p
                    return casting(mix(x0,pt[0],scale),mix(z0,pt[1],scale),d)
                grid('32 · Caliper  /  '+name,pts,profile,shape,finish,closedU=True,rev=handed!=side)
                for i in (0,-1):
                    face=[shape(q,profile[i]) for q in pts]
                    order=handed*side*(1 if i else -1)
                    mesh('32 · Caliper  /  '+name+' face',face,[tuple(range(len(face)))[::order]],finish,False)
            # Radiused perimeter rings avoid bevel triangles on the broad faces.
            billet('casting',outline,(.141,0.),
                   [(.857,-.058),(.975,-.053),(1.,-.045),(1.,-.009),(.968,-.003),(.878,0.)],enamel)
            for dz in (-.049,.049):
                billet('piston bank',rect(.141,dz,.064,.068,.017,2),(.141,dz),
                       [(1.,-.004),(1.,.002),(.89,.006)],enamel)
            for dz in (-.069,.069):
                pt=casting(.126,dz,.006)
                lathe('32 · Caliper  /  retaining screw',pt,'x',
                      [(0.,.006),(side*.0025,.005),(side*.0025,.0001)],STEEL,8,rev=side<0)
            legend('32 · Caliper  /  monogram','V',lambda x,z,d:casting(.139+x*handed*side,z,.0068+d),
                   0.,0.,.031,.037,.04,.006,IVORY)


def tyre(w,r):
    profile=[(-w*.86,r),(-w*.989,wr*.941),(-w*.73,wr),
             (w*.73,wr),(w,wr*.941),(w*.92,r)] if lod else [
        (-w*.84,r-.004),(-w*.974,r+.014),(-w,wr-.031),
        (-w*.968,wr-.017),(-w*.903,wr-.006),(-w*.822,wr-.001)]
    if not lod:
        for i,k in enumerate((-.559,-.174,.174,.559)):
            h=.005 if i in (0,3) else .0065
            z=wr-.001*abs(k)
            profile.extend([(w*k-h,z),(w*k-h+.003,z-.006),(w*k+h-.003,z-.006),(w*k+h,z)])
        profile+=[(w*.82,wr-.001),(w*.90,wr-.006),(w*.953,wr-.012),
                  (w*.986,wr-.023),(w,wr-.036),(w*1.013,r+.027),
                  (w*1.006,r+.012),(w*.973,r+.005),(w*.942,r+.004),
                  (w*.91,r-.003)]
    lathe('30 · Radial  /  casing and water channels',(0,0,0),'x',profile,TIRE,64)
    if lod:return
    # A thin raised mould split and diagonal sipes wrap the outside tread.
    lathe('30 · Radial  /  bead',(0,0,0),'x',[(w*1.009,r+.018),(w*1.016,r+.016),
          (w*1.016,r+.013),(w*1.004,r+.012)],TIRE,64)
    verts=[];faces=[]
    for i,a in enumerate(seq(0,tau,52)[:-1]):
        k=len(verts)
        for t,h,c in ((.626,-.00015,-.019),(.813,-.00064,.008),(.907,-.00683,.028),(.976,-.018,.047)):
            for da in (-.007,.007):
                verts.append((w*t+.00045,(wr+h)*cos(a+c+da),(wr+h)*sin(a+c+da)))
        for j in (0,2,4):faces.append((k+j,k+j+1,k+j+3,k+j+2))
    mesh('30 · Radial  /  tread sipes',verts,faces,DARK,False)

    # The sidewall lettering is subtle vulcanised rubber. Both labels curve with
    # the tyre and stay on the bead while the whole wheel rotates.
    centre=.5*(r+wr-.009)
    def stamp(t,h,d):
        a=t/centre
        depth=w*mix(1.013,1.,clamp((h-r-.027)/(wr-r-.063)))+.00065
        return depth,h*sin(a),h*cos(a)
    for t,text in ((0.,'VELOCE'),(pi*centre,('SPORT','TRACK','TURBO')[car])):
        legend('30 · Radial  /  moulded legend',text,stamp,t,centre,.0175,.013,.0187,.0028,DARK,.164)
    for a0 in (pi*.5,pi*1.5):
        for a in seq(a0-.12,a0+.12,5):
            grid('30 · Radial  /  mould release',[a-.008,a+.008],[centre-.008,centre+.007],
                 lambda t,h:stamp(t*centre+.38*(h-centre),h,0.),DARK)


def rotor(r):
    R=r*.782
    if lod:
        lathe('31 · Brake disc',(0,0,0),'x',[(.047,R),(.05,.013)],STEEL,14)
        return
    o=(0,0,0)
    # Separate the flat braking track from the chamfer to avoid a chrome
    # reflection rolling across a planar disc as the wheel turns.
    lathe('31 · Drilled disc  /  edge',o,'x',[(.021,R-.004),(.025,R),(.04,R),(.043,R-.002)],ALLOY,48)
    lathe('31 · Drilled disc  /  friction track',o,'x',[(.043,R-.002),(.0434,R*.853),
          (.0434,R*.642),(.043,R*.493)],STEEL,48)
    lathe('31 · Brake disc  /  hat',o,'x',[(.043,R*.499),(.045,R*.46),(.053,R*.394),(.055,.014)],ALLOY,36)
    lathe('31 · Brake disc  /  wear ring',o,'x',[(.0437,R*.947),(.0438,R*.941)],ALLOY,48)
    verts=[];faces=[]
    for a in seq(0,tau,14)[:-1]:
        for j,k in enumerate((.571,.681,.777,.881)):
            x=a+j*.081
            cy,cz=R*k*cos(x),R*k*sin(x)
            first=len(verts)
            for t in seq(0,tau,7)[:-1]:
                verts.append((.0444,cy+.0047*cos(t),cz+.0047*sin(t)))
            faces.append(tuple(range(first,len(verts))))
    mesh('31 · Brake disc  /  ports',verts,faces,DARK,False)


def wheel():
    w=(.145,.147,.128)[car]
    r=(.262,.273,.221)[car]
    o=(0,0,0)
    tyre(w,r)
    rotor(r)
    if lod:
        lathe('33 · Metallic lip',o,'x',[(w-.074,r*.93),(w-.001,r),(w+.002,r*.911),(w-.024,r*.87)],SILVER,14)
        lathe('33 · Centre cap',o,'x',[(w-.014,.055),(w,.004)],ALLOY,12)
        for a in seq(0,tau,5 if car!=1 else 7)[:-1]:
            def simple(p,u):
                y,b,h,x=p
                d=b+h*u
                return (x,y*cos(a)-d*sin(a),y*sin(a)+d*cos(a))
            if car==2:
                grid('33 · Radial spoke',[(.034,0,.033,.122),(.097,0,.018,.119),(.138,0,.024,.094),(.19,0,.055,.086)],
                     [-1.,1.],simple,GOLD)
            else:
                grid('33 · Spoke heel',[(.036,0,.024,.127),(.123,0,.021,.131)],[-1.,1.],simple,SILVER)
                for s in (-1,1):
                    grid('33 · Spoke arm',[(.113,.009*s,.014,.132),(r-.018,.065*s,.017,.135)],
                         [-1.,1.],simple,STEEL if car==1 else SILVER)
        return
    lathe('33 · Inner barrel',o,'x',[(-w*.871,r*.98),(-w*.87,r-.017),
          (w*.719,r-.022),(w*.947,r-.016)],ALLOY,52,rev=True)
    lathe('33 · Machined lip',o,'x',[(w*.87,r-.002),(w*.943,r+.006),(w*.993,r+.005),
          (w,r+.002),(w,r-.004),(w*.989,r-.007),(w*.971,r-.012),(w*.938,r-.017)],
          SILVER if car!=1 else ALLOY,64)
    if car==2:
        lathe('33 · Deep-dish seat',o,'x',[(w*.945,r-.011),(w*.87,r-.019),(w*.625,r-.032),(w*.571,r-.046)],SILVER,56)
        bolts=[]
        for a in seq(0,tau,25)[:-1]:
            bolts.append(lathe('Fastener',(.079,(r-.031)*cos(a),(r-.031)*sin(a)),'x',
                  [(0,.005),(.007,.005),(.009,.001)],STEEL,6))
        merge('33 · Deep-dish seat  /  fasteners',bolts)
    # Each forging is a continuous rolled fork. A new inner bevel begins
    # at the saddle, so neither branch overhangs or intersects the stem.
    # Rows are radius, sweep, inner offset, outer offset and face depth.
    if car==0:
        fork=[(.033,0.,0.,.03,.126),(.058,0.,0.,.027,.124),(.082,0.,0.,.02,.123),
              (.103,0.,0.,.023,.127),(.123,0.,0.,.029,.132),(.127,0.,.005,.031,.133),
              (.144,0.,.009,.036,.137),(.174,0.,.018,.047,.145),(.212,0.,.042,.072,.147),
              (.234,0.,.061,.096,.139),(.242,0.,.066,.104,.132)]
    elif car==1:
        fork=[(.036,0.,0.,.024,.127),(.059,-.002,0.,.021,.129),(.087,-.008,0.,.017,.135),
              (.112,-.01,0.,.017,.143),(.131,-.011,0.,.021,.146),(.135,-.011,.004,.022,.147),
              (.145,-.01,.006,.026,.148),(.175,-.006,.013,.036,.15),(.231,0.,.051,.077,.144),(.252,0.,.062,.096,.135)]
    else:
        fork=[(.039,0.,0.,.036,.125),(.065,0.,0.,.029,.127),(.092,0.,0.,.02,.116),
              (.124,0.,0.,.021,.097),(.151,0.,0.,.031,.086),(.175,0.,0.,.052,.08),(.191,0.,0.,.062,.07)]
    groups=[[],[]]
    count=7 if car==1 else 5
    for a in seq(0,tau,count)[:-1]:
        def P(row,h):
            distance,sweep,inside,outside,rise=row
            u,drop=h
            tangent=sweep+side*mix(inside,outside,u)
            return rise+drop,distance*cos(a)-tangent*sin(a),distance*sin(a)+tangent*cos(a)
        for side in (-1,1):
            shoulder=[(.776,0),(.924,-.0017),(1.,-.004),(1.,-.026),(.768,-.031)]
            groups[0].append(grid('Spoke shoulder',fork,shoulder,P,ALLOY,rev=side<0))
            if car!=2:
                def contour(row,h):
                    u,d=h
                    opening=smooth(.0,.004,row[2])
                    return P(row,(opening*(1-u),d))
                groups[0].append(grid('Fork saddle',fork[4:],shoulder,contour,ALLOY,rev=side>0))
            def finish(row,h):
                t,d=h
                opening=smooth(.0,.004,row[2])
                return P(row,(mix(.224*opening,.776,t),d))
            groups[1].append(grid('Machine face',fork,[(0.,0.),(.419,.0006),(1.,0.)],finish,
                                  (SILVER,STEEL,GOLD)[car],rev=side<0))
    merge('33 · Forging  /  spoke shoulders',groups[0])
    merge('33 · Forging  /  machined face',groups[1])
    lathe('34 · Hub',o,'x',[(.041,.056),(.072,.062),(.119,.067),(.13,.058),(.132,.052),(.131,.024)],ALLOY,36)
    lathe('34 · Hub  /  spun ring',o,'x',[(.129,.032),(.135,.0315),(.137,.028),(.134,.026)],SILVER,36)
    lathe('34 · Hub  /  enamel',o,'x',[(.133,.028),(.135,.025),(.138,.001)],PIANO,28)
    bolts=[]
    if car!=1:
        for a in seq(pi/5,tau+pi/5,5)[:-1]:
            y,z=.045*cos(a),.045*sin(a)
            lathe('34 · Lug seat',(0,y,z),'x',[(.126,.013),(.1335,.012),(.134,.006)],DARK,10)
            bolts.append(lathe('Bolt',(0,y,z),'x',[(.134,.009),(.14,.0085),(.142,.006),(.142,.001)],STEEL,6))
        merge('34 · Hub  /  bolts',bolts)
    else:
        lathe('34 · Centre lock',o,'x',[(.127,.052),(.136,.05),(.14,.041),(.135,.032)],RED,12)
    valveAngle=.392 if car!=1 else .27
    radius=r-.018
    valve=(w*.892,radius*cos(valveAngle),radius*sin(valveAngle))
    lathe('34 · Rim valve',valve,'x',[(-.012,.0045),(.011,.0045),(.015,.003),(.016,.0002)],DARK,8)
    lathe('34 · Valve cap',valve,'x',[(.009,.0048),(.014,.0048),(.016,.003),(.016,.0002)],ALLOY,8)
    emblem=[(-.017,.012),(-.009,.012),(0,-.005),(.009,.012),(.017,.012),(.002,-.014),(-.002,-.014)]
    plate('34 · V monogram',emblem,lambda y,z,d:(.139+d,y,z),IVORY,.002,0,rev=True)


def collection(name,parent):
    coll=bpy.data.collections.new(name)
    parent.children.link(coll)
    return coll
def bake_shading(pos,norm,idx,material):
    # Finite-radius visibility in local space, with shared hemisphere samples.
    if fast:return np.full(len(pos),243,dtype=np.uint8)
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(pos.tolist(),idx.reshape(-1,3).tolist(),all_triangles=True)
    total=24 if lod else 64
    rays=[]
    for i in range(total):
        h=2*(i+.5)/total-1;a=2.39996323*i
        rays.append(Vector((sqrt(1-h*h)*cos(a),sqrt(1-h*h)*sin(a),h)))
    out=[]
    for p,n,mid in zip(pos.tolist(),norm.tolist(),material.tolist()):
        broad=mid in (PAINT,GLASS)
        n=Vector(n); p=Vector(p)+n*.00145
        ocl=0
        for ray in rays:
            dp=n.dot(ray)
            if dp<=0:continue
            hit=tree.ray_cast(p,ray,.302)[3]
            if hit is not None:
                # A tiny rivet or rubber seam should not darken an entire body panel.
                contact=clamp((hit-.003)/.019) if broad else 1.
                ocl+=dp*min(1.,1.08-hit*3.47)*contact
        out.append(255*clamp(1.-ocl*(3.46 if broad else 3.96)/total,.36 if broad else .085))
    # Preserve the crease between panels but diffuse sample noise across smooth
    # spans. A second pass suppresses spike artefacts at the base of an A-pillar.
    values=np.asarray(out)
    face=idx.reshape(-1,3)
    origin=face.ravel()
    target=np.roll(face,-1,axis=1).ravel()
    ab=np.sum(norm[origin]*norm[target],axis=1)
    w=np.maximum(0.,ab)**4
    a,b=np.r_[origin,target],np.r_[target,origin]
    w=np.r_[w,w]
    count=np.bincount(a,weights=w,minlength=len(pos))
    strength=np.where(material==PAINT,.72,np.where(material==GLASS,.46,.12))
    strength[count<.01]=0.
    for _ in range(2):
        neighbours=np.bincount(a,weights=values[b]*w,minlength=len(pos))/np.maximum(.00001,count)
        values+=(neighbours-values)*strength
    return np.rint(values).astype(np.uint8)
def packet(group):
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    av=[];ai=[];offset=0
    for ob in group.objects:
        o=ob.evaluated_get(deps)
        m=o.data
        m.calc_loop_triangles()
        if not len(m.loop_triangles):continue
        pos=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',pos)
        vi=np.empty(len(m.loops),np.int32);m.loops.foreach_get('vertex_index',vi)
        nos=np.empty(len(m.loops)*3,np.float32);m.corner_normals.foreach_get('vector',nos)
        indices=np.empty(len(m.loop_triangles)*3,np.int32);m.loop_triangles.foreach_get('loops',indices)
        vertex=np.concatenate([pos.reshape(-1,3)[vi],nos.reshape(-1,3),np.full((len(vi),1),mats.index(ob.data.materials[0]),np.float32)],axis=1)
        av.append(vertex);ai.append(indices+offset);offset+=len(vi)
    v,inv=np.unique(np.round(np.vstack(av),6),axis=0,return_inverse=True)
    indices=inv.ravel()[np.concatenate(ai)].astype('<u4')
    # Blender mesh space to right handed Y-up, +Z behind the vehicle
    v=v[:,[0,2,1,3,5,4,6]].copy()
    v[:,2]*=-1;v[:,5]*=-1
    packed=np.zeros((len(v),8),dtype='<i2')
    packed[:,:3]=np.round(v[:,:3]*12000)
    packed[:,3:6]=np.round(v[:,3:6]*32000)
    # Drop sub-pixel collapses caused by the 1/12000 m coordinate grid. Match
    # winding to the stored normals after quantization, including on tiny fillets.
    tri=indices.reshape(-1,3)
    xyz=packed[tri,:3].astype(np.float32)
    area=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    keep=np.any(area!=0,axis=1)
    flip=np.sum(area*np.sum(v[tri,3:6],axis=1),axis=1)<0
    tri[flip]=tri[flip][:,::-1]
    # Keep vertex fetches local to each part. np.unique sorts by position
    # and otherwise leaves gaps wherever quantization removed a triangle.
    used,first,slots=np.unique(tri[keep].ravel(),return_index=True,return_inverse=True)
    order=np.argsort(first)
    remap=np.empty(len(order),dtype='<u4')
    remap[order]=np.arange(len(order))
    indices=remap[slots.ravel()]
    v=v[used[order]]
    packed=packed[used[order]]
    packed[:,6]=v[:,6]
    packed[:,7]=bake_shading(v[:,:3],v[:,3:6],indices,packed[:,6])
    print(group.name,len(v),'verts',len(indices)//3,'triangles',flush=True)
    return struct.pack('<II',len(v),len(indices))+packed.tobytes()+indices.tobytes()
ASSEMBLIES = {
    '01 Coachwork': (0,1),
    '02 Canopy and glazing': (10,11,12),
    '03 Doors, mirrors and sills': (13,14,15,16,60),
    '04 Nose and splitter': (40,41,42,43,58,70,72,73),
    '05 Headlights': (44,59,69,71),
    '06 Tail lights and script': (21,22,51,52,61,62),
    '07 Plate and camera': (20,),
    '08 Deck and aero': (23,24,56,66,67,68),
    '09 Diffuser and exhaust': (25,26,53,54,55,63,64,65),
    '10 V10 and braces': (57,),
}
ASSEMBLY_FOR = {index:title for title,ids in ASSEMBLIES.items() for index in ids}


def pivot(name,parent,group,position,size):
    ob=bpy.data.objects.new(name,None)
    ob.empty_display_type='PLAIN_AXES'
    ob.empty_display_size=size
    ob.show_in_front=True
    ob.parent=parent
    ob.location=position
    group.objects.link(ob)
    return ob


def workshop(root,body,wheels):
    """Poseable local-space parts in the .blend, after writing the game packet."""
    prefix=MODELS[car]+'  /  '
    root.color_tag=('COLOR_05','COLOR_01','COLOR_04')[car]
    base=pivot(root.name,None,root,(3.51*(car-1),0,0),.7)
    base['Wheelbase (m)']=wb
    base['Game model']=f'{car}.car'
    carrier=pivot(prefix+'Sprung body',base,body,(0,0,.402),.39)
    body.name=prefix+'Body'
    # Keep one editable forging per chassis. The carrier moves the caliper
    # and rolling assembly together, while a second pivot spins only the rim.
    original=list(wheels.objects)
    brakes={}
    for axle,r in zip(axles,(wr,wf)):
        for side in (-1,1):
            where=('Rear' if axle<0 else 'Front')+(' L' if side<0 else ' R')
            master=axle<0 and side>0
            name=prefix+where
            group=wheels if master else collection(name,root)
            if master:group.name=name
            knuckle=pivot(name+' · Knuckle',base,group,(hub*side,axle,r),.27)
            roller=pivot(name+' · Spin',knuckle,group,(0,0,0),.18)
            brakes[(sign(axle),side)]=(knuckle,group)
            scale=Matrix.Diagonal((1,r/wr,r/wr,1))
            orientation=Matrix.Rotation(0 if side>0 else pi,4,'Z')
            for ob in original:
                dup=ob if master else ob.copy()
                if not master:group.objects.link(dup)
                dup.parent=roller
                dup.matrix_basis=orientation@scale

    groups={}
    for ob in list(body.objects):
        if ob==carrier:continue
        code=int(ob.name[:2])
        if code==32:
            # One caliper is a set of small parts, all on the same upright.
            x,y,z=ob.data.vertices[0].co
            knuckle,group=brakes[(sign(y),sign(x))]
            ob.parent=knuckle
            ob.location=-knuckle.location
        else:
            title=ASSEMBLY_FOR[code]
            if code==59 and any(k in ob.name for k in ('hood','crest','shield','extractor','vane')):
                title=ASSEMBLY_FOR[43]
            if code==52 and 'plate lamp' in ob.name:title=ASSEMBLY_FOR[20]
            if title not in groups:groups[title]=collection(prefix+title,body)
            group=groups[title]
            ob.parent=carrier
            ob.location=-carrier.location
        group.objects.link(ob)
        body.objects.unlink(ob)


def store_project():
    info=bpy.data.texts.new('Tejas · Scene guide')
    info.write("""TEJAS   /   COACHWORKS

Shakti 6S     ·   Rear-engine sports coupe
Garud R      ·   Mid-engine V10 track car
Baan 82    ·   Turbocharged classic

Each collection holds one complete car in metres, with its nose along +Y.
Select the empty named after the complete car to move it. Pitch and roll
the sprung body separately. At each corner rotate the knuckle about Z to
steer, or rotate Spin about X to roll the wheel. The caliper follows the
knuckle. Each chassis shares its forged wheel mesh across all four corners.

The material number is the STR1 shader slot. The browser adds wet paint,
moving reflections, lighting, panel deformation and wheel motion. To build
new game packets, edit coachwork.py and run the command in its header.
Saving this scene alone does not publish changes to the game.
""")
    info.use_fake_user=True
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        view=area.spaces.active
        view.region_3d.view_distance=9.9
        view.region_3d.view_location=(0,0,.61)
        view.region_3d.view_rotation=mathutils.Euler((1.24,0,.274),'XYZ').to_quaternion()
        view.clip_start=.015
        view.clip_end=160
        view.shading.type='SOLID'
        view.shading.color_type='MATERIAL'
        view.shading.show_cavity=True
        view.shading.cavity_type='SCREEN'
        view.shading.curvature_ridge_factor=.66
        view.shading.curvature_valley_factor=.81
        view.overlay.show_overlays=False
    scene.render.engine='BLENDER_WORKBENCH'
    scene.display.shading.color_type='MATERIAL'
    scene.display.shading.show_cavity=True
    scene.display.shading.cavity_type='SCREEN'
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    path=ROOT/'temp'/'vworkshop.blend' if preview else ROOT/'art'/'Tejas.blend'
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


def build(i,low):
    global mats,col,lod
    lod=low
    chassis(i)
    mats=make_materials(i)
    title='Tejas '+MODELS[i]
    root=collection(title+(' LOD' if low else ''),scene.collection)
    col=body=collection('Body',root)
    shell()
    trim()
    col=wheels=collection('Wheel master',root)
    wheel()
    data=struct.pack('<4s6f',b'STR1',hub,wr,wf,-axles[0],-axles[1],-tail)+packet(body)+packet(wheels)
    path=ROOT/'public'/'models'/('%s%s.car'%(i,'-lite' if low else ''))
    if preview:path=ROOT/'temp'/('v'+path.name)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data)
    if low:
        for obj in list(root.all_objects):
            mesh=obj.data
            bpy.data.objects.remove(obj,do_unlink=True)
            bpy.data.meshes.remove(mesh)
        for group in (wheels,body,root):bpy.data.collections.remove(group)
    elif save_scene:
        workshop(root,body,wheels)


only=sorted({int(c) for c in args if c.isdigit()}) or [0,1,2]
if any(i>=len(MODELS) for i in only):
    raise ValueError('Valid chassis IDs are 0, 1 and 2.')
save_scene=('low' not in args and
            ((not preview and len(only)==len(MODELS)) or 'scene' in args))
for i in only:
    if 'body' not in args:build(i,True)
    if 'low' not in args:build(i,False)
if save_scene:store_project()
