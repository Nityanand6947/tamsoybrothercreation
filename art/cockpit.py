"""Three Tejas driver compartments for Lago.

Batch generation in Blender.  Run from project root
  node tools/cockpit-layout.mjs
  blender -b --factory-startup --threads 1 --python-exit-code 1 --python art/cockpit.py --
Use --preview --audit after the separator to skip AO and .blend while iterating.
Use --audit to leave the production files untouched and print per-part counts.
Use --stage to keep both meshes in temp/cabin-refit while comparing versions.
Use --stage --mesh-only for an AO-baked runtime mesh before synchronising the dials.
The first command prepares editable studio dials from game instrument commands.
Coordinates are metres, X right, Y forward, Z up.
"""
import bpy
import gzip
import io
import math
import os
import struct
import sys
import time
from math import cos, sin, sqrt, pi, tau, radians, atan2, exp
from mathutils import Vector as V, Euler, Matrix
from mathutils.bvhtree import BVHTree
from pathlib import Path
from array import array
from contextlib import contextmanager

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PREVIEW = '--preview' in ARGS
AUDIT = '--audit' in ARGS
START = time.perf_counter()
ROOT = Path(__file__).resolve().parents[1]
STAGE = '--stage' in ARGS
MESH_ONLY = STAGE and '--mesh-only' in ARGS
STAGING = ROOT / 'temp' / 'cabin-refit'
OUT = ((STAGING if STAGE else ROOT / 'temp') / 'cockpit-audit.bin' if AUDIT else
       (STAGING if STAGE else ROOT / 'public' / 'models') / 'cockpit.bin')
BLEND = (STAGING if STAGE else ROOT/'art') / 'Cockpits.blend'
if PREVIEW and not (AUDIT or STAGE):
    raise RuntimeError('Preview meshes have no AO. Add --audit or --stage to isolate the export.')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = 'Tejas • Driver compartments'
sc.unit_settings.system = 'METRIC'
sc.unit_settings.scale_length = 1
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = 100
bpy.context.preferences.filepaths.save_version = 0

# Part material ids double as the finish attribute in the browser's cabin shader.
(
    HIDE, PERF, NUBUCK, BLACK, ABS, PIANO, INOX, BRIGHT, TITANIUM, CARBON,
    TRIM, YARN, SEWN, VENEER, TANNED, HEADLINER, SPEAKER, BLACKOUT, PAINT, CLEAR,
    DIALS, RADIO, STAMP, LED, REAR, SIDE, SCREEN, GLASS, WARNING, KNURL,
    STEM, CHAMFER, BROGUE, LOGO, CERAMIC, DASH, TWEETER, PAD, VENTS, SOFT,
    ARM_L, ARM_R, BLADE_L, BLADE_R, PANEL_GAP,
    GLOVE,GAUNTLET,GLOVE_PAD,GLOVE_TRIM,GLOVE_LIGHT,FABRIC,SEAM,GLOVE_DARK,GLOVE_TYPE,
    CHRONO, PRESSURE, VOLT,
    GLOVE_SEWN, BRASS, SADDLE, LIGHT_GUIDE, PORCELAIN, NEEDLE, BLACK_ICE, BRUSHED,
    BURL, MESH_INLAY, SUEDE, WELT, GLOVES_WELT, ABS_LAMP, TC_LAMP, BRAKE_LAMP, RAIN_LAMP,
    VERDE, RIM_HIDE, ALLOY, OXBLOOD, DUCT, GLINT, GRAIN
) = range(81)
# Materials whose grain is measured in metres. The glove pads already have
# their own charts along the fingers. Screen, label and wiper UVs are data.
cloth={HIDE,NUBUCK,TANNED,HEADLINER,DASH,PAD,GLOVE,GAUNTLET,FABRIC,
       SADDLE,SUEDE,WELT,GLOVES_WELT,RIM_HIDE,GRAIN,CARBON,VENEER,BURL}
swatches = [
    ('Nappa',0x222327),('Punched hide',0x242527),('Microfibre',0x303236),('Gasket',0x101112),
    ('Soft touch',0x28282b),('Piano black',0x171719),('Stainless',0x99999d),('Chrome',0xcacdd2),
    ('Anodized',0x45454a),('Twill',0x343535),('Accent',0xb4371c),('Thread',0xdf9a44),
    ('Saddle seam',0x764c3d),('Walnut',0x693720),('Cuoio',0x824934),('Headlining',0x353639),
    ('Punched grille',0x292a2c),('Frit',0x161719),('Exterior',0x526372),('Lens',0x869bb3),
    ('Instruments',0x27282b),('Auxiliary display',0x1e2529),('Engraving',0x959698),('Shift guide',0xd19227),
    ('Mirror',0x618f93),('Wing glass',0x648590),('Windscreen',0x618088),('Door glass',0x69808d),
    ('Caution',0xf1511c),('Knurl',0x4e5053),('Boss',0x1e1f21),('Chamfer',0x767579),
    ('Piping',0x28272a),('Tejas crest',0xb97e30),('Ceramic',0xe8e8ec),('Dashboard',0x29292c),
    ('Speaker cloth',0x212324),('Horn pad',0x202327),('Vents',0x131416),('Dome lamp',0xb5af9c),
    ('Driver wiper',0x22252a),('Passenger wiper',0x22252a),('Driver blade',0x11151a),
    ('Passenger blade',0x11151a),('Lamp reveal',0x101214),
    ('Glove nappa',0x25272a),('Glove suede',0x282728),('Grip pad',0x46484a),
    ('Race stripe',0xc68a39),('Embroidery',0xe8e5e1),('Sleeve',0x151619),
    ('French seam',0x898783),('Gusset shadow',0x0b0c0d),('Cuff script',0xdddcd7),
    ('Chronograph',0x151619),('Power delivery',0x181511),('Lateral load',0x181511),
    ('Glove quilting',0xa5957d),('Champagne alloy',0xb8996e),('Saddle leather',0x78492d),
    ('Light guide',0xf3b877),('Ivory enamel',0xffe6bd),('Vermilion hand',0xf65325),
    ('Obsidian',0x0e1114),('Satin alloy',0x929797),('Smoked walnut',0x543520),
    ('Speaker inlay',0x686b67),('Brushed microfibre',0x343338),('Welting',0x624636),
    ('Glove welting',0x4e4b46),('Anti-lock lens',0xd4a048),('Traction lens',0xcf8e2d),
    ('Brake lens',0xe14324),('Wet lens',0x6bb2c1),
    ('Bottle enamel',0x17603f),('Glazed wheel hide',0x703d21),('Turned aluminium',0xaea494),
    ('Rosso enamel',0xaa241c),('Deep vent',0x0d0e10),('Satin lip',0x93999e),('Fine grained hide',0x201e1e)
]
mats=[]
for k,(name,color) in enumerate(swatches):
    m=bpy.data.materials.new(name)
    m.diffuse_color=tuple((((color>>x)&255)/255)**2.2 for x in (16,8,0))+(.12 if k in (CLEAR, SCREEN, GLASS) else 1,)
    m.metallic=.87 if k in (BRIGHT, INOX, TITANIUM, CHAMFER, KNURL, PAINT, BRASS, BRUSHED, MESH_INLAY, ALLOY, GLINT) else .08
    m.roughness=.12 if k in (BRIGHT,PIANO,PAINT,CLEAR,LOGO,CARBON,SIDE,REAR,BLACK_ICE,BRASS,PORCELAIN,VERDE,OXBLOOD,CERAMIC) else .32 if k in (BRUSHED,BURL,MESH_INLAY,GLINT,ALLOY,RIM_HIDE) else .57
    mats.append(m)
eye=V((-.345,-.18,1.105))
NAMES=['Shakti 6S','Garud R','Baan 82']
PIVOTS=[(-.345,.306,.813,.272),(-.345,.296,.805,.233),(-.345,.318,.803,.321)]
IDENT=Matrix.Identity(4)
store=[[],[],[]]
holder=None

def mix(x,y,t):
    return x+(y-x)*t

def sign(x):
    return 1 if x>=0 else -1

def sp(x,n):
    return sign(x)*abs(x)**n

def clamp(x,a=0,b=1):
    return max(a,min(b,x))

def smooth(x):
    t=clamp(x)
    return t*t*(3-2*t)

def local(pos,r=(0,0,0)):
    return Matrix.LocRotScale(V(pos),Euler(r),None)

def vec(x):
    return x if isinstance(x,V) else V(x)

def arc(n,minA=0,maxA=tau):
    return [mix(minA,maxA,i/n) for i in range(n+1)]

def cat(seq,sub=4,loop=False):
    """Cardinal interpolation with endpoint clamp."""
    pts=[V(p) for p in seq]
    out=[]
    for i in range(len(pts) if loop else len(pts)-1):
        a,b,c,d=[pts[j%len(pts) if loop else int(clamp(j,0,len(pts)-1))] for j in (i-1,i,i+1,i+2)]
        for k in range(sub):
            t=k/sub
            out.append(.5*(2*b+(c-a)*t+(a*2-b*5+c*4-d)*t*t+(-a+3*b-3*c+d)*t*t*t))
    if not loop:
        out.append(pts[-1])
    return out

@contextmanager
def transform(matrix):
    m=holder.mx
    holder.mx=m@matrix
    yield
    holder.mx=m

class Assembly:
    def __init__(self,name,mat):
        self.name=name
        self.mat=mat
        self.mx=IDENT
        self.p=[]
        self.f=[]
        self.uv=[]
        self.fm=[]
        self.control=0
        self.closed=False
        self.labels=[]
        self.caps=[]
        self.charts={}

    def point(self,p,uv=(0.,0.)):
        idx=len(self.p)
        self.p.append(self.mx@vec(p))
        self.uv.append(uv)
        return idx

    def face(self,ids,mat,rev=False,cap=False):
        self.f.append(tuple(reversed(ids)) if rev else ids)
        self.fm.append(mat)
        self.labels.append((self.control,self.closed,cap))
        if cap:self.caps.append(len(self.f)-1)

    def commit(self,coll,group,origin):
        if not self.p:
            return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.p,[],self.f)
        palette=list(dict.fromkeys(self.fm))
        for k in palette: me.materials.append(studio_finish(k,variant))
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
        for i in self.caps:me.polygons[i].use_smooth=False
        me.polygons.foreach_set('material_index',[palette.index(x) for x in self.fm])
        me.update()
        # A roll of leather follows the section length on both sides of
        # its fold. Cut seams have two texture coordinates at one geometric
        # point, so they never split the normal along the steering hoop.
        mapped=[]
        for poly in me.polygons:
            i=poly.index
            if i in self.charts:
                corners=self.charts[i]
            elif self.fm[i] in cloth:
                # Short inserts use a planar cut on their broadest face.
                # Adjacent faces of the same cut share their coordinates.
                a,b,c=map(abs,poly.normal)
                u,v=(1,2) if a>max(b,c) else (0,1) if c>b else (0,2)
                corners=((self.p[j][u],self.p[j][v]) for j in self.f[i])
            else:
                corners=(self.uv[j] for j in self.f[i])
            for corner in corners:mapped.extend(corner)
        layer=me.uv_layers.new(name='Layout')
        layer.uv.foreach_set('vector',mapped)
        ob=bpy.data.objects.new(self.name,me)
        coll.objects.link(ob)
        ob.parent=origin
        if group==3:
            # The shader applies this translation as part of the grip pose.
            # Keep the studio model and the contact-occlusion bake aligned.
            ob.location.x=(-1 if self.name.startswith('Left') else 1)*(rim_center(0).x-.171)
        ob['runtime_group']=group
        ob['finish_ids']=palette
        store[variant].append((ob,palette,group,self.uv,self.labels))

@contextmanager
def control(tag):
    prev=holder.control
    holder.control=tag
    yield
    holder.control=prev

@contextmanager
def part(name,k=HIDE,group=0):
    global holder
    before=holder
    holder=Assembly(name,k)
    yield
    holder.commit(collections[group],group,origins[group])
    holder=before

def along(points):
    """Develop a section without stretching its outer radii."""
    result=[0.]
    for a,b in zip(points,points[1:]):
        result.append(result[-1]+(vec(a)-vec(b)).length)
    return result

