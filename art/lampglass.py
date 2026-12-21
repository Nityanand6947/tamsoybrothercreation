"""Clear replaceable lamp covers for the three Tejas sports cars.

    blender -b --factory-startup --threads 1 --python-exit-code 1 --python art/lampglass.py

The optional arguments "-- dry" check the packed mesh without publishing.
The cap, polished exit bevel and seal are one continuous surface. A second
interior wall is intentionally absent from the realtime transmission pass.
Coordinates are in metres, Blender +Y faces forward. The packet maps +Y to -Z.
"""
import ast
import math
import struct
import sys
from math import cos, sin, tau, pi, sqrt, exp
from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
DRY='dry' in sys.argv
NAMES=('Shakti 6S','Garud R','Baan 82')

# Reuse the master station curves and the coachbuilder's projection. Only
# the mathematical functions are loaded, never its scene or export steps.
reference=ROOT/'art'/'coachwork.py'
names=set('clamp mix smooth curve sign seq profiles chassis top topheight superp '
          'archDistance sideX lightRise tailLine noseLine endInset project onEnd onTop'.split())
tree=ast.parse(reference.read_text(encoding='utf8'))
tree.body=[t for t in tree.body if isinstance(t,ast.FunctionDef) and t.name in names]
assert len(tree.body)==len(names)
lod=False
exec(compile(tree,str(reference),'exec'))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.name='Tejas · Clear optics'
scene.render.threads_mode='FIXED'
scene.render.threads=1


def material(name,rgb,metal,rough,transmission=0):
    mat=bpy.data.materials.new(name)
    if mat.node_tree is None:mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*rgb,1)
    shader.inputs['Metallic'].default_value=metal
    shader.inputs['Roughness'].default_value=rough
    shader.inputs['Transmission Weight'].default_value=transmission
    shader.inputs['IOR'].default_value=1.583
    mat.diffuse_color=(*rgb,1-.62*transmission)
    mat.roughness=rough
    mat.metallic=metal
    return mat


MATS=[material('PC · optical hardcoat',(.553,.724,.834),0,.053,.975),
      material('PC · polished return',(.58,.68,.73),.43,.107,.46),
      material('EPDM · double lip',(.008,.013,.017),.12,.36)]


