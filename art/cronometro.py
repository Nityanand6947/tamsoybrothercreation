"""Ghat • Cronometro. Metric course hardware, Y up the road, Z vertical.
Run with Blender in single-threaded background mode, no scene rendering.
The two collection offsets are only for inspection. Export reads the actual
mesh elements, vertex colours and lamp circuit assignments from Blender.
"""
from pathlib import Path
from math import sin, cos, sqrt, tau, pi
import struct, sys, gzip

ROOT=Path(__file__).resolve().parents[1]
MODEL=ROOT/'public/models/cronometro.bin'
SOURCE=ROOT/'art/Cronometro.blend'
INK=(29,31,34)
BLACK=(15,17,20)
STEEL=(151,156,159)
CHROME=(190,192,192)
ORANGE=(249,97,16)
MANDARIN=(255,146,23)
IVORY=(247,239,214)
RUBBER=(50,51,49)
SLATE=(79,84,86)
# Finish codes retained in the control channel. 32 and up are lamp addresses.
MAT,ALU,ENAMEL,GLASS,FABRIC,PRINT,STATUS,LED,LAMP,AMBER=range(10)
Z=(0,0,1)
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def cross(a,b):return a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]
def unit(a):return mul(a,1/sqrt(sum(x*x for x in a)))
def tint(c,m):return tuple(min(255,round(a*m)) for a in c)

