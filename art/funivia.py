"""Bhor Ghat, an operating detachable gondola for GHAT.

Blender, in background mode
    blender --background --factory-startup --threads 1 --python-exit-code 1 --python art/funivia.py
    blender --background --factory-startup --threads 1 --python-exit-code 1 --python art/funivia.py -- --audit

A modelling pass without Blender writes nothing
    python art/funivia.py --estimate

Local X points out to the right of an uphill passenger, Y runs up the
ropeway in plan and Z is the vertical. All dimensions below are metres.
The station grid is centred over the road at arc distance 17,242 metres.
"""
from collections import Counter, defaultdict
from bisect import bisect_right
from dataclasses import dataclass
from math import asinh, atan, ceil, cos, cosh, floor, hypot, pi, sin, sinh, sqrt, tau
import gzip
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'art' / 'Funivia.blend'
PACK = ROOT / 'public' / 'models' / 'funivia.bin'
ORIGIN, YAW = 17242., -16. * pi / 180.
RADIUS = 3.35
LOW, HIGH = -488., 214.
SLOW, FAST, RUNOUT = 1.36, 5.85, 18.
CABINS = 34
RADIUS_OF_CABLE = .034
X, Y, Z = (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)


def add(a, b):
    return tuple(x+y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def mul(a, b):
    return tuple(x*b for x in a)


def cross(a, b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def unit(a):
    return mul(a, 1/hypot(*a))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def lerp(a, b, t):
    return a+(b-a)*t


def grid(lo, hi, count):
    for i in range(count+1):
        yield lerp(lo, hi, i/count)


class Span:
    """Self-weight equilibrium between supports with unequal elevations."""
    a = 1190.

    def __init__(self, lo, hi):
        t, h = lo
        x, y = hi
        half = (x-t)/(2*self.a)
        self.u = asinh((y-h)/(2*self.a*sinh(half)))-half
        self.t, self.h = t, h

    def __call__(self, t):
        v = (t-self.t)/self.a+self.u
        return self.h+self.a*(cosh(v)-cosh(self.u)), sinh(v)


# Rope elevations are measured through the centre of each steel wire rope.
# A finite train of sheaves replaces the ideal change of tangent at a tower.
ANCHORS = [(-480., -336.), (-25., 11.), (34., 27.), (108., 39.), (205., 54.8)]
SADDLES = [4.1, 3.14, 2.03, 1.89, 3.2]
SPANS = [lambda t: (-336., 0.)]
SPANS += [Span(a, b) for a, b in zip(ANCHORS, ANCHORS[1:])]
SPANS += [lambda t: (54.8, 0.)]


def profile(t):
    for i, ((x, _), r) in enumerate(zip(ANCHORS, SADDLES)):
        if t < x-r:
            return SPANS[i](t)
        if t <= x+r:
            # Hermite blend across the physical rollers, matching the
            # catenary and its first derivative at both tangent points.
            h, s = SPANS[i](x-r)
            k, w = SPANS[i+1](x+r)
            v = (t-x+r)/(2*r)
            a = (k-h)/(2*r)
            b, c = 3*a-2*s-w, w+s-2*a
            return h+2*r*v*(s+v*(b+v*c)), s+v*(2*b+3*v*c)
    return SPANS[-1](t)


def rope_track():
    samples = set(grid(LOW, HIGH, int((HIGH-LOW)*2)))
    for (x, _), r in zip(ANCHORS, SADDLES):
        samples.update(grid(x-r, x+r, ceil(22*r)))
    out = []
    for t in sorted(samples):
        if out and t-out[-1][1] < .003:
            continue
        h, slope = profile(t)
        length = 0 if not out else out[-1][0]+hypot(t-out[-1][1], h-out[-1][2])
        out.append((length, t, h, atan(slope)))
    return out


TRACK = rope_track()
DISTANCES = [s for s, *_ in TRACK]
LENGTH = DISTANCES[-1]
TURN = pi*RADIUS/SLOW
RAMP = 2*RUNOUT/(FAST+SLOW)
LINE = 2*RAMP+(LENGTH-2*RUNOUT)/FAST
CYCLE = 2*(LINE+TURN)
START_PHASE = RAMP+(next(s for s, t, *_ in TRACK if t >= -4)-RUNOUT)/FAST


def carrier(time):
    """The preview and game share the same arc length and drive schedule."""
    u = time % CYCLE
    desc = u >= LINE+TURN
    if desc:
        u -= LINE+TURN
    if u >= LINE:
        theta = (u-LINE)*pi/TURN+(pi if desc else 0)
        end = LOW if desc else HIGH
        return (RADIUS*cos(theta), end+RADIUS*sin(theta), profile(end)[0]), theta, 0.
    k = min(u, LINE-u)
    x = k*(SLOW+.5*k*(FAST-SLOW)/RAMP) if k < RAMP else RUNOUT+(k-RAMP)*FAST
    if (u > LINE/2) != desc:
        x = LENGTH-x
    j = max(0, min(len(TRACK)-2, bisect_right(DISTANCES, x)-1))
    v = (x-DISTANCES[j])/(DISTANCES[j+1]-DISTANCES[j])
    t, h, pitch = (lerp(a, b, v) for a, b in zip(TRACK[j][1:], TRACK[j+1][1:]))
    side = -1 if desc else 1
    return (side*RADIUS, t, h), pi if desc else 0., side*pitch


# Values are artistic display colours. The game applies the scene's exposure,
# directional light and reflected sky after material-specific weathering.
@dataclass(frozen=True)
class Finish:
    name: str
    rgb: tuple
    kind: int = 0

    def shade(self, value):
        return Finish(self.name+' '+str(round(value*100)), tuple(min(255, round(k*value)) for k in self.rgb), self.kind)


IRON = Finish('Phosphated steel', (42, 48, 51), 1)
TYRE = Finish('Roller tread', (22, 23, 24))
SLATE = Finish('Fascia', (64, 71, 74), 1)
ZINC = Finish('Galvanised', (142, 153, 158), 1)
SILVER = Finish('Polished edge', (207, 213, 214), 1)
ALLOY = Finish('Brushed aluminium', (169, 178, 181), 1)
CREAM = Finish('Warm white enamel', (232, 224, 201), 2)
RED = Finish('Safety red', (228, 47, 27), 2)
ORANGE = Finish('Ochre', (247, 147, 29), 2)
GLASS = Finish('Smoked laminated glass', (23, 47, 57), 3)
CONCRETE = Finish('Cast concrete', (149, 142, 123), 4)
TIMBER = Finish('Larch', (145, 83, 41), 5)
LIGHT = Finish('Warm opal', (255, 211, 125), 6)
BEACON = Finish('Obstruction light', (255, 34, 13), 7)
LIVERY = Finish('Alpine red', (244, 44, 21), 8)
STEEL_ROPE = Finish('Track rope', (42, 46, 47), 9)
LIMESTONE = Finish('Station masonry', (144, 135, 119), 10)
SNOW = Finish('Corn snow', (217, 226, 234), 11)
DEEP_GLASS = Finish('Station glass', (29, 48, 54), 12)
ROLLER = Finish('Bearing plate', (186, 193, 193), 13)
BULLWHEEL = Finish('Drive wheel', (194, 58, 34), 14)
WINDSOCK = (Finish('Signal white', (234, 224, 192), 15), Finish('Signal orange', (249, 114, 22), 15))
PALETTE = (LIVERY, RED, LIVERY, Finish('Giallo', (253, 165, 18), 8),
           LIVERY, Finish('Azzurro', (14, 129, 158), 8), RED, LIVERY)


class Part:
    """Indexed geometry with face-level detail tiers and custom normals."""

    def __init__(self, group, title, *, grip=False, level=0):
        self.group = group
        self.title = title
        self.grip = grip
        self.level = level
        self.positions, self.normals, self.surfaces = [], [], []
        self.faces, self.detail, self.angles = [], [], []
        self.offset = (0., 0., 0.)

    def vertex(self, p, n, material):
        index = len(self.positions)
        self.positions.append(add(p, self.offset))
        self.normals.append(n)
        self.surfaces.append(material)
        self.angles.append(255)
        return index

    def tri(self, a, b, c):
        self.faces.append((a, b, c))
        self.detail.append(self.level)

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(c, d, a)

    def face(self, material, points, normal=None):
        a, b, c = points[:3]
        n = normal or unit(cross(sub(b, a), sub(c, a)))
        ids = [self.vertex(p, n, material) for p in points]
        for j in range(1, len(ids)-1):
            self.tri(ids[0], ids[j], ids[j+1])

    def box(self, material, mid, size, basis=(X, Y, Z), ends=True):
        u, v, w = [mul(a, b*.5) for a, b in zip(basis, size)]
        lo = sub(mid, w)
        hi = add(mid, w)
        bottom = [add(add(lo, mul(u, a)), mul(v, b)) for a, b in ((-1,-1),(1,-1),(1,1),(-1,1))]
        top = [add(p, sub(hi, lo)) for p in bottom]
        if ends:
            self.face(material, bottom[::-1])
            self.face(material, top)
        for i in range(4):
            self.face(material, [bottom[i-1], bottom[i], top[i], top[i-1]])

    def beam(self, material, a, b, width, depth=None, ends=False, guide=None):
        n = unit(sub(b, a))
        if guide is None:
            guide = X if abs(n[0]) < .79 else Y
        v = unit(cross(n, guide))
        u = cross(v, n)
        self.box(material, mul(add(a, b), .5), (width, depth or width, hypot(*sub(a,b))), (u, v, n), ends)

    def ribbon(self, material, a, b, w):
        half = mul(w, .5)
        self.face(material, [sub(a, half), sub(b, half), add(b, half), add(a, half)])

    def tube(self, material, a, b, radius, sides=8, end_radius=None, ends=False):
        w = unit(sub(b, a))
        guide = X if abs(w[0]) < .82 else Y
        v = unit(cross(w, guide))
        u = cross(v, w)
        r2 = radius if end_radius is None else end_radius
        axial = mul(w, (radius-r2)/hypot(*sub(a, b)))
        first, last = [], []
        ids, jd = [], []
        for j in range(sides):
            ang = j*tau/sides
            d = add(mul(u, cos(ang)), mul(v, sin(ang)))
            n = unit(add(d, axial))
            pa, pb = add(a, mul(d, radius)), add(b, mul(d, r2))
            first.append(pa)
            last.append(pb)
            ids.append(self.vertex(pa, n, material))
            jd.append(self.vertex(pb, n, material))
        for i in range(sides):
            self.quad(ids[i-1], ids[i], jd[i], jd[i-1])
        if ends:
            self.face(material, first[::-1], mul(w,-1.))
            self.face(material, last, w)

    def wheel(self, material, mid, u, v, radius, sides):
        """Radial coordinates allow witness marks to rotate at line speed."""
        a = len(self.positions)
        points = []
        for i in range(sides):
            angle = tau*i/sides
            points.append(add(mid,add(mul(u,radius*cos(angle)),mul(v,radius*sin(angle)))))
        self.face(material,points)
        for i in range(sides):
            self.angles[a+i] = round(i*255/sides)

    def validate(self):
        for tri in self.faces:
            a, b, c = [self.positions[i] for i in tri]
            if hypot(*cross(sub(a, b), sub(c, b))) < 1e-8:
                raise ValueError(f'{self.title} contains degenerate face {tri}')
        assert len(self.faces) == len(self.detail)
        assert len(self.surfaces) == len(self.normals) == len(self.positions)
        assert all(abs(hypot(*n)-1.) < .001 for n in self.normals)



def cabin_ring(z, w, length, corner, divisions):
    """Rounded rectangular sections, ordered counterclockwise from +X."""
    out = []
    for side, (sx, sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for a in grid(side*pi/2, (side+1)*pi/2, divisions):
            out.append((sx*(w-corner)+corner*cos(a), sy*(length-corner)+corner*sin(a), z))
    return out


def shell(part, sections, divisions):
    """Smooth corners, keeping separate normals at the seals and glazing."""
    loops = [cabin_ring(*desc[1:], divisions) for desc in sections]
    for pair, (lower, upper) in enumerate(zip(loops, loops[1:])):
        material = sections[pair][0]
        ai, bi = [], []
        for i in range(len(lower)):
            side, j = divmod(i, divisions+1)
            angle = (side+j/divisions)*pi/2
            vertical = sub(upper[i], lower[i])
            normal = unit(cross((-sin(angle), cos(angle), 0.), vertical))
            ai.append(part.vertex(lower[i], normal, material))
            bi.append(part.vertex(upper[i], normal, material))
        for i in range(len(ai)):
            part.quad(ai[i-1], ai[i], bi[i], bi[i-1])
    part.face(TYRE, loops[0][::-1], (0,0,-1))
    part.face(SLATE, loops[-1], Z)


def crest(part, x, y, z, width, material, side=False):
    """Two overlapping peaks, the line operator's enamel badge."""
    def point(u, v):
        if side:
            return x, y+width*(u-.5), z+width*(v-.18)
        return x+width*(u-.5), y, z+width*(v-.18)
    for shape in [
        [(0,0),(.287,.385),(.369,.302),(.153,0)],
        [(.251,0),(.536,.462),(.581,.354),(.405,0)],
        [(.536,.462),(.861,0),(.706,0),(.531,.253)],
        [(.776,.185),(.865,.185),(1.,0),(.903,0)]]:
        part.face(material, [point(*uv) for uv in shape])


def cabin_shape(level):
    group = ['car.far','car.middle','car.near'][level]
    car = Part(group, ['Cabin silhouette', 'Cabin glazing', 'Aquile • detachable cabin'][level])
    grip = Part(group, 'Detachable grip', grip=True)
    if level == 0:
        shell(car, [
            (LIVERY, -4.58, 1.14, 1.06, .25),
            (GLASS,  -3.73, 1.34, 1.22, .37),
            (LIVERY, -2.22, 1.25, 1.12, .31),
            (SLATE,  -1.94, 1.12, 1.02, .28)], 1)
        car.beam(IRON,(0,0,0),(.46,0,0),.193)
        car.beam(ALLOY, (.42, 0, .016), (.42, 0, -1.48), .15)
        car.beam(IRON, (.43, 0, -1.42), (.04, 0, -2.), .18)
        return [car]
    if level == 1:
        shell(car, [
            (IRON,   -4.612, 1.08, .98, .24),
            (LIVERY, -4.45, 1.21, 1.09, .26),
            (CREAM,  -3.91, 1.315, 1.192, .33),
            (LIVERY, -3.839, 1.322, 1.197, .339),
            (TYRE,   -3.74, 1.325, 1.204, .34),
            (GLASS,  -3.682, 1.337, 1.21, .35),
            (LIVERY, -2.245, 1.252, 1.135, .32),
            (IRON,   -2.043, 1.197, 1.081, .3),
            (SLATE,  -1.938, 1.077, .951, .29)], 1)
    else:
        shell(car, [
            (SLATE,  -4.639, .992, .879, .24),
            (IRON,   -4.58, 1.131, 1.029, .274),
            (TYRE,   -4.51, 1.197, 1.071, .291),
            (LIVERY, -4.432, 1.216, 1.092, .296),
            (LIVERY, -4.358, 1.248, 1.119, .301),
            (LIVERY, -4.081, 1.297, 1.167, .328),
            (CREAM,  -3.922, 1.313, 1.188, .332),
            (LIVERY, -3.851, 1.322, 1.198, .339),
            (TYRE,   -3.743, 1.333, 1.205, .343),
            (GLASS,  -3.685, 1.337, 1.21, .35),
            (GLASS,  -3.159, 1.336, 1.207, .351),
            (TYRE,   -2.248, 1.254, 1.137, .32),
            (LIVERY, -2.198, 1.241, 1.123, .313),
            (LIVERY, -2.102, 1.221, 1.098, .302),
            (IRON,   -2.041, 1.19, 1.077, .298),
            (SLATE,  -1.978, 1.162, 1.019, .29),
            (SLATE,  -1.934, 1.069, .952, .281)], 3)
    for s in (-1, 1):
        car.ribbon(TYRE, (s*1.345, 0, -3.75), (s*1.277, 0, -2.221), (0,.091,0))
        for x in (-.87, .87):
            car.ribbon(IRON, (x, s*1.231, -3.746), (x*.953, s*1.151, -2.223), (.069,0,0))
        if level == 1:
            continue
        # The two sliding doors carry a narrow interlock and illuminated
        # push plates. Ski tubes sit below the sill on the opposite face.
        for y in (-.744,.744):
            car.ribbon(TYRE, (s*1.346, y, -3.753), (s*1.269, y, -2.22), (0,.058,0))
            car.ribbon(TYRE, (s*1.339, y, -3.773), (s*1.239, y, -4.454), (0,.029,0))
        car.ribbon(TYRE, (s*1.338, 0, -3.735), (s*1.226, 0, -4.44), (0,.043,0))
        car.ribbon(SILVER, (s*1.354, .036, -3.74), (s*1.285, .036, -2.22), (0,.015,0))
        car.box(CREAM, (s*1.352, .126, -3.668), (.023,.112,.129))
        car.box(IRON, (0, s*1.151, -2.34), (1.567,.044,.169))
        car.box(LIGHT, (0, s*1.176, -2.366), (.583,.008,.037))
        for x in (-.493,.493):
            car.ribbon(SILVER, (x-.218, s*1.182, -2.309), (x+.218, s*1.182, -2.309), (0,0,.029))
        # Badges follow the taper of the belly.
        crest(car, -.39, s*1.186, -4.161, .614, CREAM)
        car.box(IRON, (0, s*.712, -4.675), (1.86,.178,.113))
    if level >= 2:
        for i in range(5):
            car.box(SLATE, (-1.337, -.46+.23*i, -4.227), (.196, .172, .383))
        car.beam(SILVER, (-1.433,-.612,-4.077), (-1.433,.612,-4.077), .049)
        car.box(IRON, (0,0,-1.876), (1.608,1.66,.112))
        for j in range(6):
            car.beam(ALLOY, (-.693, -.61+j*.244, -1.809), (.693, -.61+j*.244, -1.809), .039)
    # The suspension arm passes around the outside of the sheaves. The
    # hinge at local (.48,0,0) is independent of the slope of the grip.
    car.beam(ALLOY, (.48,0,.02), (.51,0,-1.288), .15,.208)
    car.beam(ALLOY, (.511,0,-1.239), (.01,0,-1.677), .147,.208)
    car.beam(IRON, (0,0,-1.608), (0,0,-2.004), .282)
    car.box(IRON, (0,0,-1.801), (.862,.443,.111))
    grip.box(SLATE, (.207,0,.103), (.61,.323,.224))
    grip.beam(IRON, (.029,-.53,.125), (.029,.53,.125), .158,.126)
    if level == 2:
        car.tube(ZINC, (.42,0,0), (.605,0,0), .168, 8, ends=True)
        for s in (-1,1):
            car.beam(TYRE, (.48,.132*s,-.506), (.1,.452*s,-1.914), .064)
            grip.box(IRON, (.028,s*.293,.08), (.233,.149,.159))
            grip.tube(ZINC, (-.129,.395*s,.163), (.176,.395*s,.163), .101, 6, ends=True)
    return [car, grip]


def travel_rope():
    # Preserve the shape through each saddle. Long intervals can use coarser
    # rings while the actual path is still sampled in sub-metre increments.
    values = set()
    start = LOW
    for (t,_), r in zip(ANCHORS,SADDLES):
        length = t-r-start
        values.update(grid(start, t-r, ceil(length/(8.2 if length>200 else 4.))))
        values.update(grid(t-r,t+r,ceil(2*r/.58)))
        start = t+r
    values.update(grid(start,HIGH,2))
    stations = []
    for t in sorted(values):
        if stations and t-stations[-1][0]<.006:
            continue
        stations.append((t, *profile(t)))
    nodes = []
    def point(t,h,side,slope):
        n = unit((0.,-slope,1.))
        nodes.append(((side*RADIUS,t,h), (side,0.,0.), n))
    for t,h,slope in stations:
        point(t,h,1,slope)
    for k in range(1,14):
        angle = k*pi/14
        x,y = cos(angle),sin(angle)
        nodes.append(((RADIUS*x,HIGH+RADIUS*y,54.8), (x,y,0.), Z))
    for t,h,slope in reversed(stations):
        point(t,h,-1,slope)
    for k in range(1,14):
        angle = pi+k*pi/14
        x,y = cos(angle),sin(angle)
        nodes.append(((RADIUS*x,LOW+RADIUS*y,-336.), (x,y,0.), Z))
    m = Part('rope', 'Haul rope • endless loop')
    rings = []
    for p,r,n in nodes:
        loop = []
        for i in range(5):
            a = tau*i/5
            v = add(mul(r,cos(a)),mul(n,sin(a)))
            loop.append(m.vertex(add(p,mul(v,RADIUS_OF_CABLE)),v,STEEL_ROPE))
        rings.append(loop)
    for i, current in enumerate(rings):
        prev = rings[i-1]
        for j in range(5):
            m.quad(prev[j-1], current[j-1], current[j], prev[j])
    return m



def tower_ladder(m, low, high, bottom, top, cage=True):
    """Folded rungs and a bent safety cage on the valley side."""
    def where(x, z, extension=.0):
        return x, -lerp(bottom, top, (z-low)/(high-low))-.176-extension, z
    m.level = 1
    for s in (-1,1):
        m.beam(ZINC, where(.268*s,low),where(.268*s,high),.068,.088)
        if cage:
            m.beam(SLATE,where(.356*s,low+2.58,.363),where(.356*s,high,.363),.043)
    m.level = 2
    for z in grid(low,high,ceil((high-low)/.307)):
        a,b = where(-.267,z),where(.267,z)
        m.ribbon(SILVER,a,b,(0,.022,.033))
        m.ribbon(ZINC,a,b,(0,.042,-.021))
    for z in grid(low+.22,high-.37,ceil((high-low)/2.61)):
        for s in (-1,1):
            m.beam(IRON, where(.252*s,z), where(.20*s,z,-.278), .049)
        if cage and z>low+2.5:
            hoop = [where(.356*cos(k*pi/6),z,.103+.416*sin(k*pi/6)) for k in range(7)]
            for a,b in zip(hoop,hoop[1:]):
                m.ribbon(ALLOY,a,b,(0,0,.048))
    if cage:
        m.beam(IRON,where(0,low+2.68,.514),where(0,high,.514),.039)


def work_platform(m, h, width, reach):
    """Split access deck, grated walkway and bolted handrail."""
    m.level = 1
    for s in (-1,1):
        mid = s*(width+.46)/2.
        m.box(SLATE,(mid,-.167,h),(width-.46,2*reach+.334,.132))
        m.beam(IRON,(0,0,h-.84),(s*width,.02,h),.113)
        m.beam(ZINC,(s*width,-reach-.344,h),(s*width,reach,h),.123)
    m.box(ZINC,(0, (reach+.416)*.5,h),(.935,reach-.416,.132))
    m.level = 2
    for s in (-1,1):
        for y in (-reach-.337,.0,reach):
            m.beam(ALLOY,(s*width,y,h),(s*width,y,h+1.077),.048)
        for z in (h+.558,h+1.05):
            m.beam(ORANGE if z>h+.7 else ZINC,(s*width,-reach-.338,z),(s*width,reach,z),.054)
            m.beam(ZINC,(s*width,-reach-.338,z),(s*.429,-reach-.338,z),.051)
        m.beam(ZINC,(s*.429,-reach-.338,h),(s*.429,-reach-.338,h+1.05),.067)
    for z in (h+.52,h+1.05):
        m.beam(ALLOY,(-width,reach,z),(width,reach,z),.046)


def pylon_number(m, pole, h, y):
    """Enamel identification shield with cut numerals and hazard tape."""
    m.level = 1
    m.box(CREAM,(0,y,h),(.988,.113,1.121))
    for s in (-1,1):
        m.beam(IRON,(s*.264,y,h),(s*.264,y+.801,h),.091)
    m.face(IRON,[(-.461,y-.064,h-.531),(.461,y-.064,h-.531),
                 (.461,y-.064,h+.531),(-.461,y-.064,h+.531)])
    crest(m,0,y-.071,h+.278,.718,CREAM)
    m.level = 2
    sections = ((0,1,1,1),(1,1,1,.5),(1,.5,1,0),(1,0,0,0),(0,0,0,.5),(0,.5,0,1),(0,.5,1,.5))
    for x,num in ((-.327,0),(.052,pole)):
        for segment in {0:(0,1,2,3,4,5), 1:(1,2), 2:(0,1,6,4,3), 3:(0,1,2,3,6)}[num]:
            u,v,p,q = sections[segment]
            a,b = (x+u*.247,y-.072,h-.412+v*.407),(x+p*.247,y-.072,h-.412+q*.407)
            m.ribbon(CREAM,a,b,(0,0,.056) if v==q else (.056,0,0))


def monopole(number, t, base, bottom):
    name = 'P'+str(number)
    m = Part('pylons',name+' • galvanised mast')
    m.offset = (0,t,0)
    head = profile(t)[0]-.66
    # Deep downhill face embedded in the actual road cut. The cap remains
    # horizontal as the legs climb different contours on each shoulder.
    m.box(CONCRETE,(0,0,(bottom+base)/2),(2.391,2.214,base-bottom))
    m.box(CONCRETE.shade(1.13),(0,0,base-.133),(2.456,2.281,.281))
    m.tube(IRON,(0,0,base),(0,0,base+.217),.951,12,ends=True)
    lo = base+.188
    def radius(z):
        return lerp(.714,.393,(z-lo)/(head-lo))
    m.tube(ZINC,(0,0,lo),(0,0,head),radius(lo),14,radius(head))
    for h in (head-4.81,head-3.57):
        m.tube(RED,(0,0,h),(0,0,h+.635),radius(h)+.009,14,radius(h+.635)+.009)
        m.tube(CREAM,(0,0,h-.592),(0,0,h),radius(h-.592)+.009,14,radius(h)+.009)
    m.level = 1
    for h in grid(lo+.13,head-.36,4):
        m.tube(IRON,(0,0,h),(0,0,h+.123),radius(h)+.039,14)
        m.tube(ALLOY,(0,0,h+.052),(0,0,h+.122),radius(h)+.065,14)
    for s in (-1,1):
        m.beam(IRON,(s*.314,.649,lo),(s*.18,.36,head),.053,.091)
    m.level = 2
    for j in range(10):
        a,b = .811*cos(j*pi/5),.811*sin(j*pi/5)
        m.tube(SILVER,(a,b,base+.21),(a,b,base+.353),.062,6,ends=True)
    # A danger plate and a connection box on the side facing the shoulder.
    side = -1 if number==2 else 1
    m.box(SLATE,(side*.774,0,lo+1.255),(.271,.62,.912))
    m.box(ALLOY,(side*.94,0,lo+1.248),(.065,.581,.862))
    m.face(ORANGE,[(side*.975,-.178,lo+1.164),(side*.975,.178,lo+1.164),(side*.975,.0,lo+1.484)])
    m.ribbon(TYRE,(side*.979,-.06,lo+1.231),(side*.979,.043,lo+1.371),(0,.056,0))
    tower_ladder(m,lo+.105,head-1.024,.701,.402)
    work_platform(m,head-1.809,1.229,1.126)
    pylon_number(m,number,lo+5.25,-1.519)
    return m


def truss(t):
    m = Part('pylons','P3 • tapering open trestle')
    m.offset = (0,t,0)
    foot = [(-1,-1,-7.41),(1,-1,-3.123),(1,1,-4.21),(-1,1,-8.591)]
    head = profile(t)[0]-.684
    def corner(i,z):
        s,r,_ = foot[i]
        w = lerp(2.135,.51,(z+6.46)/(head+6.46))
        return s*w,r*w,z
    for j, (s,r,z) in enumerate(foot):
        a = corner(j,z)
        m.box(CONCRETE,(a[0],a[1],z-2.873),(1.54,1.54,5.74))
        m.box(SLATE,a,(1.176,1.176,.228))
        m.beam(ZINC,a,corner(j,head),.283)
    # Hot-dip zinc legs are linked by X-braced bays with riveted gussets.
    for i, lo in enumerate(grid(-3.,head-3.755,10)):
        hi = min(head, lo+(head+3.-3.755)/10)
        for leg in range(4):
            a,b,c,d = corner(leg-1,lo),corner(leg,lo),corner(leg-1,hi),corner(leg,hi)
            m.level = 0
            m.beam(IRON if i%2 else ZINC, a, d, .128)
            m.level = 1
            m.beam(SLATE, b, c, .092)
            m.beam(ALLOY, a, b, .113)
            if i%2==0:
                m.level = 2
                m.box(IRON, b, (.321,.321,.387))
    m.level = 1
    for i,(_,_,z) in enumerate(foot):
        if z < -4:
            m.beam(ZINC, corner(i,z),corner(i-1,-3.),.191)
    # Narrow internal ladder up the front face.
    tower_ladder(m,-6.91,head-1.584,2.087,.563,False)
    work_platform(m,head-1.894,1.226,1.18)
    pylon_number(m,3,1.028,-2.163)
    return m


def support(number):
    t = ANCHORS[number][0]
    h = profile(t)[0]
    m = Part('pylons','P'+str(number)+' • crosshead and sheaves')
    m.offset = (0,t,h)
    # The first saddle takes the steepest grade change. Rake its girder
    # to the rope and shorten the knee braces so the suspended car clears
    # the uphill lip as the grip leaves the tower.
    rake = atan(profile(t)[1])
    offset = .186 if number==1 else 0.
    basis = (X, (0,cos(rake),sin(rake)), (0,-sin(rake),cos(rake)))
    mid = (0,0,offset-.916)
    m.box(SLATE,mid,(6.379,.622,.389),basis)
    m.box(ALLOY,add(mid,mul(basis[2],.199)),(6.467,.723,.093),basis)
    m.box(IRON,add(mid,mul(basis[2],-.203)),(6.467,.723,.118),basis)
    m.box(ZINC,(0,0,-.671),(1.443,1.134,.361))
    for s in (-1,1):
        m.beam(ZINC,(s*.28,0,-2.41),(s*1.876,0,offset-.998),.191,.247)
        m.beam(ZINC,(s*1.805,0,.433),(s*2.886,0,offset-.892),.108,.163)
        # Lifting arch and access hook above the wheel sets.
        m.beam(RED,(s*1.917,0,-.697),(s*1.739,0,2.452),.179,.197)
        m.beam(ZINC,(s*.879,0,-.71),(s*1.824,0,1.088),.141,.163)
    m.box(RED,(0,0,2.398),(7.973,.259,.281))
    m.box(CREAM,(0,0,2.401),(3.926,.262,.291))
    m.box(IRON,(0,0,2.61),(.276,.277,.158))
    m.tube(BEACON,(0,0,2.692),(0,0,2.963),.119,8,ends=True)
    radius = SADDLES[number]
    count = 12 if number==1 else 6
    for s in (-1,1):
        q = s*RADIUS
        m.level = 0
        # The centres are measured perpendicular to the local rope
        # tangent. This keeps contact even on the first 45 degree grade.
        rollers = []
        for u in grid(-radius,radius,count-1):
            z, slope = profile(t+u)
            dz = .259/hypot(1.,slope)
            rollers.append((q,u+dz*slope,z-h-dz))
        for i in range(0,count,2):
            a,b = rollers[i:i+2]
            m.level = 0
            m.beam(ZINC,add(a,(-s*.198,-.132,0)), add(b,(-s*.198,.132,0)), .128,.267,True)
            fork = mul(add(a,b),.5)
            m.beam(IRON,(q-s*.341,fork[1],fork[2]-.361),add(fork,(-s*.218,0.,0.)), .129,.156)
            if i!=0:
                prev = mul(add(*rollers[i-2:i]),.5)
                m.beam(SLATE,add(prev,(-s*.331,0.,-.317)),add(fork,(-s*.331,.0,-.317)),.206,.229)
        m.level = 1
        for pos in rollers:
            m.tube(TYRE,add(pos,(-s*.119,0.,0.)),add(pos,(s*.119,.0,.0)),.232,9,ends=True)
            m.level = 2
            m.tube(ALLOY,add(pos,(s*.116,0.,0.)),add(pos,(s*.154,.0,.0)),.163,8)
            m.wheel(ROLLER,add(pos,(s*.154,0.,0.)),Y,mul(Z,s),.163,8)
            m.level = 1
        anchor = (s*1.765,0.,2.283)
        m.beam(IRON,anchor,(s*2.783,0.,2.128),.076,.119)
        m.box(ORANGE,(q,0,2.167),(.281,.359,.211))
        m.box(IRON,(q,0,2.191),(.148,.381,.093))
        m.level = 2
        for u in (-1,1):
            m.beam(SILVER,(s*1.916,u*.147,-.767),(s*1.739,u*.124,2.44),.044)
            m.beam(ALLOY,(s*3.818,u*.107,2.268),(s*1.916,u*.107,2.27),.059)
        # Service cradle tucked inside each arm, well clear of the cars.
        m.box(SLATE,(s*1.445,0,-1.147),(.831,1.739,.104))
        for u in (-1,1):
            m.beam(ZINC,(s*1.838,u*.801,-1.149),(s*1.838,u*.801,-.17),.058)
            m.beam(ORANGE,(s*1.838,u*.801,-.17),(s*1.046,u*.801,-.17),.054)
        m.beam(ZINC,(s*1.838,.801,-.17),(s*1.838,-.801,-.17),.062)
    return m



def title(m, y, z, size):
    """Folded white aluminium letters on the red fascia."""
    letters = {
        'A': [[(0,0),(.5,1),(1,0)],[(.22,.39),(.78,.39)]],
        'Q': [[(.25,0),(.0,.21),(0,.79),(.22,1),(.78,1),(1,.79),(1,.21),(.75,0),(.25,0)],
              [(.601,.32),(1.144,-.116)]],
        'U': [[(0,1),(0,.20),(.29,0),(.71,0),(1,.2),(1,1)]],
        'I': [[(.5,1),(.5,0)]],
        'L': [[(0,1),(0,0),(1,0)]],
        'E': [[(1,1),(0,1),(0,0),(1,0)],[(0,.50),(.843,.50)]],
    }
    for i, glyph in enumerate('AQUILE'):
        def locate(x,h):
            return ((i-2.5)*1.12+(x-.5)*.81)*size,y,z+(h-.5)*size
        for line in letters[glyph]:
            for a,b in zip(line,line[1:]):
                p,q = locate(*a),locate(*b)
                width = mul(unit(cross(sub(p,q),Y)),.139*size)
                m.ribbon(CREAM,p,q,width)


def terminal_base(m, summit):
    m.level = 0
    m.box(CONCRETE,(0,-1.47,-6.431),(18.622,19.86,1.193))
    m.box(SLATE,(0,-1.46,-5.857),(18.805,19.944,.217))
    if not summit:
        m.box(LIMESTONE,(0,-1.471,-16.238),(16.868,18.033,20.114))
        m.box(CONCRETE,(-13.51,.09,-17.748),(10.244,19.,1.618))
        for x in (-17.9,-9.41):
            for y in (-7.68,0.,7.68):
                m.tube(IRON,(x,y,-26),(x,y,-17.221),.441,6)
        m.beam(ZINC,(-10.56,6.834,-16.85),(-10.56,-8.71,-5.924),2.85,.64,True)
        return
    # A cantilever on a steep shoulder. The lowest pier reaches through
    # the downhill rock and the short ones emerge beside the upper terrace.
    for y in (-9.52,-.73,6.485):
        m.box(CONCRETE,(0,y,-7.56),(17.96,1.489,1.437))
        for x in (-7.533,-2.631,2.631,7.533):
            base = -36.48 if x<0 else -30.62
            m.box(LIMESTONE,(x,y,(base-7.63)*.5),(1.649,1.473,-7.63-base))
            m.box(CONCRETE.shade(.852),(x,y,-8.664),(1.932,1.797,.669))
        m.level = 1
        for x in (-5.08,0.,5.08):
            for s in (-1,1):
                m.beam(CONCRETE,(x+1.764*s,y,-11.262),(x,y,-7.932),.816,1.31)
        m.level = 0
    for s in (-1,1):
        m.box(IRON,(s*8.235,-1.313,-7.008),(.658,19.234,.986))
    m.level = 1
    for y in (-9.546,-.647):
        m.beam(IRON,(-7.811,y,-17.64),(-7.811,y+8.22,-8.14),.408)
        m.beam(ZINC,(-7.751,y,-8.141),(-7.751,y+8.22,-17.64),.416)
    # Continuous handrail along the public viewing terrace.
    for x in (-9.122,9.122):
        for z in (-5.11,-4.546):
            m.beam(ZINC,(x,-11.249,z),(x,8.118,z),.083)
        for y in grid(-11.249,8.11,9):
            m.beam(ZINC,(x,y,-5.782),(x,y,-4.514),.069)
        m.beam(IRON,(x,-11.249,-4.493),(x*.59,-11.249,-4.493),.093)
    m.level = 2
    for x in (-7.843,-6.396,-5.36,5.36,6.396,7.843):
        m.beam(SLATE,(x,-11.249,-5.818),(x,-11.249,-4.514),.084)
    for x in (-7.948,-2.56,2.56,7.948):
        m.box(LIGHT,(x,-11.471,-6.602),(.782,.07,.159))


def machinery(m, summit):
    # Hidden drive wheel and station rail opening, designed around the
    # full horizontal clearance envelope of the carrier during turnaround.
    m.level = 0
    m.box(SLATE,(0,5.786,-1.484),(16.16,1.306,8.347))
    for s in (-1,1):
        m.box(TIMBER,(s*6.645,-1.61,-1.317),(2.87,14.093,8.924))
        m.box(IRON,(s*5.257,-9.017,-1.372),(.433,1.516,8.82))
        m.box(DEEP_GLASS,(s*6.848,-8.696,-1.784),(2.247,.228,4.812))
        m.box(DEEP_GLASS,(s*8.062,-1.948,-1.325),(.224,12.631,3.126))
        m.box(RED,(s*6.681,-8.835,1.123),(2.703,.128,.321))
    m.box(IRON,(0,-1.473,2.843),(16.428,17.828,.784))
    m.tube(TYRE,(0,0,-.086),(0,0,.168),3.321,28,ends=True)
    m.tube(IRON,(0,0,-.183),(0,0,.298),2.931,20,ends=True)
    m.tube(SLATE,(0,0,-.31),(0,0,2.641),.619,10,ends=True)
    m.wheel(BULLWHEEL,(0,0,-.194),X,mul(Y,-1),2.853,24)
    if not summit:
        return
    m.level = 1
    m.box(ALLOY,(0,-4.739,-5.271),(3.001,9.454,1.038))
    for s in (-1,1):
        # Cabin opening with rubber seals, access lights and tyre conveyor.
        m.box(IRON,(s*RADIUS,-4.65,.822),(1.046,9.39,.816))
        m.box(RED,(s*RADIUS,-9.388,.761),(1.245,.203,1.091))
        m.box(LIGHT,(s*RADIUS,-9.511,.617),(.741,.031,.197))
        m.box(ORANGE,(s*1.467,-4.741,-4.741),(.177,9.281,.036))
        m.box(IRON,(s*5.134,-5.233,-4.988),(.19,8.237,.402))
        for y in grid(-8.202,4.354,9):
            m.beam(TIMBER,(s*8.233,y,-3.104),(s*8.233,y,.376),.149)
        for x in (5.844,6.815,7.82):
            m.beam(IRON,(x*s,-8.866,-4.241),(x*s,-8.866,.754),.117)
        for z in (-1.267,-2.962):
            m.beam(TIMBER,(s*5.613,-8.84,z),(s*8.098,-8.84,z),.102)
        m.beam(IRON,(s*8.259,-8.417,-2.939),(s*8.259,4.263,-2.939),.164)
    m.level = 2
    for s in (-1,1):
        for y in grid(-8.703,-.638,7):
            h = profile(HIGH+y)[0]-54.8+.416
            m.tube(TYRE,(s*(RADIUS-.475),y,h),(s*(RADIUS+.475),y,h),.198,7)
        for x in grid(5.632,7.909,10):
            m.beam(TIMBER.shade(1.11),(x*s,-8.779,-5.718),(x*s,-8.779,-4.276),.096)
        for z in (-2.736,-1.372,.227):
            m.beam(IRON,(s*8.277,-8.31,z),(s*8.277,4.262,z),.076)


def station_roof(m, summit):
    m.level = 0
    m.box(RED,(0,-10.249,3.582),(15.047,.639,2.217))
    title(m,-10.578,3.609,1.592)
    for s in (-1,1):
        # Two long chalet pitches with deep timber eaves and zinc gutters.
        m.beam(SLATE,(0.,-1.552,7.478),(s*9.739,-1.552,3.774),20.793,.429,True,guide=Y)
        if summit:
            m.beam(SNOW,(0.,-1.552,7.787),(s*9.731,-1.552,4.081),20.918,.237,True,guide=Y)
        m.beam(TIMBER,(0.,-11.956,7.489),(s*9.739,-11.956,3.781),.431,.389,True,guide=Y)
        m.beam(SLATE,(s*9.811,-12.102,3.706),(s*9.811,8.789,3.706),.274,.286)
        m.face(TIMBER,[(0.,-10.561,7.46),(s*8.673,-10.561,4.629),(0.,-10.561,4.629)])
        m.face(TIMBER,[(0.,6.482,7.46),(s*9.105,6.482,2.462),(0.,6.482,2.462)])
        m.box(TIMBER,(s*8.059,-1.926,3.261),(.612,16.891,2.455))
        crest(m,s*6.274,-10.588,3.593,1.89,CREAM)
    if not summit:
        return
    m.level = 1
    for s in (-1,1):
        for y in grid(-10.216,6.129,9):
            m.beam(TIMBER.shade(.787),(s*8.16,y,3.31),(s*9.616,y,3.614),.23,.287)
        m.beam(TIMBER,(0,-10.564,4.787),(s*8.507,-10.564,4.787),.27,.342)
        m.beam(SLATE,(s*8.934,-8.225,3.724),(s*8.934,-8.225,-5.735),.156)
        for x in grid(0.,6.631,6):
            m.beam(TIMBER.shade(.694),(s*x,-10.584,4.922),(s*x,-10.584,7.321-x*.341),.116)
    m.level = 2
    for y in grid(-10.581,8.49,9):
        for s in (-1,1):
            m.beam(ZINC,(s*9.661,y,3.56),(s*9.943,y,3.56),.083)
    # Ridge anemometer and a striped Alpine windsock.
    m.tube(ALLOY,(0,1.622,7.629),(0,1.622,13.475),.09,7)
    m.tube(BEACON,(0,1.622,13.45),(0,1.622,13.79),.158,7,ends=True)
    for s in (-1,1):
        m.beam(ZINC,(0,1.622,13.144),(-.658,1.622,13.07+s*.456),.048)
    for i in range(5):
        def tip(j):
            return -.635-.693*j,1.622+.291*j,13.073-.063*j*j
        m.tube(WINDSOCK[1-i%2],tip(i),tip(i+1),.461-.053*i,8,.408-.053*i)
    for s in (-1,1):
        m.beam(ZINC,(0.,1.622,10.521),(s*3.438,1.622,6.469),.063)
    m.box(LIMESTONE,(3.672,4.471,7.483),(1.169,1.313,2.744))
    m.box(IRON,(3.672,4.471,8.874),(1.341,1.433,.198))


def terminal(summit):
    group = 'summit' if summit else 'valley'
    parts = []
    for label, func in (('Foundations', terminal_base), ('Drive house', machinery), ('Roof and fascia', station_roof)):
        m = Part(group, ('Rifugio' if summit else 'Imbarcadero')+' • '+label)
        func(m,summit)
        if not summit and func in (station_roof, machinery):
            m.positions = [(-x,-y,z) for x,y,z in m.positions]
            m.normals = [(-x,-y,z) for x,y,z in m.normals]
        elif not summit:
            m.positions = [(x,-y,z) for x,y,z in m.positions]
            m.normals = [(x,-y,z) for x,y,z in m.normals]
            m.faces = [(i,k,j) for i,j,k in m.faces]
        shift = (0,HIGH,54.8) if summit else (0,LOW,-336.)
        m.positions = [add(p,shift) for p in m.positions]
        parts.append(m)
    return parts


def kit():
    parts = [travel_rope(), monopole(1,-25,-10.835,-19.9),
             monopole(2,34,5.148,1.57), truss(108)]
    parts.extend(support(i) for i in (1,2,3))
    parts.extend(terminal(True))
    parts.extend(terminal(False))
    for level in range(3):
        parts.extend(cabin_shape(level))
    for part in parts:
        part.validate()
    return parts



def pack(parts):
    """Single compact stream of the Blender meshes and motion profile."""
    groups = defaultdict(list)
    for part in parts:
        groups[part.group].append(part)
    blocks = []
    data = bytearray()
    for name,pieces in groups.items():
        tier = [[],[],[]]
        mask = bytearray()
        tint = bytearray()
        points = bytearray()
        base = 0
        for part in pieces:
            for (x,y,z), (a,b,c), paint, angle in zip(part.positions,part.normals,part.surfaces,part.angles):
                points.extend(struct.pack('<fff',x,z,-y))
                code = paint.kind + (64 if part.grip else 0)
                mask.extend(struct.pack('<bbbb',round(127*a),round(127*c),-round(127*b),code))
                tint.extend((*paint.rgb,angle))
            for level,face in zip(part.detail,part.faces):
                tier[level].extend(v+base for v in face)
            base += len(part.positions)
        assert base < 65536
        far, medium, full = len(tier[0]), len(tier[0])+len(tier[1]), sum(map(len,tier))
        blocks.append(dict(name=name,count=base,far=far,medium=medium,full=full))
        data.extend(points)
        data.extend(mask)
        data.extend(tint)
        for indices in tier:
            data.extend(struct.pack('<%dH' % len(indices),*indices))
        if len(data)%4:
            data.extend(bytes(2))
    table = [dict(t=t,h=profile(t)[0],r=r) for (t,_),r in zip(ANCHORS,SADDLES)]
    desc = dict(origin=ORIGIN,yaw=YAW,radius=RADIUS,stationSpeed=SLOW,
                speed=FAST,runout=RUNOUT,cabins=CABINS,phase=START_PHASE,
                colours=[c.rgb for c in PALETTE],supports=table,blocks=blocks,
                samples=len(TRACK))
    meta = json.dumps(desc, separators=(',',':')).encode('utf-8')
    meta += b' '*(-len(meta)%4)
    track = b''.join(struct.pack('<ffff',*row) for row in TRACK)
    return struct.pack('<4sI',b'AQL1',len(meta))+meta+track+data


def estimate():
    parts = kit()
    by = defaultdict(Counter)
    for part in parts:
        by[part.group].update(part.detail)
    for key,levels in by.items():
        print(key, sum(levels.values()), 'triangles', dict(levels))
    print(f'{LENGTH:.2f} m one way, {CABINS} cabins, {CYCLE/CABINS:.2f} s interval')
    print(f'{len(TRACK)} samples, {len(pack(parts)):,} uncompressed bytes')


def make_finish(bpy, paint, cache):
    if paint in cache:
        return cache[paint]
    mat = bpy.data.materials.new(paint.name)
    mat['Coating'] = paint.kind
    mat['sRGB'] = list(paint.rgb)
    color = tuple((c/255.)**2.2 for c in paint.rgb)+(1.,)
    mat.diffuse_color = color
    mat.metallic = {1:.62,2:.3,3:.53,8:.324,9:.621,12:.451}.get(paint.kind,0.)
    mat.roughness = {1:.305,2:.18,3:.129,8:.184,9:.533,12:.217}.get(paint.kind,.671)
    if not mat.node_tree:
        mat.use_nodes = True
    node = mat.node_tree.nodes.get('Principled BSDF')
    if node:
        node.inputs['Base Color'].default_value = color
        node.inputs['Metallic'].default_value = mat.metallic
        node.inputs['Roughness'].default_value = mat.roughness
        if paint.kind in (6,7):
            node.inputs['Emission Color'].default_value = color
            node.inputs['Emission Strength'].default_value = 2.
    cache[paint] = mat
    return mat


def assemble(bpy, part, index, materials):
    mesh = bpy.data.meshes.new(part.title)
    mesh.from_pydata(part.positions,[],part.faces)
    mesh.update()
    assert not mesh.validate(verbose=True,clean_customdata=False),part.title
    mesh['Export group'] = part.group
    mesh['Part index'] = index
    mesh['Detachable grip'] = part.grip
    palette = dict.fromkeys(part.surfaces)
    for paint in palette:
        palette[paint] = len(mesh.materials)
        mesh.materials.append(make_finish(bpy,paint,materials))
    ids = [palette[part.surfaces[f[0]]] for f in part.faces]
    mesh.polygons.foreach_set('material_index', ids)
    mesh.polygons.foreach_set('use_smooth', [True]*len(part.faces))
    mesh.normals_split_custom_set_from_vertices(part.normals)
    level = mesh.attributes.new('Detail tier','INT','FACE')
    level.data.foreach_set('value',part.detail)
    phase = mesh.attributes.new('Drive angle','INT','POINT')
    phase.data.foreach_set('value',part.angles)
    normals = mesh.attributes.new('Profile normal','FLOAT_VECTOR','POINT')
    normals.data.foreach_set('vector',[x for vec in part.normals for x in vec])
    mesh.update()
    return mesh


def extract(mesh):
    """Resolve the actual Blender material slots, geometry and LOD labels."""
    result = Part(mesh['Export group'],mesh.name,grip=mesh['Detachable grip'])
    result.positions = [tuple(v.co) for v in mesh.vertices]
    result.surfaces = [None]*len(result.positions)
    result.normals = [tuple(v.vector) for v in mesh.attributes['Profile normal'].data]
    result.detail = [p.value for p in mesh.attributes['Detail tier'].data]
    result.angles = [p.value for p in mesh.attributes['Drive angle'].data]
    palette = [Finish(mat.name,tuple(mat['sRGB']),mat['Coating']) for mat in mesh.materials]
    for f in mesh.polygons:
        face = tuple(f.vertices)
        assert len(face)==3
        result.faces.append(face)
        paint = palette[f.material_index]
        for i in face:
            assert result.surfaces[i] in (None,paint)
            result.surfaces[i] = paint
    assert None not in result.surfaces
    return result


def mesh_data(bpy):
    parts = [mesh for mesh in bpy.data.meshes if 'Part index' in mesh]
    parts.sort(key=lambda m:m['Part index'])
    return pack([extract(mesh) for mesh in parts])


def animate(ob, station, grip):
    last = -pi
    ob.rotation_mode = 'ZXY'
    for frame in range(1,482,12):
        t = START_PHASE+station*CYCLE/CABINS+(frame-1)/24.
        p,yaw,pitch = carrier(t)
        if yaw<last-pi:
            yaw += tau
        last = yaw
        ob.location = p
        ob.rotation_euler = (pitch if grip else 0.,0.,yaw)
        ob.keyframe_insert(data_path='location',frame=frame,group='Cable travel')
        ob.keyframe_insert(data_path='rotation_euler',frame=frame,group='Cable travel')


def build():
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.name = 'GHAT • Funivia delle Aquile'
    scene.unit_settings.system = 'METRIC'
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 1
    scene.render.fps = 24
    scene.frame_start,scene.frame_end = 1,481
    scene.world = bpy.data.worlds.new('Alpine blue')
    scene.world.color = (.178,.209,.247)
    scene['Road station (m)'] = ORIGIN
    scene['Cabin interval (s)'] = CYCLE/CABINS
    scene['Line length (m)'] = LENGTH
    scene['Service speed (m/s)'] = FAST
    scene['Terminal speed (m/s)'] = SLOW
    scene['Survey convention'] = 'Origin above the road at 17,242 m. Positive Y runs uphill. Z points up.'
    labels = {'pylons':'01 • Supports','rope':'02 • Haul rope','summit':'03 • Rifugio',
              'valley':'04 • Imbarcadero','car.near':'05 • In service','proxies':'06 • Distance models'}
    layers = {}
    for key,label in labels.items():
        coll = bpy.data.collections.new(label)
        scene.collection.children.link(coll)
        layers[key] = coll
    layers['proxies'].hide_render = True
    layers['proxies'].hide_viewport = True
    cache = {}
    for i, part in enumerate(kit()):
        mesh = assemble(bpy,part,i,cache)
        if part.group=='car.near':
            for n in range(CABINS):
                slot = 'Grip' if part.grip else 'Cabin'
                ob = bpy.data.objects.new(f'{slot} {n+1:02}',mesh)
                layers[part.group].objects.link(ob)
                ob['Carrier'] = n
                for mat in ob.material_slots:
                    if mat.material['Coating']==8:
                        mat.link = 'OBJECT'
                        mat.material = make_finish(bpy,PALETTE[n%len(PALETTE)],cache)
                animate(ob,n,part.grip)
        else:
            ob = bpy.data.objects.new(part.title,mesh)
            layers.get(part.group,layers['proxies']).objects.link(ob)
            if part.group.startswith('car.'):
                ob.location = (RADIUS,3.,0.)
    scene.frame_set(1)
    light = bpy.data.lights.new('Alpine sun',type='SUN')
    light.energy,light.angle = 3.8,.064
    lamp = bpy.data.objects.new('Alpine sun',light)
    scene.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((.64,-.71,-.42)).to_track_quat('-Z','Y').to_euler()
    # Frame the crossing rather than the whole 825 m ascent.
    for area in bpy.context.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        view = area.spaces.active
        view.shading.color_type = 'MATERIAL'
        view.shading.show_cavity = True
        view.shading.cavity_type = 'BOTH'
        view.shading.show_shadows = True
        view.overlay.show_overlays = False
        view.clip_end,view.lens = 2400,48
        view.region_3d.view_location = (0.,-13.,12.)
        view.region_3d.view_distance = 57.8
        view.region_3d.view_rotation = Vector((.676,.697,-.178)).to_track_quat('-Z','Y')
    payload = gzip.compress(mesh_data(bpy),compresslevel=5,mtime=0)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE),compress=True)
    PACK.parent.mkdir(exist_ok=True,parents=True)
    PACK.write_bytes(payload)
    print(f'Funivia saved • {CABINS} cabins, {len(payload):,} bytes.',flush=True)


def audit():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    meshes = [mesh for mesh in bpy.data.meshes if 'Part index' in mesh]
    for mesh in meshes:
        assert not mesh.validate(verbose=True,clean_customdata=False),mesh.name
    scene = bpy.context.scene
    carriers = [ob for ob in scene.objects if 'Carrier' in ob]
    assert len(carriers)==2*CABINS
    for frame in (1,157,301,481):
        scene.frame_set(frame)
        for ob in carriers:
            n = ob['Carrier']
            p,_,_ = carrier(START_PHASE+n*CYCLE/CABINS+(frame-1)/24.)
            assert hypot(*sub(p,ob.location))<.0005,ob.name
    assert gzip.decompress(PACK.read_bytes())==mesh_data(bpy)
    print(f'Checked {len(meshes)} meshes and {CABINS} animated carriers. Saved model matches the game package.')


if __name__ == '__main__':
    if '--estimate' in sys.argv:
        estimate()
    elif '--draft' in sys.argv:
        # In-memory geometry check before starting a Blender export.
        sys.stdout.buffer.write(pack(kit()))
    elif '--audit' in sys.argv:
        audit()
    else:
        build()
