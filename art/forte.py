"""GHAT • Rocca dell'Airone

An island fortress for the north shore of Pawna Sarovar. All dimensions in
metres. Model X is east, Y is north, Z is height above the waterline.

python art/forte.py --surface
blender --background --factory-startup --threads 1 --python-exit-code 1 --python art/forte.py
blender --background --factory-startup --threads 1 --python-exit-code 1 --python art/forte.py -- --audit

Only the surface pass needs NumPy and Pillow. No image inputs are required.
"""
from collections import Counter
import gzip
import json
from math import atan2, ceil, cos, exp, floor, hypot, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'public' / 'models' / 'forte.bin'
ATLAS = ROOT / 'public' / 'surface' / 'forte.webp'
SOURCE = ROOT / 'art' / 'Forte.blend'
# The western bank projects into the lake at this bend. Keep at least
# sixteen metres of open water to the surveyed shoreline.
SITE = (-54., 3172., -.104719755)
TILE, PAD = 384, 6
N = TILE-2*PAD


def clamp(x, a=0, b=1):
    return min(b, max(a, x))


def mix(a, b, t):
    return a+(b-a)*t


def grid(lo, hi, count):
    for j in range(count+1):
        yield mix(lo,hi,j/count)


def smooth(lo, hi, x):
    f = clamp((x-lo)/(hi-lo))
    return f*f*(3-2*f)