class Part:
    def __init__(self,kit,name):
        kit.append(self)
        self.name=name
        self.nodes=[]
        self.table={}
        self.faces=[]
        self.small=[]
        self.detail=False

    def face(self,points,c,k=0,norms=None):
        n=unit(cross(sub(points[1],points[0]),sub(points[2],points[0])))
        ids=[]
        for i,p in enumerate(points):
            normal=norms[i] if norms else n
            row=(p,tuple(round(q*127) for q in normal),c,k)
            if row not in self.table:
                self.table[row]=len(self.nodes)
                self.nodes.append(row)
            ids.append(self.table[row])
        for j in range(2,len(ids)):
            self.faces.append((ids[0],ids[j-1],ids[j]))
            self.small.append(self.detail)

    def box(self,x,y,z,w,d,h,c,k=MAT):
        corners=[(x+i*w/2,y+j*d/2,z+a*h/2) for a in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        for i in range(4):
            j=(i+1)%4
            self.face([corners[q] for q in (i,j,j+4,i+4)],c,k)
        self.face(corners[4:],c,k)
        self.face(corners[3::-1],tint(c,.73),k)

    def tube(self,a,b,r,c=STEEL,k=ALU,m=7,r2=None,cap=False):
        v=unit(sub(b,a))
        e=unit(cross(v,Z if abs(v[2])<.9 else (0,1,0)))
        t=cross(v,e)
        dirs=[add(mul(e,cos(tau*i/m)),mul(t,sin(tau*i/m))) for i in range(m)]
        p=[add(a,mul(n,r)) for n in dirs]
        q=[add(b,mul(n,r if r2 is None else r2)) for n in dirs]
        for i in range(m):
            j=(i+1)%m
            self.face([p[i],p[j],q[j],q[i]],c,k,[dirs[i],dirs[j],dirs[j],dirs[i]])
        if cap:
            self.face(p[::-1],c,k)
            self.face(q,c,k)

    def cable(self,pts,r=.008,c=BLACK):
        for a,b in zip(pts,pts[1:]):self.tube(a,b,r,c,MAT,5)

    def panel(self,x,y,z,w,d,h,b,c,k=MAT):
        # Aluminium cassette with folded return along all eight edges.
        u,v=w*.5,h*.5
        corners=[(-u+b,-v),(u-b,-v),(u,-v+b),(u,v-b),(u-b,v),(-u+b,v),(-u,v-b),(-u,-v+b)]
        front=[(x+i,y-d*.5,z+j) for i,j in corners]
        back=[(x+i,y+d*.5,z+j) for i,j in corners]
        self.face(front,c,k)
        self.face(back[::-1],tint(c,.88),k)
        for i in range(8):
            self.face([back[i-1],back[i],front[i],front[i-1]],tint(c,.73),k)

    def stud(self,x,y,z,r=.012):
        self.tube((x,y+.011,z),(x,y-.012,z),r,CHROME,ALU,6,cap=True)

# Original cut vinyl capitals made from mitred stroke bands. One em is 10 units.
font={
'S':[[ (6.6,8.5),(5.5,9.3),(1.6,9.3),(.68,8.4),(.68,6.6),(1.8,5.6),(5.4,4.6),(6.44,3.8),(6.44,1.67),(5.45,.73),(1.54,.73),(.43,1.65)]],
'T':[[(0,9.26),(7,9.26)],[(3.5,9.26),(3.5,0)]],
'R':[[(.77,0),(.77,9.26),(5.23,9.26),(6.22,8.22),(6.22,5.93),(5.1,4.8),(.72,4.8)],[(3.24,4.8),(6.48,.21)]],
'A':[[(.57,.07),(3.14,9.22),(3.94,9.22),(6.66,.08)],[(1.52,3.28),(5.66,3.28)]],
'D':[[(.76,.7),(.76,9.28),(4.5,9.28),(6.29,7.44),(6.29,2.38),(4.54,.7),(0,.7)]],
'P':[[(.78,0),(.78,9.25),(5.19,9.25),(6.27,8.22),(6.27,5.56),(5.26,4.55),(.78,4.55)]],
'L':[[(.78,10),(.78,.74),(6.99,.74)]],
'I':[[(3.5,0),(3.5,10)]],
'V':[[(.65,9.86),(3.21,.79),(3.88,.79),(6.38,9.86)]],
'O':[[(3.5,.76),(1.9,.76),(.73,1.94),(.73,8.13),(1.9,9.26),(5.14,9.26),(6.27,8.11),(6.27,1.89),(5.14,.76),(3.5,.76)]],
'E':[[(6.85,9.25),(.76,9.25),(.76,.75),(6.85,.75)],[(.76,5.11),(5.74,5.11)]]}

def word(g,text,fn,c,k=ENAMEL,slant=1.27):
    advances=[4.88 if a=='I' else 9.18 for a in text]
    width=sum(advances)-2.18+slant
    cursor=0
    for ch,dx in zip(text,advances):
        for path in font.get(ch,[]):
            sides=[]
            for a,b in zip(path,path[1:]):
                x,z=sub(b,a)
                sides.append(unit((-z,x)))
            prev=None
            for i,(x,z) in enumerate(path):
                a=sides[max(0,i-1)];b=sides[min(i,len(sides)-1)]
                n=mul(add(a,b),.777/(1+a[0]*b[0]+a[1]*b[1]))
                def point(q):
                    v=(z+q*n[1])/10
                    u=(cursor+x+q*n[0]+slant*v+(dx-9.18)*.5)/width
                    return fn(u,v)
                line=point(-1),point(1)
                if prev:g.face([prev[0],line[0],line[1],prev[1]],c,k)
                prev=line
        cursor+=dx

def plane(x,y,z,w,h,reverse=False):
    return lambda u,v:(x+(u-.5)*w*(-1 if reverse else 1),y,z+(v-.5)*h)

def crest(g,fn,c,k=ENAMEL):
    for x,w in ((0,13),(18,10),(33,13)):
        g.face([fn(u/63,v) for u,v in [(x,0),(x+w,0),(x+w+17,1),(x+17,1)]],c,k)

def check(g,x,y,z,w,h,cols,rows,back=False):
    fn=plane(x,y,z,w,h,back)
    for i in range(cols):
        for j in range(rows):
            g.face([fn(u/cols,v/rows) for u,v in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))],
                   BLACK if (i+j)%2 else IVORY,ENAMEL)

def digit(g,id,x,y,z,h,reverse=False):
    # Seven independent bevel-cut apertures, clockwise from the top.
    fn=plane(x,y,z,h,h,reverse)
    for i,(u,v,rot) in enumerate(((0,.463,0),(.234,.235,1),(.234,-.235,1),(0,-.463,0),
                                    (-.234,-.235,1),(-.234,.235,1),(0,0,0))):
        q=[(-.213,0),(-.173,-.041),(.172,-.041),(.213,0),(.172,.041),(-.173,.041)]
        if rot:q=[(-b,a) for a,b in q]
        g.face([fn(.5+u+a+.064*(v+b),.5+v+b) for a,b in q],MANDARIN,32+id*7+i)