class Cover:
    def __init__(self,label,kind,reverse=False):
        self.name=label
        self.tags=[]
        self.pts=[]
        self.faces=[]
        self.kind=kind
        self.reverse=reverse

    def vertex(self,point,bond=0,edge=0,shoulder=0):
        self.tags.append((bond,edge,self.kind,shoulder))
        self.pts.append(point)
        return len(self.pts)-1

    def face(self,ids):
        self.faces.append(ids[::-1] if self.reverse else ids)

    def join(self,inner,outer):
        for i,k in enumerate(outer):
            ids=(inner[0] if len(inner)==1 else inner[i-1],outer[i-1],k)
            self.face(ids if len(inner)==1 else ids+(inner[i],))

    def patch(self,us,vs,fn,lip):
        # Grid the optical face first. A single shared boundary carries
        # the stepped polished rim and bonded seal around all four sides.
        n=len(us)
        for j,v in enumerate(vs):
            for i,u in enumerate(us):
                p,w=fn(u,v,0)
                k=self.vertex(p,0,.24 if i in (0,n-1) or j in (0,len(vs)-1) else 0,w)
                if i and j:self.face((k-n-1,k-n,k,k-1))
        m=len(vs)
        boundary=[*range(n),*range(2*n-1,n*m,n),*range(n*m-2,n*(m-1)-1,-1),*range(n*(m-2),0,-n)]
        previous=boundary
        for j,(bond,edge) in enumerate(lip):
            row=[self.vertex(fn(us[i%n],vs[i//n],j+1)[0],bond,edge,1) for i in boundary]
            self.join(previous,row)
            previous=row

    def polar(self,n,profile,fn):
        row=[self.vertex(fn(0,0,profile[0][1]))]
        for r,d,bond,edge,shoulder in profile[1:]:
            next_row=[self.vertex(fn(tau*j/n,r,d),bond,edge,shoulder) for j in range(n)]
            self.join(row,next_row)
            row=next_row

    def build(self,group):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.pts,[],self.faces)
        mesh.update()
        assert not mesh.validate(),self.name
        for mat in MATS:mesh.materials.append(mat)
        for face in mesh.polygons:
            face.use_smooth=True
            bond=sum(self.tags[i][0] for i in face.vertices)/len(face.vertices)
            edge=sum(self.tags[i][1] for i in face.vertices)/len(face.vertices)
            face.material_index=2 if bond>.4 else 1 if edge>.17 else 0
        for j,key in ((0,'Lens bond'),(1,'Exit bevel'),(3,'Fluted shoulder')):
            a=mesh.attributes.new(key,'FLOAT','POINT')
            a.data.foreach_set('value',[v[j] for v in self.tags])
        obj=bpy.data.objects.new(self.name,mesh)
        obj['Optical type']=self.kind
        obj.location.x=3*(car-1)
        group.objects.link(obj)
        return mesh


def falco(side):
    # This asymmetrical teardrop must clear the upper shoulders of the
    # two fixed projector barrels. The inner 42 mm cup sits highest.
    lens=Cover('Garud · swept bi-LED',1,side<0)
    def base(u,v):
        q=.875-.743*abs(2*u-1)**4
        return Vector(onTop(side*(.483+.388*u+.048*v*q),2.139-.431*u+.133*v*q))
    def cover(u,v,row):
        if row:
            step,d=[(.004,.0164),(.011,.0136),(.021,.0125),(.031,.0078)][row-1]
            p=base(mix(u,.5,-.39*step),v*(1+step))
            w=1.
        else:
            # A quadratic cross-section fairs out the fender's bonnet
            # ridge. Its perimeter and crown follow the carrier exactly.
            a,b,c=base(u,-1),base(u,0),base(u,1)
            p=mix(a,c,.5+.5*v)+(b-.5*(a+c))*(1-v*v)
            shape=sqrt(max(0.,4*u*(1-u)*(1-v*v)))
            d=.0186+(.094-.057*u)*shape
            w=1-smooth(.09,.55,shape)
        return p+Vector((0,.294*d,d)),w
    lens.patch([.5-.5*cos(i*pi/34) for i in range(35)],
               [-cos(i*pi/18) for i in range(19)],cover,
               [(0,.91),(.11,.47),(.95,.039),(1,0)])
    return lens


def corsa(side):
    lens=Cover('Shakti · ellipsoid',0,side<0)
    def cover(a,r,d):
        u=superp(cos(a),.92)*r
        v=superp(sin(a),.884)*r
        x,y,z=onTop(side*(.675+.135*u-.026*v),1.938+.222*v-.018*u)
        if d is None:
            d=.018+.091*sqrt(max(0,1-r*r))*(1-.139*u+.06*v)
        d+=.017-.013*v
        return x,y+.42*d,z+d
    profile=[(0,None)]
    for r in (.135,.266,.396,.514,.62,.712,.802,.873,.923,.96,.985,.995):
        profile.append((r,None,0,0,smooth(.74,.999,r)))
    profile.extend([(1,.018,0,.26,1),(1.004,.014,0,.88,1),(1.008,.011,.26,.39,1),
                    (1.016,.0095,.93,.018,1),(1.022,.006,1,0,1)])
    lens.polar(48,profile,cover)
    return lens


def sealed_beam(side):
    lens=Cover('Baan · sealed cassette',2,side>0)
    def cover(a,r,d):
        x=.124*r*superp(cos(a),.34)
        z=.774+.073*r*superp(sin(a),.41)
        return side*(.598+x),1.828-.21*(z-.663)-.011*x/.139+d,z
    lens.polar(40,[(0,.048),(.24,.0479,0,0,0),(.46,.0474,0,0,.06),
        (.61,.0464,0,0,.17),(.73,.0449,0,0,.37),(.82,.0433,0,0,.64),
        (.891,.0409,0,0,.84),(.94,.037,0,.07,.95),(.976,.031,0,.11,1),
        (.991,.024,0,.17,1),(1,.018,0,.87,1),(1.004,.015,.39,.41,1),
        (1.011,.012,.97,0,1),(1.012,.009,1,0,1)],cover)
    return lens


def bridge():
    # A continuous, achromatic cover encloses the lettering and brake
    # guides. Keep the high stop lamp and the painted rear deck exposed.
    lens=Cover(NAMES[car]+' · optical bridge',3)
    def cover(u,v,row):
        t=2*v-1
        if car==1:
            x=.936*u*(1-.017*t**8)
            z=mix(.617+.032*abs(u)**6,.77-.01*abs(u)**10,v)
            depth=endInset(-1,x,.691+lightRise(x))
            # The upswept outer reflector runs closer to the upper
            # return than the straight light pipe. Carry the shoulder
            # forward here, tapering back into the original seal.
            lift=.008*smooth(.67,.89,abs(x))*smooth(.55,.92,v)
            d=.048+.007*(1-t*t)+lift
            inset=[0,.0016,.0048,.012,.026][row]+lift*(row*.25)**2
        else:
            x=.854*u*(1-.011*t**8)
            z=mix(.635+.026*abs(u)**10,.766-.004*abs(u)**14,v)
            z+=.006*smooth(.697,.839,abs(x))*smooth(.66,1.,v)
            h=.691+lightRise(x)
            depth=endInset(-1,x,h)-tailLine(h,x)+.051-.006*smooth(.757,.853,abs(x))
            d=.0203+.006*(1-t*t)
            inset=[0,.0014,.0036,.007,.0155][row]
        p=(x+u*row*.00055,tail+depth-d+inset,z+lightRise(x)+t*row*.00055)
        return p,smooth(.61,1.,max(abs(u)**7,abs(t)))
    lens.patch([-cos(i*pi/52) for i in range(53)],[.5-.5*cos(i*pi/10) for i in range(11)],
               cover,[(0,.88),(.08,.39),(.49,.12),(.928,0)])
    return lens


def strale_disc(side,c):
    lens=Cover('Baan · roundel',4)
    y=tail+.026+.043*c*c
    z=.663+lightRise(c)
    def cover(a,r,d):return side*c+r*cos(a),y-d,z+r*sin(a)
    lens.polar(36,[(0,.041),(.018,.04064,0,0,.03),(.035,.039,0,0,.16),
        (.056,.0349,0,0,.28),(.070,.030,0,0,.54),(.078,.0262,0,0,.72),
        (.085,.021,0,.08,.91),(.089,.0154,0,.11,.95),(.092,.010,0,.18,1),
        (.093,.0068,0,.86,1),(.0936,.0044,.3,.38,1),(.094,.0022,.92,0,1)],cover)
    return lens


def pack(group,covers):
    vertices=bytearray()
    indices=[]
    split=0
    for cover in covers:
        if cover.kind>=3 and not split:split=len(indices)
        mesh=cover.build(group)
        base=len(vertices)//16
        for vert,(bond,edge,kind,shoulder) in zip(mesh.vertices,cover.tags):
            x,y,z=vert.co
            a,b,c=vert.normal
            assert .999<vert.normal.length<1.001
            vertices.extend(struct.pack('<6h4B',*[round(12000*q) for q in (x,z,-y)],
                                        *[round(32767*q) for q in (a,c,-b)],
                                        round(255*bond),round(255*edge),kind,round(255*shoulder)))
        for face in mesh.loop_triangles:
            indices.extend(base+j for j in face.vertices)
    n=len(vertices)//16
    assert 0<split<len(indices) and max(indices)<n<65535
    print(NAMES[car],n,'points,',split//3,'front and',(len(indices)-split)//3,'rear triangles')
    return struct.pack('<3I',n,len(indices),split)+vertices+struct.pack('<%dH'%len(indices),*indices)


packet=bytearray(b'VLG1')
for index in range(3):
    chassis(index)
    group=bpy.data.collections.new(NAMES[index])
    scene.collection.children.link(group)
    covers=[(corsa,falco,sealed_beam)[index](side) for side in (-1,1)]
    covers.extend([strale_disc(s,x) for s in (-1,1) for x in (.486,.713)] if index==2 else [bridge()])
    packet.extend(pack(group,covers))

if not DRY:
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'Lampglass.blend'),compress=True)
    (ROOT/'public'/'models'/'lampglass.bin').write_bytes(packet)
print('Lamp glazing checked, %d bytes'%len(packet))