def surfaces():
    import numpy as np
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(35862)
    seed = Random(2309471)
    u = seed.uniform
    n = N
    sheet = np.empty((TILE*4,TILE*4,4),dtype=np.uint8)
    y,x = np.mgrid[0:n,0:n]/float(n)

    def store(index, pixels, repeat=True):
        a,b = index%4*TILE, index//4*TILE
        v = np.clip(pixels,0,255).astype(np.uint8)
        sheet[b:b+TILE,a:a+TILE] = np.pad(v,((PAD,PAD),(PAD,PAD),(0,0)),mode='wrap' if repeat else 'edge')

    def sat(p):
        return np.clip(p,0.,1.)

    def field(w,h=None,a=x,b=y):
        h = w if h is None else h
        grid = rng.normal(0.,1.,(h,w))
        i,j = np.floor(a*w).astype(int),np.floor(b*h).astype(int)
        fx,fy = a*w-i,b*h-j
        fx,fy = fx*fx*(3.-2.*fx),fy*fy*(3.-2.*fy)
        def row(z):
            return mix(grid[z%h,i%w],grid[z%h,(i+1)%w],fx)
        return mix(row(j),row(j+1),fy)

    def fbm(scale, octaves=6, rough=.62, a=x, b=y):
        return sum(field(scale*2**i,None,a,b)*rough**i for i in range(octaves))

    def rgba(colour, height):
        return np.dstack((colour,np.broadcast_to(height,(n,n))))

    def surface(col, brightness, height, warmth=0.):
        colour = np.array(col)*brightness[...,None]
        colour += np.asarray(warmth)[...,None]*np.array((19.,5.,-22.))
        return rgba(colour,height)

    gravel = rng.normal(0.,1.,(n,n))
    patina = fbm(4)
    ledge = .51*fbm(12)+.35*gravel
    for i, (w,h,pigment,joints,breakup) in enumerate((
        (8,13,(200,181,149),.039,.061),
        (11,16,(169,156,132),.057,.132),
        (14,28,(167,92,55),.081,.059))):
        # Individually shifted courses, rough chiselled edges and darker
        # lower arrises distinguish cut stone, rubble and Roman brickwork.
        a = x*w+.054*field(10,8)+breakup*.34*ledge+.039*patina
        b = y*h+.019*field(8,19)+breakup*(.395*ledge+.408*patina)
        shift = rng.uniform(.228,.811,h)
        a += shift[np.floor(b).astype(int)%h]
        ix,iy = np.floor(a).astype(int)%w,np.floor(b).astype(int)%h
        fx,fy = a%1.,b%1.
        distance = np.minimum(np.minimum(fx,1-fx)*h/w,np.minimum(fy,1-fy))
        edge = sat(distance/(joints*1.17)+.119*ledge)
        height = 88+101*edge+6*patina+11*ledge+7*gravel
        label = rng.normal(0.,1.,(h,w))[iy,ix]
        hue = rng.normal(0.,.39,(h,w))[iy,ix]
        brightness = 1.+.113*label+.055*patina+.068*ledge+.053*gravel
        brightness *= 1.+.173*(1.-sat(fy/.128))-.247*sat((fy-.88)/.14)
        brightness -= .333*(1.-sat((distance-.036)/.091))*sat(-ledge*.79)
        rock = surface(pigment,brightness,height,hue+.11*patina)
        joint = surface((99,88,73) if i<2 else (172,146,107),1.+.13*ledge,height,.15*patina)
        store(i,mix(joint,rock,edge[...,None]))

    bloom = fbm(3,rough=.73)
    streaks = field(42,4)+.43*field(113,6)
    bare = sat((bloom-.921+.209*ledge)*1.69)
    plaster = surface((223,192,148),1.+.025*streaks+.034*gravel+.049*patina,
                      157+6.*gravel+9.*ledge-27.*bare,.419*patina)
    under = surface((167,141,111),1.+.064*ledge+.041*bloom,131+12.*gravel)
    store(3,mix(plaster,under,bare[...,None]))

    # Concave and convex coppi, overlapped at the end of each run.
    v = y*13.+.044*field(11,12)
    a = x*20.+.093*field(9,8)+.072*np.sin(2*pi*v)
    row = v%1.
    ridge = (a%1.-.5)*2.
    crown = np.sqrt(np.maximum(0.,1.-(ridge*1.82)**2))
    tile = rng.normal(0.,1.,(13,20))[np.floor(v).astype(int)%13,np.floor(a).astype(int)%20]
    pigment = .85+.157*tile+.112*patina+.057*gravel
    pigment += .217*crown-.131*np.sin(tau*a)
    underlap = sat(row/.13)*sat((1.-row)/.11)
    pigment *= .591+.459*underlap
    store(4,surface((167,86,51),pigment,97.+71.*crown+43.*row+7.*gravel,.256*tile+.16*patina))

    # Weathered limestone with inclined bedding planes and split faces.
    a = x+.046*patina+.004*ledge
    b = y+.044*bloom+.18*np.sin(tau*x)*.38
    faults = abs(fbm(3,6,.551,a,b))
    folds = abs(fbm(7,5,.698,a+.04*patina,b))
    strata = abs(field(9,27,a,b))
    crack = 1.-sat(faults/.124)
    grain = .127*gravel+.103*ledge
    schist = 1.08+grain+.215*patina-.163*folds-.147*strata-.261*crack
    store(5,surface((146,139,125),schist,127+39*faults+26*folds-32*crack+42*grain,.39*fbm(6)))

    for index,w,colour in ((6,9,(76,118,107)),(7,13,(128,87,56))):
        a = x*w+.014*ledge
        upright = field(154,3)+.511*field(226,8)
        joint = 1.-sat(np.minimum(a%1,1-a%1)/.043)
        dye = rng.normal(0.,1.,w)[np.floor(a).astype(int)%w]
        bright = 1.+.075*patina+.118*dye+.061*upright+.057*gravel
        if index==6:
            bright += .53*joint-.318*sat((a%1-.936)*16)
            height = 144+74*joint
        else:
            bright -= .49*joint
            height = 165-71*joint+9*upright
        store(index,surface(colour,bright,height,.24*bloom))

    # A hand-drawn set of stained glass, wrought iron and carved surrounds.
    # The alpha channel records window light rather than transparency in the
    # stonework, reserving zero for the arches' actual cut-out silhouette.
    def canvas(size=n):
        im=Image.new('RGBA',(size,size),(59,48,38,0))
        return im,ImageDraw.Draw(im)

    def colour(rgb,k=1.,light=66):
        return tuple(round(clamp(v*k,0,255)) for v in rgb)+(light,)

    def wood(x0,y0,x1,y1,tone):
        d.rectangle((x0,y0,x1,y1),colour(tone,.594))
        d.rectangle((x0+4,y0+4,x1-4,y1-4),colour(tone))
        for k in range(y0+12,y1-9,8):
            d.rectangle((x0+7,k,x1-7,k+4),colour(tone,u(.52,.81)))
            d.line((x0+7,k+6,x1-7,k+6),colour(tone,u(1.13,1.42)),2)
        for k in (y0+11,y1-15):
            d.rectangle((x0,k,x1,k+7),colour(tone,.427))

    def arc(xc,base,r,bottom,pigment):
        d.pieslice((xc-r,base-r,xc+r,base+r),180,360,pigment)
        d.rectangle((xc-r,base,xc+r,bottom),pigment)

    def halo(xc,base,r,bottom,width,steps=15):
        for i in range(steps):
            def pixel(t,dr):
                q=pi+pi*t/steps
                return xc+dr*cos(q),base+dr*sin(q)
            tone=colour((203,178,132),u(.813,1.173))
            rr=r+width*(1.182 if i==steps//2 else 1.)
            points=(pixel(i,r),pixel(i+.973,r),pixel(i+.973,rr),pixel(i,rr))
            d.polygon(points,tone,outline=(92,71,52,66))
        for s in (-1,1):
            x0=xc+(r if s>0 else -r-width)*1.
            for y0 in range(base,bottom,37):
                d.rectangle((x0,y0,x0+width,y0+35),colour((191,165,128),u(.723,1.129)))
            d.rectangle((x0-4,base-3,x0+width+4,base+8),colour((226,198,154)))

    def bars(x0,y0,x1,y1,cols,rows,lit=True):
        d.rectangle((x0,y0,x1,y1),colour((39,34,32)))
        for j in range(cols):
            for i in range(rows):
                a=x0+j*(x1-x0)/cols
                b=y0+i*(y1-y0)/rows
                glass=colour((65,76,83),u(.511,1.174),seed.randint(172,255) if lit else 86)
                d.rectangle((a+2,b+2,a+(x1-x0)/cols-2,b+(y1-y0)/rows-3),glass)
                d.line((a+3,b+2,a+(x1-x0)/cols-2,b+2),colour((111,117,129)),1)

    def aged(index,im):
        v=np.asarray(im,dtype=float)
        v[...,:3]*=1.+(.05*gravel+.052*patina+.041*streaks)[...,None]
        store(index,v,False)

    im,d=canvas()
    d.rectangle((75,15,297,355),colour((91,77,64)))
    d.rectangle((81,17,292,350),colour((221,197,158)))
    d.rectangle((91,26,282,341),colour((49,45,41)))
    bars(103,39,271,333,4,6)
    d.rectangle((183,36,191,336),colour((141,95,61)))
    for a,b in ((1,81),(291,370)):
        wood(a,29,b,338,(49,81,73))
    d.rectangle((65,337,305,363),colour((132,111,85)))
    d.rectangle((60,335,311,344),colour((238,219,181)))
    d.rectangle((70,7,301,17),colour((209,190,152)))
    aged(8,im)

    im,d=canvas()
    arc(186,163,148,355,colour((64,52,43)))
    halo(186,163,141,321,25,19)
    for xc in (124,248):
        arc(xc,166,55,329,colour((35,34,32)))
        bars(xc-47,164,xc+47,327,3,5)
        for i in range(-2,3):
            d.line((xc,166,xc+sin(i*.578)*46,166-cos(i*.578)*46),colour((135,117,82)),4)
        halo(xc,166,52,319,11,11)
    for r,col in ((25,(218,188,145)),(17,(66,52,42)),(9,(193,151,87))):
        d.ellipse((186-r,76-r,186+r,76+r),colour(col))
    d.rectangle((10,328,361,342),colour((237,210,165)))
    d.rectangle((15,343,357,355),colour((137,112,83)))
    aged(9,im)

    im,d=canvas()
    arc(186,168,152,360,colour((26,28,30)))
    halo(186,168,149,344,23,23)
    for j in range(15):
        a=j*pi/8.
        d.line((186+43*cos(a),168+43*sin(a),186+136*cos(a),168+136*sin(a)),colour((139,110,69)),4)
    d.rectangle((42,163,331,355),colour((38,39,40)))
    bars(59,174,314,352,6,6)
    for j in range(7):
        a=56+j*44
        d.line((a,164,a,357),colour((23,26,26)),5)
    d.line((40,288,330,288),colour((24,26,25)),9)
    for j in range(16):
        a=62+j*16
        d.line((a,288,a,361),colour((25,24,24)),5)
    aged(10,im)

    im,d=canvas()
    arc(186,164,151,371,colour((48,33,23)))
    for j in range(19):
        a=54+j*14
        b=168-sqrt(max(0,131**2-(a-186)**2))
        d.rectangle((a,b,a+12,371),colour((103,64,39),u(.69,1.13)))
    halo(186,164,141,371,26,21)
    for s in (-1,1):
        for b in (174,305):
            x0=186+s*123
            d.line((x0,b,186+s*26,b),colour((37,33,29)),11)
            for x1 in range(34,127,23):
                a=186+s*x1
                d.ellipse((a-2,b-2,a+2,b+2),colour((147,129,91)))
        a=186+s*28
        d.ellipse((a-9,229,a+9,252),outline=colour((187,137,69)),width=5)
    d.line((186,51,186,371),colour((42,32,25)),6)
    aged(11,im)

    # A gilt heron and eight-point star on cloth, also used on the gates.
    im,d=canvas()
    d.rectangle((0,0,n,n),colour((140,25,16)))
    d.rectangle((8,8,n-9,n-9),outline=colour((236,174,53)),width=8)
    d.rectangle((22,22,n-23,n-23),outline=colour((227,146,44)),width=2)
    ivory=colour((251,226,156))
    gold=colour((236,182,65))
    for j in range(6):
        d.polygon(((217,201),(72,76+j*17),(146,204+j*6),(218,219)),ivory)
    for j in range(4):
        d.polygon(((205,210),(61,233+j*11),(151,214+j*16),(207,235)),gold)
    d.ellipse((143,185,253,241),ivory)
    d.line(((208,229),(249,187),(220,145),(244,110),(267,114)),ivory,width=19,joint='curve')
    d.polygon(((261,104),(323,121),(258,124)),gold)
    d.ellipse((250,105,259,114),colour((51,41,26)))
    d.line(((197,225),(149,280),(111,303)),gold,width=5)
    d.line(((225,221),(193,285),(194,323)),gold,width=5)
    for j in range(8):
        d.line((171,72,171+29*cos(j*pi/4),72+29*sin(j*pi/4)),gold,6)
    aged(12,im)

    # Leaf clusters are built branch by branch. Mipmapped alpha gives a
    # fine skyline at the scale of the surrounding masonry.
    im,d=canvas()
    d.polygon(((177,364),(184,19),(192,19),(199,364)),(54,48,35,255))
    for i in range(437):
        q=u(.031,.901)
        w=132*sin(q*pi)**.627*(.41+q*.943)
        sx=seed.choice((-1,1))
        x0=186+sx*w*u(.053,1.179)
        y0=q*n
        tone=u(.584,1.123)*(1.23-.479*q-.22*sx)
        d.line((186,y0+21,x0,y0),colour((56,56,32),tone,255),4)
        for j in range(32):
            a=seed.gauss(x0,16.75)
            b=seed.gauss(y0,10.36)
            r=u(2.,7.)
            if a<9 or a>n-9 or b<9 or b>n-26:
                continue
            d.polygon(((a-r,b+3),(a+sx*r*.51,b-r*2.),(a+r,b+3)),colour((73,85,42),tone*u(.679,1.426),255))
    store(13,np.asarray(im),False)

    im,d=canvas()
    for i in range(246):
        theta=u(0,tau)
        reach=u(0,1.)**.625
        x0=183+139*reach*cos(theta)
        y0=194+115*reach*sin(theta)
        light=u(.612,1.211)*(1.011+.284*reach-.199*sin(theta)+.177*cos(theta))
        for j in range(67):
            a=seed.gauss(x0,17.42)
            b=seed.gauss(y0,13.13)
            r=u(.719,5.29)
            if a<8 or a>n-8 or b<8 or b>n-8:
                continue
            d.ellipse((a-r,b-r,a+r,b+r*.871),colour((95,110,57),light*u(.514,1.43),255))
    store(14,np.asarray(im),False)

    im,d=canvas()
    for i in range(172):
        x0=u(.04,.96)*n
        length=clamp(.441+.26*sin(2.62+x0*.067)+u(-.116,.42),.11,.978)
        turn=u(-3,3)
        tone=u(.469,1.251)
        for j in range(int(length*71)):
            b=4.8*j+5.
            a=x0+sin(j*.32+turn)*11+.126*j*turn
            if a<16 or a>n-17:continue
            r=u(2.6,8.2)
            d.polygon(((a-r,b),(a,b+1.47*r),(a+r,b),(a,b-r)),colour((98,112,46),tone*u(.61,1.281),255))
            if seed.random()<.053 and j<22:
                d.ellipse((a,b,a+6,b+7),colour((231,88,95),tone,255))
    store(15,np.asarray(im),False)
    ATLAS.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(sheet).save(ATLAS,'WEBP',quality=84,method=3,exact=True)
    print(f'16 original finishes, {ATLAS.stat().st_size:,} bytes',flush=True)


if __name__ == '__main__' and '--surface' in sys.argv:
    surfaces()
    sys.exit(0)


# Geometry is split by architectonic element for editing in Blender. Two
# detail bands add mouldings and vegetation to one shared skyline. Distances
# are in metres, all masonry courses run horizontally around their returns.
rng = Random(458912)
u = rng.uniform
PARTS = []
WHITE, WARM, COOL = (255,)*3, (247,230,207), (205,213,218)
IRON, COPPER, BRASS = (59,54,49), (137,92,55), (224,158,78)
UP = (0.,0.,1.)
SCALES = (5.28,5.78,4.52,6.,5.42,8.52,4.5,3.8)


def rgb(c, t=1.):
    return tuple(round(clamp(t*a,0.,255.)) for a in c)


def vadd(a,b):
    return (a[0]+b[0], a[1]+b[1], a[2]+b[2])


def sub(a,b):
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def mul(a,t):
    return (a[0]*t, a[1]*t, a[2]*t)


def unit(a):
    t = hypot(*a)
    if t<1.e-6: raise ValueError(f'Zero length {a}')
    return mul(a,1/t)


def ring(x,y,r,n,a=0.):
    return [(x+cos(t)*r,y+sin(t)*r) for t in (a+i*tau/n for i in range(n))]


def edges(path):
    for i,pt in enumerate(path):
        yield pt,path[(i+1)%len(path)]


def rect(x,y,w,b,a=0.):
    c,s = cos(a),sin(a)
    return [(x+(c*j*w-s*k*b)/2,y+(s*j*w+c*k*b)/2)
            for j,k in ((-1,-1),(1,-1),(1,1),(-1,1))]


def surface_uv(pt,n,k):
    x,y,z = pt
    scale = SCALES[k] if k<8 else 7.
    if abs(n[2])>.79: return (x/scale, y/scale)
    return ((x if abs(n[1])>=abs(n[0]) else y)/scale, z/scale)


class Part:
    def __init__(self,section,name):
        self.section = section
        self.name = name
        self.faces = []
        self.xyz = []
        self.attrs = []
        self.tiers = []
        PARTS.append(self)

    def face(self,points,k=0,c=WHITE,t=0,uv=None,n=None):
        if n is None:
            n = unit(cross(sub(points[1],points[0]),sub(points[-1],points[0])))
        start = len(self.xyz)
        self.faces.append(tuple(range(start,start+len(points))))
        self.tiers.append(t)
        self.xyz.extend(points)
        self.attrs.extend((n,k,c,uv[i] if uv else surface_uv(p,n,k)) for i,p in enumerate(points))

    def stack(self,path,z1,z2,k=0,c=WHITE,t=0,top=True,bottom=False,upper=None):
        lo = [(x,y,z1) for x,y in path]
        hi = [(x,y,z2) for x,y in (upper or path)]
        for (p,q),(r,s) in zip(edges(lo), edges(hi)):
            self.face((p,q,s,r),k,c,t)
        if top: self.face(hi,k,c,t)
        if bottom: self.face(lo[::-1],k,c,t)

    def box(self,x,y,z1,w,b,z2,k=0,c=WHITE,t=0,ang=0.,top=True,bottom=False):
        self.stack(rect(x,y,w,b,ang),z1,z2,k,c,t,top,bottom)

    def roll(self,path,h,k=0,c=WHITE,t=0,top=True,bottom=False,a=0.):
        x,y,n = path
        def row(r,z):
            return [(i,j,z) for i,j in ring(x,y,r,n,a)]
        lo = row(*h[0])
        if bottom:self.face(lo[::-1],k,c,t)
        for radius,z in h[1:]:
            if radius:
                hi = row(radius,z)
                for (p,q),(r,s) in zip(edges(lo),edges(hi)):
                    self.face((p,q,s,r),k,c,t)
                lo = hi
            else:
                for p,q in edges(lo):self.face((p,q,(x,y,z)),k,c,t)
                return
        if top:self.face(lo,k,c,t)

    def beam(self,p,q,width,depth=None,k=7,c=WHITE,t=2,ends=False):
        v = unit(sub(q,p))
        axis = UP if abs(v[2])<.98 else (1.,0.,0.)
        x = unit(cross(axis,v))
        y = unit(cross(v,x))
        section = [vadd(mul(x,a*width/2),mul(y,b*(depth or width)/2))
                   for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
        lo = [vadd(p,d) for d in section]
        hi = [vadd(q,d) for d in section]
        for (i,j),(r,s) in zip(edges(lo),edges(hi)):
            self.face((i,j,s,r),k,c,t)
        if ends:
            self.face(lo[::-1],k,c,t)
            self.face(hi,k,c,t)

    def screen(self,f,x,z,w,h,k,c=WHITE,t=1,d=.075):
        l,r = x-w/2,x+w/2
        self.face((f.p(l,z,d), f.p(r,z,d), f.p(r,z+h,d), f.p(l,z+h,d)),k,c,t,
                  ((0,0),(1,0),(1,1),(0,1)))


class Wall:
    """Horizontal frame along a wall, positive offset faces the lake."""
    def __init__(self,x,y,a=0.,width=1.):
        self.x,self.y,self.a,self.w = x,y,a,width
        self.c,self.s = cos(a),sin(a)

    def p(self,x,z,d=0.):
        return (self.x+x*self.c+d*self.s,self.y+x*self.s-d*self.c,z)

    def strip(self,g,x,z,w,b,h,k=0,c=WHITE,t=1,d=0.,bottom=False):
        a,b0,_ = self.p(x,z,d)
        g.box(a,b0,z,w,b,z+h,k,c,t,self.a,bottom=bottom)


def walls(path):
    for (x,y),(a,b) in edges(path):
        yield Wall((a+x)/2,(b+y)/2,atan2(b-y,a-x),hypot(a-x,b-y))


def lin(lo,hi,n):
    if n==1: return (mix(lo,hi,.5),)
    return tuple(grid(lo,hi,n-1))


def bays(width,n):
    return lin(-width/2+width/(2*n),width/2-width/(2*n),n)


def roof(g,x,y,w,b,z,rise,a=0.,t=0,hip=True,c=WHITE):
    # The ridge runs along the long axis. A little exposed soffit beneath
    # every eave catches light even with the sun behind the palazzo.
    if w<b: return roof(g,x,y,b,w,z,rise,a+pi/2,t,hip,c)
    w+=.86
    b+=.86
    plane=Wall(x,y,a)
    low = [(*q,z) for q in rect(x,y,w,b,a)]
    L = .5*(w-b*.88 if hip else w)
    p,q = (plane.p(d,z+rise) for d in (-L,L))
    def tile(points,c):
        mid = Wall(points[0][0],points[0][1],atan2(points[1][1]-points[0][1],points[1][0]-points[0][0]))
        uv = [(((px-mid.x)*mid.c+(py-mid.y)*mid.s)/4.3,(pz-z)*.36) for px,py,pz in points]
        g.face(points,4,c,t,uv)
    tile((low[0],low[1],q,p),c)
    tile((low[2],low[3],p,q),rgb(c,.89))
    for j,k,r in ((1,2,q),(3,0,p)):
        if hip:tile((low[j],low[k],r),c)
        else:g.face((low[j],low[k],r),0,c,t)
    g.box(x,y,z-.32,w,b,z,7,(174,160,146),t,a,False,True)
    g.beam(p,q,.28,.22,4,(248,223,199),max(t,1),True)
    if hip:
        for i,r in enumerate((p,q,q,p)):
            g.beam(low[i],r,.163,.17,4,(244,218,191),2)


def chimney(g,x,y,z):
    g.box(x,y,z-2.28,.78,.85,z+.73,2,WHITE,1)
    g.box(x,y,z+.665,1.08,1.17,z+.88,0,WHITE,2)
    g.box(x,y,z+.883,.74,.72,z+1.24,16,(43,37,29),1)
    g.box(x,y,z+1.243,1.21,1.23,z+1.45,4,(248,214,178),1)


def window(g,f,x,z,w,h,k=9,t=1,lit=.51):
    light = k+32 if k in (8,9,10) and rng.random()<lit else k
    g.screen(f,x,z,w,h,light,rgb(WHITE,u(.857,1.)),t)
    if k in (8,9):
        f.strip(g,x,z+.019,w*(.69 if k==8 else .94),.34,.14,0,WHITE,2,.084)


def ivy(g,f,x,z,w,h,d=.116,t=1):
    g.screen(f,x,z-h,w,h,15,rgb(WHITE,u(.74,1.)),t,d)


def lantern(g,f,x,z,d=.32,s=1.):
    # A bronze bracket, a long frosted glass cylinder and a black hood.
    g.beam(f.p(x,z+.52*s),f.p(x,z+.52*s,d+.16),.078,None,17,IRON,2)
    f.strip(g,x,z-.12*s,.29*s,.26*s,.57*s,18,(255,213,146),1,d,True)
    f.strip(g,x,z+.45*s,.48*s,.413*s,.107*s,17,IRON,2,d)
    f.strip(g,x,z-.21*s,.31*s,.27*s,.10*s,17,IRON,2,d)


def crenel(g,f,z,w,h,x=0.,d=0.,depth=.84,k=0,c=WHITE,t=1):
    # Ghibelline swallow tails. Built as two convex buttresses that share
    # a diagonal edge at the central notch and keep a clean silhouette.
    l,r=x-.5*w,x+.5*w
    poly=((l,z),(r,z),(r,z+h),(x,z+h*.543),(l,z+h))
    outer=[f.p(s,t0,d+depth*.5) for s,t0 in poly]
    inner=[f.p(s,t0,d-depth*.5) for s,t0 in poly]
    for arr in (outer,inner[::-1]):
        if arr is outer:
            g.face(arr[:4],k,c,t)
            g.face((arr[0],arr[3],arr[4]),k,c,t)
        else:
            g.face((arr[4],arr[1],arr[2],arr[3]),k,c,t)
            g.face((arr[4],arr[0],arr[1]),k,c,t)
    for i in range(1,5):
        j=(i+1)%5
        g.face((outer[i],inner[i],inner[j],outer[j]),k,c,t)


def standard(g,x,y,z,height,width,a=-.28,full=True):
    foot=(x,y,z)
    tip=(x,y,z+height)
    g.beam(foot,tip,.171,None,17,IRON,0)
    g.roll((x,y,6),[(.15,z+height-.28),(.242,z+height+.064),(0,z+height+.52)],17,BRASS,1)
    f = Wall(x,y,a)
    cols,rows=12,3
    def point(q,r):
        return f.p(q*width,z+height-.32-width*.62*(1.-r)-.34*q,
                   sin(11.*q+.57*r)*q*.21)
    for i in range(cols):
        for j in range(rows):
            uv=((i/cols,j/rows),((i+1)/cols,j/rows),((i+1)/cols,(j+1)/rows),(i/cols,(j+1)/rows))
            g.face(tuple(point(*p) for p in uv),44,WHITE,0 if full else 1,uv)


# The headland is closed down to well below the water line. The surveyed
# triangles also determine the exact altitude of each coastal tree's roots.
BED = []
PROFILE = ((.0,36.4),(.302,35.9),(.385,33.8),(.536,24.),(.624,22.3),(.672,18.3),
           (.728,14.7),(.837,7.2),(.897,4.7),(.954,1.56),(1.003,.41),(1.07,-3.18))


def island(t,r):
    a=1.+(.68+.25*r)*(.067*cos(4*t+.45)+.055*sin(7*t-.17)+.058*sin(3*t-.211)+.016*cos(13*t))
    return (-4.2+46.31*r*cos(t)*a,2.1+53.37*r*sin(t)*a)


def elevation(x,y):
    # Barycentric interpolation of the exact tessellation, including
    # tilted shelves along the foot of the cliff.
    for x0,y0,x1,y1,a,b,c,d,p,q,r,h in BED:
        if x<x0 or x>x1 or y<y0 or y>y1:continue
        u0,v0=x-a,y-b
        i,j=(u0*d-v0*c)/h,(v0*p-u0*q)/h
        if i>=-.00001 and j>=-.00001 and i+j<=1.00001:
            return r[0]+i*r[1]+j*r[2]
    return -3.2


def triangle(g,a,b,c,detail=0):
    x,y,z = zip(a,b,c)
    p,q = x[1]-x[0],y[1]-y[0]
    v,w = x[2]-x[0],y[2]-y[0]
    det = p*w-q*v
    assert det>0,(a,b,c)
    BED.append((min(x),min(y),max(x),max(y),x[0],y[0],v,w,p,q,(z[0],z[1]-z[0],z[2]-z[0]),det))
    n=unit(cross(sub(b,a),sub(c,a)))
    moss = smooth(.58,.98,n[2])*smooth(.43,2.42,sum(z)/3.)
    c0 = tuple(mix(rock,grass,moss) for rock,grass in zip((245,234,217),(97,123,54)))
    g.face((a,b,c),5,rgb(c0,u(.789,1.069)),detail)


def boulder(g,x,y,w,z,b,h,a,t=1):
    # Fractured, slanting limestone plates. Filled all the way to the
    # mountain inside so the ridge line survives low camera angles.
    base = rect(x,y,w,b,a)
    upper = rect(x+cos(a)*w*.15,y+sin(a)*w*.15,w*.78,b*.84,a)
    lo=[(*p,z-h) for p in base]
    hi=[(*p,z+h*u(.06,.68)) for p in upper]
    mid = (x,y,z+h*.756)
    c = rgb((244,236,227),u(.713,1.06))
    for (p,q),(r,s) in zip(edges(lo),edges(hi)):
        g.face((p,q,s,r),5,rgb(c,u(.86,1.062)),t)
        g.face((r,s,mid),5,rgb((178,177,128),u(.72,1.139)),t)


def paved(x,y,z):
    return z<28.0 and (min(hypot(x-29,y+10),hypot(x-21,y-26),hypot(x+23,y+21))<7.24 or
                       (x>27. and y<-16. and x<32.26 and z<10.))


def cypress(g,x,y,z,h,t=0):
    if paved(x,y,z):return
    a=u(0,pi)
    w=h*u(.172,.246)
    c=rgb((232,247,233),u(.634,1.032))
    for i in range(3):
        g.screen(Wall(x,y,a+i*pi/3),0,z-.071*h,w,1.071*h,13,c,t,0.)


def bush(g,x,y,z,w,h,t=1,c=WHITE):
    a=u(0.,pi)
    for i in range(3):
        g.screen(Wall(x,y,a+i*pi/3),0,z-.18*h,w,h,14,rgb(c,u(.76,1.)),t,0.)


def pine(g,x,y,z,h,t=1):
    if paved(x,y,z):return
    c=rgb((219,236,184),u(.639,1.))
    lean=u(-.068,.068)*h
    fork=(x+lean,y,z+.542*h)
    g.beam((x,y,z-.18*h),fork,h*.044,None,7,COOL,t)
    a0=u(.05,pi)
    for i in range(4):
        a=a0+i*pi/2
        w=h*u(.284,.372)
        hood = (x+lean+w*.62*cos(a),y+w*.62*sin(a),z+h*(.712+.149*sin(a+.45)))
        g.beam(fork,hood,h*.016,None,7,c,t)
        bush(g,*hood,w*2.15,w*1.41,t,c)


def shore():
    bed = Part('01 • Promontorio','Glacial limestone')
    n=64
    last=None
    for j,(radius,height) in enumerate(PROFILE[1:]):
        row=[]
        for i in range(n):
            angle=tau*i/n
            r=radius+u(-.017,.017)
            x,y=island(angle,r)
            falloff=smooth(.3,.51,r)*(1.-smooth(.81,1.03,r))
            wave=.71*sin(angle*11+3.1)+.52*cos(angle*8-1.6)+.76*cos(angle*4-1.)
            z=height+mix(.28,1.82,falloff)*(wave+u(-.74,.81))
            row.append((x,y,z))
        if last:
            for (p,q),(r,s) in zip(edges(last),edges(row)):
                triangle(bed,p,r,s)
                triangle(bed,p,s,q)
        else:
            for p,q in edges(row):
                triangle(bed,(-4.,2.,36.46),p,q)
        last=row
    rock = Part('01 • Promontorio','Scree and broken shelves')
    grove = Part('01 • Promontorio','Stone pines')
    for i in range(208):
        a=tau*(i+u(-.27,.27))/208.
        r=u(.672,1.047)
        x,y=island(a,r)
        if x>27. and y<-22. or -16<x<26 and y<-26: continue
        z=elevation(x,y)
        if z<-.98 or z>24.7:continue
        w=u(1.43,6.21)
        if i%2==0:
            boulder(rock,x,y,w,z,u(.79,1.134)*w,u(1.33,4.31),a+u(-.27,.49),1 if w>3.75 else 2)
        elif z>.8:
            if i%7==1 and r>.775:pine(grove,x,y,z,u(5.21,11.37))
            elif i%9==3 and r>.752:cypress(grove,x,y,z,u(7.46,12.25),1)
            else:bush(grove,x,y,z,u(4.6,8.4),u(3.,6.1))
    # Small pockets of trees extending to the surface of the lake.
    for a0,r0 in ((-.36,.884),(.41,.793),(.836,.849),(-2.31,.86),(2.97,.882)):
        for i in range(5):
            x,y=island(a0+(i-2)*.061,r0+u(-.029,.026))
            z=elevation(x,y)
            if z>.53:cypress(grove,x,y,z,u(5.69,14.72),0 if i%2 else 1)


def arcade(g,f,x,z,w,spring,head,depth=.68,k=0,c=WHITE,t=1,steps=9,band=False):
    """Freestanding voussoirs and soffit. No opaque wall spans the opening."""
    radius=w*.5
    assert spring+radius<head
    back=-depth
    dark=rgb(c,.641)
    def arch(a,r,d):
        return f.p(x+cos(a)*r,spring+sin(a)*r,d)
    for i in range(steps):
        a,b = pi*i/steps,pi*(i+1)/steps
        p,q = arch(a,radius,0.),arch(b,radius,0.)
        r,s = arch(a,radius,back),arch(b,radius,back)
        u0,u1 = x+cos(a)*radius,x+cos(b)*radius
        g.face((q,p,f.p(u0,head),f.p(u1,head)),k,c,t)
        g.face((r,s,f.p(u1,head,back),f.p(u0,head,back)),k,dark,t)
        g.face((p,q,s,r),k,dark,t)
        if band:
            w0=radius+.25
            tone=rgb(WHITE,u(.792,1.))
            g.face((arch(a,radius,.056),arch(a,w0,.056),arch(b,w0,.056),arch(b,radius,.056)),0,tone,2)


def loggia(g,f,z,head,n,b=.83,depth=.74,t=1,band=False):
    pitch=(f.w-b)/n
    w=pitch-b
    spring=head-w/2-.397
    assert spring>z+.17
    for x in bays(f.w-b,n):
        arcade(g,f,x,z,w,spring,head,depth,0,WHITE,t,9,band)
    for x in lin(-(f.w-b)/2,(f.w-b)/2,n+1):
        f.strip(g,x,z,b,depth,head-z,0,WHITE,t,-depth/2)
        f.strip(g,x,spring-.185,b+.24,depth+.26,.215,0,WARM,2,-depth/2)
        f.strip(g,x,z,b+.18,depth+.192,.32,0,WARM,2,-depth/2)
    f.strip(g,0,head-.02,f.w+.34,depth+.27,.31,0,WHITE,t,-depth/2)


def balcony(g,f,z,x,w=3.82,depth=1.65):
    f.strip(g,x,z-.245,w+.29,depth,.279,0,WHITE,1,depth*.451,True)
    f.strip(g,x,z+.931,w+.11,.124,.12,17,IRON,1,depth*.903)
    for q in lin(-w*.5,w*.5,12):
        g.beam(f.p(x+q,z,depth*.90),f.p(x+q,z+.968,depth*.90),.061,None,17,IRON,2)
    for sign in (-1,1):
        p=x+sign*w*.5
        g.beam(f.p(p,z+.98),f.p(p,z+.98,depth*.903),.12,None,17,IRON,2)
        p=x+sign*w*.335
        g.beam(f.p(p,z-.946),f.p(p,z-.146,depth*.76),.215,None,7,WHITE,2)


OUTER = ((-31.,-7.),(-23.,-21.),(-11.,-28.),(4.,-30.),(23.,-22.),(29.,-10.),
         (29.,12.),(21.,26.),(-5.,31.),(-23.,23.),(-31.,11.))
SEAT = '02 • Muraglia'
CORTILE = '03 • Corte maggiore'
KEEP = '04 • Torre maestra'
CHAPEL = '05 • Santa Chiara'
HARBOUR = '06 • Scalo vecchio'


def turret(name,x,y,r,n,z,peak,roofed=True,brick=False):
    g=Part(SEAT,name)
    a=-pi/2-pi/n
    h=z-2.27
    k=2 if brick else 0
    g.roll((x,y,n),[(r+1.21,-4.),(r+1.21,17.4),(r+.17,26.8),(r,28.67)],1,WARM,0,False,a=a)
    g.roll((x,y,n),[(r,28.67),(r,h)],k,WHITE,0,False,a=a)
    g.roll((x,y,n),[(r+.24,27.87),(r+.24,28.57),(r,28.90)],0,WHITE,1,False,a=a)
    g.roll((x,y,n),[(r-.012,h),(r+.61,h+.63),(r+.61,z)],0,WARM,0,a=a)
    g.roll((x,y,n),[(r+.62,z-.286),(r+.737,z-.213),(r+.72,z+.03)],0,WHITE,1,a=a)
    toward=ring(x,y,r,n,a)
    for i,f in enumerate(walls(toward)):
        near=sin(f.a)-cos(f.a)*-1.>-.41
        if i%2==0:
            window(g,f,0,h-4.1,f.w*.851,3.54,10,1 if near else 2,.39)
            if near and not roofed:lantern(g,f,.12,h-5.189,.346)
        elif near:
            g.screen(f,0,h-3.98,.237,2.1,16,(46,38,33),1)
            g.screen(f,0,h-9.17,.23,1.52,16,(46,38,33),1)
        if i%3==0:ivy(g,f,0,27.73,f.w*u(.81,1.08),u(3.21,9.78),.356,1)
        if near:
            f.strip(g,0,h-.84,.578,.72,1.37,0,COOL,2,.232)
        if not roofed:
            crenel(g,f,z-.04,f.w*.69,1.515,d=.19,depth=.99,t=1)
    if roofed:
        g.roll((x,y,n),[(r+.92,z+.035),(r+.92,z+.388),(r+.54,z+1.12),(0.,peak)],4,WHITE,0,a=a)
        g.beam((x,y,peak-.39),(x,y,peak+1.74),.124,None,17,IRON,1)
        g.roll((x,y,6),[(.09,peak+1.59),(.27,peak+1.83),(0.,peak+2.104)],17,BRASS,1)
    else:
        g.roll((x,y,n),[(r-.62,z+.017),(r-.62,z+.671),(0.,peak)],4,(187,197,196),1,a=a)
        standard(g,x,y,peak-.36,5.41,3.54,a=-.346,full=False)


def gatehouse(f):
    g=Part(SEAT,'Porta dei Pescatori')
    x,y,_=f.p(0,0,-1.7)
    a=f.a
    g.box(x,y,.4,9.21,7.23,30.71,1,WARM,0,a,False)
    g.box(x,y,30.71,8.98,7.05,40.86,0,WHITE,0,a)
    g.box(x,y,37.072,9.16,7.27,37.36,2,WHITE,1,a)
    g.box(x,y,40.18,9.53,7.48,40.70,0,WHITE,0,a)
    roof(g,x,y,9.21,7.36,41.24,2.986,a,c=(224,209,196))
    face=next(walls(rect(x,y,8.98,7.05,a)))
    window(g,face,0,30.773,5.42,6.24,11,0)
    window(g,face,0,37.424,2.2,2.49,9,1,1.)
    for sign in (-1,1):
        p=sign*3.51
        face.strip(g,p,28.,.857,.57,9.14,0,WARM,1,.033)
        face.strip(g,p,36.86,1.06,.711,.44,0,WHITE,1,.033)
        lantern(g,face,p,34.41,.671,1.56)
        face.strip(g,p,39.951,1.97,.45,.21,7,WHITE,1,.09)
        g.screen(face,p,37.117,1.61,2.91,12,WHITE,1,.245)
    for sign in (-1,1):
        p=sign*3.78
        face.strip(g,p,2.,1.21,1.174,28.51,1,WARM,1,.265)
        ivy(g,face,p,30.1,1.61,u(4.3,9.8),.9,1)
    return face


def fortification():
    g=Part(SEAT,'Curtain and firing step')
    # Continuous retaining wall underneath the rampart. Each course rises
    # just above the last one and laps around the entry spur.
    g.stack(OUTER,-4.13,29.52,1,WHITE,0,False)
    g.stack(OUTER,29.52,31.14,0,WARM,0)
    for i,f in enumerate(walls(OUTER)):
        near=i<7
        f.strip(g,0,28.77,f.w+.199,.521,.53,0,WARM,0,.037,True)
        f.strip(g,0,30.601,f.w+.46,1.08,1.364,0,WHITE,0,-.08)
        f.strip(g,0,31.948,f.w+.26,1.194,.302,0,WARM,1,-.08)
        for x in bays(f.w,max(3,round(f.w/2.312))):
            if i==3 and abs(x)<4.378:continue
            crenel(g,f,32.212,1.415,1.53,x,-.09,.92,t=1 if near else 2)
        for j,x in enumerate(bays(f.w,max(2,round(f.w/5.38)))):
            if i==3 and abs(x)<4.716:continue
            if near:
                g.screen(f,x,25.8,.229,1.37,16,(48,44,41),1)
                if (j+i)%2==0:ivy(g,f,x,28.841,u(3.71,7.33),u(3.16,9.183),.179,1)
                if (j+i)%4==2:lantern(g,f,x,29.99,.436,1.27)
                if j%2==0:
                    g.screen(f,x,14.61,.378,2.23,16,(52,46,37),2)
            if j or i in (0,5):
                x-=2.133
                x0,y0,_=f.p(x,0.)
                pad=rect(x0,y0,1.732,2.471,f.a)
                cap=rect(x0,y0,1.164,.841,f.a)
                g.stack(pad,-3.129,28.01,1,WARM,1,True,False,cap)
                f.strip(g,x,27.761,1.401,1.116,.453,0,WHITE,2)
    g=Part(SEAT,'Upper enceinte')
    inner=((-25.,-10.),(-17.,-19.),(0.,-23.),(17.,-18.),(23.,-8.),(23.,17.),(12.,23.),(-16.,22.),(-25.,13.))
    g.stack(inner,17.2,37.43,1,WHITE)
    for i,f in enumerate(walls(inner)):
        f.strip(g,0,37.26,f.w+.42,.72,1.021,0,WARM,0,-.127)
        if i<6:
            for j,x in enumerate(bays(f.w,max(2,round(f.w/4.7)))):
                if j%2==0:ivy(g,f,x,37.3,4.48,5.084,.144,1)
                else:g.screen(f,x,33.712,.38,1.9,16,(42,40,36),1)
                f.strip(g,x,38.18,.78,.85,.77,0,WHITE,1)
    turret('Torre dello Scoglio',29.,-10.,5.42,14,45.13,46.94,False)
    turret('Bastione di ponente',-23.,-21.,5.26,9,40.54,47.26,True,True)
    turret('Torre delle Ronde',21.,26.,5.46,10,43.32,51.47)
    return gatehouse(tuple(walls(OUTER))[3])


def donjon():
    x,y,z=-5.84,5.72,37.43
    n=12.74
    g=Part(KEEP,'Bugnato and narrow lights')
    lower=rect(x,y,n+2.13,n+2.13)
    tower=rect(x,y,n,n)
    g.stack(lower,34.1,44.82,1,WARM,0,False,False,tower)
    g.stack(tower,44.82,59.86,0,(236,229,224),0,False)
    g.stack(tower,59.86,68.94,2,WHITE,0,False)
    for z0,h,b,k in ((44.44,.456,.471,0),(58.92,.291,.203,2),(59.67,.61,.466,0),
                     (60.56,.214,.24,0),(66.81,.451,.376,0),(68.241,.548,.811,0)):
        g.box(x,y,z0,n+b,n+b,z0+h,k,WHITE,1,bottom=h>.434)
    for i,f in enumerate(walls(tower)):
        if i in (0,1):
            for p in (-1,1):
                for j in range(10):
                    z0=45.01+j*1.35
                    b=1.13 if j%2 else .72
                    f.strip(g,p*(n-b)/2,z0,b+.1,.214,1.09,0,WHITE,2)
            for z0 in (46.7,51.38):
                for p in (-3.119,3.119):
                    g.screen(f,p,z0,.31,2.041,16,(50,47,44),1)
            if i==1:window(g,f,0.,54.238,3.61,4.458,9,0,1.)
        for p in (-3.124,0,3.124):
            window(g,f,p,61.547,2.331,4.186,9,0,.59)
        if i==0:
            tower_clock(f)
    g=Part(KEEP,'Machicolations and Ghibelline parapet')
    cap=n+1.648
    g.box(x,y,68.90,cap,cap,69.70,0,COOL,0,bottom=True)
    g.box(x,y,69.70,cap-.26,cap-.26,71.58,2,WHITE)
    g.box(x,y,71.53,cap+.041,cap+.041,71.98,0,WARM,0,bottom=True)
    for i,f in enumerate(walls(rect(x,y,cap,cap))):
        for x0 in bays(cap-.71,7):
            f.strip(g,x0,67.483,.566,1.46,1.564,0,WARM,1,-.693)
            if i in (0,1):
                g.beam(f.p(x0,66.84,-.88),f.p(x0,68.02,-.167),.556,.44,0,WHITE,2)
        for x0 in bays(cap,6):
            crenel(g,f,71.946,1.613,2.271,x0,-.462,.97,t=0)
        if i<2:
            for p in (-4.213,4.213):
                g.screen(f,p,69.894,.318,1.096,16,(39,39,41),1)
    roof(g,x,y,9.12,9.41,72.07,2.789,c=(218,197,193))
    standard(g,x,y,74.18,8.84,6.83,a=-.267)


def palazzo():
    g=Part(CORTILE,'Palazzo degli Aironi')
    x,y,w,b=10.812,9.833,17.138,17.317
    g.box(x,y,35.27,w,b,43.64,1,WARM,0,top=False)
    g.box(x,y,43.64,w,b,55.55,3,(253,238,222),0)
    g.box(x,y,43.41,w+.51,b+.52,43.981,0,WARM,1,bottom=True)
    g.box(x,y,49.52,w+.32,b+.32,49.85,0,WHITE,1)
    g.box(x,y,54.707,w+.345,b+.325,55.34,0,WHITE,1)
    roof(g,x,y,w+.19,b+.11,55.851,4.482)
    chimney(g,16.392,8.84,58.329)
    chimney(g,6.34,16.1,58.27)
    for i,f in enumerate(walls(rect(x,y,w,b))):
        n=5 if i%2==0 else 4
        for j,x0 in enumerate(bays(f.w,n)):
            if i<2:window(g,f,x0,39.13,1.971,3.718,10,1,.267)
            window(g,f,x0,44.76,2.957,3.933,9,1 if i<3 else 2,.543)
            window(g,f,x0,50.362,2.938,3.792,8,1 if i<3 else 2,.34)
            if i<2 and j%2:
                ivy(g,f,x0,43.39,3.137,u(1.43,3.179),.267)
            if i<2 and j in (0,n-1):lantern(g,f,x0,49.197)
        if i==0:balcony(g,f,44.63,0.,5.141)
        if i==1:
            for q in (-2.11,2.11):balcony(g,f,44.63,q,3.13)
    g=Part(CORTILE,'South wing')
    x,y,w,b=3.951,-9.41,19.65,7.287
    g.box(x,y,35.61,w,b,49.9,0,(245,231,211))
    roof(g,x,y,w,b,50.224,3.882,c=(252,233,196))
    chimney(g,-2.61,-10.141,52.99)
    for i,f in enumerate(walls(rect(x,y,w,b))):
        if i==2:continue
        for x0 in bays(f.w,6 if i==0 else 2):
            window(g,f,x0,45.021,2.541,3.819,10,1,.734)
            window(g,f,x0,39.82,2.221,3.417,8,1,.4)
        f.strip(g,0.,44.021,f.w+.29,.567,.311,0,WHITE,1,.037)
    g=Part(CORTILE,'Portico and gallery')
    x,y,w,b=4.81,-14.307,17.112,2.611
    g.box(x,y,36.116,w,b,38.32,0,WARM)
    f=next(walls(rect(x,y,w,b)))
    loggia(g,f,38.274,43.84,5,.671,.682,1,True)
    g.box(x,y,44.016,w+.44,b+.221,44.42,4,WHITE,0,bottom=True)
    for p in (-8.192,8.192):
        f.strip(g,p,38.212,.643,b,5.87,0,WARM,0,-b/2)
    for q in (-7.16,-3.48,0,3.48,7.16):
        f.strip(g,q,44.414,.874,.897,.991,0,WHITE,1,-.19)
    f.strip(g,0.,45.372,w,.344,.191,0,WHITE,1,-.19)
    g=Part(CORTILE,'Garden and orchard')
    for x,y,z,h in ((-9.,-16.2,37.4,11.7),(-12.,-16.1,37.4,9.411),(15.,-14.,37.39,11.2),
                    (17.3,-10.,37.4,8.1),(18.7,-6.2,37.4,14.56),(20.5,-3.,37.4,12.77),
                    (21.,5.74,37.39,8.674),(-16.8,18.3,37.4,13.2),(-22.6,14.6,37.4,11.13),
                    (-16.45,-22.,31.13,11.66),(23.9,-16.31,31.13,9.547),(-6.43,-26.,31.12,12.43),
                    (-3.,-25.31,31.12,9.84),(25.8,12.4,31.14,13.31),(26.,8.21,31.14,9.13)):
        cypress(g,x,y,z,h)
        bush(g,x,y,z,4.913,3.53,1)
    for x,y,z,h in ((-7.,-20.2,37.41,6.27),(18.67,-12.1,37.4,7.584),
                    (25.58,1.67,31.12,8.46),(-11.6,18.,37.3,8.73)):
        pine(g,x,y,z,h)


def rosette(g,f,z,r):
    n=16
    def rim(i,r,d):
        a=tau*i/n
        return f.p(r*cos(a),z+r*sin(a),d)
    for i in range(n):
        def band(b1,b2,d1,d2,k,c):
            g.face((rim(i,b1,d1),rim(i,b2,d2),rim(i+1,b2,d2),rim(i+1,b1,d1)),k,c,1)
        band(r*.78,r*.83,.132,.307,0,COOL)
        band(r*.83,r,.307,.307,0,(237,219,198))
        band(r,r*1.04,.307,.0,0,COOL)
        band(r*.06,r*.78,.116,.116,16,rng.choice(((49,58,63),(63,41,38),(53,44,42))))
        band(r*.173,r*.235,.144,.144,0,WHITE)
        if i%2==0:
            g.beam(rim(i,r*.194,.186),rim(i,r*.82,.186),.114,None,0,WHITE,1)
    g.screen(f,0,z-r*.14,.28*r,.28*r,17,BRASS,1,.167)


def cross_finial(g,x,y,z,h):
    g.beam((x,y,z-.345),(x,y,z+h),.167,None,17,IRON,0,True)
    g.beam((x-h*.303,y,z+h*.66),(x+h*.303,y,z+h*.66),.156,None,17,IRON,0,True)
    g.roll((x,y,7),[(.174,z-.16),(.38,z+.34),(.317,z+.651),(.154,z+.86)],17,BRASS,1)


def basilica():
    g=Part(CHAPEL,'Nave and apse')
    x,y,w,b=-17.475,2.911,10.126,17.812
    south=y-b/2
    g.roll((x,y+b/2-.086,14),[(4.71,35.8),(4.71,47.942)],0,WARM)
    g.roll((x,y+b/2-.086,14),[(4.99,47.92),(4.99,48.32),(0.,51.03)],4,WHITE)
    g.box(x,y,34.21,w,b,50.43,0,WARM)
    roof(g,x,y,w+.184,b+.16,50.67,4.761,hip=False)
    cross_finial(g,x,south+.01,55.33,2.661)
    for i,f in enumerate(walls(rect(x,y,w,b))):
        if i==0:
            # Roof returns and a stone rose, set back behind the porch.
            for j in (-1,1):
                g.beam(f.p(j*(w/2+.24),50.454,.558),f.p(0.,55.236,.558),.396,.25,0,WHITE,1)
                f.strip(g,j*(w/2-.44),37.42,.846,.7,12.974,0,WHITE,1)
                window(g,f,3.456*j,40.641,1.749,4.351,9,1,.54)
            rosette(g,f,48.29,2.031)
            window(g,f,0,37.44,4.34,6.689,11,0)
            g.box(x,south-1.42,37.38,5.51,3.51,37.81,0,WHITE)
            for s in (-1,1):
                f.strip(g,s*2.15,37.78,.53,.53,5.887,0,WHITE,0,2.608)
                lantern(g,f,s*2.15,41.47,3.,1.29)
            roof(g,x,south-1.48,5.,2.82,43.89,1.362)
            f.strip(g,0,50.135,w,.63,.183,2,COOL,2)
        elif i%2:
            for j,p in enumerate(bays(f.w-1.186,4)):
                window(g,f,p,44.08,2.242,5.23,9,1,.786)
                f.strip(g,p-1.489,37.4,.61,.89,12.73,0,COOL,1)
            f.strip(g,0.,49.838,f.w+.223,.61,.281,2,WHITE,1)
    g=Part(CHAPEL,'Campanile')
    x,y,w=-26.427,-7.814,6.76
    g.box(x,y,17.,w+.88,w+.88,32.,1,WARM)
    g.box(x,y,31.9,w,w,45.55,0,WHITE)
    g.box(x,y,45.48,w,w,53.42,2,WHITE)
    for z,b,t in ((32.,.32,1),(38.814,.41,1),(45.31,.453,0),(52.90,.788,0)):
        g.box(x,y,z,w+b,w+b,z+.493,0,WARM,t,bottom=True)
    for i,f in enumerate(walls(rect(x,y,w,w))):
        window(g,f,0.,46.913,3.073,4.467,9,1,.59)
        if i<2:
            for q in (-1.,1.):g.screen(f,q,40.482,.29,2.69,16,(52,46,43),1)
            ivy(g,f,-2.337,38.893,2.456,5.98)
        loggia(g,f,53.404,59.894,2,b=.764,depth=.754,t=0,band=True)
    g.box(x,y,60.,w+.728,w+.728,60.768,0,WHITE,0,bottom=True)
    g.box(x,y,60.66,w+1.,w+1.,60.997,4,WHITE,0,bottom=True)
    g.roll((x,y,8),[(3.274,60.991),(3.,61.719),(2.47,62.281),(.181,69.3)],6,WHITE,0,a=pi/8)
    for i,f in enumerate(walls(rect(x,y,w,w))):
        q,p,_=f.p(-2.586,0,-.726)
        g.roll((q,p,4),[(.791,60.86),(.676,61.937),(0.,64.24)],0,WARM,1)
    cross_finial(g,x,y,69.13,3.28)
    g=Part(CHAPEL,'Bronze bells')
    for s in (-1,1):
        centre=x+s*1.462
        g.beam((centre,y,56.884),(centre,y,60.147),.284,None,7,COOL,0)
        g.beam((centre-1.16,y,58.124),(centre+1.16,y,58.124),.178,None,7,COOL,1)
        g.roll((centre,y,9),[(1.031,55.19),(1.028,55.413),(.743,55.633),(.554,57.098),(.346,57.416)],17,(127,88,45),1,bottom=True)
        g.beam((centre,y,54.887),(centre,y,55.634),.155,None,17,IRON,1)
        g.roll((centre,y,6),[(.044,54.672),(.184,54.791),(.173,54.983),(.086,55.067)],17,IRON,2)


def stair(g,p,q,outward,index):
    # The projecting sills and parapet are part of the continuous structure.
    # A thin set of individual risers appears in the closest detail band.
    x,y,z=p
    u0,v,h=q
    f=Wall(x,y,atan2(v-y,u0-x),hypot(v-y,u0-x))
    w=3.78 if index!=4 else 3.15
    a,b=.937,f.w-.906
    def level(s):return mix(z,h,clamp((s-a)/(b-a)))
    for s in (1,-1):
        d=s*w*.5
        a1=f.p(a,z-.073,d)
        a2=f.p(b,h-.073,d)
        g.face((f.p(0.,-3.41,d),f.p(f.w,-3.41,d),a2,a1)[::s],1,WARM)
        for t1,t2,k,c in ((-.381,-.056,0,WHITE),(-.081,.794,1,WHITE),(.788,1.049,0,WHITE)):
            edge=d+.032*s*(k==0)
            g.face((f.p(a,z+t1,edge),f.p(b,h+t1,edge),f.p(b,h+t2,edge),f.p(a,z+t2,edge))[::s],k,c)
        g.face((f.p(a,z-.134,d-.418*s),f.p(a,z+.914,d-.418*s),
                f.p(b,h+.914,d-.418*s),f.p(b,h-.134,d-.418*s))[::s],1,COOL,1)
        g.face((f.p(a,z+1.049,d-.471*s),f.p(a,z+1.049,d+.032*s),
                f.p(b,h+1.049,d+.032*s),f.p(b,h+1.049,d-.471*s))[::s],0,WHITE)
        if s!=outward:continue
        for j,t0 in enumerate(bays(b-a-1.,max(1,round(f.w/6.2)))):
            p0=t0+(b+a)/2.
            z0=level(p0)
            r1,r2,_=f.p(p0,0.,d)
            f.strip(g,p0,-3.171,1.163,1.91,z0+2.361,1,COOL,1,d)
            g.stack(rect(r1,r2,1.167,1.907,f.a),z0-.83,z0+.176,0,WHITE,1,True,False,rect(r1,r2,.916,.534,f.a))
            f.strip(g,p0,z0-.091,.94,.658,1.71,0,WARM,1,d)
            f.strip(g,p0,z0+1.49,1.142,.846,.284,0,WHITE,1,d)
            if j%2==0:
                lantern(g,f,p0,z0+.832,d+s*.587,1.17)
                ivy(g,f,p0,z0-1.177,1.583,u(2.93,6.724),d+s*1.011)
            if p0>3.1 and z0>9.:
                ivy(g,f,p0-1.975,z0-.115,2.822,u(2.18,7.284),d+s*.071)
            if p0<5.821 and index==0:
                g.screen(f,p0+2.52,z0-12.359,2.76,5.91,10,COOL,1,d+s*.082)
    g.face((f.p(a,z-.103,w*.5),f.p(b,h-.103,w*.5),
            f.p(b,h-.103,-w*.5),f.p(a,z-.103,-w*.5)),0,WHITE)
    steps=max(2,round((z-h)/.187))
    d=.5*w-.331
    for j in range(steps):
        p0=mix(a,b,j/steps)
        p1=mix(a,b,(j+1)/steps)
        z0=level(p0)
        z1=level(p1)
        g.face((f.p(p0,z0,d),f.p(p1,z0,d),f.p(p1,z0,-d),f.p(p0,z0,-d)),0,WHITE,2)
        g.face((f.p(p1,z0,d),f.p(p1,z1,d),f.p(p1,z1,-d),f.p(p1,z0,-d)),0,COOL,2)


def ramp(gate):
    g=Part(HARBOUR,'Scalinata dei Pescatori')
    path=[gate.p(0.,30.826,1.76),(-10.,-38.26,24.137),(-10.,-44.512,21.608),
          (18.44,-44.512,10.367),(26.87,-37.911,6.127),(32.11,-42.12,2.218)]
    for i,(x,y,z) in enumerate(path):
        g.roll((x,y,9),[(2.739,-3.31),(2.588,z-.422),(2.824,z-.036)],1,WARM,a=.216)
        g.roll((x,y,9),[(2.849,z-.324),(2.849,z)],0,WHITE,0,a=.216)
        if i and i<5:
            s=-1. if i<3 else 1.
            a=2.178*s
            g.box(x+a,y,z,.752,.732,z+1.633,0,WARM)
            g.box(x+a,y,z+1.54,.934,.937,z+1.89,0,WHITE,1)
            g.box(x+a,y,z+1.864,.368,.362,z+2.481,18,(255,208,156),1)
            g.roll((x+a,y,4),[(.458,z+2.481),(0.,z+2.988)],17,IRON,1)
    for i,(p,q) in enumerate(zip(path,path[1:])):
        stair(g,p,q,(-1,-1,1,1,1)[i],i)
    # A pair of garden terraces behind the descending stair.
    g=Part(HARBOUR,'Limonaia')
    upper=((-11.64,-36.94),(4.52,-32.21),(22.313,-25.1),(26.,-15.238),
           (22.166,-12.),(3.21,-25.),(-17.897,-26.91))
    g.stack(upper,-1.35,22.274,1,WARM)
    garden=((9.11,-40.571),(16.,-41.815),(28.071,-32.84),(32.,-21.141),
            (30.,-10.532),(23.211,-15.155),(19.,-23.),(11.,-27.55))
    g.stack(garden,-3.04,11.876,1,COOL)
    for i,f in enumerate(walls(garden)):
        if i>3:continue
        f.strip(g,0,11.582,f.w+.34,.56,1.21,0,WHITE,0)
        f.strip(g,0,12.746,f.w+.37,.73,.291,0,WARM,1)
        for p in bays(f.w,max(1,round(f.w/5.32))):
            g.screen(f,p,7.3,1.953,3.98,10,COOL,1)
            f.strip(g,p-1.68,-2.,.83,1.231,14.48,1,WARM,1)
            ivy(g,f,p-1.69,12.653,2.594,u(4.524,7.73),.688)
    for x,y,z,h in ((-15.,-30.5,22.27,8.5),(-13.24,-32.357,22.27,10.42),
                    (18.79,-25.113,22.27,8.981),(22.34,-23.743,22.27,10.72),
                    (19.041,-34.06,11.873,9.78),(21.291,-32.37,11.873,7.152),
                    (26.41,-28.3,11.873,10.08),(28.05,-25.05,11.873,12.955),
                    (29.22,-21.33,11.873,9.75),(29.64,-17.,11.873,11.841)):
        cypress(g,x,y,z,h)
        bush(g,x,y,z,h*.436,h*.346)
    for x,y,z,h in ((-14.213,-29.97,22.27,7.91),(11.02,-39.315,11.87,5.732),
                    (24.47,-27.938,11.87,8.45),(26.93,-23.192,11.87,7.25)):
        pine(g,x,y,z,h)
    g=Part(HARBOUR,'Cottage of the gardener')
    x,y,w,b=14.912,-33.16,5.268,7.604
    g.box(x,y,10.207,w,b,18.652,3,(245,211,182))
    roof(g,x,y,w,b,18.947,2.843)
    chimney(g,13.728,-31.928,20.72)
    for i,f in enumerate(walls(rect(x,y,w,b))):
        if i>1:continue
        for x0 in bays(f.w,2):
            window(g,f,x0,15.46,2.313,2.64,8,1,.71)
            if x0<0. and i==1:
                window(g,f,x0,11.924,2.372,3.259,11,1)
            else:
                window(g,f,x0,12.613,1.934,2.172,8,1)


def boathouse():
    # The eastern wall straddles the lake. Two boat bays reach all the way
    # to the inner quay. Side walls, vaults, soffits and the dark back are
    # real surfaces so the reflected camera can also see into the shed.
    g=Part(HARBOUR,'Darsena')
    x,y,w,b=34.42,-32.612,8.231,11.937
    e=x+w/2
    west=x-w/2
    south=y-b/2
    north=y+b/2
    g.box(west-.11,y,-3.411,1.363,b,6.74,1,(164,152,144))
    for j in (-1,1):
        g.box(x,y+j*(b-.751)/2,-3.161,w,.751,6.763,1,WARM)
    front=Wall(e,y,pi/2,b)
    loggia(g,front,-1.677,6.481,2,.831,1.108,0,True)
    g.box(x,y,6.619,w+.543,b+.542,7.043,0,WHITE,0,bottom=True)
    g.box(x,y,7.041,w,b,12.473,3,(255,238,214))
    g.box(x,y,11.876,w+.329,b+.286,12.231,2,WHITE,1)
    roof(g,x,y,w+.213,b+.199,12.748,3.575)
    chimney(g,32.963,-29.181,15.284)
    for i,f in enumerate(walls(rect(x,y,w,b))):
        n=3 if i%2 else 2
        for p in bays(f.w,n):
            window(g,f,p,8.094,2.767,3.212,8,1,.48)
            if i==0:window(g,f,p,2.784,1.948,2.746,9,1,.28)
        if i==1:
            balcony(g,f,7.913,0.,4.51,1.281)
            for x0 in (-5.172,0.,5.172):lantern(g,f,x0,5.03,.511,1.623)
        if i==0:
            f.strip(g,0.,7.118,w+.436,.483,.287,0,WHITE,1)
            lantern(g,f,0.,6.293,.41,1.36)
    # Quay and inclined gangway to the covered landing.
    g.box(32.94,-42.129,-3.21,9.415,5.42,2.214,1,WHITE,0)
    g.box(32.94,-42.129,1.881,9.86,5.74,2.216,0,WHITE,0)
    g.box(35.33,-39.421,-3.02,4.821,2.173,2.218,1,WHITE)
    g.box(27.291,-35.92,-3.09,7.182,4.639,6.121,1,WHITE)
    g.box(27.291,-35.92,5.834,7.439,4.987,6.126,0,WHITE)
    g.box(39.071,-41.38,-3.38,4.231,8.17,.843,1,COOL)
    g.box(39.071,-41.38,.628,4.57,8.449,.864,0,WARM)
    for i in range(7):
        x0=37.422+i*.347
        g.box(x0,-42.263,.84,.368,3.374,2.201-i*.201,0,WHITE,1)
    for j in range(6):
        x0=29.1+j*2.203
        g.roll((x0,-45.14,6),[(.168,-1.134),(.168,.978),(.238,1.129),(.217,1.259)],7,WARM,2)
    for x0,y0 in ((40.778,-37.72),(40.778,-44.274),(34.241,-44.321)):
        z=.861 if x0>40. else 2.218
        g.beam((x0,y0,z-.041),(x0,y0,z+3.941),.147,None,17,IRON,1)
        g.box(x0,y0,z+3.412,.427,.427,z+4.141,18,(255,223,171),1)
        g.roll((x0,y0,4),[(.52,z+4.126),(0.,z+4.624)],17,IRON,1)
    # Bollards and long weathered clusters of oak mooring posts.
    for p in (-4.946,-.04,4.965):
        for d in (1.846,4.487):
            x0,y0,_=front.p(p,0.,d)
            for j in range(3):
                g.roll((x0+.267*cos(tau*j/3),y0+.267*sin(tau*j/3),5),
                       [(.186,-1.17),(.163,u(1.461,2.131))],7,COOL,2)
            g.roll((x0,y0,7),[(.48,.834),(.492,1.31)],17,IRON,2)
    standard(g,35.206,-32.317,15.624,4.418,2.712,a=-.397,full=False)


def tartana():
    g=Part(HARBOUR,'Vela al terzo')
    f=Wall(34.84,-49.34,.193)
    # Swept gunwales with a pronounced sheer at the bow and a shallow
    # clinker-planked hull. The compressed waterline is always submerged.
    pts=[]
    for i in range(22):
        a=tau*i/22
        x=6.232*cos(a)
        d=1.664*sin(a)*(1.-.263*cos(a))
        z=.978+.65*abs(cos(a))**4+.286*cos(a)
        pts.append((x,d,z))
    for (x,d,z),(x1,d1,z1) in edges(pts):
        rows=((-.69,.794,.516,.0),(0.,.929,.864,.084),
              (.0,.999,.966,.744),(.0,1.,1.,.876),(.0,1.,1.,1.))
        for i,(r0,r1) in enumerate(zip(rows,rows[1:])):
            def here(x,d,z,k):
                p,q,h,v=k
                return f.p(x*q,p+z*v,d*h)
            c=((76,54,46),(97,66,45),(202,210,174),(56,75,79))[i]
            g.face((here(x,d,z,r0),here(x1,d1,z1,r0),here(x1,d1,z1,r1),here(x,d,z,r1)),80,c,1)
        p,q=f.p(x,z,d),f.p(x1,z1,d1)
        g.beam(p,q,.149,.143,71,WARM,1)
        g.face((p,q,f.p(0.,.917)),71,WARM,1)
    g.beam(f.p(.36,.79),f.p(.71,12.713),.191,None,71,WHITE,1)
    g.beam(f.p(-3.39,3.058),f.p(4.187,13.509),.163,None,71,WHITE,1)
    g.beam(f.p(-4.14,2.944),f.p(5.147,2.944),.112,None,71,WHITE,1)
    for x in (-5.412,5.7):
        for d in (-.632,.632):
            g.beam(f.p(.671,11.831),f.p(x,1.335,d),.047,None,80,IRON,2)
    # The lowered lateen sail is gathered in bunches along the yard.
    for i in range(11):
        a=(i-.049)/11.
        b=(i+1.049)/11.
        r=u(.264,.51)
        g.beam(f.p(-3.39+7.57*a,3.058+10.451*a,.193),
               f.p(-3.39+7.57*b,3.058+10.451*b,.193),r,r,80,rgb((236,210,174),u(.792,1.)),1,True)
    for i in range(5):
        x=-2.461+i*1.122
        g.beam(f.p(x,1.039,-1.37),f.p(x,1.039,1.37),.273,.164,71,WARM,2)
    g.box(31.95,-49.878,.898,1.322,1.317,1.613,71,WHITE,1,.193)
    for j in (-1,1):
        a=f.p(5.21*j,1.401,-.713)
        b=(34.84+j*4.65,-44.48,1.087)
        g.beam(a,b,.065,None,7,COOL,2)


def model():
    rng.seed(458912)
    PARTS.clear()
    BED.clear()
    shore()
    gate=fortification()
    donjon()
    palazzo()
    basilica()
    ramp(gate)
    boathouse()
    tartana()
    return PARTS


# The face is radial, the numerals are raised, and the two independent
# hands take their local pivot to WebGL. It reads a quarter to five on a
# sunny afternoon. The hands advance with the clock and the light preset.
DIAL = (-5.84,55.632)
INITIAL = 16.75


def tower_clock(f):
    g=Part(KEEP,'Orologio')
    n=48
    mid=DIAL[1]
    assert abs(f.x-DIAL[0])<.00001
    def p(i,r,d):
        a=tau*i/n
        return f.p(r*cos(a),mid+r*sin(a),d)
    bands=((3.61,.011),(3.61,.211),(3.375,.381),(3.303,.431),
           (3.238,.289),(3.06,.31),(2.972,.192))
    for j in range(n):
        for i,((r,h),(q,k)) in enumerate(zip(bands,bands[1:])):
            kind,paint=((0,COOL),(0,WHITE),(21,BRASS),(0,WARM),(17,IRON),(21,BRASS))[i]
            g.face((p(j,r,h),p(j+1,r,h),p(j+1,q,k),p(j,q,k)),kind,paint,0 if i in (0,1,5) else 1)
        g.face((p(j,2.978,.188),p(j+1,2.978,.188),f.p(0.,mid,.188)),20,(36,56,71),0)
        if j%4==0:
            g.face((p(j,1.861,.254),p(j+1,.794,.254),p(j-1,.794,.254)),21,(209,136,51),1)
        for r in (.818,1.998):
            g.face((p(j,r,.248),p(j,r+.062,.248),p(j+1,r+.062,.248),p(j+1,r,.248)),21,BRASS,1)
    def clock_point(angle,x,y,z):
        return f.p(sin(angle)*y+cos(angle)*x,mid+cos(angle)*y-sin(angle)*x,z)
    for i in range(60):
        a=tau*i/60
        w=.084 if i%5==0 else .031
        h=2.792 if i%5==0 else 2.891
        pts=((-w,h),(w,h),(w,2.967),(-w,2.967))
        g.face([clock_point(a,x,y,.245) for x,y in pts],21,BRASS,1 if i%5==0 else 2)
    for i,number in enumerate(('XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI')):
        a=tau*i/12
        for offset,glyph in zip(bays(len(number)*.263,len(number)),number):
            lines={'I':[(0.,0.)],'V':[(.124,0.),(-.124,0.)],'X':[(.124,-.124),(-.124,.124)]}[glyph]
            for u0,v in lines:
                pts=((v-.042,2.144),(v+.042,2.144),(u0+.042,2.686),(u0-.042,2.686))
                g.face([clock_point(a,offset+x,y,.264) for x,y in pts],21,(251,203,119),1)
    for k,a,r,d,w in ((22,INITIAL*tau/12,1.85,.313,.166),(23,INITIAL*tau,2.66,.379,.113)):
        pts=((-w,-.334),(w,-.334),(w*.532,r*.621),(w,r*.71),(0.,r),(-w,r*.71),(-w*.532,r*.621))
        g.face([clock_point(a,x,y,d) for x,y in pts],k,(255,231,141),0)
    for i in range(16):
        g.face((p(3*i,.28,.421),p(3*i+3,.28,.421),f.p(0.,mid,.514)),21,BRASS,1)


# ---------------------------------------------------------------------
# Native materials and export
# ---------------------------------------------------------------------

FINISHES = ('Hewn limestone','Fieldstone','Fired brick','Ochre plaster','Coppi',
            'Bedded schist','Verdigris','Oak boards','Persiana','Bifora','Ferrata',
            'Portone','Airone','Cypress','Umbrella pine','Trailing vine','Paint',
            'Forged metal','Opal lantern','Unassigned','Blue enamel','Gilt bronze',
            'Hour hand','Minute hand')
POSITION_UNITS=320
UV_UNITS=1024


def estimate():
    summary=Counter()
    vertices=0
    model()
    assert len(set(g.name for g in PARTS))==len(PARTS)
    for g in PARTS:
        assert len(g.faces)==len(g.tiers) and len(g.xyz)==len(g.attrs)
        assert all(abs(q)*POSITION_UNITS<32767 for p in g.xyz for q in p)
        assert all(abs(q)*UV_UNITS<32767 for n,k,c,v in g.attrs for q in v)
        assert all(abs(hypot(*n)-1.)<.0001 for n,k,c,v in g.attrs)
        for t,face in zip(g.tiers,g.faces):
            assert 0<=t<=2 and len(face)>=3
            points={tuple(round(q*POSITION_UNITS) for q in g.xyz[i]) for i in face}
            assert len(points)==len(face),g.name
            summary[t]+=len(face)-2
        vertices+=len(g.xyz)
    assert vertices<65536
    print(f'{len(PARTS)} components, {vertices:,} vertices')
    print(f'Triangles by cumulative tier: {summary[0]:,}, {summary[0]+summary[1]:,}, {sum(summary.values()):,}')


def material(bpy,cache,image,code):
    if code in cache:return cache[code]
    k=code%32
    name=FINISHES[k]+(' • warm' if code&32 else '')+(' • boat' if code&64 else '')
    m=bpy.data.materials.new(name)
    m['Finish code']=code
    cache[code]=m
    palette=((190,172,140),(138,122,104),(133,71,42),(213,175,127),(144,65,41),
             (113,108,95),(77,116,99),(111,72,49),(63,81,69),(90,72,59),(58,54,45),
             (91,57,38),(156,42,18),(43,58,27),(74,91,36),(60,74,36),(58,51,46),
             (80,71,61),(255,186,87),(126,135,156),(43,59,73),(214,150,86),(233,178,78),(223,173,68))
    m.diffuse_color=tuple((v/255.)**2.2 for v in palette[k])+(1.,)
    if m.node_tree is None:m.use_nodes=True
    graph=m.node_tree
    def node(code,x,y,operation=None):
        n=graph.nodes.new(code)
        n.location=(x,y)
        if operation:n.operation=operation
        return n
    link=graph.links.new
    bs=next(n for n in graph.nodes if n.type=='BSDF_PRINCIPLED')
    bs.location=(404,351)
    bs.inputs['Roughness'].default_value=.31 if k in (6,17,20,21,22,23) else .83
    bs.inputs['Metallic'].default_value=.731 if k in (6,17,21,22,23) else 0.
    next(n for n in graph.nodes if n.type=='OUTPUT_MATERIAL').location=(740,280)
    tint=node('ShaderNodeVertexColor',-241,587)
    tint.layer_name='Stone tint'
    colour=tint.outputs['Color']
    if k<16:
        uv=node('ShaderNodeUVMap',-1315,308)
        uv.uv_map='Metric map'
        vector=uv.outputs['UV']
        if k<8:
            repeat=node('ShaderNodeVectorMath',-1105,304,'FRACTION')
            link(vector,repeat.inputs[0])
            vector=repeat.outputs[0]
        scale=node('ShaderNodeVectorMath',-911,303,'SCALE')
        scale.inputs['Scale'].default_value=N/(4*TILE)
        link(vector,scale.inputs[0])
        shift=node('ShaderNodeVectorMath',-708,303,'ADD')
        shift.inputs[1].default_value=((k%4)*.25+PAD/(TILE*4),(3-k//4)*.25+PAD/(TILE*4),0)
        link(scale.outputs[0],shift.inputs[0])
        tex=node('ShaderNodeTexImage',-482,301)
        tex.image=image
        link(shift.outputs[0],tex.inputs['Vector'])
        blend=node('ShaderNodeMixRGB',94,352)
        blend.blend_type='MULTIPLY'
        blend.inputs[0].default_value=1.
        link(tex.outputs['Color'],blend.inputs[1])
        link(colour,blend.inputs[2])
        colour=blend.outputs[0]
        if k<8:
            bump=node('ShaderNodeBump',97,-33)
            bump.inputs['Strength'].default_value=.49
            bump.inputs['Distance'].default_value=.094 if k==5 else .026
            link(tex.outputs['Alpha'],bump.inputs['Height'])
            link(bump.outputs[0],bs.inputs['Normal'])
        else:
            mask=node('ShaderNodeMath',29,-36,'GREATER_THAN')
            mask.inputs[1].default_value=.148 if k<13 else .397
            link(tex.outputs['Alpha'],mask.inputs[0])
            link(mask.outputs[0],bs.inputs['Alpha'])
            if code&32 and k in (8,9,10):
                glow=node('ShaderNodeMath',21,-281,'GREATER_THAN')
                glow.inputs[1].default_value=.53
                link(tex.outputs['Alpha'],glow.inputs[0])
                link(glow.outputs[0],bs.inputs['Emission Strength'])
                bs.inputs['Emission Color'].default_value=(1.,.452,.092,1.)
    link(colour,bs.inputs['Base Color'])
    if k==18:
        bs.inputs['Emission Color'].default_value=(1.,.649,.23,1.)
        bs.inputs['Emission Strength'].default_value=2.75
    return m


def assemble(bpy,image,cache,part,number):
    mesh=bpy.data.meshes.new(part.name)
    mesh.from_pydata(part.xyz,[],part.faces)
    mesh.update()
    assert not mesh.validate(verbose=True,clean_customdata=False),part.name
    mesh['Survey order']=number
    codes=sorted({k for n,k,c,v in part.attrs})
    slots={code:i for i,code in enumerate(codes)}
    for code in codes:
        mesh.materials.append(material(bpy,cache,image,code))
    mesh.polygons.foreach_set('material_index',[slots[part.attrs[f[0]][1]] for f in part.faces])
    mesh.attributes.new('Detail tier','INT','FACE').data.foreach_set('value',part.tiers)
    mesh.attributes.new('Profile normal','FLOAT_VECTOR','POINT').data.foreach_set(
        'vector',[a for n,k,c,v in part.attrs for a in n])
    uv=mesh.uv_layers.new(name='Metric map')
    uv.data.foreach_set('uv',[a for f in part.faces for i in f for a in part.attrs[i][3]])
    tint=mesh.color_attributes.new(name='Stone tint',type='FLOAT_COLOR',domain='POINT')
    tint.data.foreach_set('color',[q for n,k,c,v in part.attrs for q in
                                   ((c[0]/255.)**2.2,(c[1]/255.)**2.2,(c[2]/255.)**2.2,1.)])
    mesh.update()
    return mesh


def meshes(bpy):
    return sorted((m for m in bpy.data.meshes if 'Survey order' in m),key=lambda m:m['Survey order'])


def daylight(parts):
    """Static geometric visibility. No image bake, render or GPU passes.

    The low sun crosses the same headland at two elevations. A pair of
    binary visibility samples accompanies six bits of diffuse sky exposure
    per corner. This island never enters the road's dynamic shadow cascade.
    """
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    positions=[]
    faces=[]
    for mesh in parts:
        base=len(positions)
        positions.extend(v.co.copy() for v in mesh.vertices)
        kinds=[m['Finish code']%32 for m in mesh.materials]
        for face in mesh.polygons:
            if kinds[face.material_index] in (0,1,2,3,4,5,6,7,17):
                faces.append(tuple(base+j for j in face.vertices))
    tree=BVHTree.FromPolygons(positions,faces)
    solar=[]
    az=-.536+SITE[2]
    for h in (.206,.062):
        solar.append(Vector((sin(az)*cos(h),cos(az)*cos(h),sin(h))))
    directions={}
    def rays(n):
        key=tuple(int(a*1024) for a in n)
        if key in directions:return directions[key]
        count=9
        r=[]
        x=n.orthogonal().normalized()
        y=n.cross(x)
        for i in range(count):
            angle=tau*i*.381966
            z=sqrt(1.-(i+.457)/count)
            a=sqrt(1.-z*z)
            r.append(x*(a*cos(angle))+y*(a*sin(angle))+n*z)
        directions[key]=r
        return r
    def exposure(p,n,kind):
        if kind in (12,13,14,15,18,21,22,23):return 255
        eye=p+n*.126
        light=0
        for bit,d in enumerate(solar):
            if n.dot(d)>.0 and tree.ray_cast(eye,d,190.)[0] is None:light|=64<<bit
        blocked=0.
        for r in rays(n):
            dist=tree.ray_cast(eye,r,13.691)[3]
            if dist is not None:blocked+=1.-dist/14.
        return light+int(round(63.*(1.-blocked/9.)))
    seen={}
    for mesh in parts:
        kinds=[m['Finish code']%32 for m in mesh.materials]
        finish=[0]*len(mesh.vertices)
        for face in mesh.polygons:
            k=kinds[face.material_index]
            for i in face.vertices:finish[i]=k
        result=[]
        normal=mesh.attributes['Profile normal'].data
        for i,vertex in enumerate(mesh.vertices):
            p,n,k=vertex.co,normal[i].vector,finish[i]
            key=tuple(int(a*38) for a in (*p,*n))+(k,)
            if key not in seen:seen[key]=exposure(p,n,k)
            result.append(seen[key])
        mesh.attributes.new('Sky and sunlight','INT','POINT').data.foreach_set('value',result)
        mesh.update()
    print(f'{len(seen):,} geometric visibility probes',flush=True)


def pack(parts):
    # Three draw ranges share a single vertex stream. All attributes come
    # back from Blender, including the triangulation of irregular cornices.
    xyz,uv,coat,tint=(bytearray() for _ in range(4))
    bands=[bytearray() for _ in range(3)]
    groups={}
    base=0
    for mesh in parts:
        mesh.calc_loop_triangles()
        count=len(mesh.vertices)
        groups[mesh.name]=[base,count]
        profile=mesh.attributes['Profile normal'].data
        surface=mesh.color_attributes['Stone tint'].data
        exposure=mesh.attributes['Sky and sunlight'].data
        detail=mesh.attributes['Detail tier'].data
        metric=mesh.uv_layers['Metric map'].data
        codes=[m['Finish code'] for m in mesh.materials]
        mats=[None]*count
        coords=[None]*count
        for face in mesh.polygons:
            k=codes[face.material_index]
            for i,j in zip(face.vertices,face.loop_indices):
                assert mats[i] in (None,k)
                mats[i]=k
                coords[i]=metric[j].uv
        for i,v in enumerate(mesh.vertices):
            p=v.co
            xyz.extend(struct.pack('<hhh',round(p.x*POSITION_UNITS),round(p.z*POSITION_UNITS),round(-p.y*POSITION_UNITS)))
            normal=profile[i].vector
            coat.extend(struct.pack('<bbbb',round(127*normal.x),round(127*normal.z),round(-127*normal.y),mats[i]))
            tint.extend(round(255*clamp(q)**(1/2.2)) for q in surface[i].color[:3])
            tint.append(exposure[i].value)
            uv.extend(struct.pack('<hh',*(round(x*UV_UNITS) for x in coords[i])))
        for f in mesh.loop_triangles:
            tier=detail[f.polygon_index].value
            bands[tier].extend(struct.pack('<HHH',*(base+i for i in f.vertices)))
        base+=count
    assert base<65536
    sizes=[sum(len(x) for x in bands[:i+1])//2 for i in range(3)]
    data={'count':base,'positionUnits':POSITION_UNITS,'uvUnits':UV_UNITS,'site':SITE,
          'dial':DIAL,'indexCounts':sizes,'groups':groups}
    header=json.dumps(data,ensure_ascii=True,separators=(',',':')).encode('ascii')
    header+=b' '*(-len(header)%4)
    print(f'{base:,} vertices • {", ".join(str(x//3) for x in sizes)} triangles',flush=True)
    return b''.join([struct.pack('<4sI',b'FOR1',len(header)),header,xyz,coat,tint,uv,*bands])


def build():
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    if hasattr(bpy.context.preferences.filepaths,'file_preview_type'):
        bpy.context.preferences.filepaths.file_preview_type='NONE'
    scene=bpy.context.scene
    scene.name="Rocca dell'Airone • Pawna Sarovar"
    scene.unit_settings.system='METRIC'
    scene.render.threads_mode='FIXED'
    scene.render.threads=1
    scene['Survey convention']='Z up. Local origin on the water. North along +Y.'
    scene['Game origin']=list(SITE)
    scene['Detail tiers']='0 silhouette, 1 architecture, 2 enrichments'
    scene['Time on dial']=INITIAL
    scene.world=bpy.data.worlds.new('Sera • late afternoon')
    scene.world.color=(.201,.218,.271)
    image=bpy.data.images.load(str(ATLAS))
    image.alpha_mode='CHANNEL_PACKED'
    image.pack()
    cache={}
    layers={}
    for i,part in enumerate(model()):
        if part.section not in layers:
            layers[part.section]=bpy.data.collections.new(part.section)
            scene.collection.children.link(layers[part.section])
        mesh=assemble(bpy,image,cache,part,i)
        ob=bpy.data.objects.new(part.name,mesh)
        layers[part.section].objects.link(ob)
    parts=meshes(bpy)
    print(f'Modelled {len(parts)} elements',flush=True)
    daylight(parts)
    light=bpy.data.lights.new('Sunlight',type='SUN')
    light.energy,light.angle=3.92,.045
    lamp=bpy.data.objects.new('Sunlight',light)
    scene.collection.objects.link(lamp)
    lamp.rotation_euler=Vector((.571,-.782,-.246)).to_track_quat('-Z','Y').to_euler()
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        view=area.spaces.active
        view.overlay.show_overlays=False
        view.shading.color_type='MATERIAL'
        view.shading.show_shadows=True
        view.shading.show_cavity=True
        view.shading.cavity_type='BOTH'
        view.region_3d.view_location=(0.,0.,37.)
        view.region_3d.view_distance=139.
        view.region_3d.view_rotation=Vector((-.571,.782,-.189)).to_track_quat('-Z','Y')
    payload=gzip.compress(pack(parts),compresslevel=5,mtime=0)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE),compress=True)
    MODEL.parent.mkdir(exist_ok=True,parents=True)
    MODEL.write_bytes(payload)
    print(f'{MODEL.name} • {len(payload):,} bytes',flush=True)


def audit():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    parts=meshes(bpy)
    assert len(parts)==len(model())
    assert any(image.packed_file for image in bpy.data.images if image.name==ATLAS.name)
    for mesh in parts:
        assert not mesh.validate(verbose=True,clean_customdata=False),mesh.name
    assert pack(parts)==gzip.decompress(MODEL.read_bytes())
    print('Saved meshes, materials, UVs and vertex visibility match the game file.')


if __name__=='__main__':
    if '--estimate' in sys.argv:estimate()
    elif '--audit' in sys.argv:audit()
    else:build()