def display(g):
    g.panel(0,-.275,5.332,4.05,.184,.993,.053,SLATE,ALU)
    g.panel(0,-.373,5.332,3.993,.041,.938,.041,BLACK,GLASS)
    cursor=-1.87
    for i in range(8):
        if i in (3,5):
            for dz in ((-.139,.139) if i==3 else (-.229,)):
                g.tube((cursor+.065,-.391,5.332+dz),(cursor+.065,-.411,5.332+dz),.037,
                       MANDARIN,LED,8,cap=True)
            cursor+=.148
        h=.637 if i<5 else .473
        w=.462 if i<5 else .357
        digit(g,i,cursor+w*.5,-.411,5.332-(.637-h)*.5,h)
        cursor+=w
    g.box(0,-.381,5.803,4.04,.201,.043,INK,ENAMEL)
    g.box(0,-.374,4.866,3.98,.079,.031,ALU_GRAY,ALU)
    g.detail=True
    for x in (-1.949,1.949):
        for z in (4.949,5.721):g.stud(x,-.395,z,.018)
    for x in (-1.78,-.706,.706,1.78):
        g.box(x,-.191,5.313,.061,.101,1.04,STEEL,ALU)
    for i in range(4):
        x=(i-1.5)*.969
        g.panel(x,.239,5.294,.915,.064,.599,.03,INK)
        for j in range(6):g.box(x+.304,.276,5.124+j*.067,.178,.017,.024,BLACK)
    word(g,'PASSO SERA',plane(0,.281,5.307,2.996,.318,True),IVORY)

ALU_GRAY=(127,131,129)


def sensor(g,s,x,attached=False):
    """Transmitter/receiver pair with lens hood and recessed status LEDs."""
    # The optical axis is on y=0, below the blue nameboard and above the
    # steel rail's reflector. Its centre height follows the road crossfall.
    a=x*s
    z=1.073
    body=a-.093*s if not attached else a-(.127 if s>0 else .176)*s
    f=lambda dx,y=0,dz=0:(body-dx*s,y,z+dz)
    g.panel(body,0,z,.195,.162,.151,.018,INK,ENAMEL)
    g.panel(body,-.087,z,.186,.018,.131,.014,ORANGE,ENAMEL)
    g.box(body,-.098,z+.008,.127,.006,.062,INK)
    g.box(body+.024*s,-.104,z+.013,.053,.008,.021,IVORY,STATUS)
    g.tube(f(.094),f(.163),.061,BLACK,MAT,12,.052)
    g.tube(f(.161),f(.168),.054,ALU_GRAY,ALU,12,.053,True)
    g.tube(f(.168),f(.171),.041,(31,62,70),GLASS,12,cap=True)
    if attached:
        g.box(a-.127*s,0,z-.107,.265,.133,.036,STEEL,ALU)
        g.box(body,0,z-.084,.104,.104,.051,BLACK)
    else:
        g.tube((a,0,.269),(a,0,z-.108),.026,STEEL,ALU,8)
        g.tube((a,0,.216),(a,0,.664),.038,INK,ENAMEL,8,cap=True)
        for h in (.279,.599,.647,.921):
            g.tube((a,0,h),(a,0,h+.029),.043,ORANGE if h>.6 else RUBBER,ENAMEL,8,cap=True)
        g.box(a-s*.046,0,z-.103,.211,.125,.043,SLATE,ALU)
        g.box(body,0,z-.081,.127,.126,.024,BLACK)
        # A narrow three-leg pod fits behind the beam. The contact shoes
        # are seated individually against the actual verge in the runtime.
        toe=(.078,-.136) if s>0 else (.185,.031)
        for dx,y in ((-.019,-.253),(-.019,.253),toe):
            foot=(a+s*dx,y,.047)
            g.tube((a,0,.488),foot,.017,ALU_GRAY,ALU,6,.013)
            g.tube((a+s*dx,y,-.021),foot,.036,BLACK,MAT,7,.027,True)
    g.detail=True
    # Serrated focus ring and anodised adjustment knob.
    for j in range(4):
        t=.101+j*.013
        g.tube(f(t),f(t+.007),.061,SLATE if j==3 else RUBBER,MAT,10)
    g.tube(f(.166,0,.002),f(.174,0,.002),.022,(17,28,40),GLASS,10,cap=True)
    g.tube(f(.172,-.008,.011),f(.176,-.008,.011),.008,(127,172,192),GLASS,7,cap=True)
    g.tube(f(-.064,0,.068),f(-.064,0,.092),.018,BLACK,MAT,8,cap=True)
    g.tube(f(-.064,0,.089),f(-.064,.014,.143),.007,RUBBER,MAT,6,.004,True)
    g.box(body,0,z+.079,.132,.068,.011,SLATE,ALU)
    for dx in (-.075,.075):
        for dz in (-.046,.046):g.stud(body+dx,-.094,z+dz,.006)
    for i in range(3):g.box(body-s*.034,-.103,z+.027-i*.017,.039,.006,.007,CHROME)
    g.tube(f(-.011,.081),f(-.011,.103),.019,ALU_GRAY,ALU,8,cap=True)
    if attached:
        pts=[f(-.011,.103),f(-.011,.139,-.047),f(-.024,.149,-.184),f(-.083,.144,-.257),f(-.113,.123,-.276)]
    else:
        pts=[f(-.011,.103),f(.006,.142,-.081),f(-.018,.132,-.221),f(-.088,.068,-.302),
             (a,.025,.707),(a,.026,.55)]
    g.cable(pts,.007)
    if not attached:
        for i in (-1,1):
            g.box(a+s*.043,i*.047,.522,.112,.026,.174,INK)
        g.box(a+s*.083,0,.53,.071,.105,.208,RUBBER)
        g.box(a+s*.083,-.059,.519,.056,.013,.149,SLATE)
        g.box(a+s*.084,-.068,.574,.042,.006,.018,AMBER_TONE,ENAMEL)