def upholstery(rows,swap=False):
    # Measure each course down the middle of the pad. Both dimensions are
    # physical distances, independent of how finely the profile was sampled.
    u=along(rows[len(rows)//2])
    v=along([row[len(row)//2] for row in rows])
    return (lambda i,j:(v[j],u[i])) if swap else (lambda i,j:(u[i],v[j]))

def grid(rows,m=None,close=False,loop=False,rev=False,uv=None,caps=False,solid=False,chart=None):
    """Rows run along local V, columns local U. Outward normal follows U cross V."""
    if m is None: m=holder.mat
    w,h=len(rows[0]),len(rows)
    before=holder.closed
    holder.closed=solid or (close and (caps or loop))
    ids=[]
    for j,row in enumerate(rows):
        ids.append([holder.point(p, uv(i,j) if uv else (i/(w-1),j/(h-1))) for i,p in enumerate(row)])
    for j in range(h if loop else h-1):
        j2=(j+1)%h
        for i in range(w if close else w-1):
            t=(i+1)%w
            finish=m(j,i) if callable(m) else m
            if chart and finish in cloth:
                corners=(chart(i,j),chart(i+1,j),chart(i+1,j+1),chart(i,j+1))
                holder.charts[len(holder.f)]=corners[::-1] if rev else corners
            holder.face((ids[j][i],ids[j][t],ids[j2][t],ids[j2][i]),finish,rev)
    if caps:
        for j in (0,h-1):
            holder.face(tuple(ids[j]),m(max(j-1,0),0) if callable(m) else m,rev!=(j==0),cap=True)
    holder.closed=before

def ring(x,y,z,w,h,r,n=5):
    """Rectangle outline around XZ with corner bevel r."""
    r=min(r,w*.5-.000093,h*.5-.000093)
    return [(x+sx*(w*.5-r)+r*cos(a),y,z+sz*(h*.5-r)+r*sin(a))
            for s,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for a in arc(n,s*pi*.5,(s+1)*pi*.5)]

def plate(x,y,z,w,h,d,r=.005,b=.0009,m=None,n=4):
    """Soft-bevel instrument shell or trim insert."""
    b=min(b,d*.49,r*.96)
    profile=[(d*.5,b),(d*.5-b,0),(-d*.5+b,0),(-d*.5+b*.32,b*.22),(-d*.5,b)]
    if b<.00005: profile=[(d*.5,0),(-d*.5,0)]
    elif n<2:profile=[(d*.5,0),(-d*.5+b,0),(-d*.5,b)]
    rows=[ring(x,y+dy,z,w-2*s,h-2*s,max(.0001,r-s),n) for dy,s in profile]
    grid(rows,m,True,caps=True)

def rib(x,y,z,w,h,d,r,width,m,n=5):
    profile=[(d,0),(0,0),(-width*.31,width*.39),(-width*.31,width*.78),(0,width)]
    rows=[ring(x,y+dy,z,w-2*s,h-2*s,max(.0001,r-s),n) for dy,s in profile]
    grid(rows,m,True)

def uvface(x,y,z,w,h,m,r=.0007,n=2,rect=(0,0,1,1),curve=0):
    """Mapped panel with rounded corners."""
    u,v,a,b=rect
    pts=ring(x,y,z,w,h,r,n)
    ids=[]
    for xp,yp,zp in pts:
        U=(xp-x)/w
        Vv=(zp-z)/h
        ids.append(holder.point((xp,yp+curve*U*U,zp),(u+(.5+U)*a,v+(.5+Vv)*b)))
    center=holder.point((x,y,z),(u+.5*a,v+.5*b))
    for j,i in enumerate(ids): holder.face((center,i,ids[(j+1)%len(ids)]),m)

def box(x,y,z,w,d,h,m):
    grid([[(x-w*.5,y+t,z-h*.5),(x+w*.5,y+t,z-h*.5),(x+w*.5,y+t,z+h*.5),(x-w*.5,y+t,z+h*.5)] for t in (d*.5,-d*.5)],m,True,caps=True)

def tube(seq,r,m=None,n=6,loop=False,axis=(0,-1,0),factor=1.,cap=False,reverse=False):
    """Cross-sections may vary along a path. Side ratio follows axis."""
    pts=[vec(p) for p in seq]
    rows=[]
    for i,p in enumerate(pts):
        bef=pts[i-1] if i or loop else pts[0]
        aft=pts[(i+1)%len(pts)] if i+1<len(pts) or loop else pts[-1]
        tangent=(aft-bef).normalized()
        u=tangent.cross(V(axis))
        if u.length<.00001: u=tangent.cross(V((1,0,0)))
        u.normalize()
        v=tangent.cross(u)
        rr=r(i) if callable(r) else r
        rows.append([p+rr*(cos(a)*u+sin(a)*v*factor) for a in arc(n)[:-1]])
    grid(rows,m,True,loop,rev=reverse,caps=cap,solid=True)

def lathe(x,y,z,prof,m,n=40,aspect=1.,power=1.,cap=False):
    """Profile runs from hidden back toward observer, then into recess."""
    grid([[(x+r*sp(cos(a),power),y+depth,z+r*aspect*sp(sin(a),power)) for a in arc(n)[:-1]]
            for r,depth in prof],m,True,caps=cap)

def turned(x,y,z,profile,n=40,aspect=1.,power=1.,cap=False):
    """Lathe with a separate finish on each return and highlight bevel."""
    lathe(x,y,z,[(r,d) for r,d,k in profile],lambda j,i:profile[j][2],n,aspect,power,cap)

def button(x,y,z,r,d,m,n=12,b=.00065):
    lathe(x,y,z,[(r,d),(r,b),(r-b,0)],m,n,cap=True)

def extrude(poly,y,d,b,m):
    """Convex CCW XZ contour with a short mitred bevel."""
    if sum(poly[i-1][0]*p[1]-poly[i-1][1]*p[0] for i,p in enumerate(poly))<0:
        poly=poly[::-1]
    pts=[]
    for j,p in enumerate(poly):
        a,c=V(p)-V(poly[j-1]),V(poly[(j+1)%len(poly)])-V(p)
        a.normalize();c.normalize()
        offset=(a+c).normalized()*b/max(.35,sqrt((1+clamp(a.dot(c),-1,1))*.5))
        pts.append((p[0]-offset.y,p[1]+offset.x))
    grid([[(x,y+dy,z) for x,z in row] for row,dy in ((poly,d),(poly,b),(pts,0))],m,True,caps=True)

def mould(contour,profile,reverse=False,cap=True):
    """Press a convex XZ shape. Each layer has explicit depth and tangent roll."""
    pts=[V(p) for p in contour]
    centre=sum(pts,V((0,0)))/len(pts)
    if sum(pts[i-1].x*p.y-pts[i-1].y*p.x for i,p in enumerate(pts))<0:
        pts.reverse()
    rows=[]
    for scale,y,k in profile:
        rows.append([(u,y,v) for u,v in (centre+(p-centre)*scale for p in pts)])
    grid(rows,lambda j,i:profile[j][2],True,rev=reverse,caps=cap)

# Compact part frames, decals are drawn into a single canvas in cockpit-dials.js.
def stamp(x,y,z,w,h,idx):
    i,j=idx%8,idx//8
    uvface(x,y,z,w,h,STAMP,.0001,1,(i/8,1-(j+1)/8,1/8,1/8))


def crest(x,y,z,rad):
    """Three-colour fired enamel held by a rolled bright rim."""
    def badge(d,r,m):
        pts=[(x+u*r,z+v*r) for u,v in ((-.99,.73),(-.83,.41),(0.,-1.),(.83,.41),(.99,.73))]
        extrude(radiused(pts,.135*r,3),y+d,.00064,.00015,m)
    badge(.00017,rad*1.14,BLACK)
    badge(-.00017,rad*1.077,BRUSHED)
    badge(-.00039,rad*1.023,BRASS if not track else TITANIUM)
    badge(-.00057,rad*.96,BLACK_ICE)
    badge(-.00073,rad*.87,BRUSHED if track else ALLOY)
    for s,k in ((-1,VERDE),(1,OXBLOOD)):
        inlay=[(.815,.604),(.677,.604),(.0,-.624),(.0,-.837)]
        extrude([(x+u*rad*s,z+v*rad) for u,v in inlay],y-.00091,.00048,.00011,k)
        arm=[(.0,-.429),(.463,.435),(.253,.435),(.0,-.017)]
        extrude([(x+u*rad*s,z+v*rad) for u,v in arm],y-.00118,.00053,.00016,BLACK_ICE)

def rim_center(a):
    s,c=sin(a),cos(a)
    if track:
        # Flat-topped, softened rectangular track hoop.
        # More clearance above the live rev band than at the driver's knees.
        height=.135 if s<0 else .149
        r=(abs(c/.166)**3.52+abs(s/height)**3.52)**(-1/3.52)
        return V((r*c,-.002*s,r*s+(.008 if s<0 else .015)*s*s))
    if vintage:
        return V((.178*c,.006*s,.178*s))
    z=.178*s
    if z<-.126: z=-.126-(1-exp((z+.126)/.018))*.018
    return V((.171*c,.003*s,z))

def grip(a):
    z=sin(a)
    side=abs(cos(a))
    base=.0158 if vintage else (.0197 if track else .0187)
    mould=(.0028*side**6+.0037*exp(-((z-.422)/.136)**2)+.0018*exp(-((z+.24)/.28)**2)) if not vintage else .00075*side
    return base+mould

def rim_point(a,b,grow=0):
    p=rim_center(a)
    t=(rim_center(a+.0001)-rim_center(a-.0001)).normalized()
    normal=V((t.z,0,-t.x)).normalized()
    profile=.873 if not vintage else .949
    thumb=exp(-((sin(a)-.281)/.239)**2)
    back=max(0.,sin(b))
    finger=back*(.00087+.00096*abs(cos(a))**4)*(.57+.43*cos(41*a))
    r=grip(a)+grow+finger-.00187*thumb*max(0.,-cos(b))**3
    q=p+r*(normal*sp(cos(b),profile)+V((0,1.045*sp(sin(b),profile),0)))
    # Trim back the front of the crown under the shift light cartridge. The
    # moulded swells along the rear stay clear of the fingertips.
    if track and q.y<-.01 and q.z>.146 and abs(q.x)<.051:
        recess=smooth((.051-abs(q.x))/.009)*smooth((.013-abs(q.z-.164))/.007)
        q.y+=.0031*recess*smooth((-.01-q.y)/.006)
    return q

def wheel_rim():
    n=152
    aseq=arc(n)
    bseq=arc(28 if track else 24,.5*pi,2.5*pi)[:-1]
    def finish(j,i):
        a=(aseq[j]+aseq[j+1])*.5
        if vintage:return RIM_HIDE
        if track:return SUEDE
        return GRAIN if abs(sin(a))<.56 else HIDE

    with part('Rim | finger swells and thumb relief',group=1):
        rows=[[rim_point(a,b) for b in bseq] for a in aseq[:-1]]
        length=along([rim_center(a) for a in aseq])
        around=along(rows[n//4]+[rows[n//4][0]])
        grid(rows,finish,True,True,chart=lambda i,j:(length[j],around[i]))
        # Thin butt seams separate leather panels. The track hoop is a
        # single unbroken suede casting around the recessed shift lights.
        if not track:
            for a in ((.602,pi-.602,pi+.602,tau-.602) if not vintage else (.095,pi-.095)):
                grid([[rim_point(a+da,b,.00034) for b in bseq] for da in (-.004,.004)],BLACK,True)
        # A single flush joint along the inside return. No contrast thread.
        tube([rim_point(a,pi*1.164,-.00015) for a in aseq[:-1]],.00063,BLACK,n=5,loop=True)

def drilled_spoke(s):
    """One continuous pressed web with three swaged bores and folded margins.

    Adjacent bore cells share vertices at their boundaries, keeping the
    brushed face and its normals continuous across the entire casting.
    """
    xs=(.035,.095,.121,.163)
    def outer(x,up):return x,.001+(x-.075)*.127+up*(.0181-.021*(x-.064))
    def point(x,y,z):
        return (s*x,y-.00073*((x-.092)*14)**2+.00044*((z-.001-(x-.075)*.127)/.018)**2,z)
    connected={}
    def add(p):
        key=tuple(round(q,7) for q in p)
        if key not in connected:connected[key]=holder.point(p)
        return connected[key]
    n=6
    for k,(xc,r) in enumerate(((.078,.0096),(.108,.0072),(.133,.0053))):
        x0,x1=xs[k:k+2]
        zc=.001+(xc-.075)*.127
        corners=[outer(x1,-1),outer(x1,1),outer(x0,1),outer(x0,-1)]
        perimeter=[]
        for i,(x,z) in enumerate(corners):
            u,v=corners[(i+1)%4]
            for j in range(n):
                xx=mix(x,u,j/n)
                zz=mix(z,v,j/n)
                top=outer(xx,1)[1]
                influence=(zz-top)/(top-outer(xx,-1)[1])*2+1
                perimeter.append((xx,zz,influence))
        def margin(y,pad):return [point(x,y,z-pad*side) for x,z,side in perimeter]
        def bore(y,rad):
            return [point(xc+rad*cos(t),y,zc+rad*sin(t)) for t in arc(4*n,-pi/4,7*pi/4)[:-1]]
        # Flat outer sheet catches the curve of the real trim. Only the
        # inner press rises toward the viewer around the punched throat.
        rows=[margin(-.02075,.00146),bore(-.02075,r+.0028),
              bore(-.02091,r+.00215),bore(-.02123,r+.00128),
              bore(-.02114,r+.00081),bore(-.02067,r+.00025),bore(-.01982,r),
              bore(-.01485,r),bore(-.01411,r+.00046),margin(-.01411,.0015)]
        ids=[[add(p) for p in row] for row in rows]
        for j,mat in enumerate((ALLOY,ALLOY,ALLOY,GLINT,BRUSHED,TITANIUM,BLACK_ICE,TITANIUM,BRUSHED)):
            for i in range(4*n):
                following=(i+1)%(4*n)
                holder.face((ids[j][i],ids[j][following],ids[j+1][following],ids[j+1][i]),mat,s<0)
        edges=[ids[-1]]+[[add(p) for p in margin(y,b)] for y,b in
               ((-.0148,.00038),(-.01562,0),(-.01931,0),(-.02027,.00038),(-.02068,.00092))]+[ids[0]]
        for j,mat in enumerate((TITANIUM,TITANIUM,TITANIUM,BRUSHED,GLINT,ALLOY)):
            for i in (*range(n,n*2),*range(n*3,n*4)):
                t=(i+1)%(n*4)
                holder.face((edges[j][i],edges[j][t],edges[j+1][t],edges[j+1][i]),mat,s<0)

def softened(poly,mm=.004):
    """Controlled fillets keep plate inserts crisp without pointed corners."""
    result=[]
    for i,p in enumerate(poly):
        a,b,c=V(poly[i-1]),V(p),V(poly[(i+1)%len(poly)])
        length=min(mm,(a-b).length*.28,(c-b).length*.28)
        l,r=b+length*(a-b).normalized(),b+length*(c-b).normalized()
        result.extend([l,.25*l+.5*b+.25*r,r])
    return result

def radiused(poly,r=.006,n=5):
    """Quadratic fillets, with common stations on both sides of a return."""
    out=[]
    for i,xy in enumerate(poly):
        a,b,c=V(poly[i-1]),V(xy),V(poly[(i+1)%len(poly)])
        reach=min(r,(a-b).length*.47,(c-b).length*.47)
        u=b+reach*(a-b).normalized()
        v=b+reach*(c-b).normalized()
        for j in range(n):
            t=j/(n-1)
            out.append((1.-t)**2*u+2.*(1-t)*t*b+t*t*v)
    return out

def alloy_spoke(s):
    # The cast skeleton is visible around all four keys, flaring where it
    # crosses under the padded horn. The machined lip rolls into a reveal.
    if track:
        outer=[(.043,-.034),(.089,-.025),(.143,-.019),(.148,-.012),
               (.136,.018),(.115,.029),(.081,.036),(.038,.051)]
        inner=[(.077,-.012),(.087,-.011),(.13,-.008),(.132,-.004),
               (.121,.012),(.112,.019),(.084,.023),(.078,.021)]
    else:
        outer=[(.042,-.043),(.088,-.025),(.138,-.021),(.154,-.009),
               (.141,.023),(.123,.033),(.081,.042),(.038,.049)]
        inner=[(.075,-.014),(.092,-.014),(.131,-.011),(.138,-.006),
               (.127,.015),(.116,.023),(.086,.029),(.076,.03)]
    rim=radiused(outer,.018)
    hole=radiused(inner,.008)
    def metal(u,d):
        row=[]
        for a,b in zip(rim,hole):
            x,z=mix(a,b,u)
            flare=smooth((.106-x)/.065)
            crown=.0015*((x-.106)/.058)**2-.00194*sin(pi*u)
            y=d-.023-.0082*flare*(1.-u)+crown
            row.append((s*x,y,z))
        return row
    # The forged back shell carries a satin face. A separate polished
    # return runs into the dark key recess, never across the buttons.
    base=BRUSHED if track else ALLOY
    profile=[(-.044,.037,BLACK),(-.081,.017,PAD),(-.082,.009,PAD),
             (-.043,.0046,CARBON if track else BLACK),(-.018,.0037,BLACK_ICE),(.01,.002,TITANIUM),
             (.064,.00031,GLINT),(.111,-.00059,base),(.205,-.00165,base),
             (.461,-.00222,base),(.725,-.00239,base),(.851,-.0024,GLINT),
             (.921,-.00215,TITANIUM),(.97,-.00117,BRUSHED),(1.,.0004,BLACK_ICE),(1.,.0043,BLACK),
             (1.317,.0053,BLACK)]
    grid([metal(u,d) for u,d,k in profile],lambda j,i:profile[j][2],True,rev=s<0)
    # A continuous black recess below the keys catches their contact shadows.
    extrude([(s*p.x,p.y) for p in hole],-.0184,.008,.00136,BLACK)
    # Moulded leather bridge over the point where alloy meets the rim.
    outline=[(.139,-.016),(.147,-.028),(.168,-.033),
             (.171,.041),(.155,.043),(.137,.025)]
    coat=SUEDE if track else GRAIN
    mould([(s*p.x,p.y) for p in radiused(outline,.008,4)],
          [(.89,.014,coat),(1.,.006,coat),(.998,-.0094,coat),
           (.925,-.013,coat),(.769,-.0155,coat),(.641,-.016,coat)])

def spokes():
    with part('Spokes | recessed skeleton',group=1):
        for s in (-1,1):
            if vintage:
                drilled_spoke(s)
                # A rolled leather saddle cups the pressed spoke ends.
                end=radiused([(.145,-.009),(.157,-.012),(.172,-.018),
                              (.175,.038),(.157,.031),(.145,.026)],.0078,4)
                mould([(s*p.x,p.y) for p in end],
                      [(.79,.009,BLACK),(1.,.001,RIM_HIDE),(1.,-.0197,RIM_HIDE),
                       (.949,-.0225,RIM_HIDE),(.776,-.0248,RIM_HIDE),(.623,-.0252,RIM_HIDE)])
            else:alloy_spoke(s)
        if vintage:
            # The vertical arm has the same rolled through-bores as the pair
            # to either side. Its slight dish carries the horn into the cabin.
            with transform(local((0,.0014,0),(0,pi*.5,0))):
                drilled_spoke(1)
                # Envelop the last few millimetres of the lower web so that
                # no cut alloy edge sits on the face of the rolled hide.
                end=radiused([(.144,-.006),(.161,-.012),(.17,-.014),
                              (.17,.038),(.16,.035),(.144,.026)],.0072,4)
                mould(end,[(.77,.009,BLACK),(1.,.001,RIM_HIDE),
                           (1.,-.0197,RIM_HIDE),(.951,-.0225,RIM_HIDE),
                           (.767,-.0248,RIM_HIDE),(.61,-.0252,RIM_HIDE)])
            return
        # Tapered open fork. Each cast arm flares into the hub and curls
        # underneath at the hoop. One inset edge catches the window light.
        bottom=-.112 if track else -.139
        for s in (-1,1):
            rim=BRUSHED if track else TITANIUM
            profile=[(.093,.016,STEM),(0.,.01,BLACK),(0.,.004,BLACK),
                     (.038,.001,GLINT),(.108,-.00072,rim),(.28,-.0014,rim),
                     (.69,-.00187,rim),(.845,-.00143,CARBON if track else TITANIUM),(.916,-.00071,BRUSHED),
                     (.979,.0007,GLINT),(1.,.0024,BLACK),(.987,.0067,BLACK),
                     (.932,.014,STEM),(.85,.017,STEM)]
            rows=[]
            for j in range(15):
                t=j/14
                out=.034+.036*t**1.32
                gap=.007+.029*t**1.6
                z=mix(bottom,-.033,t)
                d=-.0189-.006*t-.005*t*t+.0045*smooth(1.-t*6)
                rows.append([(s*mix(gap,out,u),d+depth,z+.0022*(1.-u)) for u,depth,k in profile])
            grid(rows,lambda j,i:profile[i][2],True,rev=s<0,caps=True)
        # Flush bridge terminates the two branches within the lower grip.
        bridge=[(-.038,bottom+.005),(-.026,bottom+.011),(.026,bottom+.011),
                (.038,bottom+.005),(.031,bottom-.012),(-.031,bottom-.012)]
        cover=SUEDE if track else HIDE
        mould(radiused(bridge,.009,4),
              [(.88,.012,BLACK),(1.,.002,cover),(.977,-.015,cover),
               (.874,-.0197,cover),(.697,-.0216,cover),(.43,-.0222,cover)])

def wheel_hub():
    with part('Hub | horn button and enamel crest',group=1):
        if vintage:
            turned(0,-.022,0,[(.048,.042,BLACK),(.052,.008,STEM),(.052,-.0006,TITANIUM),
                     (.0514,-.0021,GLINT),(.0504,-.00284,BRUSHED),(.0493,-.0031,ALLOY),
                     (.038,-.0031,ALLOY),(.036,-.0027,GLINT),(.0355,-.0014,BLACK_ICE),(.0355,.001,BLACK)],72)
            turned(0,-.0239,0,[(.035,.0016,BLACK),(.035,-.003,STEM),
                     (.033,-.004,GRAIN),(.0301,-.0056,GRAIN),(.0188,-.0069,GRAIN)],48,cap=True)
            for a in arc(6,pi/6,tau+pi/6)[:-1]:
                x,z=.0434*cos(a),.0434*sin(a)
                turned(x,-.025,z,[(.0051,.001,BLACK),(.0051,-.0005,GLINT),
                       (.0043,-.0011,TITANIUM),(.0038,-.0011,BLACK_ICE)],18)
                turned(x,-.0272,z,[(.00387,.0014,TITANIUM),(.00381,.0006,GLINT),
                      (.00344,.0001,BRUSHED),(.00231,.0001,ALLOY),(.00196,.00032,BLACK)],12)
                button(x,-.02695,z,.00209,.00096,BLACK,6,.00016)
            crest(0,-.031,0,.0137)
        elif track:
            # Swollen cover corners continue the line of the contoured rim.
            form=[(-.065,-.031),(-.036,-.059),(.036,-.059),(.065,-.031),(.069,.007),
                  (.049,.047),(.027,.059),(-.027,.059),(-.049,.047),(-.069,.007)]
            outline=radiused(form,.022,6)
            sections=[(.92,.013,STEM),(1.05,-.012,CARBON),(1.059,-.019,BLACK),
                      (1.043,-.024,TITANIUM),(1.029,-.025,BRUSHED),(1.011,-.0254,BLACK),
                      (.992,-.0246,BLACK),(.985,-.026,NUBUCK),(.976,-.031,NUBUCK),
                      (.925,-.036,NUBUCK),(.875,-.0394,NUBUCK),(.829,-.0412,NUBUCK),
                      (.788,-.04186,WELT),(.772,-.04164,SUEDE),(.751,-.04229,SUEDE),
                      (.697,-.04285,SUEDE),(.48,-.0437,SUEDE),(.31,-.0441,SUEDE),
                      (.254,-.0441,SUEDE)]
            grid([[(p.x*sc,y,p.y*sc) for p in outline] for sc,y,k in sections],
                 lambda j,i:sections[j][2],True,caps=True)
            crest(0,-.04441,.0014,.0134)
        else:
            # Die-cast back shell, rolled grain cover and a narrow, dark
            # seam between the airbag pad and the upholstered horn face.
            turned(0,-.015,0,[
                (.061,.039,BLACK),(.068,.028,PAD),(.071,.018,PAD),(.071,.011,PAD),
                (.0694,.002,TITANIUM),(.068,-.002,GLINT),(.0667,-.003,BLACK_ICE),
                (.0661,-.012,GRAIN),(.0644,-.0172,GRAIN),(.061,-.0219,GRAIN),
                (.0585,-.0257,HIDE),(.055,-.0274,HIDE),(.0539,-.02764,TITANIUM),
                (.05345,-.02781,GLINT),(.053,-.0277,BLACK),(.0521,-.0266,BLACK_ICE),
                (.0518,-.0254,BLACK)],72,.997,.974,True)
            turned(0,-.015,0,[
                (.0515,-.023,GRAIN),(.0517,-.027,GRAIN),(.0508,-.0288,GRAIN),
                (.0491,-.0301,GRAIN),(.046,-.0308,GRAIN),(.0321,-.032,GRAIN),
                (.0184,-.0328,GRAIN)],72,.996,.981,True)
            crest(0,-.04792,.001,.0141)
            stamp(0,-.04755,-.03,.019,.004,4)

def controls():
    if vintage:return
    with part('Wheel | cast pods, membrane keys and drive control',group=1):
        for s in (-1,1):
            # Four separate keys with the outer two following the cast bevel.
            # The upper row rises toward the horn, as does the mould above it.
            if track:
                keys=[
                    ([(.08,.003),(.1,.003),(.1,.02),(.08,.022)],.09,.012,21,24),
                    ([(.101,.003),(.125,.003),(.118,.014),(.112,.018),(.101,.02)],.111,.0104,19,15),
                    ([(.08,-.010),(.1,-.0095),(.1,.002),(.08,.002)],.09,-.0039,18,28),
                    ([(.101,-.0095),(.13,-.007),(.125,.002),(.101,.002)],.113,-.0037,13,29)]
            else:
                keys=[
                    ([(.078,.0064),(.106,.0055),(.106,.023),(.078,.0278)],.092,.0165,17,23),
                    ([(.107,.0055),(.128,.0047),(.123,.015),(.115,.0218),(.107,.023)],.116,.0137,15,24),
                    ([(.078,-.012),(.106,-.011),(.106,.004),(.078,.005)],.092,-.0032,20,28),
                    ([(.107,-.011),(.135,-.0095),(.136,-.006),(.129,.003),(.107,.004)],.12,-.003,21,29)]
            for outline,x,z,left,right in keys:
                poly=radiused(outline,.00276,3)
                face=-.0244 if track else -.0247
                skin=STEM if track else BLACK_ICE
                mould([(s*p.x,p.y) for p in poly],
                      [(.96,face+.0066,BLACK),(1.,face+.0021,BLACK),
                       (.996,face+.00107,TITANIUM),(.964,face+.00068,skin),
                       (.881,face+.00019,skin),(.679,face,skin)])
                slot=left if s<0 else right
                width=.0148 if slot in (17,20,21,23,24) else .00932
                stamp(s*x,face-.00021,z,width,.00846 if track else .00934,slot)
            tube([(s*.079,-.02445,.0055 if not track else .00249),
                  (s*.105,-.02445,.00477 if not track else .0024),
                  (s*.126,-.02445,.00416 if not track else .0024)],.00046,BRUSHED,6)
            if track:
                # The pit rocker and a knurled, anodised drive selector
                # sit below each thumb, in independent carbon saddles.
                shape=[(.044,-.026),(.056,-.055),(.082,-.068),
                       (.095,-.054),(.096,-.022),(.065,-.017)]
                mould([(s*p.x,p.y) for p in radiused(shape,.012,4)],
                      [(.92,.01,BLACK),(1.,.004,STEM),(1.,-.017,CARBON),
                       (.919,-.02,CARBON),(.744,-.0218,CARBON)])
                if s<0:
                    with transform(local((-.0805,-.025,-.0454),(0,.337,0))):
                        turned(0,.0,0,[(.0132,.003,BLACK),(.0131,-.0003,TITANIUM),
                              (.0126,-.0018,BRUSHED),(.0119,-.0022,BLACK_ICE),
                              (.0112,-.0019,BLACK),(.0102,.0007,BLACK)],24,1.303,.485)
                        turned(0,-.001,0,[(.00977,.0012,BLACK),(.00972,-.003,OXBLOOD),
                              (.00907,-.0046,OXBLOOD),(.00802,-.0052,OXBLOOD),
                              (.00539,-.0056,OXBLOOD)],28,1.36,.536,True)
                        stamp(0,-.00683,.001,.0137,.00872,7)
                        tube([(x,-.00629,-.0079) for x in (-.0036,.0036)],.00043,BLACK_ICE,5)
                else:
                    x,z=.0786,-.0463
                    turned(x,0,z,[(.0189,-.0194,STEM),(.0191,-.0221,TITANIUM),(.0188,-.023,BLACK),
                        (.0165,-.0233,BLACK_ICE),(.0153,-.0228,GLINT),(.0147,-.0242,KNURL),
                        (.0146,-.0279,OXBLOOD),(.0143,-.0291,OXBLOOD),(.01344,-.0301,OXBLOOD),
                        (.0108,-.03042,OXBLOOD),(.0102,-.0301,BLACK_ICE),(.0098,-.0301,OXBLOOD),
                        (.0093,-.03042,OXBLOOD),(.0084,-.03063,OXBLOOD)],36,cap=True)
                    tube([(x,-.03063,z+r) for r in (.0107,.01348)],.00062,PORCELAIN,6)
                    stamp(x,-.03089,z,.0129,.0095,8)
                    # Reference positions on the fixed collar. The index
                    # belongs to the rotating red cap, not the metal trim.
                    for side in (-1,1):
                        stamp(x+.015*side,-.02383,z+.0078,.00452,.00452,14 if side<0 else 13)
        if not track:
            x,z=.087,-.057
            plate(x,-.006,z+.016,.031,.046,.023,.012,.0028,BLACK)
            turned(x,0,z,[(.021,-.012,STEM),(.021,-.0217,TITANIUM),(.0206,-.0224,ALLOY),
                           (.0203,-.02275,GLINT),(.01965,-.02273,TITANIUM),(.0191,-.02233,BLACK),
                           (.01854,-.02197,BLACK),(.01833,-.02362,KNURL),(.018,-.02669,GLINT),
                           (.0173,-.02723,BRASS),(.01669,-.02742,TITANIUM),(.01591,-.02725,BLACK_ICE),
                           (.0149,-.02744,PIANO),(.011,-.02796,PIANO)],40,cap=True)
            stamp(x,-.02828,z,.0238,.0106,12)
            tube([(x-.0027,-.02787,z+.0122),(x+.0027,-.02787,z+.0122)],.00052,LIGHT_GUIDE,6)

def paddles():
    pivot=local(PIVOTS[variant][:3],(-PIVOTS[variant][3],0,0))
    with part('Column | shroud, paddles and stalks'):
        with transform(pivot):
            lathe(0,.01,0,[(.038,.173),(.043,.125),(.047,.044),(.044,.037),(.038,.032),(.038,.006)],STEM,28,cap=True)
            for s in (-1,1):
                seq=[(.033*s,.113,.002),(.091*s,.1,.005),(.147*s,.083,.012),(.172*s,.07,.017)]
                tube(seq,.0087,BLACK,n=9)
                with transform(local((s*.176,.07,.017),(0,-s*.13,-s*.18))):
                    turned(0,0,0,[(.021,.011,STEM),(.026,.0055,STEM),(.026,-.0051,ABS),
                           (.0244,-.009,ABS),(.0227,-.0112,STEM),(.0168,-.0117,STEM)],24,.53,.589,True)
                    tube([(s*.0139,-.01156,.0076),(s*.0141,-.01174,0),(s*.0139,-.01156,-.0076)],
                         .00042,TITANIUM,n=5)
                    stamp(0,-.01196,.001,.012,.008,5 if s==-1 else 6)
                if vintage: continue
                q=.006 if track else .003
                shape=[(.111,-.039),(.128,-.044),(.139,.012),(.138,.054+q),(.126,.079+q),
                       (.116,.087+q),(.108,.084+q),(.106,.043)]
                # The lever pivots on the column carrier. The fingers curl
                # around the inner edge of the rim, clear of the fixed hinge.
                spine=[(.037,.081,-.001),(.066,.069,.002),(.092,.055,.006),(.107,.049,.008)]
                tube([(s*x,y,z) for x,y,z in spine],lambda i:(.012,.011,.009,.006)[i],
                     CARBON if track else STEM,8,axis=(0,0,1),factor=.71)
                tube([(.108*s,.048,z) for z in (-.009,.025)],.0046,TITANIUM,10,cap=True)
                for z in (-.008,.022):
                    tube([(.108*s,.048,z),(.108*s,.048,z+.0022)],.0052,BRUSHED,8)
                with control(1 if s<0 else 2):
                    blade=CARBON if track else BRUSHED
                    contour=radiused(shape,.0078,4)
                    # Pad reach is measured from the unturned hoop. The
                    # touring wheel's rounder rim sits slightly further aft.
                    contact=.00112 if track else .00189
                    # The blade curls in section to meet the pads of the
                    # index and middle fingers. Glyphs sit flush on the face.
                    rows=[]
                    profile=[(.919,.046,BLACK),(.984,.0447,BLACK),(1.,.043,blade),
                                  (1.,.0398,blade),(.989,.0389,BRUSHED),(.961,.03839,blade),
                                  (.928,.0381,blade),(.877,.0379,blade),(.503,.0376,blade)]
                    for scale,y,m in profile:
                        row=[]
                        for p in contour:
                            x=mix(.123,p.x,scale)
                            z=mix(.032,p.y,scale)
                            curve=.00076*((x-.121)/.016)**2+.00083*((z-.052)/.091)**2
                            row.append((s*x,y+curve-contact,z))
                        rows.append(row)
                    grid(rows,lambda j,i:profile[j][2],True,rev=s<0,caps=True)
                    stamp(.122*s,.03709-contact,.047+q,.0143,.0136,31 if s==-1 else 32)

def steering():
    wheel_rim()
    spokes()
    wheel_hub()
    controls()
    paddles()



def instrument_rings(x,r):
    """Deep painted barrel, matte anti-glare wall and turned front lip."""
    lip=TITANIUM if vintage else GLINT
    shell=STEM if vintage else BLACK_ICE
    scale=.72 if r<.04 else .85 if r<.052 else 1.
    n=48 if r<.04 else 64 if r<.052 else 76
    # Roll the metal lip into the barrel. The satin crown is only a hair
    # above the neighbouring dark chamfer so the glass sits in shadow.
    profile=[(.0082,.0016,BLACK),(.0082,-.0031,BLACK),(.0078,-.0121,shell),
             (.0071,-.0154,TITANIUM),(.0061,-.01657,lip),(.00536,-.01691,BRUSHED if vintage else ALLOY),
             (.00417,-.0168,lip),(.00317,-.01628,BLACK_ICE),(.00272,-.0151,BLACK),
             (.00258,-.0128,STEM),(.00196,-.00133,TITANIUM),(.001,-.00089,BRASS),
             (.0002,-.00039,BLACK)]
    rings=[]
    for dr,y,k in profile:
        depth=y*scale
        row=[]
        for a in arc(n)[:-1]:
            aim=x*depth*1.14
            row.append((x+aim+(r+dr*scale)*cos(a),depth,(r+dr*scale)*sin(a)))
        rings.append(row)
    grid(rings,lambda j,i:profile[j][2],True)
    # A short arc of raised bars is visible through each instrument lens.
    # Their chamfer is deliberately satin to avoid a bright flickering edge.
    if r>.04:
        # The speed scale can change units while driving. Only its zero and
        # end stops stay fixed. Its remaining marks live on the active face.
        count=9 if (vintage and x>0) or (not vintage and x==0) else (2 if x<0 else 4)
        first,last=(1.122,1.878) if not vintage and x>.08 else (.716,2.284)
        for t in arc(count-1,-pi*first,-pi*last):
            v=V((cos(t),0,sin(t)))
            across=V((-sin(t),0,cos(t)))
            centre=V((x,-.00062,0.))
            top=centre+r*.953*v
            bottom=centre+r*.871*v
            grid([[end+across*w+V((0,y,0)) for w,y in ((-.00059,.00032),
                    (-.00042,-.00029),(.00042,-.00029),(.00059,.00032))]
                    for end in (bottom,top)],lambda j,i:GLINT if i==1 else BRUSHED)

def gauge_hand(x,r,role,tip_only=False):
    """The game spins this assembly about the corresponding gauge centre."""
    with control(role):
        if tip_only: outline=[(.667,-.031),(.976,-.017),(.976,.018),(.667,.031)]
        else:
            outline=[(-.159,-.037),(.173,-.032),(.952,-.013),(.955,.012),
                     (.183,.029),(-.159,.035)]
        extrude([(x+u*r,z*r) for u,z in outline],-.0031,.00122,.00019,PORCELAIN if vintage else NEEDLE)
        p0=.686 if tip_only else .128
        extrude([(x+p0*r,.00116),(x+p0*r,.00008),(x+.949*r,0),(x+.946*r,.00045)],
                -.00337,.00049,.00012,PORCELAIN)
    if not tip_only:
        u=max(.00321,r*.125)
        turned(x,0,0,[(u,.0002,BLACK),(u,-.00412,BRUSHED),(u*.871,-.00487,BLACK_ICE),
                    (u*.539,-.00532,TITANIUM),(u*.42,-.00551,BRASS)],22,cap=True)
        button(x,-.00586,0,u*.28,.00122,BLACK_ICE if not vintage else ALLOY,12,.00024)

def leather_brow():
    # A rolled edge, upholstered upper and flocked inner return. The long
    # shoulder falls right into the upper dash instead of ending in midair.
    # Half outlines are taken from the centre to the outer lower corner.
    path=[
        [(0,.116),(.038,.114),(.075,.106),(.115,.096),(.151,.085),(.18,.076),
         (.198,.063),(.219,.037),(.232,.015),(.238,-.012),(.243,-.048),(.239,-.087),(.222,-.11)],
        [(0,.096),(.046,.097),(.062,.098),(.083,.107),(.097,.109),(.129,.106),
         (.18,.086),(.202,.074),(.222,.043),(.24,.006),(.242,-.006),(.231,-.053),
         (.216,-.074),(.198,-.094),(.165,-.107)],
        [(0,.104),(.068,.104),(.131,.103),(.192,.101),(.207,.1),(.219,.096),
         (.226,.087),(.23,.075),(.239,.011),(.248,-.059),(.248,-.078),(.241,-.102)]][variant]
    contour=cat([(-x,z) for x,z in path[:0:-1]]+path,3)
    casing=TANNED if vintage else SUEDE if track else DASH
    # The lower chamfer is polished only on the touring car. Suede and
    # black anodised metal wrap the aperture on the two starker dashboards.
    lip=BLACK_ICE if track else ALLOY if vintage else GLINT
    edge=NUBUCK if track else RIM_HIDE if vintage else GRAIN
    profile=[
        (.236,-.173,.832,casing),(.207,-.144,.895,casing),
        (.163,-.098,.979,casing),(.118,-.048,1.038,casing),
        (.074,-.016,1.061,casing),(.027,.001,1.078,casing),
        (-.009,.006,1.074,casing),(-.032,.006,1.063,casing),
        (-.048,.004,1.052,casing),(-.057,.0015,1.042,casing),
        (-.062,-.002,1.032,casing),(-.065,-.006,1.024,edge),
        (-.066,-.009,1.019,edge),(-.065,-.012,1.014,BROGUE),
        (-.0639,-.0139,1.003,lip),(-.0619,-.0149,.997,BLACK_ICE),
        (-.058,-.0157,.992,BLACK),(-.031,-.0174,.976,NUBUCK),
        (-.004,-.018,.963,NUBUCK),(.019,-.02,.958,BLACK)]
    def shape(x,z,depth,dh,scale):
        side=abs(x)/.243
        foot=smooth((.014-z)/.079)
        proud=side*side*(.018 if track else .041)
        wing=0.
        if not vintage:
            # Continued wings taper into the seam above each fascia vent.
            wing=smooth((abs(x)-.169)/.064)*smooth((dh+.036)/.04)
            wing*=1.-smooth((.016-z)/.053)
            wing*=.005 if track else .011
        # The projecting return curls back into the lower dash at the foot.
        # This removes the pointed loose tip seen across the passenger seat.
        turn=smooth((-.052-z)/.054)
        return V((x*scale*(1.-.023*turn),depth+proud-.007*foot+.037*turn,
                  z+dh+wing-.004*turn))
    rows=[[shape(x,z,d,h,w) for x,z in contour] for d,h,w,k in profile]
    grid(rows,lambda j,i:profile[j][3],chart=upholstery(rows))
    # A thin shadow break where the padded brow meets the recessed barrel.
    tube([p+V((0,-.00008,-.00018)) for p in rows[13]],.00064,BLACK,n=5)
    # A soft bottom rail receives the cluster. It also hides the open
    # lower ends of the leather brow when seen above the steering hub.
    points=[(-.236,-.075),(-.22,-.084),(-.179,-.089),(-.086,-.094),(0,-.098),
            (.086,-.094),(.179,-.089),(.22,-.084),(.236,-.075)]
    path=cat(points,3)
    sweep=[(.062,-.023,BLACK),(-.019,-.027,casing),(-.037,-.024,casing),
           (-.046,-.016,edge),(-.048,-.008,STEM),(-.045,-.004,BLACK),
           (-.041,0.,BLACK),(-.011,.005,BLACK),(.016,.004,BLACK)]
    grid([[(x,d+.031*(x/.24)**2,z+h) for x,z in path] for d,h,k in sweep],
         lambda j,i:sweep[j][2],rev=True)

def binnacle():
    mount=local((-.345,.583,.812 if variant==0 else .8),(-.348,0,0))
    with part('Binnacle | returned leather visor and dial barrels'):
        with transform(mount):
            leather_brow()
            # Inked faces are held in a shadowed die-cast box. Keep the
            # corners down behind the top roll where they meet the wings.
            plate(0,.039,-.012,.462 if vintage else .447,
                  .19 if vintage else .176,.057,.032,.0061,BLACK,6)
            plate(0,.017,-.004,.429,.169,.028,.03,.004,STEM,6)
            rib(0,.0013,0,.411,.157,.014,.026,.0044,CARBON if track else BLACK_ICE,5)
            uvface(0,0,0,.4,.15,DIALS,.023,7)
            if not track:
                clocks=[(180,108,4),(480,158,3),(780,108,5)] if not vintage else [
                    (94,71,5),(329,137,4),(631,137,3),(866,71,6)]
                for center,pixels,role in clocks:
                    x=(center-480)/2400
                    r=pixels/2400
                    instrument_rings(x,r)
                    gauge_hand(x,r,role,not vintage and role==3)
                for s in (-1,1):
                    for z in (-.054,.054):
                        screw(.184*s,-.00031,z,.00241)
    if track:
        with part('Wheel | flush shift guide and bonded lens',group=1):
            # One smoked lens only. The joint follows the crown's radius,
            # with a narrow elastomer seal and no raised switch housing.
            profile=[(.079,.0124,-.0147,SUEDE),(.0786,.0114,-.0196,BLACK),
                     (.0771,.0103,-.02072,STEM),(.076,.0094,-.02135,TITANIUM),
                     (.0748,.00868,-.02161,BLACK_ICE),(.073,.00748,-.02169,BLACK_ICE),
                     (.071,.0054,-.02164,BLACK)]
            grid([ring(0,y,.164,w,h,.44*h,6) for w,h,y,k in profile],
                 lambda j,i:profile[j][3],True)
            uvface(0,-.0219,.164,.072,.006,LED,.0024,6)

def vent(x,y,z,w,h,ang=0,horiz=True):
    """Roll the dash finish into a deep shadow box and louvred duct."""
    with transform(local((x,y,z),(-.224,0,ang))):
        lip=TITANIUM if track else BRUSHED
        metal=BRASS if vintage else TITANIUM
        shell=[(.043,-.021,-.015,DUCT),(.018,-.004,0.,BLACK),
               (.006,0.,0.,BLACK_ICE),(.001,0.,0.,BLACK_ICE),(-.0021,-.0017,-.0017,lip),
               (-.00362,-.00374,-.00374,lip),(-.0038,-.0052,-.0052,metal),
               (-.00367,-.00644,-.00644,BLACK_ICE),(-.00325,-.0087,-.0087,BLACK),
               (-.0016,-.01,-.01,DUCT),(.009,-.0103,-.0103,DUCT),
               (.017,-.0117,-.0134,DUCT),(.021,-.016,-.016,DUCT)]
        grid([ring(0,y0,0,w+dw,h+dh,.011+dh*.27,4) for y0,dw,dh,k in shell],
             lambda j,i:shell[j][3],True)
        plate(0,.022,0,w-.011,h-.011,.005,.006,.001,DUCT,2)
        count=round(h/.013) if horiz else round(w/.0155)
        for i in range(count):
            if horiz:
                zz=(i+.5-count*.5)*(h-.011)/count
                # A shallow camber catches a narrow line of reflected sky.
                section=[(.016,-.0037,DUCT),(-.001,-.00141,BLACK),
                         (-.00316,-.00113,STEM),(-.00434,-.0007,TITANIUM),
                         (-.00459,.00025,metal),(-.00391,.00116,STEM),
                         (-.0022,.00169,STEM),(.003,.00177,BLACK),(.016,.00038,DUCT)]
                half=w*.5-.0049
                rows=[[(a*half,d0+.0021*a*a,zz+dz) for d0,dz,k in section]
                      for a in (-1.,-.58,0.,.58,1.)]
                grid(rows,lambda j,q:section[q][2],rev=True)
            else:
                xx=(i+.5-count*.5)*(w-.012)/count
                # The vane turns gradually into the low pressure plenum.
                blade=[(-.0081,.015,DUCT),(-.0061,.004,BLACK),
                       (-.0024,-.0027,STEM),(-.00141,-.0042,TITANIUM),
                       (-.00063,-.00472,TITANIUM),(.00057,-.00462,STEM),
                       (.00133,-.00391,STEM),(.00163,-.0026,BLACK),
                       (.0003,.0075,DUCT),(-.0034,.015,DUCT)]
                grid([[(xx+x,d,v) for x,d,k in blade] for v in (-(h-.009)*.5,(h-.009)*.5)],
                     lambda j,q:blade[q][2])
        if horiz:
            for t in ((-.18,.18) if w>.19 else (0,)):
                plate(w*t,-.0051,0,.0063,h-.012,.0031,.002,.001,BLACK_ICE,2)
                turned(w*t,-.008,0,[(.012,.003,STEM),(.012,.0006,metal),
                       (.0115,-.001,BRUSHED),(.0102,-.00169,BLACK_ICE),
                       (.0081,-.0018,KNURL)],16,.419,.43,True)
        else:
            plate(0,-.0066,.001,w-.016,.0039,.003,.0017,.00067,BLACK_ICE,2)
            tube([(-(w-.018)*.5,-.00813,.001),((w-.018)*.5,-.00813,.001)],.00058,TITANIUM,5)
            turned(-.022,-.009,.001,[(.0132,.003,STEM),(.0132,-.0001,TITANIUM),
                   (.0125,-.00161,BRUSHED),(.0115,-.0026,BLACK_ICE),
                   (.0088,-.00276,KNURL)],20,.461,.46,True)

def side_vents():
    with part('Climate | driver vent and demisters'):
        driver_duct()
        if track:turbine(-.036,.546,.789,-.213)
        elif not vintage:clock_ducts()
        # Recessed demister outlets and speaker grills on upper leather.
        for s in (-1,1):
            with transform(local((.582*s,.721,.788),(-1.414,0,-s*.251))):
                lathe(0,0,0,[(.051,.004),(.049,-.003),(.046,-.0037),(.044,-.0022)],STEM,26,.684,.89)
                uvface(0,-.00246,0,.093,.062,SPEAKER,.031,7)

def instruments_top():
    if track:
        # A continuous light strip is tucked into the upper edge of the
        # centre outlet. The four live warnings share one unbroken lens.
        with part('Stack | integrated vent crown and telltales'):
            with transform(local((.102+NAV_SHIFT,.571,.814),(-.224,0,-.204))):
                shell=[(.187,.137,.065,-.082),(.132,.17,.062,-.064),
                       (.094,.204,.056,-.035),(.064,.229,.05,-.012),
                       (.031,.241,.043,.009),(.012,.25,.038,.019),
                       (.001,.253,.034,.021),(-.0017,.251,.032,.0216),
                       (-.0038,.247,.0299,.0216),(-.0041,.245,.0288,.0217),
                       (-.0035,.242,.0274,.0217),(-.0021,.239,.0261,.0217)]
                grid([ring(0,y,h*.5+z,w,h,.011,4) for y,w,h,z in shell],
                     lambda j,i:SUEDE if j<7 else [TITANIUM,BLACK_ICE,BLACK_ICE,BLACK][j-7],True)
                plate(0,.00146,.0347,.24,.0262,.0088,.008,.0015,BLACK_ICE,4)
                for j,m in enumerate((ABS_LAMP,TC_LAMP,BRAKE_LAMP,RAIN_LAMP)):
                    x=(j-1.5)*.0457
                    stamp(x,-.00324,.03236,(.022,.019,.027,.023)[j],.0116,39+j)
                    uvface(x,-.00322,.0413,.0155,.0029,m,.00128,3)
        return
    with part('Stack | power delivery and lateral load' if vintage else 'Stack | dashboard chronograph'):
        for i,k in enumerate((PRESSURE,VOLT) if vintage else (CHRONO,)):
            radius=.034 if vintage else .042
            x=.093+(i-.5)*.093 if vintage else .09
            y=.64-(i-.5)*.015 if vintage else .639
            with transform(local((x,y,.828 if vintage else .847),(-.328,0,-.238))):
                shell=[(radius+.001,.123),(radius+.005,.095),(radius+.009,.05),
                       (radius+.009,.016),(radius+.008,.002),(radius+.006,-.003),
                       (radius+.004,-.003),(radius+.001,.003)]
                lathe(0,0,0,shell,lambda j,i:BLACK if j>=5 else HIDE,42)
                # Fold the plinth behind the glass. Its forward return must
                # stay inside the barrel even at the bottom of the clock.
                cradle=[(-.154,1.259,.092,.081),(-.115,1.255,.087,.08),
                        (-.093,1.194,.081,.078),(-.074,1.138,.075,.073),
                        (-.062,1.074,.070,.062),(-.054,1.052,.068,.058),
                        (-.05,1.036,.068,.056),(-.045,1.023,.069,.056),
                        (-.042,1.031,.069,.056),(-.027,1.038,.069,.056),
                        (-.019,1.037,.069,.056)]
                grid([[(radius*width*sp(cos(t),.682),bias+depth*sp(sin(t),.702),z)
                       for t in arc(20)[:-1]] for z,width,bias,depth in cradle],
                      lambda j,i:BLACK_ICE if j in (6,8) else BRASS if j==7 else DASH,True)
                turned(0,0,0,[(radius+.0035,.005,BLACK),(radius+.0035,-.002,BRUSHED),
                       (radius+.0026,-.0043,BRIGHT),(radius+.0015,-.0048,BRASS),
                       (radius+.0001,-.0046,BLACK_ICE),(radius-.00056,-.003,TITANIUM),
                       (radius-.00061,.002,BLACK)],44)
                uvface(0,0,0,radius*2,radius*2,k,radius*.997,9)
                if not vintage:
                    for t in arc(12)[:-1]:
                        # The printed minute track sits below applied metal indices.
                        with transform(local((radius*.989*cos(t),-.0017,radius*.989*sin(t)),(0,-t,0))):
                            plate(-.0021,0,0,.0056,.0017,.00142,.00064,.00026,BRASS,1)
                    with transform(local((0,.01,radius+.0086),(-pi/2,0,0))):
                        turned(0,0,0,[(.0061,.005,BRUSHED),(.0061,-.0005,BLACK),
                             (.0048,-.001,KNURL),(.0048,-.0049,BRASS),(.0042,-.0056,BRASS)],16,cap=True)

def defrost_grilles(xsec):
    """Two low slots let the demister duct follow the upholstered top roll."""
    # The upper pad has a shallow angle between .816 and .895 m. Trace its
    # actual surface with eased ends at both the speaker and the centre rib.
    for signum in (-1,1):
        def sample(t,u,h):
            v=mix(.059,.624,t)
            end=smooth(min(t,1.-t)*17.)
            depth=.889-.047*v*v/.3894+.019*u*(.397+.603*end)
            z=mix(.772,.782,clamp((depth-.816)/.079,0,1))
            return V(xsec(v*signum,depth,z+h))
        ts=[0.,.006,.019,.037]+[j/16 for j in range(1,16)]+[.963,.981,.994,1.]
        shape=[(-1.16,-.003,DASH),(-1.117,.00242,WELT),
               (-1.,.00325,STEM),(-.89,.00325,BLACK_ICE),(-.84,.00176,DUCT),
               (.84,.00176,DUCT),(.89,.00322,BLACK_ICE),(1.,.00325,STEM),
               (1.09,.00241,WELT),(1.142,-.003,DASH)]
        grid([[sample(t,u,h) for u,h,_ in shape] for t in ts],
             lambda j,i:shape[i][2],rev=signum==1)
        for u in (-.43,-.03,.37):
            blade=[(u-.082,.0012,BLACK),(u-.056,.0037,STEM),
                   (u+.002,.0042,TITANIUM),(u+.044,.00347,BLACK),(u+.056,.00136,BLACK)]
            grid([[sample(t,q,h) for q,h,_ in blade] for t in ts[1:-1]],
                 lambda j,i:blade[i][2],rev=signum==1)
        for j in range(17):
            t=.026+j*.059
            tube([sample(t,u,.0025) for u in (-.91,.91)],.00093,STEM,n=5)

def dashboard():
    with part('Dash | rolled upper pad'):
        # Parametric curved pad with a returned knee bolster.
        def xsec(v,y,z):
            a=smooth((abs(v)-.63)/.37)
            if track:
                # A shallow recess in the knee roll receives the lower part
                # of the tall, driver-facing navigation bezel.
                x=.811*v-NAV_SHIFT
                setback=smooth((x+.08)/.05)*smooth((.294-x)/.049)
                y+=.033*setback*smooth((z-.582)/.053)*smooth((.733-z)/.044)
            return (.811*v,y-.102*v*v+.024*cos(v*pi*2.7),z+.025*v*v+.017*a)
        upper=SUEDE if track else DASH
        lower=TANNED if vintage else HIDE if track else SADDLE
        field=VENEER if vintage else CARBON if track else BURL
        # A rolled hide upper, a fine polished return, a recessed warm guide
        # and a separately upholstered bolster trace the top of the fascia.
        prof=[(1.122,.761,upper),(.984,.782,upper),(.895,.782,upper),(.816,.772,upper),
              (.694,.752,upper),(.645,.7425,upper),(.601,.734,upper),(.585,.729,upper),
              (.582,.726,WELT),(.584,.723,BRUSHED),(.581,.722,TITANIUM),(.58,.721,BLACK),
              (.584,.719,LIGHT_GUIDE),(.584,.7174,BLACK_ICE),(.579,.714,field),(.557,.709,field),
              (.531,.701,field),(.514,.692,TITANIUM),(.512,.691,BRASS if not track else BRUSHED),
              (.512,.689,BLACK),(.518,.686,BLACK),(.509,.682,lower),(.497,.678,lower),
              (.49,.669,lower),(.488,.658,lower),(.491,.648,lower),(.5,.641,BROGUE),
              (.52,.638,BLACK),(.533,.622,field),(.536,.61,BLACK),(.513,.609,TITANIUM),
              (.505,.605,BRUSHED),(.505,.599,STEM),(.531,.594,STEM),(.538,.583,BLACK),
              (.517,.574,lower),(.504,.554,lower),(.512,.49,HIDE),(.528,.445,HIDE),
              (.543,.434,STEM),(.582,.42,BLACK),(.675,.413,BLACK),(.748,.387,BLACK)]
        samples=[i/21 for i in range(-21,22)]
        rows=[[xsec(t,y,z) for t in samples] for y,z,k in prof]
        finishes=[k for y,z,k in prof]
        grid(rows,lambda j,i:finishes[j],rev=True,chart=upholstery(rows))
        # The lower pad and window-side demister panel meet at one recess.
        tube([xsec(t,.785,.76862) for t in samples],.00097,BLACK,n=5)
        defrost_grilles(xsec)
    side_vents()
    instruments_top()
    if vintage:strale_furniture()
    elif track:falco_spine()
    else:corsa_shelf()
    with part('Centre | rally trip counter' if vintage else 'Centre | climate and navigation stack'):
        if vintage:
            vent(.069,.475,.604,.279,.069,-.186,True)
            with transform(local(STRALE_DECK,(-.245,0,-.188))):
                rib(0,-.0022,0,.301,.124,.006,.014,.0021,BRASS,4)
                plate(0,-.006,0,.278,.095,.013,.009,.0018,BLACK_ICE)
                rib(0,-.013,0,.272,.091,.012,.008,.0024,INOX)
                rib(0,-.0135,0,.185,.08,.008,.006,.003,TITANIUM,3)
                uvface(0,-.0134,0,.178,.073,RADIO,.004,4)
                for s in (-1,1):
                    turned(.112*s,0,0,[(.0185,-.011,BRUSHED),(.0184,-.0141,BRIGHT),(.0178,-.015,BLACK_ICE),
                           (.0166,-.015,KNURL),(.0162,-.026,BRIGHT),(.0153,-.027,CHAMFER),
                           (.0129,-.027,BLACK_ICE),(.0119,-.0266,PIANO)],28,cap=True)
                    tube([(.111*s,-.0278,.001),(.102*s,-.0279,.01)],.00082,PORCELAIN,5)
        else:
            stack=(.103+NAV_SHIFT,.512,.733) if track else (.126,.505,.749)
            with transform(local(stack,(-.138 if track else -.275,0,-.204 if track else -.246))):
                w=.252 if not track else .223
                h=w*.518
                # The glass returns directly into a flush carrier. Rolled
                # shadow reveal first, then a short satin chamfer at its rim.
                profile=[(.169,.031,.062,-.075),(.098,.046,.052,-.038),
                         (.061,.046,.042,-.011),(.009,.034,.031,0.),
                         (.003,.029,.026,0.),(.001,.026,.023,0.),
                         (-.00197,.024,.021,0.),(-.0034,.022,.018,0.),
                         (-.0048,.02,.016,0.),(-.00551,.017,.014,0.),
                         (-.00564,.014,.011,0.),(-.00535,.012,.009,0.),
                         (-.0043,.009,.007,0.),(-.00241,.008,.006,0.)]
                grid([ring(0,y,z,w+dw,h+dh,.0126+dw*.15,5) for y,dw,dh,z in profile],
                     lambda j,i:((SUEDE if track else DASH),HIDE,HIDE,HIDE,BLACK,
                                 BLACK,BLACK_ICE,TITANIUM,BRUSHED,TITANIUM if track else BRASS,
                                 BLACK_ICE,BLACK_ICE,BLACK)[j],True)
                plate(0,.0001,0,w+.019,h+.016,.005,.012,.0012,BLACK_ICE,5)
                uvface(0,-.00255,0,w,h,RADIO,.008,6)
                # The two knurled crowns sit below the glass, in a recessed
                # switch bank. Each has a turned satin shoulder and an index.
                z=-h*.5-.0217
                plate(0,-.0012,z,w+.016,.041,.0136,.012,.0023,BLACK_ICE,3)
                for s in (-1,1):
                    x=s*(w*.5-.014)
                    turned(x,0,z,[(.0181,-.0074,BLACK),(.0181,-.0087,TITANIUM),
                                  (.0175,-.0094,KNURL),(.0174,-.0178,BRUSHED),
                                  (.0169,-.0188,GLINT),(.0161,-.0193,ALLOY),
                                  (.0151,-.0192,BLACK_ICE),(.0147,-.0186,BLACK),
                                  (.0138,-.0187,STEM),(.0119,-.0193,STEM),
                                  (.0087,-.01931,STEM)],32,cap=True)
                    tube([(x-.51*s*t,-.01951,z+.861*t) for t in (.009,.0136)],.0008,PORCELAIN,6)
                    stamp(x,-.01957,z-.0005,.0169,.0152,51 if s<0 else 52)
                switchgear(z)
            if track:
                vent(.102+NAV_SHIFT,.571,.814,.279,.041,-.204,False)


def glass_pt(u,t):
    # u in [-1,1], t along windshield rail, lower glass to headliner.
    width=.815-(.197 if not vintage else .178)*t
    h=mix(.773+.058*u*u,1.331-.061*u*u,t)
    depth=mix(1.02-.409*u*u,.19-.18*u*u,t)
    return V((u*width,depth+.029*sin(pi*t),h+.009*sin(pi*t)))

def envelope():
    with part('Glass | laminated windscreen and side lights',SCREEN,2):
        grid([[glass_pt(i/16,j/12) for i in range(-16,17)] for j in range(13)])
        for s in (-1,1):
            # Lower the etched portion inside the weatherstrip. The opaque
            # frit would otherwise be visible as a strip of teeth above
            # the door skin when the camera looked sideways at the glass.
            def door_glass(t):
                return glass_pt(s,t)+V((.015*s,0,-.041))*max(0.,1-t/.19)**2
            grid([[door_glass(j/9)-V((0,l,0)) for l in (.0,.14,.53,1.31)] for j in range(10)],
                 GLASS,rev=s==1)
    with part('Body | safety frame and weatherstrips'):
        for s in (-1,1):
            for shift,r,k,ratio in ((.007,.026,HEADLINER,1.),(.024,.008,HIDE,.96),(.036,.004,BLACKOUT,1.),(-.008,.014,PAINT,1.)):
                tube([glass_pt(s,i/14)+V((0,-shift,-shift*.47)) for i in range(15)],lambda i:r*(1.14-.35*sin(i*pi/14)),k,n=10,factor=ratio)
            tube([glass_pt(s*(.972-.013*(1-i/15)),i/15)+V((0,-.01,-.011)) for i in range(16)],.0084,BLACK,n=6)
            tube([glass_pt(s,i/14)+V((-.022*s,-.017,-.015)) for i in range(15)],.00106,BROGUE,n=5)
            # Individual speaker housings sit at the base of the pillars.
            p=glass_pt(s,.13)+V((-.022*s,-.073,-.031))
            if variant==0:
                # The touring car's carrier shares this station. Nest its
                # circular tweeter on the cabin side of the door seal.
                p+=V((-.034*s,-.019,0))
            panel=[[(s*x,y,z) for x,y,z in row] for row in [
                [(.774,.612,.857),(.794,.532,.826),(.781,.39,.803),(.769,.24,.805)],
                [(.746,.637,.817),(.751,.514,.79),(.754,.4,.789),(.753,.24,.803)],
                [(.729,.642,.743),(.723,.554,.749),(.72,.39,.759),(.723,.24,.776)]
            ]]
            grid([cat(row,3) for row in panel],SUEDE if track else HIDE)
            tube(cat(panel[1],3),.00156,TITANIUM,6,axis=(1,0,0))
            with transform(local(p,(-.233,0,-s*.54))):
                pillar_audio()
        tube([glass_pt(i/20,1) for i in range(-20,21)],.016,BLACK,n=8)
        profile=[(.207,1.338),(.192,1.316),(.171,1.298),(.123,1.287),(-.012,1.272),(-.122,1.277),(-.357,1.272)]
        grid([[(.632*t,y-.18*t*t,z-.059*t*t) for t in (i/20 for i in range(-20,21))] for y,z in profile],HEADLINER)
        for s in (-1,1):
            # Visor pivots sit just inside the headlining.
            with transform(local((s*.322,.017,1.259),(1.54,0,-s*.152))):
                plate(0,0,0,.396,.125,.021,.022,.0045,NUBUCK)
                rib(0,.011,0,.374,.106,.007,.015,.0018,BLACK)
            tube([(s*.12,-.015,1.258),(s*.13,.057,1.263),(s*.179,.067,1.269)],.0059,TITANIUM,8)
        # A low rubber return seats the windshield without a high crossbar.
        sill=[(-.026,-.008,HIDE),(-.014,-.001,WELT),(-.008,.0038,BLACK),
              (-.006,.0044,BROGUE),(-.004,.0043,BLACK),(.002,.0031,BLACKOUT),
              (.006,.004,BLACK),(.014,.0013,STEM),(.03,-.007,BLACK)]
        grid([[glass_pt(j/30,0)+V((0,y,z)) for y,z,k in sill]
              for j in range(-30,31)],lambda j,i:sill[i][2],rev=True)

def mirrors():
    with part('Rear view | frameless dimming mirror'):
        w=.218 if not vintage else .201
        h=.055 if not vintage else .06
        y=.236
        z=1.257 if not vintage else 1.253
        x=-.047
        tube([(x,y+.024,z),(x,y+.05,z+.021),(x*.67,.267,1.287),
              (x*.67,.254,1.305),(x*.68,.225,1.316)],.0103,BLACK,n=9)
        plate(x*.68,.225,1.322,.051,.056,.026,.008,.003,STEM)
        tube([(x*.68,.233,1.308),(x*.68,.202,1.329),(x*.64,.158,1.333)],.0046,BLACK,n=5)
        with transform(local((x,y,z),(.096,.082,-.262))):
            # Rotation around vertical aims the glass back at the driver.
            r=.0175 if vintage else .0128
            # Bonded dimming glass. No proud cover around the viewing area.
            # The stem carries a tapered backshell, with only the polished
            # glass edge and the narrow black busbar visible from the seat.
            section=[(.033,-.074,-.021,BLACK),(.027,-.03,-.01,STEM),
                     (.019,-.008,-.002,STEM),(.009,.0016,.0017,BLACK),
                     (.0044,.0032,.0032,BLACK),(.0018,.0038,.0036,BLACK_ICE),
                     (.00024,.0036,.0034,TITANIUM if vintage else BLACK_ICE),
                     (-.00043,.0028,.0027,BRUSHED if vintage else TITANIUM),
                     (-.00062,.0017,.00164,BLACK_ICE),(-.00058,.00073,.00067,BLACK),
                     (-.00022,-.00041,-.00041,BLACK)]
            grid([ring(0,d,0,w+dw,h+dh,r+dh*.34,7) for d,dw,dh,m in section],
                 lambda j,i:section[j][3],True)
            uvface(0,-.00015,0,w,h,REAR,r,9)
            if vintage:
                # The analogue model keeps a slim mechanical dipping lever.
                plate(0,.006,-.0301,.024,.0081,.013,.0034,.0011,STEM,3)
    with part('Mirrors | folded stems, housings and anti-glare glass'):
        for s in (-1,1):
            # Keep the door foot in the corresponding coachwork's socket.
            # Only the carrier rides the persistent fold or breakaway joint.
            mount=(.426,.511,.346)[variant]
            height=(.966,.936,.948)[variant]
            # The fixed foot rises from a moulded boot. Keep a smooth cap
            # around the pivot even if a mirror detaches from its stalk.
            root=.816 if variant==0 else .805
            radius=.037 if variant==0 else .045
            collar=[
                (root,.796,radius,BLACK), (root,.809,radius,STEM),
                (root+.002,.814,radius*.987,TITANIUM), (root+.004,.817,radius*.974,BLACK),
                (root+.005,.819,radius*.968,BLACK_ICE),(.829,height-.107,.0329,BLACK_ICE),
                (.834,height-.098,.0291,STEM),(.835,height-.094,.0274,BLACK),
                (.835,height-.092,.0263,TITANIUM),(.835,height-.091,.0258,BLACK_ICE),
                (.835,height-.084,.0241,BLACK_ICE),(.835,height-.081,.0204,BLACK_ICE),
                (.835,height-.079,.013,BLACK)]
            grid([[(s*x+r*cos(a),mount+.03+r*1.12*sin(a),h)
                   for a in arc(18)[:-1]] for x,h,r,k in collar],
                 lambda j,i:collar[j][3],True,caps=True)
            holder.control=9 if s<0 else 10
            x=((.978,.995,.959)[variant]-(.012 if s<0 else .004))*s
            # The far glass needs a steeper inward rake and a longer sweep
            # aft to keep its inner edge clear of the right-hand pillar.
            y=(.479,.504,.462)[variant] if s<0 else (.369,.402,.374)[variant]
            z=height-(.007 if s<0 else (.02,.012,.017)[variant])
            # Pass under the optically active area, then turn up into the
            # painted shell behind the glass. The stem stays hidden even
            # through the lower inboard corner from the driver's seat.
            path=[(.825*s,mount+.024,height-.091),(.839*s,mount+.037,z-.088),
                  (.861*s,mix(mount+.047,y+.083,.72),z-.082),
                  (x-.043*s,y+.08,z-.064),(x-.008*s,y+.078,z-.04)]
            tube(cat(path,3),lambda j:(.024,.023,.021,.020,.019,.0185,.018,.019,.02,
                 .022,.024,.026,.027)[j],BLACK_ICE,n=14,factor=.79)
            yaw=.362 if s<0 else -.533
            with transform(local((x,y,z),(-.104 if s<0 else -.071,-s*.068,yaw))):
                w=.218 if not track else .204
                h=.112 if not vintage else .124
                rad=.027 if not vintage else .025
                rows=[]
                for d,k in ((.126,.04),(.118,.328),(.097,.656),(.063,.918),(.035,1),(.014,1.046),(.002,1.033),(-.0014,1.012),(-.0016,.989),(.003,.963)):
                    rows.append(ring(.012*s*k,d,.004*k,w*k,h*k,rad*k,5))
                grid(rows,lambda j,i:(BLACK if j>=6 else
                     (PAINT if sin((i+.5)*tau/24)>0 else BLACK_ICE)),True,caps=False)
                uvface(.012*s,.0033,.004,w*.966,h*.963,SIDE,rad*.96,6)
                plate(.005*s,.076,-.023,.172,.037,.021,.015,.003,BLACK)
            holder.control=0

def hood_point(u,y):
    # Exterior surfaces, sampled from hand-faired centre and shoulder profiles.
    a=abs(u)
    w=(.915 if vintage else .948)-.057*smooth((y-1.6)/.65)
    center=([.733,.742,.728,.707,.675,.642,.605,.528],
            [.761,.728,.682,.641,.613,.589,.55,.497],
            [.75,.737,.721,.703,.674,.643,.612,.572])[variant]
    q=clamp((y-.9)/.2,0,6.999)
    mid=mix(center[int(q)],center[int(q)+1],q%1)
    shoulder=mix(.855,.892,smooth((y-.9)/.35))-.023*smooth((y-1.39)/.36)-.244*smooth((y-1.62)/.6)
    shoulder-=(.032,.049,.071)[variant]
    bulge=exp(-((a-.81)/(.17 if track else .23))**2)
    height=mix(mid,shoulder,bulge)-.019*a**2-.085*smooth((a-.88)/.12)
    return V((w*u,y,height))

def hood():
    with part('Bonnet | fender returns, lid shut lines and washer nozzles',PAINT):
        # Reserve fine sections for the fender crowns and the shut lines.
        # The flatter central sheet needs fewer lateral samples.
        section=[i*.08 for i in range(6)]+[.48+.026*i for i in range(21)]
        samples=[-u for u in section[:0:-1]]+section
        grid([[hood_point(u,.873+j*.0456) for u in samples] for j in range(31)])
        for s in (-1,1):
            tube([hood_point(s*(.604+.087*j/40),.97+.0305*j) for j in range(41)],.00194,PANEL_GAP,n=5,axis=(0,0,1))
            if vintage:
                # The raised lamp doors change the sight line of the '82.
                def lid(q,t):
                    a=abs(q)
                    x=.586+.147*q*(1-.025*t*t)
                    y=1.38+.456*t-.008*a**6
                    z=.724+.156*t+.031*sin(t*pi)-.013*a*a-.01*a**10
                    return V((x*s,y,z))
                rows=[[lid(i/8,j/10) for i in range(-8,9)] for j in range(11)]
                grid(rows,PAINT,rev=s<0)
                for q in (-1,1):
                    top=[lid(q,j/10) for j in range(11)]
                    lip=[p+V((q*s*.0018,.0,-.007)) for p in top]
                    grid([top,lip],PAINT)
                    grid([lip,[(p.x,p.y,.652) for p in lip]],PANEL_GAP)
                    tube(top,.0015,PANEL_GAP,n=4,axis=(1,0,0))
                for j in (3,4,5):
                    tube([lid(i/8,j/10)+V((0,0,.001)) for i in range(-5,6)],
                         .0027,PANEL_GAP,n=5,axis=(0,0,1),factor=.557)
                tube(rows[0],.0024,PANEL_GAP,n=5)
            if track:
                for j in range(4):
                    pts=[hood_point(s*(.276+i*.046),1.147+.049*j+.009*i)+V((0,0,.009)) for i in range(7)]
                    tube(pts,.0075,BLACK,n=5)
    with part('Wipers | bonded rubber and bowed springs'):
        for side in range(2):
            base,reach,lo,hinge=(.091,.806,.012,(-.042,.002)) if side else (.102,.892,.037,(-.652,.012))
            case,edge=(ARM_R,BLADE_R) if side else (ARM_L,BLADE_L)
            def rail(x,t,h):
                a=(hinge[0]+x*cos(lo)-t*sin(lo))/.815
                b=(hinge[1]+x*sin(lo)+t*cos(lo))/.974
                return glass_pt(a,b)+V((0,.527,.85))*h
            # Keep each vertex's physical wipe-plane coordinates under the
            # curved moulding. The shader advances each joint as a unit.
            def profiled(rows,finish):
                points=[[rail(*p) for p in row] for row in rows]
                grid(points,finish,close=True,caps=True,uv=lambda i,j:rows[j][i][:2])
            def beam(path,finish,n=8,e=.53):
                cross=[(sp(cos(a),e),sp(sin(a),e)) for a in arc(n)[:-1]]
                profiled([[(x,t+u*w,y+v*h) for u,v in cross] for x,t,y,w,h in path],finish)
            def collar(x,t,profile,finish,n=14):
                profiled([[(x+r*cos(a),t+r*sin(a),h) for a in arc(n)[:-1]]
                          for r,h in profile],finish)

            # The neck of the rubber insert flexes under a tapered spring.
            # The contact edge has the same exact radius as the wet mask.
            ts=[0.,.009,.022]+[j/12 for j in range(1,12)]+[.978,.991,1.]
            def strip(t):
                x=mix(base,reach,t)
                center=sin(pi*t)
                tip=smooth(min(t,1.-t)*46.)
                scale=(.757+.243*center)*(.397+.603*tip)
                rise=(.737+.263*center)*(.31+.69*tip)
                return x,center,scale,rise
            sections=[strip(t) for t in ts]
            beam([(x,0,.0021,.00109*w,.00199) for x,c,w,q in sections],edge,6,.86)
            beam([(x,0,.00445,.0047*w,.0016*q) for x,c,w,q in sections],edge)
            # Moulded spoiler with a rounded leading edge and low trailing
            # edge. A thin exposed ledge catches light along the spring.
            foil=[(-.0058,.005),(-.0038,.0038),(.0043,.0039),(.0057,.0049),
                  (.0054,.0056),(.0038,.0068),(.0007,.0094),
                  (-.0016,.0123),(-.00248,.0121),(-.0048,.0071)]
            profiled([[(x,u*w,.0041+(v-.0041)*q) for u,v in foil]
                      for x,c,w,q in sections],case)
            beam([(x,.0041*w,.00504,.0012*w,.00079*q) for x,c,w,q in sections],case,6,.82)

            mid=mix(base,reach,.539)
            # End caps and a sprung bridge with the release tab on its spine.
            for x0,d in ((base,1),(reach,-1)):
                beam([(x0+d*x,t,h,w,r) for x,t,h,w,r in (
                    (.0004,0,.0043,.00195,.00137),(.002,0,.0054,.0032,.00241),
                    (.005,0,.0058,.00415,.0031),(.009,0,.00625,.00461,.00333))],edge,8,.78)
            beam([(mid+x,-.0009,h,w,r) for x,h,w,r in (
                (-.034,.0081,.00437,.00218),(-.029,.0094,.0076,.0048),
                (-.024,.0105,.0083,.0066),(-.013,.011,.00852,.0071),(.011,.011,.0084,.0068),
                (.022,.0104,.0077,.0061),(.026,.0096,.0058,.0036),(.032,.009,.0036,.0019))],edge,8)
            beam([(mid+x,-.002,.0159,w,h) for x,w,h in (
                (-.023,.0037,.0012),(-.017,.0068,.0033),(-.014,.0068,.0036),
                (.006,.0068,.0034),(.011,.0056,.0023),(.013,.003,.00144))],case,8)
            collar(mid-.003,-.002,[(.0031,.0177),(.0031,.0196),(.00275,.0203)],edge,12)
            collar(mid-.003,-.002,[(.00197,.0199),(.00197,.02041)],case,10)
            # The spindle is fixed to the scuttle. A die-cast pivot cap,
            # two shoulders and the thin pressed arm overlap without a gap.
            collar(0,0,[(.0147,-.002),(.0147,.002),(.0136,.005),
                        (.0128,.006),(.012,.0082)],edge,16)
            collar(0,0,[(.0106,.0062),(.0106,.0145),(.0097,.0163),
                        (.0084,.0172),(.0071,.0175)],case,16)
            collar(0,0,[(.0067,.0165),(.0067,.01791),(.00593,.01862)],edge,14)
            collar(0,0,[(.00454,.01813),(.00454,.01883),(.00403,.01931)],case,6)
            beam([(-.006,0,.011,.0062,.003),(.0,0,.011,.0097,.0045),(.022,.0004,.012,.0095,.0045),
                  (.05,.0004,.013,.0085,.00438),(.073,.0004,.0139,.0078,.0039),
                  (.08,0,.0145,.0071,.00324),(.088,-.001,.0148,.0054,.00271)],case,12,.537)
            beam([(.051,.0004,.0132,.00866,.00447),(.053,.0004,.0133,.00877,.00449)],edge,10)
            for x in (.02,.064):
                collar(x,.00022,[(.003,.0161),(.003,.0177),(.00264,.018)],edge,10)
            path=[(.076,.00015,.014,.00668,.00277),(.094,-.0001,.0156,.00656,.00271),
                  (.113,-.002,.0165,.00619,.0026),(.147,-.008,.0187,.0053,.0021),
                  (.19,-.0118,.0206,.0049,.0019),(.25,-.013,.0213,.0046,.0019),
                  (.324,-.0113,.0216,.0043,.0018),(mid-.079,-.0099,.0203,.0041,.0018),
                  (mid-.042,-.0077,.0197,.004,.00178),(mid-.021,-.0056,.0187,.0041,.00191),
                  (mid-.015,-.0046,.0178,.0042,.0024),(mid-.006,-.003,.0167,.0046,.0023)]
            beam(path,case,10,.467)
            beam([(x,t+.53*w,h+.97*r,.00068,.0004) for x,t,h,w,r in path[1:-2]],edge,5,.9)




exec((ROOT/'art'/'cockpit-hands.py').read_text(encoding='utf-8'),globals())
exec((ROOT/'art'/'cockpit-trim.py').read_text(encoding='utf-8'),globals())
exec((ROOT/'art'/'cockpit-lower.py').read_text(encoding='utf-8'),globals())
exec((ROOT/'art'/'cockpit-studio.py').read_text(encoding='utf-8'),globals())
exec((ROOT/'art'/'cockpit-layout.py').read_text(encoding='utf-8'),globals())

def compose(index):
    global collections,origins,variant,track,vintage
    variant=index
    track,vintage=index==1,index==2
    collections=[]
    origins=[]
    main=bpy.data.collections.new(NAMES[index])
    sc.collection.children.link(main)
    for k,title in enumerate(('Cabin','Wheel','Glass','Gloves')):
        col=bpy.data.collections.new(f'{title} | {NAMES[index]}')
        main.children.link(col)
        origin=bpy.data.objects.new(f'Origin | {title} | {NAMES[index]}',None)
        col.objects.link(origin)
        origin.empty_display_size=.06
        basis=local(PIVOTS[index][:3],(-PIVOTS[index][3],0,0)) if k in (1,3) else IDENT
        origin.matrix_world=Matrix.Translation((2.44*index,0,0))@basis
        collections.append(col)
        origins.append(origin)
    # Keep the wide driving lens and the tighter instrument-study lens
    # available in the editable scene. Both use vertical field of view.
    portrait=[((-.339,-.177,1.076),-.331,-.017,36.8),
              ((-.339,-.195,1.053),-.352,-.018,36),
              ((-.342,-.15,1.051),-.332,-.018,34)][index]
    for title,(origin,pitch,yaw,fov) in (('Driver',(eye,-.065,0.,64.)),('Detail',portrait)):
        camera=bpy.data.cameras.new(f'{title} | {NAMES[index]}')
        co=bpy.data.objects.new(camera.name,camera)
        main.objects.link(co)
        camera.sensor_fit='VERTICAL'
        camera.angle_y=radians(fov)
        camera.clip_start=.077
        camera.display_size=.081
        co.matrix_world=local(V(origin)+V((2.44*index,0,0)),(pi/2+pitch,0,yaw))
        if not index and title=='Driver':sc.camera=co
    steering()
    gloves()
    binnacle()
    dashboard()
    envelope()
    lower_cabin()
    mirrors()
    hood()
    bpy.context.view_layer.update()

def cast_tree(index,hands=False):
    if PREVIEW: return None
    pos=[]
    faces=[]
    for ob,palette,group,uv,labels in store[index]:
        if group==2 or (group==3 and not hands): continue
        me=ob.data
        start=len(pos)
        pos.extend(ob.matrix_world@v.co for v in me.vertices)
        # A legend has a transparent surround. Its rectangular UV card
        # must not leave a dark rectangle on the key underneath it.
        faces.extend(tuple(start+i for i in t.vertices) for t in me.loop_triangles
                     if palette[t.material_index] not in (STAMP,GLOVE_TYPE))
    return BVHTree.FromPolygons(pos,faces,all_triangles=True)

ray_count=32
rays=[V((sqrt(q)*cos(i*2.39996),sqrt(q)*sin(i*2.39996),sqrt(1-q)))
      for i in range(ray_count) for q in [(i+.5)/ray_count]]

def contact(bvh,p,n,viewer):
    if bvh is None or n.length_squared<.1: return 255
    if n.dot(viewer-p)<0: n=-n
    x=n.cross(V((0,0,1)) if abs(n.z)<.92 else V((0,1,0))).normalized()
    y=n.cross(x)
    origin=p+n*.00042
    occ=0.
    for ray in rays:
        d=ray.x*x+ray.y*y+ray.z*n
        _,_,_,dist=bvh.ray_cast(origin,d,.173)
        if dist is not None:
            occ+=1/(1+dist*21+dist*dist*64)
    return int(255*(1-.946*occ/len(rays))+.5)

def encode(index,group,bvh):
    verts=[]
    ids=[]
    viewer=eye+V((2.44*index,0,0))
    for ob,palette,g,uv,labels in store[index]:
        if g!=group: continue
        me=ob.data
        me.calc_loop_triangles()
        layout=array('f',[0.])*(2*len(me.loops))
        me.uv_layers['Layout'].uv.foreach_get('vector',layout)
        mx=ob.matrix_world
        rotation=mx.to_3x3()
        # A closed part can omit triangles facing away from the entire head box.
        # For spinning parts take the upper bound over a full column rotation.
        # Keep the complete surfaces in Blender and in the AO tree.
        to_local=mx.inverted()
        eye_local=to_local@viewer
        passenger=to_local@V((.292+2.44*index,-.267,1.099))
        radius=math.hypot(eye_local.x,eye_local.z)
        passenger_radius=math.hypot(passenger.x,passenger.z)
        planar=V((0,eye_local.y,0)) if g==1 else eye_local
        reverse=V((0,passenger.y,0)) if g==1 else passenger
        def hidden(face,closed,role):
            if not closed or role or g>=2:return False
            n=face.normal
            a=me.vertices[face.vertices[0]].co
            d=(planar-a).dot(n)
            p=(reverse-a).dot(n)
            if g==1:
                tilt=math.hypot(n.x,n.z)
                d+=radius*tilt
                p+=passenger_radius*tilt
            return max(d,p)<-.068
        encoded_start=len(ids)
        xyz=[(round(v.co.x*12000),round(v.co.z*12000),round(-v.co.y*12000)) for v in me.vertices]
        ao={}
        lut={}
        for face in me.loop_triangles:
            pid=face.polygon_index
            field,closed,cap=labels[pid]
            # The wiper rotates across the glass. Its back faces become
            # visible during the stroke even when the arm starts out parked.
            if hidden(face,closed,field) and not 40<=palette[me.polygons[pid].material_index]<=43:continue
            ia,ib,ic=face.vertices
            if xyz[ia]==xyz[ib] or xyz[ia]==xyz[ic] or xyz[ib]==xyz[ic]:continue
            # Rounding a tight fingertip dome can make three distinct
            # points collinear. Test the exact packed integer coordinates.
            ax,ay,az=xyz[ia]
            bx,by,bz=xyz[ib]
            cx,cy,cz=xyz[ic]
            x,y,z=bx-ax,by-ay,bz-az
            u,v,w=cx-ax,cy-ay,cz-az
            if x*v==y*u and y*w==z*v and z*u==x*w:continue
            poly=me.polygons[pid]
            m=palette[poly.material_index]
            for i,loop in zip(face.vertices,face.loops):
                tu=round(layout[loop*2]*8192)
                tv=round(layout[loop*2+1]*8192)
                key=(i,m,field,pid if cap else -1,tu,tv)
                if key not in lut:
                    lut[key]=len(verts)
                    v=me.vertices[i]
                    normal=poly.normal if cap else v.normal
                    a,b,c=normal
                    if i not in ao:
                        ao[i]=contact(bvh,mx@v.co,rotation@v.normal,viewer) if group!=2 else 255
                    verts.append(struct.pack('<hhhbbbBhhBB',
                        *xyz[i],
                        round(a*127),round(c*127),round(-b*127),m,
                        tu,tv,ao[i],field))
                ids.append(lut[key])
        if AUDIT:print('Part',index,group,(len(ids)-encoded_start)//3,ob.name)
    print(f'{NAMES[index]} {group} | {len(verts)} vertices | {len(ids)//3} triangles',flush=True)
    assert len(verts)<65536
    return struct.pack('<II',len(verts),len(ids))+b''.join(verts)+struct.pack(f'<{len(ids)}H',*ids)

def bake():
    if AUDIT and '--studio-check' in ARGS:
        layout=layout_source()
        for index in range(3):compose(index)
        studio_instruments(layout)
        studio_lighting()
        return
    if not PREVIEW and not AUDIT and not MESH_ONLY:layout=layout_source()
    buf=io.BytesIO()
    buf.write(b'CKP3')
    for index in range(3):
        compose(index)
        bvh=cast_tree(index)
        x,y,z,phi=PIVOTS[index]
        buf.write(struct.pack('<ffff',x,z,-y,-phi))
        for group in range(4):
            # Self-shade the glove seams without baking a stationary pair of
            # hand shadows into the rim when the optional driver is hidden.
            if group==3:bvh=cast_tree(index,True)
            buf.write(encode(index,group,bvh))
        del bvh
    packed=gzip.compress(buf.getvalue(),compresslevel=5 if PREVIEW else 8,mtime=0)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    if not PREVIEW and not AUDIT and not MESH_ONLY:
        studio_instruments(layout)
        studio_lighting()
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    view=area.spaces.active
                    view.clip_start=.009
                    view.overlay.show_overlays=False
                    view.shading.type='SOLID'
                    view.shading.color_type='MATERIAL'
                    view.shading.show_cavity=True
                    view.region_3d.view_perspective='CAMERA'
                    view.region_3d.view_camera_zoom=10
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    # Publish atomically so a game reloading during a bake never sees half a mesh.
    candidate=OUT.with_suffix('.next')
    candidate.write_bytes(packed)
    candidate.replace(OUT)
    print(f'Wrote {OUT} | {len(packed)} bytes | {time.perf_counter()-START:.2f} s',flush=True)

if __name__=='__main__':
    bake()

