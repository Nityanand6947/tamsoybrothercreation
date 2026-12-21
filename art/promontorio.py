"""Promontorio di San Lupo. Original geological and architectural study for Pawna Sarovar.

Blender axes are east, north, up. Dimensions are metres. Run headless in Blender
to author both the .blend file and the matching compressed LAGO tile. --plan and
--geom are small CPU-only design checks that never write an asset or render.
"""
from pathlib import Path
from math import atan2, cos, sin, tau, pi, hypot, floor, degrees
from random import Random
from bisect import bisect_right
from functools import lru_cache
import gzip
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
PLAN='--plan' in sys.argv
CHECK=PLAN or '--geom' in sys.argv or '--stats' in sys.argv
TILE=24320
# Glass, tiled roof, foliage, exposed stone, sailcloth, dark wooden detail,
# light, oxide and tinted terrain. 11–14 are botanical strips from Lago.
PLASTER,ROOF,LEAF,STONE,SAIL,WOOD,LAMP,OXIDE,LAND=range(1,10)
materials=[
    ('Boscaglia',(76,84,54)),('Intonaco',(227,193,145)),('Coppi',(152,79,47)),
    ('Cipressi',(47,70,43)),('Calcarenite',(179,157,126)),('Tela',(240,221,183)),
    ('Noce',(42,51,43)),('Ottone',(255,211,137)),('Laterizio',(167,75,47)),
    ('Depositi e marne',(116,133,91))]

def sat(x):return min(1.,max(0.,x))
def sm(a,b,x):
    t=sat((x-a)/(b-a))
    return t*t*(3.-2.*t)
def mix(a,b,x):return a+x*(b-a)
def blend(a,b,t):return tuple(mix(x,y,t) for x,y in zip(a,b))
def round8(a):return round(a*8.)*.125
def snap(p):return tuple(round8(v) for v in p)
def tint(rgb,t):return tuple(min(255,max(0,round(v*t))) for v in rgb)

@lru_cache(maxsize=16384)
def lattice(a,b):
    # A repeatable continuous field in world space, stable across Blender versions.
    v=(a*1597334677+b*3812015801+1103515245)&0xffffffff
    v=((v^(v>>16))*2246822519)&0xffffffff
    v=((v^(v>>13))*3266489917)&0xffffffff
    return ((v^(v>>16))&0xffffffff)/2147483648.-1.
def field(x,y,scale):
    u=x/scale+137.38
    v=y/scale-264.75
    i,j=floor(u),floor(v)
    s,t=sm(0,1,u-i),sm(0,1,v-j)
    return mix(mix(lattice(i,j),lattice(i+1,j),s),
               mix(lattice(i,j+1),lattice(i+1,j+1),s),t)

class Spline:
    """Shape-preserving interpolator for the drafted ridge, coast and terraces."""
    def __init__(self,*knots):
        self.x,self.y=zip(*knots)
        rise=[(v-u)/(b-a) for (a,u),(b,v) in zip(knots,knots[1:])]
        self.m=[rise[0]]+[0 if a*b<=0 else 2*a*b/(a+b) for a,b in zip(rise,rise[1:])]+[rise[-1]]
    def __call__(self,x):
        if x<=self.x[0]:return self.y[0]
        if x>=self.x[-1]:return self.y[-1]
        i=bisect_right(self.x,x)-1
        w=self.x[i+1]-self.x[i];s=(x-self.x[i])/w
        return mix(self.y[i],self.y[i+1],s*s*(3.-2.*s))+w*s*(1.-s)*mix(self.m[i],-self.m[i+1],s)