AMBER_TONE=(230,137,45)

def split_panel(g):
    x,z=-5.215,1.729
    g.panel(x,.551,z,.925,.143,1.091,.066,INK,ENAMEL)
    g.panel(x,.466,z,.892,.043,1.057,.059,IVORY,ENAMEL)
    g.panel(x,.433,z-.086,.823,.037,.699,.035,BLACK,GLASS)
    g.box(x,.409,z-.374,.796,.015,.045,ORANGE,ENAMEL)
    word(g,'SPLIT',plane(x,.433,z+.383,.683,.161),INK)
    for i in (0,1):digit(g,i,x+.185*(i-.5)*2,.402,z-.062,.519)
    g.box(x,.429,z-.473,.469,.036,.035,INK)
    for j in range(-2,3):g.box(x+.093*j,.401,z-.473,.076,.019,.016,IVORY,STATUS)
    g.detail=True
    for h in (-.461,.464):
        for k in (-1,1):g.stud(x+k*.385,.441,z+h,.013)
    # Back face, spring catches, radio link and loom along the spar.
    for dz in (-.312,.317):
        g.box(x,.652,z+dz,.893,.068,.061,STEEL,ALU)
        g.box(-4.945,.764,z+dz,.113,.171,.113,SLATE,ALU)
        for dx in (-.341,.332):g.stud(x+dx,.701,z+dz,.014)
    g.box(x-.126,.664,z,.491,.083,.392,RUBBER)
    word(g,'GHAT',plane(x-.122,.714,z,.391,.099,True),IVORY)
    for i in range(4):g.box(x-.13,.714,z-.131+i*.019,.313,.018,.009,INK)
    g.tube((x-.335,.684,z+.183),(x-.335,.684,z+.27),.026,INK,ENAMEL,8)
    g.tube((x-.335,.684,z+.263),(x-.36,.694,z+.853),.0075,BLACK,MAT,6,.004,True)
    g.cable([(x-.209,.683,z-.175),(x-.217,.711,z-.223),(x-.157,.794,z-.319),
             (x+.014,.831,z-.411),(x+.155,.854,z-.503),(-4.925,.845,.863)],.012)

