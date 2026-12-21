"""Argine • bank habitats for the lower treeline in Ghat.
Geometry only. In each specimen X runs uphill, Y along the ledge, Z out
of the rock. Sockets on a stem let the whole blade bend to the local
ground in the game. Run Blender with --factory-startup --threads 1.
"""
import bpy
import struct
from math import tau,sqrt,cos,sin
from mathutils import Vector as V, Euler
from pathlib import Path
from random import Random

repo=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.name='Argine • Bhor Sandhya'
names=['Nardo • rushes and hummocks','Scaglia • mica scree','Radice • fallen timber']
materials=[]
for name,base in [('Saxifrage',(.211,.312,.067)),('Lichen',(.104,.128,.045)),('Gneiss',(.312,.306,.264)),('Wood',(.178,.111,.075)),('New shoots',(.183,.302,.099))]:
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*base,1)
    materials.append(mat)
def axis(p):return (p.x,p.z,-p.y)
def forward(angle):return V((cos(angle),sin(angle),0))
up=V((0,0,1))
def model(specimen):
    rng=Random(5501+91*specimen)
    u=rng.uniform
    pts=[];tags=[];foot=[];faces=[]
    def vertex(p,tag,occl,hue,wind,root=None):
        pts.append(p.copy())
        tags.append((float(tag),occl,hue,wind))
        r=p if root is None else root
        foot.append((r.x,-r.y))
        return len(pts)-1
    def fan(origin,diameters,height,sides,material,tilt,twist,weather):
        # The lower skirt is buried on the steep side of a cut.
        # Each rim shares an irregular fracture with the overhanging top.
        rings=[];centre=V(origin)
        m=Euler((*tilt,twist)).to_matrix()
        phase=u(-.74,.61)
        rim=[(phase+tau*(i+u(-.145,.145))/sides,u(.766,1.14)) for i in range(sides)]
        for k,(reach,rise,occl) in enumerate(((1.,-1.42,.51),(.955,.196,.757),(.73,.791,1.028))):
            row=[]
            for a,r in rim:
                a+=u(-.11,.12)
                r*=reach*u(.838,1.14)
                p=centre+m@V((diameters[0]*cos(a)*r,diameters[1]*sin(a)*r,height*(rise+u(-.255,.208))))
                row.append(vertex(p,material,occl+u(-.074,.039),weather+u(-.066,.112),0))
            if k:
                prev=rings[-1]
                for i in range(sides):
                    faces.append((prev[i-1],prev[i],row[i],row[i-1]))
            rings.append(row)
        top=vertex(centre+m@V((-.016,.028,height)),material,1.046,weather,0)
        for i in range(sides):
            faces.append((row[i-1],row[i],top))
    def grass(count,origin,size,pitch,arching,wilt=False):
        for j in range(count):
            angle=2.4*j+u(-.27,.33)
            forward_axis=forward(angle)
            side=forward(angle+u(1.05,2.1))
            radius=sqrt(rng.random())
            socket=V(origin)+forward_axis*(radius*.129*size)
            height=(1.-radius*.56)*u(.302,.499)*size
            reach=(.026+radius*radius*.308)*size
            bend=forward_axis*reach+V((pitch*height,arching*height,0))
            width=u(.009,.021)*size
            hue=u(.053,.565) if not wilt else u(.58,.924)
            base=socket-.083*up
            p=vertex(base-side*width,0,.382,hue,0,socket)
            q=vertex(base+side*width,0,.41,hue,0,socket)
            mid=socket+up*(height*.697)+bend*.324
            a=vertex(mid-side*width*.765,0,.843,hue,.54,socket)
            b=vertex(mid+side*width*.765,0,.927,hue,.54,socket)
            tip=socket+up*(height*(1.111-.699*radius**3))+bend
            end=vertex(tip,0,1.136,hue,1.,socket)
            faces.extend(((p,q,b,a),(a,b,end)))
    def shoot(a,b,base,end,distal=False):
        direction=(b-a).normalized()
        cross=direction.cross(up).normalized()
        norm=direction.cross(cross).normalized()
        rings=[]
        for centre,radius in ((a,base),(b,end)):
            row=[]
            for i in range(5):
                theta=tau*i/5
                d=cross*cos(theta)+norm*sin(theta)
                at=centre+d*u(.839,1.09)*radius
                row.append(vertex(at,3,.764+.25*d.z,u(.141,.623),0,centre))
            rings.append(row)
        for i in range(5):
            faces.append((rings[0][i-1],rings[0][i],rings[1][i],rings[1][i-1]))
        if distal:
            splinter=vertex(b+direction*end*.416,3,1.075,1.,0,b)
            for i in range(5):
                faces.append((rings[1][i-1],rings[1][i],splinter))
    def fronds(origin,n):
        # A low alpine rosette with cupped lobes and a folded midrib.
        for j in range(n):
            angle=j*2.39+u(-.44,.44)
            fd=forward(angle);side=forward(angle+1.57)
            length=u(.148,.246)
            width=.147*length
            neck=V(origin)+fd*u(0,.086)
            hue=u(.09,.729)
            blade=neck+up*u(.103,.202)+fd*(length*.519)
            p=vertex(neck-.07*up,4,.486,hue,.0,neck)
            a=vertex(blade-side*width,4,.992,hue,.61,neck)
            q=vertex(blade-up*.012,4,.91,hue,.61,neck)
            b=vertex(blade+side*width,4,.797,hue,.61,neck)
            t=vertex(blade+fd*(length*.498)+up*u(-.089,.046),4,1.037,hue,1.,neck)
            faces.extend(((p,a,q),(q,a,t),(p,q,b),(q,t,b)))
    if specimen==0:
        fan((0,.121,-.008),(.322,.551),.127,7,1,(.017,.06),-.148,.44)
        grass(20,(.002,.248,.082),1.249,-.399,-.115)
        grass(9,(-.104,-.251,.037),.969,-.291,.182)
        grass(6,(.149,.013,.047),.836,-.147,.281,True)
        fronds((-.161,.155,.084),4)
    elif specimen==1:
        fan((.032,-.278,-.014),(.347,.411),.214,7,2,(-.134,.197),.23,.423)
        fan((-.174,.212,-.021),(.241,.312),.139,6,2,(-.181,.289),.211,.687)
        fan((.154,.329,-.016),(.163,.342),.084,5,1,(-.092,.044),-.568,.286)
        grass(8,(.182,.035,.017),1.117,-.092,.392,True)
        fronds((-.143,.468,.011),6)
    else:
        fan((-.062,-.143,.007),(.223,.598),.097,6,1,(.021,-.077),.201,.288)
        start=V((-.036,-.871,-.047))
        elbow=V((.112,-.339,.069));joint=V((-.046,.114,.117))
        tip=V((.126,.725,.052))
        shoot(start,elbow,.121,.092)
        shoot(elbow,joint,.092,.084)
        shoot(joint,tip,.084,.056,True)
        shoot(joint,V((-.206,.314,.181)),.049,.021,True)
        shoot(elbow,V((.299,-.101,.031)),.046,.009,True)
        grass(11,(-.156,-.023,.041),1.047,-.36,.117)
        fronds((.077,.548,.032),6)
    mesh=bpy.data.meshes.new(names[specimen])
    mesh.from_pydata(pts,[],faces);mesh.update()
    assert not mesh.validate(),mesh.name
    for mat in materials:mesh.materials.append(mat)
    obj=bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(obj)
    obj.location=(1.61*(specimen-1),0,.511)
    for face in mesh.polygons:
        face.material_index=int(tags[face.vertices[0]][0])
        face.use_smooth=face.material_index!=2
    table=mesh.attributes.new('Biotope','FLOAT_COLOR','POINT')
    anchors=mesh.attributes.new('Basal socket','FLOAT2','POINT')
    table=mesh.attributes['Biotope']
    for i,tag in enumerate(tags):
        table.data[i].color=tag
        anchors.data[i].vector=foot[i]
    mesh.calc_loop_triangles()
    buf=[];ix=[];slot={}
    for tri in mesh.loop_triangles:
        for i in tri.vertices:
            tag=tags[i]
            key=(i,tri.polygon_index if tag[0]==2 else -1)
            if key not in slot:
                p=mesh.vertices[i]
                n=p.normal.copy()
                if tag[0]==2:n=n.lerp(mesh.polygons[tri.polygon_index].normal,.723)
                if tag[0] in (0,4):
                    # Bilateral leaves transmit light into the lower canopy.
                    if n.z<0:n=-n
                    n=n.lerp(up,.467)
                assert n.length>.0001 and max(map(abs,p.co))<=1.,p.co
                slot[key]=len(buf)
                buf.append((*axis(p.co),*axis(n.normalized()),*foot[i],*tag))
            ix.append(slot[key])
    print(names[specimen],len(buf),'vertices',len(ix)//3,'triangles')
    assert len(ix)%6==0
    return struct.pack('<II',len(buf),len(ix))+b''.join(struct.pack('<12f',*p) for p in buf)+struct.pack('<%dH'%len(ix),*ix)

all_beds=[model(i) for i in range(3)]
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        v=area.spaces.active
        v.overlay.show_overlays=False
        v.shading.color_type='MATERIAL';v.shading.show_cavity=True
        v.region_3d.view_distance=5.1
        v.region_3d.view_location=(0,0,.593)
        v.region_3d.view_rotation=Euler((1.14,0,.195),'XYZ').to_quaternion()
bpy.ops.wm.save_as_mainfile(filepath=str(repo/'art'/'Argine.blend'),compress=True)
(repo/'public'/'models'/'argine.bin').write_bytes(b'ARG1'+b''.join(all_beds))