groups=[]
class Group:
    """One named, editable mesh in Blender. All contact tests use the same
    12.5 cm positions as the LAGO export so rounding cannot open a seam."""
    def __init__(self,name,collection,smooth=False):
        self.name=name
        self.collection=collection
        self.smooth=smooth
        self.pts=[]
        self.tint=[]
        self.face=[]
        self.zero=0
        self.bounds=None
        groups.append(self)
    def point(self,p,i,c=None,k=1.):
        if c is None:c=materials[i][1]
        if k!=1.:c=tint(c,k)
        self.pts.append(snap(p))
        self.tint.append((int(c[0]),int(c[1]),int(c[2]),i))
        return len(self.pts)-1
    def tri(self,a,b,c):
        p,q,r=self.pts[a],self.pts[b],self.pts[c]
        u,v,w=q[0]-p[0],q[1]-p[1],q[2]-p[2]
        x,y,z=r[0]-p[0],r[1]-p[1],r[2]-p[2]
        if u*y==v*x and v*z==w*y and w*x==u*z:
            self.zero+=1
            return
        assert self.tint[a][3]==self.tint[b][3]==self.tint[c][3]
        self.face.append((a,b,c))
    def add(self,*indices):
        for j in range(1,len(indices)-1):
            self.tri(indices[0],indices[j],indices[j+1])
    def poly(self,poly,i,c,factors=None):
        self.add(*(self.point(p,i,c,1. if factors is None else factors[j]) for j,p in enumerate(poly)))
    def compact(self):
        remap={}
        for f in self.face:
            for i in f:
                if i not in remap:remap[i]=len(remap)
        self.pts=[self.pts[i] for i in remap]
        self.tint=[self.tint[i] for i in remap]
        self.face=[tuple(remap[i] for i in f) for f in self.face]
        self.bounds=[(min(q),max(q)) for q in zip(*self.pts)]
    def wall(self,low,high,closed=True):
        assert len(low)==len(high)
        for i in range(len(low)-(not closed)):
            j=(i+1)%len(low)
            self.add(low[i],low[j],high[j],high[i])
    def box(self,p,w,d,h,a,i,c,top=True,taper=1.,foot=.677):
        # The origin sits in the middle of the base. X is the eaves direction.
        assert w>0 and d>0 and h>0
        def rim(s,z,k):
            return [self.point(local(p,a,x*w*s,y*d*s,z),i,c,k)
                    for x,y in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
        lo=rim(1.,0.,foot)
        hi=rim(taper,h,1.)
        self.wall(lo,hi)
        if top:self.add(*hi)
    def cylinder(self,p,r,h,n,i,c,rt=None,angle=0,top=True,foot=.646):
        if rt is None:rt=r
        lo=self.ring(p,r,r,n,angle,i,c,foot)
        if rt>0.:
            hi=self.ring((p[0],p[1],p[2]+h),rt,rt,n,angle,i,c,1.)
            self.wall(lo,hi)
            if top:self.add(*hi)
        else:
            apex=self.point((p[0],p[1],p[2]+h),i,c)
            for j in range(n):self.add(lo[j],lo[(j+1)%n],apex)
    def ring(self,p,rx,ry,n,angle,i,c,k=1.):
        return [self.point((p[0]+rx*cos(angle+j*tau/n),p[1]+ry*sin(angle+j*tau/n),p[2]),i,c,k) for j in range(n)]

def local(p,a,x,y,z=0.):
    return p[0]+x*cos(a)-y*sin(a),p[1]+x*sin(a)+y*cos(a),p[2]+z

# The western point shelters a harbour facing S-SE. Its rear side turns back
# to form a second inlet around the sailboats in the original lake survey.
front=Spline((-1010,24598),(-964,24536),(-925,24449),(-877,24378),(-842,24358),
             (-804,24353),(-749,24367),(-677,24396),(-623,24412),(-558,24421),
             (-509,24424),(-454,24405),(-400,24342),(-356,24315),(-310,24306),
             (-247,24263),(-182,24229),(-144,24246),(-71,24319),(-14,24341),
             (44,24414),(132,24496),(241,24482),(286,24442),(362,24402),
             (480,24447),(541,24424),(622,24382),(760,24426),(826,24549),
             (996,24485),(1168,24586),(1307,24764),(1463,24701),(1659,24859),(1836,25210))
back=Spline((-1010,24562),(-965,24630),(-915,24697),(-830,24749),(-752,24777),
            (-693,24810),(-640,24891),(-556,24969),(-473,24946),(-422,24926),
            (-349,25134),(-266,25345),(-199,25427),(-126,25632),(-83,26053),
            (-32,26213),(136,26447),(279,26409),(558,26579),(771,26644),
            (989,26457),(1241,26532),(1402,26314),(1534,26160),(1685,25759),(1836,25143))
summit=Spline((-1008,-9),(-961,39),(-923,56),(-880,68),(-824,102),(-793,116),
              (-734,122),(-684,151),(-623,162),(-556,147),(-504,196),(-442,209),
              (-385,229),(-326,251),(-283,298),(-228,333),(-146,347),(-84,318),
              (-23,347),(26,340),(114,287),(186,301),(252,333),(324,317),
              (432,397),(530,452),(628,476),(706,421),(754,382),(845,373),
              (916,385),(1075,326),(1156,337),(1248,298),(1398,281),
              (1464,230),(1533,204),(1642,113),(1778,41),(1830,-10))
crest=Spline((-1010,24559),(-899,24580),(-754,24617),(-635,24682),(-555,24743),
             (-496,24741),(-424,24753),(-295,24688),(-197,24670),(-96,24660),
             (13,24784),(118,24906),(271,25070),(484,25015),(617,25086),
             (742,25027),(931,25197),(1164,25233),(1344,25399),(1523,25423),
             (1720,25309),(1836,25186))
# A long scree ramp is interrupted by two massive limestone steps.
profile=Spline((-1,-.28),(-.13,-.062),(0,0),(.049,.052),(.216,.119),
               (.334,.232),(.392,.277),(.48,.509),(.612,.612),(.711,.719),
               (.791,.772),(.857,.931),(.985,.999),(1.044,.98),(1.4,.797),(2.,.57))
benches=Spline((-13,-7),(-1,-1.7),(1,3.8),(6,11.4),(42,12.4),(50,32.6),
               (86,34.),(95,50.9),(131,52.4),(142,73.6),(196,74.9),
               (207,94.7),(244,96.3),(255,112.3),(277,113.1),(310,109.7))
grape=Spline((70,40),(102,57),(134,67),(143,80),(165,82),
             (184,87),(193,101),(214,103),(232,106),(241,121),(262,124),
             (282,127),(293,143),(311,147),(330,149),(350,158),(360,164))
def town(x,t):
    return sm(-889,-826,x)*(1.-sm(-543,-483,x))*(1.-sm(226,302,t))
def vines(x,t):
    return sm(-588,-516,x)*(1.-sm(-352,-289,x))*sm(78,128,t)*(1.-sm(299,356,t))
def court(x,y):
    # Battered scarp below the old fort, on a separate rock shelf.
    u=(x+172)*.978+(y-24663)*.209
    v=-(x+172)*.209+(y-24663)*.978
    return hypot(u/117.,v/79.)
def height(x,y,f,b,rise,ridge):
    t=y-f
    a=town(x,t)
    w=vines(x,t)
    coast=field(x,y,92)*39.+field(x,y,42)*13.+field(x,y,22)*7.
    s=t+(coast*(1.-a))*(1.-sm(0,235,t))
    run=max(75.,ridge-f)
    retreat=max(93.,b-ridge)
    r=(s-run)/retreat
    face=sm(0.,146.,s)*(1.-sm(.6,1.,r))
    # A ridge dislocates the strata. Serrations only survive where the
    # valley floor is steep enough to shed the forest cover.
    slip=field(x+.3*y,y,212)
    bedding=.113*slip+.047*field(x,y-.23*x,101)
    t0=s/run+face*bedding
    right=1.-sm(-422.,280.,x)
    z=profile(t0)*rise
    if r>0.:
        roll=(1.-sm(.022,.981,r))*(.96-.19*r)
        roll+=(.22-.071*right)*sm(.17,.48,r)*(1.-sm(.49,.97,r))
        z=mix(z,rise*roll,sm(0,.201,r))
    rough=12.*field(x,y,34)+22.*field(x-.53*y,y,93)+29.*field(x,y,196)
    rough+=15.*(abs(field(x,y+.67*x,69))-.38)
    rough*=min(1.,max(0.,rise*.0048))
    z+=rough*face
    z+=sm(0.,12.,s)*(1.-sm(.51,1.14,r))*field(x,y,26)*3.1
    z=max(0.,z)*(1.-sm(.803,1.,r))
    if s<0.:z=min(z,s*.53-.25)
    if r>=1.:z=min(z,(b-y)*.34-1.)
    z-=sm(.82,1.,r)*5.5
    z=mix(z,benches(t)+.96*sin(.029*x)+.44*field(x,y,25),a)
    z=mix(z,grape(t)+2.65*sin(x*.028)+1.2*field(x,y,32),w)
    q=court(x,y)
    z=mix(z,352.+.012*(x+172)+.025*(y-24663)+.5*field(x,y,41),1.-sm(.81,1.428,q))
    return min(493.,max(-40.,z))

COAST='01    Cenge e valloni'
HARBOUR='02    San Lupo · approdi'
TOWN='03    San Lupo · borgo'
FORT='04    Castello del Passero'
AGRARIO='05    Ville e vigne'
TREES='06    Boschi e filari'
ISLANDS='07    Gli scogli'
class Terrain:
    """The surveyed grid follows depth inland instead of global north. Its
    diagonal is retained for exact barycentric roots and masonry foundations."""
    depths=[-101,-57,-34,-19,-8,-2,2,7,17,29,41,49,60,74,85,94,105,117,131,143,
            155,168,181,195,206,222,239,250,265,281,294,309,332,349,365,383,398,
            419,438,456,479,497,523,548,574,602,633,669,710,749,786,830,876,921,
            971,1028,1083,1145,1207,1269,1335,1404,1478,1551,1625,1706,1793,
            1882,1960,2040,2120,2207,2298,2390,2493,2616]
    def __init__(self):
        rng=Random(330135)
        self.x=[-1008.]
        for stop,pitch in [(-888,12),(-500,11),(-302,15),(-23,17),(160,21),(901,32),(1280,42),(1830,50)]:
            p0=self.x[-1]
            n=round((stop-p0)/pitch)
            for i in range(1,n+1):
                f=i/n if i==n else (i+rng.uniform(-.135,.135))/n
                self.x.append(round8(mix(p0,stop,f)))
        self.y=[];self.z=[]
        rows=self.depths
        for ix,x in enumerate(self.x):
            f,b,rise,ridge=front(x),back(x),summit(x),crest(x)
            ts=[];zs=[]
            for j,t in enumerate(rows):
                if j and j<len(rows)-1:
                    length=min(t-rows[j-1],rows[j+1]-t)
                    jitter=length*rng.uniform(-.221,.221)*(1.-.89*town(x,t))
                else:jitter=0.
                y=round8(f+t+jitter)
                z=height(x,y,f,b,rise,ridge)
                if ix==0 or ix==len(self.x)-1:z=-9.
                ts.append(y);zs.append(round8(z))
            self.y.append(ts);self.z.append(zs)
        self.slash=[[rng.random()<.5 for _ in rows] for x in self.x]
        self.habitat=[]
    def at(self,x,y):
        # Intersection of a vertical ray with the exact quantised triangle.
        i=bisect_right(self.x,x)-1
        if i<0 or i+1>=len(self.x):return -9.
        u=(x-self.x[i])/(self.x[i+1]-self.x[i])
        left,right=self.y[i:i+2]
        lo,hi=0,len(left)-1
        if y<mix(left[lo],right[lo],u) or y>=mix(left[hi],right[hi],u):return -9.
        while hi-lo>1:
            j=(lo+hi)//2
            if mix(left[j],right[j],u)<=y:lo=j
            else:hi=j
        j=lo
        a,b=self.z[i:i+2]
        base=mix(a[j],b[j],u)
        end=mix(a[j+1],b[j+1],u)
        if self.slash[i][j]:
            edge=mix(left[j+1],right[j],u);split=mix(a[j+1],b[j],u)
        else:
            edge=mix(left[j],right[j+1],u);split=mix(a[j],b[j+1],u)
        if y<edge:
            low=mix(left[j],right[j],u)
            return mix(base,split,(y-low)/(edge-low))
        high=mix(left[j+1],right[j+1],u)
        return mix(split,end,(y-edge)/(high-edge))
    def incline(self,x,y,d=5.):
        dx=(self.at(x+d,y)-self.at(x-d,y))/(2*d)
        dy=(self.at(x,y+d)-self.at(x,y-d))/(2*d)
        return dx,dy
    def output(self,g):
        inds=[]
        for i,x in enumerate(self.x):
            col=[]
            for j,(y,z) in enumerate(zip(self.y[i],self.z[i])):
                if z>0.:
                    self.habitat.append((x,y,z))
                    sx,sy=self.incline(x,y,11.)
                    pitch=hypot(sx,sy)
                    exposed=sm(.42,1.52,pitch)
                    u=x-.21*y
                    e=field(u,y,239);v=field(x,y,76)
                    # Coarse concavity and cast shade are encoded on vertices.
                    grade=(self.at(x-19,y)-z)*.025+(self.at(x-42,y+29)-z)*.009
                    hollow=sm(.08,.99,grade)
                    hollow=min(.72,hollow)*sm(3.,21.,z)
                    grain=field(x+.11*y,y,37)
                    warmth=.83+.161*e+.122*v+.12*grain
                    woods=blend((108,122,107),(144,143,109),sat(.51+e*.41+v*.54))
                    dry=blend((123,138,143),(192,169,137),sat(.56+v*.41+grain*.32))
                    col0=blend(woods,dry,exposed)
                    col0=blend(col0,(163,145,112),town(x,y-front(x))*.59)
                    col0=blend(col0,(154,142,123),1.-sm(2.,11.,z))
                    color=tint(col0,max(.38,(1.-.349*hollow)*(.232+warmth)))
                else:color=(146,138,124)
                col.append(g.point((x,y,z),LAND,color))
            inds.append(col)
        for i in range(len(inds)-1):
            for j in range(len(inds[i])-1):
                a,b,c,d=inds[i][j],inds[i+1][j],inds[i+1][j+1],inds[i][j+1]
                for tri in (((a,b,d),(d,b,c)) if self.slash[i][j] else ((a,b,c),(a,c,d))):
                    if any(g.pts[k][2]>.01 for k in tri):g.tri(*tri)

def plan(t):
    print('Main sections x, south bank, crest, north bank. Peak silhouette')
    samples=[]
    for x in range(-970,1826,25):
        a,b=front(x),back(x)
        row=[(t.at(x,y),y) for y in range(round(a)-45,round(b)+30,6)]
        if not row:continue
        z,y=max(row)
        if z>0:
            samples.append((x,y,z))
            if x<0 or (x-5)%100==0:print(x,round(a),round(y),round(b),round(z))
    print('Ground beneath existing boat tracks')
    for x,y in [(-540,23893),(-225,24099),(-560,24285),(-751,24916),(-435,25051),
                (-376,25817),(-329,26128),(-240,25663),(-505,26627)]:
        print(x,y,round(t.at(x,y),1))
    print('Settlement shelves by depth inland')
    for x in [-862,-826,-804,-766,-744,-707,-666,-636,-588,-553,-531,-513,-484,-442,-391,-361]:
        print(x,round(front(x)),[round(t.at(x,front(x)+v)) for v in (16,63,110,157,184,220,251,282,315,351)])
    print('Summit bench')
    for y in range(24603,24724,15):
        print(y,[round(t.at(x,y)) for x in range(-262,-76,15)])
    print('Principal sight lines, azimuth and elevation in degrees')
    for x,y,z in [(136,21444,82),(207,22414,53),(124,22750,42)]:
        for tip in [(p,q,r) for p,q,r in samples if p<70 and (p-5)%100==0]:
            az=degrees(atan2(tip[0]-x,tip[1]-y));el=degrees(atan2(tip[2]-z,hypot(tip[0]-x,tip[1]-y)))
            print(x,y,tip[0],round(az,1),round(el,1))

class Reserve:
    """Small exclusion discs protect the streets, battlements and orchards."""
    def __init__(self):self.cells={}
    def add(self,x,y,r):
        for i in range(floor((x-r)/40),floor((x+r)/40)+1):
            for j in range(floor((y-r)/40),floor((y+r)/40)+1):
                self.cells.setdefault((i,j),[]).append((x,y,r*r))
    def near(self,x,y):
        return any((x-a)**2+(y-b)**2<rr for a,b,rr in self.cells.get((floor(x/40),floor(y/40)),()))
reserve=Reserve()
def plant(g,rng,p,h,typ=None):
    """Use the same botanical coordinates as Lago's orchard trees. The Y
    offsets are exact multiples of 25 cm to survive the camera-facing pivot."""
    if typ is None:typ=rng.choice((11,11,11,12,12,13,14))
    shade=rng.randrange(82,231)
    w=h*rng.uniform(.814,1.33) if typ<13 else h*rng.uniform(.585,.952)
    q=min(126,max(15,round(w*2)*3))
    x,y,z=snap(p)
    g.add(*(g.point((x,y+s*q/12,z+h*v),typ,(128+s*q,255*v,shade))
            for s,v in ((-1,0),(1,0),(1,1),(-1,1))))
def columnar(g,rng,p,h,r=None):
    """An uneven four- or five-sided cypress with a crooked terminal leader."""
    r=r if r is not None else h*rng.uniform(.101,.151)
    x,y,z=p
    n=rng.choice([4,5,5])
    roll=rng.uniform(-.45,.45)
    rays=[(cos(roll+tau*j/n),sin(roll+tau*j/n),rng.uniform(.831,1.143)) for j in range(n)]
    c=rng.choice([(43,65,41),(46,63,40),(57,74,45),(36,55,43),(58,74,48)])
    lean=rng.uniform(-.289,.314)
    last=[]
    for f,ls,k in [(0,.366,.426),(.291,1.,.817),(.707,.722,1.)]:
        rim=[]
        for a,b,v in rays:
            xx=x+r*(a*v*ls+lean*f)
            yy=y+r*b*v*ls
            zz=z+h*(f+(rng.uniform(-.046,.046) if f else 0))
            rim.append(g.point((xx,yy,zz),LEAF,c,k*(.973-.173*a+.071*b)))
        if last:g.wall(last,rim)
        last=rim
    tip=g.point((x+r*lean,y+.18*r,z+h),LEAF,c,1.224)
    for j in range(n):g.tri(last[j],last[(j+1)%n],tip)
    reserve.add(x,y,max(2.4,r*1.418))
def umbrella(g,rng,p,h):
    """Umbrella pine above the sunlit southern shore. Flat, wide cap over
    a bare red trunk, with a different wind-bent silhouette at every site."""
    x,y,z=p
    a=rng.uniform(0,tau)
    g.cylinder(p,.047*h,.705*h,4,WOOD,(75,55,36),.033*h,a,False)
    c=rng.choice([(65,84,48),(78,89,55),(55,74,52),(52,68,35)])
    shape=[(cos(a+j*tau/7),sin(a+j*tau/7),rng.uniform(.78,1.123)) for j in range(7)]
    r=rng.uniform(.326,.521)*h
    prev=[]
    for f,t,k in [(.562,.423,.361),(.737,1.,.771),(.941,.751,1.097)]:
        rim=[]
        for b,d,v in shape:
            rim.append(g.point((x+r*(b*v*t+.321*f),y+r*(d*v*t-.116*f),
                                z+h*(f+rng.uniform(-.047,.047))),LEAF,c,k*(.961-.138*b)))
        if prev:g.wall(prev,rim)
        prev=rim
    tip=g.point((x+.33*r,y,z+h),LEAF,c,1.25)
    for j in range(7):g.tri(prev[j],prev[(j+1)%7],tip)
    reserve.add(x,y,.76*r)

def crag(g,rng,p,w,d,h,a,minor=False,pale=False):
    """Battered limestone blocks split into short inclined prisms with a
    sloping cap. Each adjacent block has its own fracture orientation."""
    x,y,z=p
    tint0=(199,172,140) if pale else rng.choice([(153,151,134),(161,161,152),
            (192,171,140),(138,133,126),(185,158,135),(158,153,148)])
    lean=rng.uniform(-.214,.196)
    cut=rng.uniform(-.192,.234)
    fat=rng.uniform(.544,.934)
    corner=rng.uniform(.12,.42)
    outline=[(-.51,-.32),(-corner,-.549),(.389,-.487),(.529,.15),(.21,.56),(-.443,.467)]
    if minor:outline.pop(1)
    points=[(u+rng.uniform(-.058,.048),v+rng.uniform(-.053,.052),
             rng.uniform(-.09,.07)) for u,v in outline]
    # The raised landward edge carries a brighter broken crown.
    levels=[(0.,1.16,.429),(.619,1.,.841),(.899,.921,1.06),(1.,fat,1.151)]
    if minor:levels=[(0.,1.1,.513),(.767,.881,.957),(1.,fat,1.27)]
    rings=[]
    for f,r,k in levels:
        ring=[]
        for u,v,s in points:
            e=f+f*(cut*u+.087*v+s)*.76
            pp=local(p,a,(u*r+lean*f)*w,(v*r+.051*f)*d,e*h)
            ring.append(g.point(pp,LAND,tint0,k*rng.uniform(.883,1.127)))
        if rings:g.wall(rings[-1],ring)
        rings.append(ring)
    top=local(p,a,lean*w,.051*d,h*1.013)
    centre=g.point(top,LAND,tint0,.887)
    for j in range(len(points)):g.tri(rings[-1][j],rings[-1][(j+1)%len(points)],centre)
    if not minor and h>35. and (x< -808. or -330.<x< -33.):
        # A few broken ledges project from the sheared face. The inner
        # corners of each wedge sit on the shared edges of the rock below.
        rr=Random(round(389*x+131*y))
        for band in range(2):
            lo,hi=rings[band:band+2]
            tilt=rr.uniform(.086,.219)
            for k in range(2):
                if rr.random()<.231:continue
                l=blend(g.pts[lo[k]],g.pts[hi[k]],.441+tilt*k)
                r=blend(g.pts[lo[k+1]],g.pts[hi[k+1]],.441+tilt*(k+1))
                if min(l[2],r[2])<2.:continue
                o=rr.uniform(1.37,3.951)
                L=local(l,a,.417,-o,-.841);R=local(r,a,-.91,-o*.81,-1.481)
                under=local(blend(l,r,.538),a,0,-.47*o,-rr.uniform(3.146,6.617))
                col=(168,143,114) if band else (147,138,122)
                # Split the normals at the knife edge. The narrow underside
                # otherwise flips the averaged normal of the illuminated lip.
                span=[l,L,R,r]
                tinting=[.714,1.186,.981,.747]
                g.poly(span,STONE,col,tinting)
                for i in range(3):
                    g.poly([span[i+1],span[i],under],STONE,col,[tinting[i+1],tinting[i],.453])
        # Isolated evergreen shrubs survive on the upper fissures.
        for j in (0,1,2):
            if rr.random()<.34:continue
            u0=blend(top,g.pts[rings[-1][j]],rr.uniform(.32,.68))
            r=rr.uniform(2.28,5.77)
            root=g.point(local(u0,a,0,0,-3.22),LEAF,(34,52,29))
            peak=g.point(local(u0,a,-r*.17,0,r*1.26),LEAF,(89,107,48))
            rim=[g.point(local(u0,a,r*cos(k*tau/5.),r*.765*sin(k*tau/5.),r*rr.uniform(.184,.834)),
                         LEAF,(58,74,37),rr.uniform(.712,1.342)) for k in range(5)]
            for k in range(5):
                g.tri(rim[k],rim[(k+1)%5],peak)
                g.tri(rim[(k+1)%5],rim[k],root)
    return top

def ledges(t):
    rng=Random(62168);u=rng.uniform
    g=Group('1.02   Fratture di calcarenite',COAST)
    # Tall vertical fins below the ancient promontory fort. Leave the low
    # slope below them for a winding road towards the vineyards.
    for x,y,w,d in [(-310,24553,39,39),(-282,24565,41,43),(-250,24571,33,38),
                    (-224,24547,43,51),(-204,24550,19,32),(-179,24568,64,43),
                    (-149,24549,29,39),(-133,24551,22,47),(-106,24584,48,42),
                    (-78,24584,27,42),(-59,24599,28,44)]:
        ground=t.at(x,y)
        z0=max(-3.,min(ground-59.,t.at(x,y-d*.41)-23.))
        top=min(348.,max(ground+24.,t.at(x,y+47)+u(-13.,7.)))
        crag(g,rng,(x,y,z0),w,d,top-z0,u(-.213,.387),False,rng.random()<.58)
        reserve.add(x,y,max(w,d)*.63)
    # Exposed, broken shelves, weighted towards the slopes facing the road.
    best=[]
    for x,y,z in t.habitat:
        if y>crest(x)+26. or z<14. or z>406.:continue
        if town(x,y-front(x))>.064 or vines(x,y-front(x))>.084 or court(x,y)<1.224:continue
        dx,dy=t.incline(x,y,15.)
        grade=hypot(dx,dy)
        if grade<.721 or dy<-.086:continue
        priority=min(1.861,grade)*u(.5,1.65)-.26*sm(300,1190,x)
        best.append((priority,x,y,z,dx,dy))
    count=0
    for _,x,y,z,dx,dy in sorted(best,reverse=True):
        if reserve.near(x,y):continue
        a=atan2(-dx,dy)
        w=u(14,47);d=w*u(.428,1.34)
        step=min(61.,hypot(dx,dy)*d)
        z0=max(-4.,z-max(21.,step*.67))
        rh=z-z0+u(8.,22.)+step*.384
        crag(g,rng,(x,y,z0),w,d,rh,a,count%4==0,count%5==1)
        reserve.add(x,y,max(w,d)*.665)
        count+=1
        if count>=91:break

def island(g,grove,rng,p,rx,ry,h,a,n,m,higher):
    """An elongated, ragged, submerged ridge, separate from the main
    cape. Samples for root placement come from the actual bank triangles."""
    u=rng.uniform
    rows=[]
    for i in range(n+1):
        s=i/n*2-1
        shift=sin(5.*s)*.213+.277*field(p[0]+s*rx,p[1],86.)
        strength=max(0.,1.-s*s)**.49
        r=ry*(.23+.82*strength)*(.929+.26*cos(s*5))
        vheight=h*strength*(.873+.174*sin(7.*s+.827)+.114*field(p[0]+s*rx,p[1],68))
        if higher:vheight*=.692+.417*s
        row=[]
        for j in range(m+1):
            t=j/m*2-1
            qx=rx*s
            qy=shift*ry+t*r
            k=local(p,a,qx,qy)
            ridge=1.-abs(t)**1.374
            chip=.217*field(*k[:2],25.)+.236*field(*k[:2],67.)
            z=vheight*(ridge+chip)
            if i in (0,n) or j in (0,m):z=-8.
            col=blend((178,157,129),(117,119,99),sm(3.,h*.674,z))
            row.append(g.point((k[0],k[1],z),LAND,col,u(.736,1.24)))
        if rows:
            def span(a,b):
                return sum((u-v)**2 for u,v in zip(g.pts[a],g.pts[b]))
            for j in range(m):
                # The broken edge can shear a quad sideways by more than
                # its width. Prefer the shortest physical diagonal to keep
                # the interpolated normals inside the triangle's hemisphere.
                p0,p1,p2,p3=rows[-1][j],row[j],row[j+1],rows[-1][j+1]
                pair=((p0,p1,p3),(p1,p2,p3)) if span(p0,p2)>span(p1,p3) else ((p0,p1,p2),(p0,p2,p3))
                for tri in pair:
                    g.add(*tri)
                    if rng.random()>.193:continue
                    xyz=[g.pts[k] for k in tri]
                    x,y,z=[sum(col)/3. for col in zip(*xyz)]
                    if z<8.:continue
                    plant(grove,rng,(x,y,z-2.6),u(9.,19.))
        rows.append(row)

def skerries():
    rng=Random(98731);u=rng.uniform
    g=Group('7.01   Dorsali sommerse',ISLANDS,True)
    trees=Group('7.02   Macchia sulle isole',ISLANDS)
    island(g,trees,rng,(-1148,24981,0.),195.,99.,64.,-.192,29,13,False)
    island(g,trees,rng,(-793,25472,0.),337.,174.,183.,-.136,38,17,True)
    reef=Group('7.03   Faraglioni del Faro',ISLANDS)
    for x,y,w,d,h,a in [
            (-1341,24921,22,34,32,.14),(-1292,24912,63,47,45,-.04),(-1243,24897,32,31,42,.53),
            (-1196,24904,59,48,56,-.1),(-1186,24857,12,30,18,.4),
            (-1072,24886,84,59,73,.09),(-1023,24914,47,73,55,.11),
            (-958,24888,31,22,33,.52),(-938,24881,13,17,19,.25),
            (-1122,24672,42,37,35,.07),(-1098,24686,28,21,34,.10),
            (-1053,24582,37,33,68,-.08),(-1034,24553,25,24,44,.16),
            (-1016,24526,21,17,23,.4),(-982,24471,16,19,14,.32),
            (-949,24398,28,28,26,.17),(-912,24431,55,49,42,-.33),
            (-889,24383,34,35,27,.02),(-852,24371,20,28,56,.292),
            (-954,25332,78,79,64,.1),(-838,25336,68,49,89,.06),(-644,25361,49,65,78,-.392)]:
        tip=crag(reef,rng,(x,y,-9.),w,d,h+9.,a,False,True)
        if w>30. and h<60. and rng.random()<.67:
            columnar(trees,rng,(tip[0],tip[1],tip[2]-4.5),u(13,19))
        for _ in range(rng.randint(1,4)):
            x1,y1=x+u(-w,w),y-u(.34,1.21)*d
            if x1<-1347:continue
            crag(reef,rng,(x1,y1,-6.),u(8.,27.),u(8.,24.),u(9.,19.),u(-.611,.47),True)

crema=(238,213,167)
pietra=(187,164,132)
ombra=(37,44,41)
bronze=(72,91,72)
plasters=[(233,214,178),(231,191,134),(209,142,107),(219,184,158),
          (224,172,99),(214,192,159),(232,222,190),(201,160,119),(231,182,154)]
tiles=[(143,74,43),(175,89,51),(137,68,42),(164,91,61),(153,93,64),(124,78,56)]

def azimuth(x):return atan2(front(x+6)-front(x-6),12.)
def baselevels(t,p,w,d,a):
    levels=[t.at(*local(p,a,s*w,v*d)[:2]) for s in (-.5,0,.5) for v in (-.5,0,.5)]
    return min(levels),max(levels)

def hip(g,p,w,d,h,a,c,gable=None):
    if w<d and gable is None:
        w,d=d,w
        a+=pi/2.
    r=w*.5 if gable else max(w*.081,(w-.722*d)*.5)
    v=[g.point(local(p,a,w*x,d*y),ROOF,c,.816 if y<0 else .927)
       for x,y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
    l=g.point(local(p,a,-r,0,h),ROOF,c,1.116)
    s=g.point(local(p,a,r,0,h),ROOF,c,1.116)
    g.add(v[0],v[1],s,l);g.add(v[2],v[3],l,s)
    if gable:
        for i,j,k in ((1,2,s),(3,0,l)):
            g.poly([g.pts[i],g.pts[j],g.pts[k]],STONE,gable)
    else:
        g.tri(v[1],v[2],s)
        g.tri(v[3],v[0],l)

def doorway(g,p,w,h,a,c=ombra,kind=WOOD):
    r=.5*w
    rise=min(h*.418,r)
    edge=[(-r,0),(r,0),(r,h-rise),(.706*r,h-.293*rise),(0,h),(-.706*r,h-.293*rise),(-r,h-rise)]
    g.poly([local(p,a,x,0,z) for x,z in edge],kind,c)
def window(g,p,w,h,a,glow=False):
    g.poly([local(p,a,w*x,0,h*y) for x,y in [(-.5,0),(.5,0),(.5,1),(-.5,1)]],
           LAMP if glow else WOOD,(242,191,119) if glow else (55,56,40))
def loggia(g,p,a,length,h,count,baseColor=pietra,lights=False):
    """Recessed arch niches. Voussoirs model the lip and are dark under the
    soffit. The warm lamps are widely spaced to survive the long sight line."""
    bay=length/count
    r=bay*.382
    spring=h-min(h*.49,r)-.483
    lift=h-spring-.483
    for j in range(count):
        u=(j+.5)*bay-length*.5
        lit=lights and ((j+1)%5==0 or j==0)
        origin=local(p,a,u,0)
        doorway(g,origin,r*2.,h-.483,a,(54,47,37) if lit else (35,38,38))
        if lit:window(g,local(origin,a,0,-.256,.58),2.1,h*.519,a,True)
        path=[(cos(pi*k/6),sin(pi*k/6)) for k in range(7)]
        outer=[g.point(local(origin,a,x*(r+.523),-.315,spring+z*(lift+.534)),STONE,baseColor,1.069)
               for x,z in path]
        inner=[g.point(local(origin,a,x*r,-.387,spring+z*lift),STONE,baseColor,.78) for x,z in path]
        for k in range(6):g.add(outer[k],outer[k+1],inner[k+1],inner[k])
        if j: g.box(local(origin,a,-.5*bay,-.301,-.14),bay*.159,.97,spring+.333,a,STONE,baseColor,True,1.,.61)

occupied=[]
def clearplot(x,y,w,d,a,keep=False):
    # Separating-axis test, with room for the hipped eaves and side alleys.
    ax,ay=cos(a),sin(a)
    for X,Y,W,D,A in occupied:
        if abs(x-X)>(w+d+W+D)*.5+2:continue
        aligned=abs(cos(a-A));side=abs(sin(a-A))
        dx=X-x;dy=Y-y
        if abs(dx*ax+dy*ay)*2>w+W*aligned+D*side+2.6:continue
        if abs(-dx*ay+dy*ax)*2>d+W*side+D*aligned+2.6:continue
        if abs(dx*cos(A)+dy*sin(A))*2>W+w*aligned+d*side+2.6:continue
        if abs(-dx*sin(A)+dy*cos(A))*2>D+w*side+d*aligned+2.6:continue
        return False
    if keep:occupied.append((x,y,w,d,a))
    return True

def shutters(g,p,a,w,d,h,col,seed):
    # A row of paired painted shutters in place of the ordinary plaster
    # pattern on the upper floors of the larger lakefront palazzi.
    rr=Random(seed)
    q=local(p,a,0,-d*.5-.229,.458*h)
    g.poly([local(q,a,w*u,0,h*v) for u,v in
            ((-.494,0),(.494,0),(.494,.308),(-.494,.308))],STONE,col,[.841,.885,1.062,1.119])
    n=max(3,round(w/5.721))
    paint=rr.choice([(72,95,71),(125,73,55),(55,68,67),(74,85,70)])
    for i in range(n):
        xx=((i+.5)/n-.5)*w
        z=.257*h
        window(g,local(q,a,xx,-.248,.021*h),1.96,z,a)
        for k in (-1,1):
            if rr.random()<.103:continue
            lo=local(q,a,xx+k*1.04,-.211,.023*h)
            hi=local(q,a,xx+k*1.944,-rr.uniform(.364,.816),.024*h)
            g.poly([lo,hi,local(hi,a,0,0,z),local(lo,a,0,0,z)],WOOD,paint)
    g.box(local(q,a,0,-.172,-.152),w,.768,.382,a,STONE,crema)

def house(g,rng,t,x,y,w,d,h,a,style=0):
    """House fronts face the water. Each low plinth cuts all the way into
    the terrace, including on the switchback at the east edge of the town."""
    u=rng.uniform
    low,high=baselevels(t,(x,y,0.),w,d,a)
    if low<.314 or high-low>h*.87 or not clearplot(x,y,w,d,a,True):return False
    z=.61+mix(low,high,.763)
    p=(x,y,z)
    reserve.add(x,y,.5*hypot(w,d)+1.85)
    c=tint(rng.choice(plasters),u(.906,1.061))
    red=tint(rng.choice(tiles),u(.856,1.179))
    g.box((x,y,low-1.6),w+1.18,d+1.18,z-low+1.81,a,STONE,tint(pietra,u(.79,1.04)),True,.996,.539)
    g.box(p,w,d,h,a,PLASTER,c,False,1.,.623)
    peak=min(d*.308,w*.298,5.64)
    g.box((x,y,z+h-.66),w+.86,d+.86,.674,a,WOOD,(95,72,54),False)
    fronton=rng.random()<.243
    hip(g,(x,y,z+h),w+1.6,d+1.6,peak,a,red,c if fronton else None)
    if rng.random()<.631 or style:
        # Bases overlap the eaves. Pots and small shadowed mid-roof belvederes.
        bx=d*.227
        q=local(p,a,w*u(-.299,.297),bx,h+.183)
        g.box(q,1.745,1.631,peak+1.88,a,STONE,c)
        if rng.random()<.45:
            g.box(local(q,a,0,0,peak+1.736),2.16,2.14,.605,a,ROOF,red)
    if style==2:
        loggia(g,local(p,a,0,-.5*d-.32),a,w-.6,min(7.5,h*.423),max(3,round(w/5.65)),crema,True)
        g.box(local(p,a,0,-.5*d-.35,h*.42),w+.46,2.,.742,a,STONE,crema)
        g.box(local(p,a,0,-.5*d-.41,h*.794),w+.28,1.6,.491,a,STONE,crema)
    elif style==1 or (rng.random()<.22 and h>10.9):
        # Rain shadow below a shallow iron balcony or a folded sun awning.
        ww=w*u(.414,.791);zz=u(.364,.646)*h
        q=local(p,a,0,-.5*d-.811,zz)
        g.box(q,ww,1.82,.581,a,STONE,tint(crema,.89))
        g.box(local(q,a,0,-.762,.48),ww,.192,1.221,a,WOOD,tint(ombra,1.385),False)
        if style and rng.random()<.54:
            g.poly([local(p,a,ww*b,-d*.5+v,zz+4.12+r) for b,v,r in
                    [(-.525,-2.36,-.937),(.525,-2.36,-.937),(.525,-.21,0.),(-.525,-.21,0.)]],
                   ROOF,rng.choice([(207,169,114),(142,76,45),(86,114,97)]))
    special=style==2 or (style==1 and w>16.5 and h>14.)
    if special:shutters(g,p,a,w,d,h,c,round(x*117+y*639))
    if rng.random()<.417:
        window(g,local(p,a,w*u(-.331,.331),-d*.5-.47,h*(.843 if special else .638)),1.69,2.33,a,True)
    return True

def pier(g,a,b,width,h,c,steps=0):
    x,y=a[:2];u,v=b[:2]
    ang=atan2(v-y,u-x)
    length=hypot(u-x,v-y)
    mid=((x+u)*.5,(y+v)*.5,-2.4)
    g.box(mid,length+.75,width,h+2.4,ang,STONE,c,True,.996,.362)
    g.box((mid[0],mid[1],h-.22),length+1.23,width+.718,.582,ang,STONE,tint(c,1.231))
    for k in range(steps):
        p=local(mid,ang,((k+.5)/steps-.5)*length,-width*.406,h+2.572)
        g.box(p,1.26,1.26,3.8,ang,WOOD,(85,69,55))
        g.box(local(p,ang,0,0,3.55),1.358,1.401,.777,ang,STONE,(224,212,181))

def waterfront(t):
    g=Group('2.01   Imbarcadero e lungolago',HARBOUR)
    rng=Random(8823)
    # Quay and the stone landing below the historic stair.
    bank=[]
    for j in range(28):
        x=-828+j*10.4
        bank.append((x,front(x)-7.+1.78*sin(j*.44)))
    for a,b in zip(bank,bank[1:]):pier(g,a,b,16.,3.174,tint(pietra,rng.uniform(.814,.95)))
    # Short arcade at the water's edge with a westward breakwater.
    for x,w in [(-800,40),(-739,61),(-671,52),(-590,58)]:
        a=azimuth(x)
        p=(x,front(x)+4.67,3.1)
        g.box(p,w,9.,8.131,a,STONE,(170,144,122))
        g.box(local(p,a,0,0,7.831),w+1.,10.,1.613,a,STONE,crema)
        loggia(g,local(p,a,0,-4.78,.008),a,w,7.66,round(w/8.5),pietra,True)
    pier(g,(-817,24354),(-792,24296),8.,2.77,(147,131,112),3)
    pier(g,(-792,24296),(-693,24316),8.,2.73,(162,146,118),5)
    pier(g,(-636,24406),(-625,24352),8.,2.23,(158,137,116),3)
    pier(g,(-626,24354),(-660,24348),7.,2.16,(158,137,116),2)
    for x,y,h in [(-693,24316,6.54),(-660,24348,4.67)]:
        g.cylinder((x,y,2.),1.483,h,7,STONE,(224,193,142),1.092)
        g.cylinder((x,y,h+1.794),1.47,1.93,7,LAMP,(242,194,88))
        g.cylinder((x,y,h+3.517),1.665,.671,7,WOOD,ombra,.775)
    # Moored local passenger boat, two levels, cream stack and open bridge.
    p=(-650.,24358.,.119)
    a=.242
    build=[(-16.,-3.1),(8.,-3.77),(15.,-2.94),(18.1,0.),(15.,2.94),(8.,3.77),(-16.,3.1)]
    hull=[g.point(local(p,a,x*.943,y*.81,-1.),WOOD,(36,69,77),.48) for x,y in build]
    deck=[g.point(local(p,a,x,y,2.371+.91*sm(8.,18.,x)),WOOD,(42,83,79)) for x,y in build]
    g.wall(hull,deck)
    g.poly([g.pts[k] for k in deck],STONE,(217,205,177))
    g.box(local(p,a,-2.,0,2.221),24.,6.11,3.38,a,PLASTER,(219,221,193))
    g.box(local(p,a,-1.7,0,5.51),25.1,6.864,.597,a,STONE,(219,214,184))
    g.box(local(p,a,4.14,0,6.08),6.88,5.51,2.36,a,WOOD,(73,86,76))
    g.box(local(p,a,4.14,0,8.35),7.52,6.01,.411,a,STONE,(224,212,167))
    g.cylinder(local(p,a,-5.,0,5.99),1.42,3.32,7,OXIDE,(164,79,49))
    g.cylinder(local(p,a,-5.,0,8.81),1.53,.967,7,WOOD,ombra)

def retaining(g,t,x0,x1,deep,pitch=11.,cap=True):
    """An uninterrupted battered wall with its coping fixed to the upper
    elevation of each surveyed landing. The toe follows the lower bench."""
    n=max(2,round((x1-x0)/pitch))
    prev=None
    profile=[]
    for j in range(n+1):
        x=mix(x0,x1,j/n)
        y=front(x)+deep
        upper=t.at(x,y+5.25)+.83
        lower=min(t.at(x,y-8.6),upper-3.3)-2.4
        col=tint((169,146,117),.883+.126*field(x,y,41.))
        toe=g.point((x,y-6.1,lower),STONE,col,.383)
        head=g.point((x,y-3.5,upper),STONE,col,.978)
        cur=[toe,head]
        if cap:
            cur.extend([g.point((x,y-3.5,upper+1.62),STONE,crema,.893),
                        g.point((x,y+5.48,upper+.27),STONE,crema,.715)])
        if prev:
            for a,b,c,d in zip(prev,cur,cur[1:],prev[1:]):g.add(a,b,c,d)
        prev=cur
        profile.append([g.pts[k] for k in cur])
    return profile

def garden_wall(g,t,profile,rng,vineyard=False):
    """Ivy and overhanging gardens cling to the inclined wall. Set each
    spur on the actual lower tread and follow the sloping coping above."""
    u=rng.uniform
    for j,(A,B) in enumerate(zip(profile,profile[1:])):
        p,q=A[1],B[1]
        a=atan2(q[1]-p[1],q[0]-p[0])
        if (j%2==1 or vineyard) and rng.random()<.681:
            footing=min(A[0][2],t.at(A[0][0],A[0][1]-.67))-.116
            pillar=(p[0],.5*(A[0][1]+p[1])-.49,footing)
            color=rng.choice([(139,125,104),(169,141,111),(206,181,137)])
            g.box(pillar,u(1.71,2.669),4.15,p[2]-footing+.36,a,STONE,color,True,.661,.37)
        # Bushes grow in interrupted clumps along the wall rather than
        # obscuring the entire face with a second uninterrupted green stripe.
        if rng.random()>(.679 if vineyard else .423):continue
        color=rng.choice([(57,75,38),(77,84,38),(55,68,31),(94,103,54)])
        prev=None
        for k in range(7):
            r=.083+.139*k
            he=blend(A[2],B[2],r)
            to=blend(A[0],B[0],r)
            base=blend(to,he,u(.371,.892))
            if k in (0,6):base=blend(to,he,.974)
            h=u(.744,3.682) if k not in (0,6) else .241
            # The dark hanging tips curl back toward the stone.
            verts=(g.point((base[0],base[1]-.841,base[2]),LEAF,color,u(.359,.711)),
                   g.point((he[0],he[1]-1.174,he[2]+.42*h),LEAF,color,u(.767,1.083)),
                   g.point((he[0],he[1]+.322,he[2]+h),LEAF,color,u(1.053,1.467)),
                   g.point((he[0],he[1]+3.388,he[2]-.51),LEAF,color,.722))
            if prev:
                for r in range(3):g.add(prev[r],verts[r],verts[r+1],prev[r+1])
            prev=verts
        if not vineyard or rng.random()>.711:continue
        for _ in range(rng.randrange(1,4)):
            x,y,_=blend(A[3],B[3],u(.074,.978))
            y+=u(.06,3.31)
            plant(g,rng,(x,y,t.at(x,y)-2.46),u(6.6,12.8),11 if rng.random()<.62 else 12)

def stairs(t):
    g=Group('2.02   Scalinata dei limoni',HARBOUR)
    garden=Random(62593)
    for a,b,d in [(-826,-744,49.),(-715,-679,49.),(-649,-554,49.),
                  (-784,-674,94.),(-636,-567,94.),(-790,-698,142.),
                  (-635,-579,142.),(-726,-649,206.)]:
        garden_wall(g,t,retaining(g,t,a,b,d),garden)
    # Switchbacks. Each diagonally pitched flight is a solid side wall
    # and a pale travertine tread between the courtyards.
    def stair_flight(p,q,width):
        x,y,z=p
        u,v,w=q
        a=atan2(v-y,u-x)
        length=hypot(u-x,v-y)
        n=max(3,round((w-z)/1.07))
        for j in range(n):
            line=local(p,a,(j+.5)*length/n,0.,0.)
            floor=t.at(*line[:2])-1.
            top=mix(z,w,(j+1)/n)
            floor=min(floor,top-.69)
            g.box((line[0],line[1],floor),length/n+.216,width,top-floor,a,STONE,crema,True,1.,.414)
    for left,right,bottom,top in [(-681,-663,34.,55.),(-662,-681,79.,101.),(-682,-664,121.,147.)]:
        x,y=left,front(left)+bottom
        u,v=right,front(right)+top
        stair_flight((x,y,t.at(x,y)+.38),(u,v,t.at(u,v)+.61),6.63)

def basilica(t):
    g=Group('3.01   Chiesa di San Lupo',TOWN)
    a=azimuth(-740.)
    x=-740.;y=front(x)+165.
    p=(x,y,76.45)
    # Reserve the piazza and the modulated stone retaining wall below.
    assert clearplot(x-5,y,82.,51.55,a,True)
    reserve.add(x,y,50.)
    g.box(local(p,a,-5.,0,-8.),76.,48.5,8.07,a,STONE,pietra)
    g.box(local(p,a,-5.,0,-.7),77.,49.,1.02,a,STONE,crema)
    for k in (-1,1):
        g.box(local(p,a,28*k,-23.87,.041),17.,1.395,1.637,a,STONE,pietra)
        for j in range(4):
            q=local(p,a,k*(20.68+4.71*j),-23.9,.18)
            g.box(q,1.882,1.64,2.38,a,STONE,crema)
    fronton=local(p,a,0,-18.96,.14)
    g.box(local(p,a,0,-1.,-.613),22.5,34.9,22.3,a,STONE,(225,191,139))
    hip(g,local(p,a,0,-1.,21.58),36.361,23.77,5.88,a+pi/2,(163,83,47),crema)
    for k in (-1,1):
        g.box(local(p,a,k*13.4,-1.,0),6.6,32.1,13.2,a,STONE,pietra)
        hip(g,local(p,a,k*13.4,-1.,13.18),33.,7.14,2.75,a+pi/2,(149,75,43))
        g.box(local(p,a,k*15.498,9.,0),7.42,13.39,17.4,a,STONE,crema)
        hip(g,local(p,a,k*15.498,9.,17.3),7.81,14.,3.2,a,(131,71,41))
    # Pediment, side aisles, oculus and a stepped entrance.
    g.box(fronton,24.21,2.113,22.15,a,STONE,(236,211,167))
    g.box(local(fronton,a,0,0,20.72),25.21,2.711,1.57,a,STONE,crema)
    g.poly([local(fronton,a,dx,-1.152,z) for dx,z in [(-12.,22.),(12.,22.),(0,28.7)]],STONE,(237,218,176))
    for j in (-1,1):
        for dx in (4.11,10.48):
            g.box(local(fronton,a,j*dx,-1.05,0.),1.341,1.87,20.7,a,STONE,crema)
        doorway(g,local(fronton,a,j*7.52,-1.381,.789),3.749,6.45,a,(82,66,45))
    doorway(g,local(fronton,a,0,-1.387,.235),6.45,10.322,a,(56,48,37))
    g.poly([local(fronton,a,2.857*cos(j*tau/10),-1.42,15.542+2.857*sin(j*tau/10))
            for j in range(10)],WOOD,(44,64,59))
    for j in range(3):
        g.box(local(fronton,a,0,-3.551+.387*j,.18+j*.367),18.-2.*j,2.01,.473,a,STONE,crema)
    # Recessed pediment, a rose in the oculus and a cruciform stone finial.
    g.poly([local(fronton,a,dx,-1.36,z) for dx,z in [(-8.27,22.83),(8.27,22.83),(0.,27.38)]],
           STONE,(164,131,92))
    for k in range(6):
        ang=tau*k/6.
        g.poly([local(fronton,a,r*cos(ang+d),-1.602,15.542+r*sin(ang+d)) for r,d in
                [(0.,0.),(2.611,-.119),(2.611,.119)]],STONE,pietra)
    g.box(local(fronton,a,0,-.822,28.15),.657,.723,4.07,a,STONE,crema)
    g.box(local(fronton,a,0,-.822,30.629),3.369,.728,.614,a,STONE,crema)
    for k in (-1,1):
        for j in range(3):
            doorway(g,local(p,a,k*16.969,-10.+8.68*j,5.721),3.78,5.99,a+k*pi/2.,(47,54,49))
    tambour=local(p,a,0,8.13,18.55)
    g.cylinder(tambour,11.114,9.42,10,PLASTER,(219,188,144))
    prev=None
    for z,r,col in ((27.72,12.3,bronze),(33.17,11.23,(74,101,83)),(38.07,8.24,(91,117,95)),(41.8,2.82,(127,139,112))):
        ring=g.ring(local(p,a,0,8.13,z),r,r,10,a,ROOF,col)
        if prev:g.wall(prev,ring)
        prev=ring
    g.cylinder(local(p,a,0,8.13,41.658),3.026,3.682,8,STONE,crema)
    g.cylinder(local(p,a,0,8.13,45.14),3.421,4.58,8,ROOF,bronze,0.)
    # Separate square campanile. The four belfry piers and the space
    # under the crown read against the sky from across the water.
    b=Group('3.02   Campanile e lanterna',TOWN)
    shaft=local(p,a,-26.44,-5.7,-.31)
    def at(z):return local(shaft,a,0,0,z)
    b.box(at(-2.28),14.02,14.02,8.47,a,STONE,(172,152,125),True,.951)
    b.box(at(5.58),12.8,12.8,31.41,a,STONE,(221,191,148),False,.978,.726)
    for z in [6.24,21.8,35.42]:
        b.box(at(z),13.461,13.461,1.07 if z<34. else 2.12,a,STONE,crema)
    for side in range(4):
        ang=a+side*pi*.5
        here=local(shaft,ang,0,-6.564,0)
        doorway(b,local(here,ang,0,0,12.94),1.68,6.728,ang,(74,62,47))
        # Face of the clock.
        b.poly([local(here,ang,3.293*cos(j*tau/12),-.03,29.24+3.293*sin(j*tau/12))
                for j in range(12)],WOOD,ombra)
        b.poly([local(here,ang,2.813*cos(j*tau/12),-.236,29.24+2.813*sin(j*tau/12))
                for j in range(12)],STONE,(237,210,149))
        # Bronze clock hands, with a second arched slit in the lower shaft.
        b.poly([local(here,ang,u,-.444,z+29.24) for u,z in
                [(-.261,-.31),(2.18,.651),(2.01,1.064),(.031,.431)]],WOOD,ombra)
        b.poly([local(here,ang,u,-.475,z+29.24) for u,z in
                [(-.241,-.18),(.263,.18),(-.186,2.324),(-.599,2.124)]],WOOD,ombra)
        for dx in (-3.693,3.693):
            doorway(b,local(here,ang,dx,0,12.88),1.418,6.64,ang,(93,71,51))
        for dx in (-5.256,5.256):
            b.box(local(here,ang,dx,.227,6.84),1.19,1.06,28.75,ang,STONE,(236,205,158))
        # Hollow central bay with a suspended bell.
        b.box(local(shaft,ang,-4.58,-4.58,37.36),2.68,2.68,10.97,ang,STONE,crema)
        b.box(local(shaft,ang,-4.58,-4.58,46.76),3.37,3.37,1.14,ang,STONE,pietra)
    b.cylinder(at(41.28),2.28,4.58,8,WOOD,(67,62,39),1.27)
    b.cylinder(at(45.46),.57,3.17,5,WOOD,ombra)
    b.box(at(47.84),13.285,13.285,2.923,a,STONE,crema,True,1.093)
    b.box(at(50.62),14.74,14.74,.918,a,WOOD,(82,67,48))
    b.cylinder(at(51.42),6.351,4.662,8,STONE,pietra,5.991,a)
    b.cylinder(at(55.94),6.862,1.045,8,STONE,crema,6.443,a)
    b.cylinder(at(56.76),6.531,5.83,8,ROOF,bronze,3.549,a)
    b.cylinder(at(62.49),3.681,10.36,8,ROOF,(76,104,86),.38,a)
    b.cylinder(at(72.26),.391,4.28,5,WOOD,(85,63,38))
    b.box(local(shaft,a,0,0,74.9),4.189,.561,.641,a,WOOD,(103,77,52))
    print('Bell tower crown',tuple(round(v,2) for v in at(76.54)),flush=True)

def village(t):
    rng=Random(620031);u=rng.uniform
    g=Group('3.03   Case e logge',TOWN)
    orch=Group('3.04   Giardini ed orti',TOWN)
    basilica(t)
    # Room for the stair that cuts through the streets.
    for depth in (23.,64.,110.,165.,197.,224.):
        x=-671.5
        occupied.append((x,front(x)+depth,19.,31.,azimuth(x)))
    # Palazzo above the ferry landing and a second one on a high court.
    for x,v,w,d,h in [(-613.,22.,37.,18.,22.87),(-724.,67.,31.,17.,20.26),
                      (-592.,169.,29.,22.9,19.5),(-811.,164.,20.,16.,18.)]:
        house(g,rng,t,x,front(x)+v,w,d,h,azimuth(x),2)
    for row,(depth,start,stop) in enumerate([(22,-826.,-531.),(66,-829.,-536.),
                                             (112,-824.,-553.),(159,-838.,-535.),
                                             (183,-688.,-544.),(221,-821.,-572.),
                                             (248,-705.,-579.)]):
        x=start
        while x<stop:
            w=u(11.13,22.41) if row<4 else u(13.,24.)
            d=u(10.73,18.27)
            x+=w*.5
            if x+w*.4>stop:break
            y=front(x)+depth+u(-3.2,3.1)
            a=azimuth(x)+u(-.071,.078)
            high=u(13.13,21.83) if row<3 else u(9.54,16.58)
            style=rng.choices([0,1,2],weights=[6,4,1])[0]
            if not (row>4 and x< -744.) and rng.random()<.924:
                house(g,rng,t,x,y,w,d,high,a,style)
            x+=w*.5+u(2.94,8.93)
    # Narrow infill on the three most densely occupied streets. The larger
    # buildings above retain their courtyards and the views from the church.
    fill=Random(620091)
    for vx in (65.,112.,24.,159.,183.,216.):
        for j in range(32):
            x=-829.+j*9.18
            a=azimuth(x)+fill.uniform(-.041,.051)
            y=front(x)+vx+fill.uniform(-1.6,1.7)
            w=fill.uniform(8.15,12.37);d=fill.uniform(9.8,14.7)
            if (vx>184 and x< -740) or not clearplot(x,y,w,d,a):continue
            if fill.random()<.57:
                house(g,fill,t,x,y,w,d,fill.uniform(12.6,18.75),a)
    # Deliberately plant the skyline above the church sparsely. Its bell
    # openings and the sloped copper roof must clear the nearest trees.
    for _ in range(197):
        x=u(-887,-528);v=u(13.,257.)
        y=front(x)+v
        z=t.at(x,y)
        if z<2.5 or reserve.near(x,y):continue
        if x< -740. and v>183.:continue
        if not clearplot(x,y,1.,1.,0.):continue
        if rng.random()<.801:columnar(orch,rng,(x,y,z-1.36),u(12.,24.86))
        else:umbrella(orch,rng,(x,y,z-1.23),u(13.4,19.36))
    # Lower citrus and oak crowns between courts and in the garden west
    # of the piazza. Leave a corridor behind the open lantern.
    citrus=Random(40184)
    count=0
    for _ in range(690):
        x=citrus.uniform(-904.,-546.)
        y=front(x)+citrus.uniform(14.,218.)
        if not clearplot(x,y,1.875,1.875,0):continue
        z=t.at(x,y)
        if z<8.61 or z>92.:continue
        if hypot(*t.incline(x,y))>1.31:continue
        h=citrus.uniform(8.7,14.6)
        plant(orch,citrus,(x,y,z-2.367),h,citrus.choice([11,11,12,14]))
        count+=1
        if count>=112:break
    print('Terraced houses',len(occupied)-7,flush=True)

def stats(t):
    print('Main residential plots, x/depth inland')
    print([(int(x),round(y-front(x))) for x,y,w,d,a in occupied[7:]])
    print('Ramp to the fort')
    for x in range(-400,201,30):
        print(x,[round(t.at(x,y)) for y in range(24250,24701,30)])
    print('Vine row west, heights by depth')
    for x in range(-530,-319,12):
        print(x,round(front(x)),[round(t.at(x,front(x)+v)) for v in (127,153,181,201,217,243,259,281,300,314,333)])
    print('Sight line to the campanile through all registered solid geometry')
    for eye in [(136.,21444.,82.),(207.,22414.,53.),(124.,22750.,42.)]:
        ex,ey,ez=eye
        x,y,z=-762.89,24520.65,152.68
        f=(x-ex)/(y-ey)
        samples=[]
        for g in groups:
            if g.name.startswith('3.02'):continue
            for xx,yy,zz in g.pts:
                if abs(xx-ex-f*(yy-ey))>15.:continue
                samples.append((ez+(zz-ez)*(y-ey)/(yy-ey),g.name,xx,yy))
        if samples:print(eye,max(samples))

def row_of_merlons(g,p,a,w,z,n,c,swallow=False):
    for j in range(n):
        x=w*((j+.5)/n-.5)
        width=.565*w/n
        q=local(p,a,x,0,z)
        if swallow:
            for k in (-1,1):
                g.poly([local(q,a,u*width*k,-.078,v) for u,v in
                       [(0.,0.),(.512,0.),(.512,2.966),(.281,2.294),(0.,1.596)]],
                       STONE,c)
        else:g.box(q,width,1.736,2.244,a,STONE,c)

def hillfort(t):
    walls=Group('4.01   Cortine e bastioni',FORT)
    keep=Group('4.02   Mastio del Passero',FORT)
    rng=Random(1781);u=rng.uniform
    warm=(208,178,134);flint=(158,146,127)
    o=(-172.,24663.,352.938)
    a=.211
    corners=[(-79.,-18.),(-43.,-39.),(35.,-39.),(82.,-22.),(79.,20.),(46.,36.),(-32.,35.),(-74.,16.)]
    reserve.add(*o[:2],110.)
    g=walls
    for j,(pt,qt) in enumerate(zip(corners,corners[1:]+corners[:1])):
        x,y,_=local(o,a,*pt);b,d,_=local(o,a,*qt)
        ang=atan2(d-y,b-x)
        length=hypot(b-x,d-y)
        z=352.
        p=((x+b)/2,(y+d)/2,z)
        h=12.77+u(-.457,1.025)
        c=tint(warm,u(.814,1.047))
        g.box(local(p,ang,0,0,-13.),length+1.,9.2,13.+h,ang,STONE,c,True,.887,.414)
        g.box(local(p,ang,0,-.267,h-1.11),length+1.47,9.331,2.346,ang,STONE,crema)
        if j<3 or j==7:
            row_of_merlons(g,local(p,ang,0,-3.523),ang,length,h+.957,round(length/5.28),warm)
            for k in range(1,round(length/16)):
                q=local(p,ang,-length*.5+16*k,-4.01,-8.)
                g.box(q,3.717,5.722,19.74,ang,STONE,flint,True,.631)
        if j==1:
            gate=local(p,ang,5.39,-3.61,-4.58)
            g.box(gate,22.69,12.53,26.747,ang,STONE,warm)
            g.box(local(gate,ang,0,0,25.9),24.327,13.43,2.71,ang,STONE,crema)
            row_of_merlons(g,local(gate,ang,0,-5.7),ang,22.968,28.28,5,warm,True)
            doorway(g,local(gate,ang,0,-6.54,1.33),8.63,13.65,ang,ombra)
            for k in (-1,1):
                window(g,local(gate,ang,k*4.77,-6.566,19.31),1.671,3.566,ang)
    # The outer towers range from a partly fallen west roundel to the
    # steep tiled northeast turret. None is a scaled copy of the main keep.
    for j,r,h in [(0,10.66,23.13),(2,9.965,21.94),(3,11.06,29.67),(5,8.981,18.9),(7,8.7,16.9)]:
        p=local(o,a,*corners[j])
        g.cylinder(local(p,a,0,0,-11.),r*1.234,17.92,12,STONE,flint,r,a,True,.531)
        g.cylinder(local(p,a,0,0,6.12),r,h-6.02,12,STONE,warm,r*.947,a,True,.74)
        g.cylinder(local(p,a,0,0,h-.852),r*.947,2.89,12,STONE,crema,r*1.12,a)
        if j in (3,5):
            g.cylinder(local(p,a,0,0,h+1.89),r*1.186,r*.957,12,ROOF,(142,79,49),0.,a)
        else:
            for m in range(12):
                yaw=a+tau*m/12
                if j==7 and m in (1,3,7):continue
                g.box(local(p,yaw,0,-r*.971,h+1.736),r*.274,2.27,2.241,yaw,STONE,warm)
        if j<=3:
            for k in range(5):
                yaw=a+(k-2)*tau/9
                doorway(g,local(p,yaw,0,-r*.983,h-8.31),1.826,4.683,yaw)
    g=keep
    p=local(o,a,-29.,-6.,-.29)
    # The square keep spans 26 m and steps down into a colonnaded court.
    g.box(local(p,a,0,0,-3.8),31.5,31.5,17.1,a,STONE,flint,True,.882)
    g.box(local(p,a,0,0,12.83),27.31,27.31,31.78,a,STONE,warm,True,.969,.774)
    g.box(local(p,a,0,0,31.85),27.893,27.893,1.478,a,STONE,pietra)
    g.box(local(p,a,0,0,43.04),26.91,26.91,4.615,a,STONE,crema,True,1.135,.723)
    for side in range(4):
        ang=a+side*pi*.5
        row_of_merlons(g,local(p,ang,0,-14.41),ang,29.82,47.544,6,crema,True)
        for k in (-1,0,1):
            doorway(g,local(p,ang,k*6.366,-13.699,35.284),3.127,5.417,ang)
            window(g,local(p,ang,k*5.863,-13.897,23.46),1.743,3.418,ang,k==0 and side==0)
            g.box(local(p,ang,k*8.766,-13.338,41.371),2.472,2.477,2.983,ang,STONE,pietra,True,1.196)
    # White stone quoins and deep recesses give the tall keep its scale.
    for k in (-1,1):
        for j in (-1,1):
            g.box(local(p,a,k*12.881,j*12.881,9.247),2.453,2.453,34.02,a,STONE,crema,True,.827,.617)
    for j in range(2):
        ang=a+j*pi*.5
        for k in (-1,1):
            doorway(g,local(p,ang,k*4.44,-13.751,16.387),1.687,4.752,ang,(72,57,38))
    # Inner hall and stone loggia to the east of the mastio.
    hall=local(o,a,24.,5.,-.871)
    g.box(hall,54.72,24.21,21.654,a,PLASTER,(219,185,142))
    g.box(local(hall,a,0,0,20.87),55.61,25.361,1.054,a,STONE,crema)
    hip(g,local(hall,a,0,0,21.89),56.98,26.77,8.313,a,(147,69,46))
    loggia(g,local(hall,a,0,-12.39,12.81),a,48.,7.737,7,warm,True)
    for k in (-1,1):
        g.box(local(hall,a,k*16.,4.34,25.),3.14,3.026,6.73,a,STONE,warm)
    print('Fort skyline',tuple(round(v,2) for v in local(p,a,0,0,50.51)),flush=True)

def arcades(t):
    """The far coast road comes out of the headland and crosses a small
    inlet. The lake is visible through the intrados of every open span."""
    g=Group('5.01   Viadotto di Levante',AGRARIO)
    rng=Random(47162)
    n=15
    def axis(s):
        return (-172.+398.*s,24369.+234.*s-78.*sin(pi*s),47.7+6.46*s+1.53*sin(pi*s))
    def yaw(s):return atan2(234.-78.*pi*cos(pi*s),398.)
    def point(s,depth,z):return local(axis(s),yaw(s),0,depth,z)
    clear=[]
    for j in range(n):
        p,q=axis(j/n),axis((j+1)/n)
        length=hypot(q[0]-p[0],q[1]-p[1])
        radius=.5*length-2.67
        inset=radius/length
        c=tint((195,169,134),rng.uniform(.816,1.037))
        clear.append(round(axis((j+.5)/n)[2]-5.1-t.at(*axis((j+.5)/n)[:2])))
        # Arch intrados, stone arch ring, spandrel, coping and parapet.
        rows=[]
        for k in range(11):
            a=pi*k/10
            s=(j+.5-inset*cos(a))/n
            h=-4.04-radius*(1.-sin(a))
            rim=-4.04-radius+(radius+1.72)*sin(a)
            outside=(j+.5-(inset+1.72/length)*cos(a))/n
            verts=[g.point(point(s,-5.923,h),STONE,pietra,.58),
                   g.point(point(outside,-6.017,rim),STONE,crema,1.011),
                   g.point(point(outside,-5.624,rim-.161),STONE,c,.732),
                   g.point(point(outside,-5.624,0),STONE,c),
                   g.point(point(s,5.624,h),STONE,c,.483),
                   g.point(point(s,5.624,0.),STONE,c,.881)]
            if rows:
                old=rows[-1]
                for b,d in ((0,1),(2,3),(4,0),(5,4)):g.add(old[b],verts[b],verts[d],old[d])
            rows.append(verts)
        for k in range(4):
            s1=(j+k/4)/n;s2=(j+(k+1)/4)/n
            for y1,h1,y2,h2,col in [(-6.,-.713,-6.,1.363,crema),
                                     (-6.,1.363,5.866,1.363,(145,132,107))]:
                g.poly([point(s1,y1,h1),point(s2,y1,h1),point(s2,y2,h2),point(s1,y2,h2)],
                       STONE,col,[.77,.77,1.,1.])
        for k in (0.,.5):
            s=(j+k)/n
            g.box(point(s,-5.316,1.19),1.546,1.536,1.747,yaw(s),STONE,crema)
        for k in range(5):
            a=axis((j+k/5.)/n)
            reserve.add(*a[:2],12.4)
    for j in range(n+1):
        p=axis(j/n);ang=yaw(j/n)
        low=min(t.at(*local(p,ang,x,y)[:2]) for x in (-4.,0.,4.) for y in (-7.68,0.,7.68))
        floor=max(-5.,min(low-6.,p[2]-22.21))
        c=tint((162,147,124),rng.uniform(.785,1.023))
        # Piers continue behind the springers. A square cap joins adjacent
        # rings where the bridge gradient and turn angle change.
        g.box((*p[:2],floor),7.91,16.56,p[2]-16.47-floor,ang,STONE,c,True,.807,.454)
        g.box(local(p,ang,0,0,-18.082),6.49,13.251,18.16,ang,STONE,c,True,.949,.707)
        g.box(local(p,ang,0,0,-17.85),7.53,14.116,1.65,ang,STONE,pietra)
        if low<4.:
            g.box((*p[:2],-4.),9.45,17.92,8.243,ang,STONE,c,True,.852,.382)
    print('Viaduct clearance above the bed at midspan',clear,flush=True)

def vineyards(t):
    rng=Random(82221);u=rng.uniform
    g=Group('5.02   Le pergole e i muretti',AGRARIO)
    c=Group('5.03   Il podere e la limonaia',AGRARIO)
    trees=Group('5.04   Filari di cipressi',AGRARIO)
    garden=Random(1908)
    cottages=[(-482.,164.,14.1,10.31),(-388.,208.,13.4,9.3),(-496.,261.,13.68,11.38),(-379.,307.,14.6,9.56)]
    # A south-facing stepped limestone escarpment. The tracks curve with
    # the spring line, stopping short of the cypress-bordered farm lane.
    def pergola(x0,x1,d,saturation,slope,phase):
        n=round((x1-x0)/9.)+1
        color=blend((67,79,41),(123,121,59),saturation)
        prev=None
        for k in range(n+1):
            x=mix(x0,x1,k/n)
            y=front(x)+d+slope*(k/n-.5)+1.96*sin(k/n*pi+phase)
            if any(abs(x-X)<w*.5+2.6 and abs(y-front(X)-v)<depth*.5+1.6 for X,v,w,depth in cottages):
                prev=None
                continue
            z=t.at(x,y)
            lo=min(z,t.at(x,y-2.33))
            hi=max(z,t.at(x,y+1.81))
            h=hi+u(2.116,3.257)
            p=[g.point((x,y-2.136,lo-.66),LEAF,color,.54),
               g.point((x,y-.872,h),LEAF,color,u(.969,1.337)),
               g.point((x,y+1.86,h-.556),LEAF,color,u(.891,1.142)),
               g.point((x,y+2.35,z-.511),LEAF,color,.73)]
            if prev:
                for r in range(3):g.add(prev[r],p[r],p[r+1],prev[r+1])
            prev=p
    for j,depth in enumerate((144.,194.,244.,295.)):
        x0=-520.+u(-7.,6.)+j*4.5
        x1=-350.-u(0,7.)-j*4.3
        sep=-446.+j*4.
        # Break each long wall at the footpath and at the natural bare
        # limestone reveals. Varying ledge lengths avoid a staircase skyline.
        for left,right in [(x0+garden.uniform(0.,14.),sep-garden.uniform(7.,15.)),
                           (sep+garden.uniform(6.,12.),x1-garden.uniform(3.,16.))]:
            wall=retaining(g,t,left,right,depth+garden.uniform(-2.01,2.78),9.2)
            garden_wall(g,t,wall,garden,True)
            for x1a in (left,right):
                for _ in range(garden.randrange(2,6)):
                    xx=x1a+garden.uniform(-5.,5.)
                    yy=front(xx)+depth+garden.uniform(-12.,9.)
                    plant(trees,garden,(xx,yy,t.at(xx,yy)-2.36),garden.uniform(9.,19.),garden.choice((11,12,14)))
        for lo,hi in ((x0,sep-6.1),(sep+6.4,x1)):
            phase=u(0,tau)
            slope=u(-5.,3.8)
            for k in range(4):
                if k==3 and j==3:break
                pergola(lo+u(0.,6.),hi-u(0.,7.),depth+8.8+k*9.39,u(.179,.931),slope,phase)
        for k in range(4):
            x=sep+u(-.962,.911)+(-3.31 if k%2 else 3.17)
            y=front(x)+depth+5.86+12.1*k
            columnar(trees,rng,(x,y,t.at(x,y)-1.12),u(12.,18.43))
    # Stone road between the harbour, eastern farmstead and old cut.
    for start,stop in [(-527.,-463.),(-437.,-349.)]:
        garden_wall(g,t,retaining(g,t,start,stop,104.,8.),garden,True)
    for j in range(21):
        x=-531+j*9.78
        if j in (5,8,11,18):continue
        y=front(x)+111.5+u(-1.81,1.236)
        columnar(trees,rng,(x,y,t.at(x,y)-1.51),u(14.55,24.64))
    farms=0
    for x,v,w,d,h in [(-505.,46.,26.,16.,18.),(-474.,53.,22.,14.,21.44),
            (-460.,78.,16.,15.,12.),(-431.,61.,18.,14.,17.),(-420.,39.,13.,13.,13.),
            (-406.,63.,19.,15.,21.),(-381.,59.,13.,13.,13.),(-372.,37.,17.,13.,16.8),
            (-354.,68.,19.,13.,14.),(-484.,83.,18.,12.,16.3)]:
        farms+=house(c,rng,t,x,front(x)+v,w,d,h,azimuth(x)+u(-.113,.092),2 if w>20 else 1)
    # On the far abutment of the viaduct, a second smaller group of
    # houses around a terraced orchard. The upper slope returns to forest.
    for j in range(55):
        x=u(119.,337.);y=u(24565.,24694.)
        if reserve.near(x,y):continue
        w=u(11.9,22.26);d=u(10.47,17.86)
        if t.at(x,y)<42.6:continue
        sx,sy=t.incline(x,y)
        if hypot(sx,sy)>.492:continue
        a=min(.49,max(-.49,atan2(-sx,max(.112,sy))))+u(-.081,.077)
        if house(c,rng,t,x,y,w,d,u(12.62,19.86),a,j%3):
            farms+=1
            qx,qy,_=local((x,y,0),a,.71*w,-.47*d)
            columnar(trees,rng,(qx,qy,t.at(qx,qy)-2.),u(14.,21.55))
        if farms>=22:break
    # The small vaulted garden houses keep the stair landings in scale.
    for x,v,w,d in cottages:
        a=azimuth(x)
        y=front(x)+v
        farms+=house(c,garden,t,x,y,w,d,garden.uniform(8.76,12.48),a)
        xx,yy,_=local((x,y,0),a,w*.82,d*.25)
        columnar(trees,garden,(xx,yy,t.at(xx,yy)-1.9),garden.uniform(12.8,19.65))
    print('Vineyard and east bank farmhouses',farms,flush=True)

def shore_rocks(t):
    # Pick actual edge intersections. Drawn outcrops are embedded in the
    # lakebed. Short shingle points break up otherwise perfectly smooth bays.
    rng=Random(5194);u=rng.uniform
    coast=groups[0]
    segment=[]
    for tri in coast.face:
        points=[coast.pts[j] for j in tri]
        if min(q[2] for q in points)>0:continue
        banks=[]
        for a,b in zip(points,points[1:]+points[:1]):
            if (a[2]>0)==(b[2]>0):continue
            r=a[2]/(a[2]-b[2])
            banks.append((mix(a[0],b[0],r),mix(a[1],b[1],r)))
        if len(banks)!=2:continue
        ((x,y),(xx,yy))=banks
        if y>crest(x) or -847<x< -513 or x>1190:continue
        if x> -232 and y<24204.:continue
        length=hypot(xx-x,yy-y)
        if length>4.5:segment.append((x,y,xx,yy,length))
    g=Group('1.03   Le ghiaie',COAST)
    rng.shuffle(segment)
    count=0
    for x,y,xx,yy,length in segment:
        if reserve.near(x,y):continue
        a=atan2(yy-y,xx-x)
        if rng.random()<.54:
            f=u(.2,.8)
            tip=(mix(x,xx,f),mix(y,yy,f),-5.111)
            crag(g,rng,tip,min(29.,length*1.35),u(7.,20.),u(9.,19.),a,True,True)
            count+=1
        for j in range(rng.randint(1,3)):
            f=u(.09,.936)
            p=(mix(x,xx,f),mix(y,yy,f)-u(2.4,12.4),-4.1)
            crag(g,rng,p,u(3.2,12.8),u(4.2,11.),u(5.3,9.3),a+u(-.35,.35),True)
            count+=1
        if count>82:break

def thickets(t):
    """Broadleaf crowns for the broken woodland edge. Tall cypresses on
    the sunny coves and umbrella pines on the less exposed rock shelves."""
    rng=Random(751098);u=rng.uniform
    pines=Group('6.01   Cipresseta e pini domestici',TREES)
    olive=Group('6.02   Lecci e olivastri',TREES)
    woods=Group('6.03   Fascia di roverella',TREES)
    ridge=Group('6.04   Abeti di crinale',TREES)
    def allowed(x,y,z):
        if z<4.2 or z>482. or court(x,y)<1.17 or reserve.near(x,y):return False
        if vines(x,y-front(x))>.13:return False
        if town(x,y-front(x))>.21:return False
        if -880.<x< -732. and y>24490. and z>88.:
            # Thin out the handful of trees that might hide the lantern.
            for u0,v0 in [(136.,21444.),(207.,22414.),(124.,22750.)]:
                if abs(x-u0+(762.89+u0)*(y-v0)/(24520.65-v0))<23.:return False
        return True
    # Close to the hill towns expose irregular groups of individual trees.
    planted=0
    for _ in range(2300):
        x=u(-975.,676.)
        y=u(front(x)+13.,crest(x)+24.)
        z=t.at(x,y)
        if not allowed(x,y,z):continue
        if hypot(*t.incline(x,y))>.85:continue
        if field(x,y,71.)<-.25 and rng.random()<.73:continue
        h=u(14.8,25.9)
        if rng.random()<.617:
            columnar(pines,rng,(x,y,z-1.784),h)
        else:
            umbrella(pines,rng,(x,y,z-1.879),h*u(.814,1.121))
        planted+=1
        if planted==183:break
    # Small irregular evergreen masses on slopes between the upright trees.
    planted=0
    for _ in range(2800):
        x=u(-966.,1006.)
        y=u(front(x)+5.,crest(x)+28.)
        z=t.at(x,y)
        if not allowed(x,y,z):continue
        dx,dy=t.incline(x,y)
        if hypot(dx,dy)>1.345:continue
        if field(x,y,148.)<-.19 and rng.random()<.74:continue
        h=u(7.5,15.9)
        a=u(0,tau)
        c=rng.choice([(55,72,48),(73,85,54),(53,76,45),(75,87,51),(72,76,43)])
        r=h*u(.538,.896)
        verts=[(cos(a+j*tau/5),sin(a+j*tau/5),u(.82,1.24)) for j in range(5)]
        top=olive.point((x+.227*r,y-.115*r,z+h),LEAF,c,u(1.047,1.35))
        skirt=[olive.point((x+xx*r*k,y+yy*r*k,z+h*u(.251,.658)),LEAF,c,u(.641,1.071)) for xx,yy,k in verts]
        root=olive.point((x,y,z-.42*h),LEAF,c,.394)
        for j in range(5):
            olive.tri(skirt[j],skirt[(j+1)%5],top)
            olive.tri(skirt[(j+1)%5],skirt[j],root)
        planted+=1
        if planted==386:break
    # Interlocking patches of mixed woodland and upper pine forest use
    # real roots on surveyed triangles. The peak spacing is intentionally
    # denser than the valleys, where grove shading supplies the understory.
    count=0;cells=set()
    for _ in range(23600):
        x=u(-982.,1490.) if rng.random()<.683 else u(-974.,364.)
        crown=crest(x)
        if rng.random()<.428:
            v=u(-1.,1.)
            y=crown+v*abs(v)*112.
        else:
            y=u(front(x)+2.,min(crown+168.,back(x)-7.))
        key=(round(x/6.1),round(y/6.1))
        if key in cells:continue
        z=t.at(x,y)
        if not allowed(x,y,z):continue
        density=.734+.647*field(x,y,162.)+.372*field(x-.17*y,y,57.)
        if abs(y-crown)>51. and rng.random()>density:continue
        grade=hypot(*t.incline(x,y))
        if grade>1.17 or (grade>.734 and rng.random()<.486):continue
        cells.add(key)
        wet=field(x,y,229.)
        pine=sm(173.,402.,z+83.*wet)
        h=u(12.,22.2)+2.7*wet+pine*5.2
        if rng.random()<pine:
            plant(ridge,rng,(x,y,z-2.214),h,13 if rng.random()<.854 else 14)
        else:
            plant(woods,rng,(x,y,z-2.417),h,11 if rng.random()<.633 else 12)
        count+=1
        if count>=4520:break
    print('Tree strips',count,flush=True)

def validate(g):
    assert g.zero==0 and 0<len(g.pts)<65536
    for p,c in zip(g.pts,g.tint):
        x,y,z=p
        assert -1386.<=x<=1842. and 23885.<=y<=26826. and -100.<=z<=530.,(g.name,p)
        if x>=-230.:assert y>=24150.,(g.name,p)
        assert all(0<=v<=255 for v in c)
        assert c[3] in (1,2,3,4,5,6,7,8,9,11,12,13,14)
    # No exposed boundary edges are allowed on either surveyed land mesh.
    if g.name.startswith(('1.01','7.01')):
        edges=set()
        for f in g.face:
            a,b,c=[g.pts[k] for k in f]
            assert (b[0]-a[0])*(c[1]-a[1])>(b[1]-a[1])*(c[0]-a[0])
            for i,j in zip(f,f[1:]+f[:1]):
                if (j,i) in edges:edges.remove((j,i))
                else:edges.add((i,j))
        for i,j in edges:
            assert max(g.pts[i][2],g.pts[j][2])<=0.,('dry boundary',g.pts[i],g.pts[j])

def author(verts,tris):
    # This is the only file-writing path. The tile is read back from Blender
    # mesh coordinates, loop triangles, normals and per-vertex finish data.
    import bpy
    import numpy as np
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='Promontorio di San Lupo'
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='METERS'
    scene['Survey']='East, north, elevation. One Blender unit equals one metre above Pawna Sarovar.'
    scene['LAGO tile origin']=TILE
    scene['LAGO triangles']=tris
    scene['LAGO vertices']=verts
    cols={}
    material=[]
    for i,(name,c) in enumerate(materials):
        mat=bpy.data.materials.new(name=name)
        mat.diffuse_color=(*[(v/255.)**2.15 for v in c],1.)
        mat['LAGO index']=i
        material.append(mat)
    def segment(g):
        if g.collection not in cols:
            dest=bpy.data.collections.new(g.collection)
            scene.collection.children.link(dest)
            cols[g.collection]=dest
        mesh=bpy.data.meshes.new(g.name)
        mesh.from_pydata(g.pts,[],g.face)
        mesh.update()
        for mat in material:mesh.materials.append(mat)
        n=len(mesh.vertices);k=len(mesh.polygons)
        assert n==len(g.pts) and k==len(g.face)
        finish=np.asarray(g.tint,dtype=np.uint8)
        m=finish[np.array(g.face)[:,0],3].astype(np.int32)
        m[m>10]=LEAF
        mesh.polygons.foreach_set('material_index',m)
        if g.smooth:mesh.polygons.foreach_set('use_smooth',np.ones(k,dtype=bool))
        # Two independent attributes keep the byte-exact survey and its
        # botanical pivot data separate from Blender's solid preview colour.
        scale=finish.astype(np.float32)/255.
        channel=mesh.color_attributes.new(name='LAGO pigment and class',type='FLOAT_COLOR',domain='POINT')
        channel.data.foreach_set('color',scale.ravel())
        display=scale.copy();display[:,3]=1.
        display[finish[:,3]>10,:3]=np.array([.204,.293,.156],np.float32)
        display[finish[:,3]==LAND,:3]*=np.array([.708,.861,.619],np.float32)
        display[:,:3]**=2.15
        paint=mesh.color_attributes.new(name='Survey colours',type='BYTE_COLOR',domain='POINT')
        paint.data.foreach_set('color',display.ravel())
        mesh.color_attributes.active_color_index=1
        ob=bpy.data.objects.new(g.name,mesh)
        cols[g.collection].objects.link(ob)
        ob['LAGO triangles']=k
        ob['LAGO vertices']=n
        ob['Material classes']=','.join(str(v) for v in sorted(set(int(c[3]) for c in g.tint)))
        if np.any(finish[:,3]>10):
            ob['Grove coordinates']='The game turns the broadleaf strips about their roots using the signed R channel.'
        mesh.calc_loop_triangles()
        xyz=np.empty(n*3,np.float32);normal=np.empty_like(xyz)
        mesh.vertices.foreach_get('co',xyz)
        mesh.vertices.foreach_get('normal',normal)
        data=np.empty(n*4,np.float32)
        mesh.color_attributes['LAGO pigment and class'].data.foreach_get('color',data)
        colors=np.rint(data*255.).astype(np.uint8)
        assert np.array_equal(colors,finish.ravel())
        p=xyz.reshape(-1,3)[:,(0,2,1)].copy()
        p[:,0]+=2048.;p[:,2]=TILE-p[:,2]
        p=np.rint(p*8.)
        assert np.max(np.abs(p))<32768
        d=normal.reshape(-1,3)[:,(0,2,1)].copy()
        d[:,2]*=-1.
        length=np.linalg.norm(d,axis=1)
        assert np.all((length>.999)&(length<1.001)),(g.name,'bad normals',length.min())
        idx=np.empty(3*len(mesh.loop_triangles),np.int32)
        mesh.loop_triangles.foreach_get('vertices',idx)
        assert len(idx)==3*k and int(idx.min())>=0 and int(idx.max())<n
        # Catch shading errors on either side of very sharp creases before
        # writing the survey. Test the normal exactly as stored by LAGO.
        f=idx.reshape(-1,3)
        v=p[f]
        face=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
        weighted=np.sum(np.rint(d[f]*127.),axis=1)
        assert np.all(np.sum(face*weighted,axis=1)>0),(g.name,'opposing normals')
        return b''.join([struct.pack('<II',n,len(idx)),p.astype('<i2').tobytes(),
                         np.rint(d*127.).astype(np.int8).tobytes(),colors.tobytes(),
                         idx.astype('<u2').tobytes()])
    parts=[segment(g) for g in sorted(groups,key=lambda g:g.name)]
    raw=struct.pack('<4sIiI',b'LAGO',1,TILE,len(parts))+b''.join(parts)
    packed=gzip.compress(raw,compresslevel=5,mtime=0)
    print('LAGO',len(parts),'submeshes in one tile, bytes',len(raw),'compressed',len(packed),flush=True)
    assert len(packed)<1_000_000
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active
            v.clip_end=35000.;v.clip_start=.51
            v.region_3d.view_distance=1608.
            v.region_3d.view_location=(-212.,24631.,175.)
            v.region_3d.view_rotation=Vector((.391,-.899,.31)).to_track_quat('Z','Y')
            v.shading.color_type='VERTEX'
            v.overlay.show_overlays=False
    output=ROOT/'art'/'Promontorio.blend'
    result=bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    assert 'FINISHED' in result and output.stat().st_size>50000
    (ROOT/'public'/'models'/'promontorio.bin').write_bytes(packed)

def build():
    t=Terrain()
    if PLAN:
        plan(t)
        return
    t.output(Group('1.01   Punta delle Torri',COAST,True))
    ledges(t)
    skerries()
    waterfront(t)
    stairs(t)
    village(t)
    hillfort(t)
    arcades(t)
    vineyards(t)
    shore_rocks(t)
    thickets(t)
    if '--stats' in sys.argv:stats(t)
    verts=tris=0
    for g in groups:
        g.compact()
        print(g.name,len(g.pts),len(g.face),'triangles',g.zero,'discarded',flush=True)
        verts+=len(g.pts);tris+=len(g.face)
    print('TOTAL',verts,'vertices',tris,'triangles',flush=True)
    for g in groups:validate(g)
    assert verts<65536 and 45000<=tris<=75000
    if not CHECK:author(verts,tris)

if __name__=='__main__':build()