def pennant(g,s):
    # Carbon mast with a socketed shepherd's crook. Each pennant has its
    # own sewn sleeve, free corner, cord tensioner and cut vinyl lettering.
    a,y=4.945*s,.806
    g.tube((a,y,.145),(a,y,2.447),.028,INK,ENAMEL,8,.018)
    g.tube((a,y,-.024),(a,y,.221),.068,RUBBER,MAT,8,.056,True)
    g.tube((a,y,.128),(a,y,1.174),.045,SLATE,ALU,8,.033,True)
    for z in (.204,.886,.989,1.153,2.426):
        g.tube((a,y,z),(a,y,z+.046),.048,ORANGE if z<1.16 else INK,ENAMEL,7,cap=True)
    def surface(u,v,ink=False):
        # The free edge lifts slightly. Broad folds sit clear of printed ink.
        w=.647-.179*max(0.,(v-.841)/.159)**2
        x=a+s*(u*w+.087*v*v)
        z=2.428+2.037*v+.176*u*(1-v)**3+.117*sin(u*pi)*v**3-.049*u*v
        wave=.013*sin(9*v+2*u)+.014*sin(3*u-4*v)
        return x,y+.153*u+.033*v+wave*u-(.013 if ink else 0),z
    cols=(0,.053,.24,.46,.677,.858,.972,1.)
    rows=(0,.022,.065,.09,.133,.196,.267,.339,.411,.483,.555,.627,.699,.771,.792,.819,.861,.905,.942,.973,1.)
    for j,v in enumerate(rows[:-1]):
        t=rows[j+1]
        for i,u in enumerate(cols[:-1]):
            w=cols[i+1]
            c=ORANGE if s>0 else INK
            if i==0:c=BLACK
            elif i==len(cols)-2:c=INK if s>0 else ORANGE
            elif j<=1:c=INK if s>0 else ORANGE
            elif j==2:c=IVORY
            elif j==14:c=IVORY
            elif j>=15:c=INK if s>0 else ORANGE
            points=[surface(u,v),surface(w,v),surface(w,t),surface(u,t)]
            g.face(points if s>0 else points[::-1],c,FABRIC)
    # Read both words from the bottom to the crown of the pole.
    word(g,'GHAT',lambda u,v:surface(.507+s*(.5-v)*.473,.135+.622*u,True),IVORY,PRINT,1.8)
    crest(g,lambda u,v:surface(.493+s*(u-.5)*.686,.849+.097*v,True),IVORY,PRINT)
    # Short bent sections follow the head and the sleeve.
    rail=[surface(0,v) for v in (0,.23,.47,.71,.893,1.)]+[surface(u,1) for u in (.19,.41,.62,.84,1.)]
    for p,q in zip(rail,rail[1:]):g.tube(p,q,.017,BLACK,MAT,6)
    g.detail=True
    for h in (1.408,1.827,2.207):
        g.tube((a,y,h),(a,y,h+.023),.036,RUBBER,MAT,8,cap=True)
    g.cable([(a,y,2.215),(a,y-.021,2.276),surface(.08,.012)],.006)
    g.box(a,y,.026,.143,.171,.086,INK)
    g.box(a,y,.082,.125,.121,.023,SLATE,ALU)

def split():
    kit=[]
    for s,side in ((-1,'Left'),(1,'Right')):
        sensor(Part(kit,'Cell / '+side),s,5.033)
        pennant(Part(kit,'Feather / '+side),s)
    split_panel(Part(kit,'Intertempo / sector repeater'))
    return kit


def portal_leg(g,side,x):
    # Narrow stage right jack shoes fit the slot in front of the terrace.
    g.panel(x,0,.258,.361,.749,.58,.033,INK)
    g.box(x,0,.544,.366,.741,.043,STEEL,ALU)
    g.box(x,0,.143,.367,.756,.083,ORANGE,ENAMEL)
    g.box(x,0,.211,.366,.755,.021,IVORY,ENAMEL)
    for sx in (-1,1):
        for sy in (-1,1):
            a=x+sx*.134
            b=sy*.182
            g.tube((a,b,.513),(a,b,5.697),.032,CHROME,ALU,8)
            g.tube((a,b,.537),(a,b,.821),.048,SLATE,ALU,8,cap=True)
    for y in (-.188,.188):
        for j in range(10):
            z=.739+j*.466
            dx=.138*(-1 if j%2 else 1)
            g.tube((x-dx,y,z),(x+dx,y,z+.466),.015,STEEL,ALU,5)
    for dx in (-.138,.138):
        for j in range(10):
            z=.739+j*.466
            dy=.182*(-1 if j%2 else 1)
            g.tube((x+dx,-dy,z),(x+dx,dy,z+.466),.016,STEEL,ALU,5)
    for z in (.763,2.067,3.514,4.994,5.706):
        g.box(x,0,z,.348,.442,.051,SLATE,ALU)
    # Padded towers. Vertical reflective ribs and eyelets sit outside the
    # lens, leaving the ray between the two cells entirely unobstructed.
    g.panel(x,-.244,2.125,.347,.062,2.733,.03,INK,ENAMEL)
    g.box(x-side*.142,-.281,2.124,.059,.011,2.666,ORANGE,ENAMEL)
    g.box(x+side*.159,-.281,2.124,.014,.011,2.626,IVORY,ENAMEL)
    word(g,'GHAT',lambda u,v:(x+side*.005+(.5-v)*.179,-.288,1.323+u*1.521),IVORY,ENAMEL,1.77)
    crest(g,plane(x,-.289,3.105,.247,.131),MANDARIN)
    g.box(x,-.282,1.058,.214,.021,.071,BLACK)
    g.box(x,-.298,1.058,.177,.015,.037,IVORY,STATUS)
    g.panel(x,-.242,4.531,.339,.059,.834,.031,BLACK,ENAMEL)
    check(g,x,-.279,4.523,.308,.768,4,10)
    g.detail=True
    for z in (.841,1.177,2.011,2.826,3.408,4.186,4.939):
        for dx in (-.138,.138):g.stud(x+dx,-.276,z,.009)
        g.box(x,0,z,.344,.472,.027,RUBBER)
    for i in (-1,1):
        g.tube((x,.181*i,.769),(x,.323*i,.554),.027,CHROME,ALU,6)
        g.box(x,i*.38,.359,.176,.015,.086,BLACK)
        g.box(x,i*.395,.359,.129,.012,.034,SLATE,ALU)
    for j in range(4):
        z=.781+j*1.267
        g.box(x,.217,z,.299,.052,.25,INK)
        g.box(x,.249,z,.21,.019,.082,ORANGE)
        for dx in (-.114,.114):
            g.tube((x+dx,.238,z+.079),(x+dx,.262,z+.079),.013,STEEL,ALU,6,cap=True)
    g.cable([(x,.14,.566),(x+.081,.135,.853),(x+.092,.135,2.811),
             (x+.058,.139,3.79),(x+.119,.133,5.154),(x-.046*side,.091,5.379)],.018)

def lattice(g):
    x0=-5.466
    x1=4.805
    for y in (-.181,.181):
        for z in (4.997,5.662):
            g.tube((x0-.149,y,z),(x1+.139,y,z),.036,CHROME,ALU,8,cap=True)
        for j in range(20):
            a=x0+j*(x1-x0)/20
            b=x0+(j+1)*(x1-x0)/20
            u,v=(4.997,5.662) if j%2 else (5.662,4.997)
            g.tube((a,y,u),(b,y,v),.018,STEEL,ALU,5)
    for j in range(11):
        x=x0+j*(x1-x0)/10
        for z in (4.997,5.662):
            g.tube((x,-.185,z),(x,.185,z),.023,STEEL,ALU,6)
    for x,s in ((x0,-1),(x1,1)):
        for y in (-.129,.129):
            g.tube((x-.097*s,y,4.148),(x-.951*s,y,4.995),.045,SLATE,ALU,8)
            g.tube((x-.111*s,y,4.513),(x-.595*s,y,4.998),.016,STEEL,ALU,5)
    g.detail=True
    # Spigots on a transportable truss; no impossible 10-metre case.
    for j in range(1,5):
        x=x0+j*(x1-x0)/5
        for y in (-.181,.181):
            for z in (4.997,5.662):
                g.tube((x-.073,y,z),(x+.073,y,z),.047,SLATE,ALU,8,cap=True)
                g.tube((x,y-.068,z),(x,y+.068,z),.013,CHROME,ALU,6,cap=True)
    for j in range(10):
        x=x0+j*(x1-x0)/10
        step=(x1-x0)/10
        g.cable([(x,.109,5.035),(x+.362*step,.123,4.98),
                 (x+.678*step,.132,4.976),(x+step,.109,5.035)],.012)
    for x in (-3.81,-2.523,2.523,3.81):
        # Rain lips, dissipator fins and a recessed warm-white finish strip.
        g.box(x,0,4.977,.062,.27,.12,BLACK)
        g.panel(x,-.077,4.89,.364,.194,.105,.023,SLATE,ALU)
        g.box(x,-.077,4.833,.312,.164,.013,BLACK)
        g.box(x,-.077,4.82,.262,.127,.013,IVORY,LAMP)
        for j in range(6):g.box(x-.126+j*.05,-.181,4.895,.019,.031,.072,INK)

def fascia(g):
    # A clock at the road centre, independent of the unequal leg setbacks.
    for side in (-1,1):
        x=3.41*side
        g.panel(x,-.238,5.341,2.719,.119,.772,.049,ALU_GRAY,ALU)
        c=INK if side<0 else ORANGE
        g.panel(x,-.309,5.341,2.663,.035,.732,.039,c,ENAMEL)
        g.box(x,-.339,5.029,2.524,.022,.038,ORANGE if side<0 else INK,ENAMEL)
        if side<0:
            crest(g,plane(-4.371,-.341,5.361,.479,.259),MANDARIN)
            word(g,'GHAT',plane(-3.111,-.342,5.365,1.881,.347),IVORY,ENAMEL,1.83)
        else:
            word(g,'ARRIVO',plane(3.094,-.341,5.356,1.816,.39),IVORY)
            check(g,4.387,-.34,5.361,.513,.513,5,5)
        for dx in (-1.145,1.145):
            g.box(x+dx,-.162,5.347,.044,.094,.712,STEEL,ALU)
        g.detail=True
        for dx in (-1.279,1.279):
            for dz in (-.299,.299):g.stud(x+dx,-.325,5.341+dz,.014)
        g.detail=False
    # Trim the extra bay over the outside footway in enamel.
    g.panel(-5.232,-.241,5.348,.789,.147,.762,.043,INK,ENAMEL)
    check(g,-5.232,-.327,5.35,.719,.706,6,6)

def finish():
    kit=[]
    for s,x,name in ((-1,-5.466,'West'),(1,4.805,'East')):
        leg=Part(kit,'Gantry / '+name+' extension')
        portal_leg(leg,s,x)
        if s>0:
            # Slim east spigot and jack between the verge and the terrace.
            # Preserve the optical path and correct compressed tube normals.
            def slot(p,n,c,k):
                v=unit((n[0]/.737,n[1],n[2]))
                return ((x+(p[0]-x)*.737,p[1],p[2]),tuple(round(q*127) for q in v),c,k)
            leg.nodes=[slot(*row) for row in leg.nodes]
        sensor(Part(kit,'Finish / '+name+' cell'),s,abs(x),True)
    lattice(Part(kit,'Spigot truss / braces and wiring'))
    fascia(Part(kit,'Enamel / Arrivo'))
    display(Part(kit,'LED / timekeeper'))
    return kit

def check_sizes(kit):
    n=sum(len(g.nodes) for g in kit)
    f=sum(len(g.faces) for g in kit)
    print(f'{len(kit)} assemblies, {n:,} vertices, {f:,} triangles ({f-sum(sum(g.small) for g in kit):,} far)')
    assert n<65536
    for g in kit:
        for i,j,k in g.faces:
            a,b,c=(tuple(round(4096*q) for q in g.nodes[index][0]) for index in (i,j,k))
            assert any(cross(sub(b,a),sub(c,a))), (g.name,a,b,c)

def sculpture(bpy,g,group,index):
    mesh=bpy.data.meshes.new(g.name)
    mesh.from_pydata([q[0] for q in g.nodes],[],g.faces)
    assert not mesh.validate(verbose=True),g.name
    mesh.update()
    mesh['Number']=index
    mesh.attributes.new('VertexNormal','FLOAT_VECTOR','POINT')
    mesh.attributes.new('Circuit','INT','POINT')
    mesh.attributes.new('Close','BOOLEAN','FACE')
    mesh.color_attributes.new(name='Surface',type='FLOAT_COLOR',domain='POINT')
    pigment=mesh.color_attributes['Surface'].data
    normal=mesh.attributes['VertexNormal'].data
    circuit=mesh.attributes['Circuit'].data
    close=mesh.attributes['Close'].data
    for i,(p,n,c,k) in enumerate(g.nodes):
        pigment[i].color=(*((x/255)**2.2 for x in c),1.)
        normal[i].vector=[x/127 for x in n]
        circuit[i].value=k
    for i,v in enumerate(g.small):close[i].value=v
    obj=bpy.data.objects.new(g.name,mesh)
    group.objects.link(obj)
    obj.location.y=group['Layout']
    obj['Function']='Circuit 32+ comprises seven light segments per decimal place'
    return obj

def pack(bpy):
    payload=bytearray(b'CRN1')
    for stage in range(2):
        group=next(c for c in bpy.data.collections if c.get('Kit')==stage)
        rows=bytearray()
        first=bytearray()
        second=bytearray()
        n=0
        for obj in sorted(group.objects,key=lambda o:o.data['Number']):
            mesh=obj.data
            for index,v in enumerate(mesh.vertices):
                x,y,z=v.co
                a,b,c=mesh.attributes['VertexNormal'].data[index].vector
                colour=mesh.color_attributes['Surface'].data[index].color
                kind=mesh.attributes['Circuit'].data[index].value
                rows.extend(struct.pack('<hhhbbbBBBB',*(round(q*4096) for q in (x,z,-y)),
                    *(round(q*127) for q in (a,c,-b)),*(round(max(0,q)**(1/2.2)*255) for q in colour[:3]),kind))
            for i,f in enumerate(mesh.polygons):
                target=second if mesh.attributes['Close'].data[i].value else first
                target.extend(struct.pack('<3H',*(n+j for j in f.vertices)))
            n+=len(mesh.vertices)
        payload.extend(struct.pack('<3I',n,len(first)//2,(len(first)+len(second))//2))
        payload.extend(rows+first+second)
    return bytes(payload)

def build():
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    prefs=bpy.context.preferences.filepaths
    prefs.save_version=0
    if hasattr(prefs,'file_preview_type'):prefs.file_preview_type='NONE'
    scene=bpy.context.scene
    scene.name='Cronometro • Bhor Sandhya'
    scene.unit_settings.system='METRIC'
    scene.render.threads_mode='FIXED'
    scene.render.threads=1
    scene['Survey convention']='Metres. Y up the road. Z height over the road. The runtime fits tripods to the bank.'
    for i,(name,kit) in enumerate([('01 — Intertempi',split()),('02 — Korlai Dipstambh',finish())]):
        check_sizes(kit)
        group=bpy.data.collections.new(name)
        scene.collection.children.link(group)
        group['Layout']=8.*i
        group['Kit']=i
        for j,g in enumerate(kit):sculpture(bpy,g,group,j)
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        view=area.spaces.active
        view.overlay.show_overlays=False
        view.shading.color_type='VERTEX'
        view.shading.show_cavity=True
        view.region_3d.view_distance=14.9
        view.region_3d.view_location=(0.,4.,2.15)
        view.region_3d.view_rotation=Vector((.251,.963,-.207)).to_track_quat('-Z','Y')
    payload=gzip.compress(pack(bpy),compresslevel=5,mtime=0)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE),compress=True)
    MODEL.write_bytes(payload)
    print('Geometry archive:',len(payload))

def audit():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    for m in bpy.data.meshes:assert not m.validate(verbose=True),m.name
    assert pack(bpy)==gzip.decompress(MODEL.read_bytes())
    print('All meshes in Cronometro.blend match the published archive.')

if __name__=='__main__':
    if '--estimate' in sys.argv:
        check_sizes(split())
        check_sizes(finish())
    elif '--audit' in sys.argv:audit()
    else:build()

