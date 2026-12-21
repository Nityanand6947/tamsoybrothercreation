"""CPU-only check of the published Cockpits.blend and companion game mesh.

Run from the root with blender -b --factory-startup --disable-autoexec
--threads 1 --python-exit-code 1 --python tools/cockpit-readback.py
"""
import bpy
import gzip
import json
import math
import struct
import sys
from pathlib import Path

root=Path(__file__).resolve().parents[1]
staged='--stage' in sys.argv
stage_dir=root/'temp'/'cabin-refit'
src=(stage_dir if staged else root/'art')/'Cockpits.blend'
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
sc=bpy.context.scene
assert sc.camera is not None
assert len([o for o in sc.objects if o.type=='CAMERA'])==6
assert len([o for o in sc.objects if o.type=='LIGHT'])==9
sample=json.loads(bpy.data.texts['cockpit-layout.json'].as_string())
assert len(sample['cars'])==3
for folder,name in [('art',p) for p in ('cockpit.py','cockpit-hands.py','cockpit-trim.py','cockpit-lower.py',
         'cockpit-studio.py','cockpit-layout.py')]+[('src','cockpit-dials.js'),('src','instrument-type.js'),('tools','cockpit-layout.mjs')]:
    source=(root/folder/name).read_text(encoding='utf-8')
    assert bpy.data.texts[name].as_string().strip()==source.strip(),'Rebuild after editing '+name
assert all(i.source!='FILE' for i in bpy.data.images),'Unexpected bitmap dependency'
for index,car in enumerate(('Shakti 6S','Garud R','Baan 82')):
    assert car in sc.collection.children
    for key,angle in (('Driver',64.),('Detail',(36.8,36.,34.)[index])):
        camera=sc.objects[key+' | '+car].data
        assert camera.sensor_fit=='VERTICAL'
        assert abs(math.degrees(camera.angle_y)-angle)<.001
    for part in ('Cabin','Wheel','Glass','Gloves'):
        children=bpy.data.collections[part+' | '+car].objects
        assert any(o.type=='MESH' for o in children),(car,part)
        finishes={int(k) for o in children if o.type=='MESH' for k in o['finish_ids']}
        assert finishes.isdisjoint({1,10,11,12,39,48,49,51,53,57}),('legacy decoration',car,part)
        if part=='Gloves':
            assert all(o.hide_get() for o in children if o.type=='MESH'),('show bare wheel initially',car)
        else:
            assert finishes.isdisjoint({45,46,47,50,52,69}),('glove group',car,part)
        if part=='Cabin':assert 23 not in finishes,('duplicate shift light',car)
    inst=bpy.data.collections['Instruments | '+car]
    expected=sample['cars'][index]
    labels=[o for o in inst.objects if o.type=='FONT']
    assert len(labels)>25 and any(o.type=='MESH' for o in inst.objects)
    assert all(o.parent and math.isfinite(o.scale.x) and o.scale.x>0 for o in labels)
    for k in ('gear','speed','rpm'):
        assert inst['sample_'+('kmh' if k=='speed' else k)]==expected[k]
    for k in ('gear','speed'):
        assert any(o.data.body==str(expected[k]) for o in labels)
    layer=inst.children['Officina | '+car]
    assert len(layer.objects)==len(labels),(car,'instrument glyphs')
    assert all(o.hide_render and o.hide_get() for o in labels),('double text',car)
    for o in layer.objects:
        assert o.type=='CURVE' and o.parent and not o.hide_render and not o.hide_get()
        assert 350<=o['weight']<=850 and o.data.bevel_depth>0
        assert all(0<a<.001 for a in o.scale)
        assert len(o.data.splines)
        for curve in o.data.splines:
            assert curve.type=='BEZIER' and len(curve.bezier_points)>1
            assert all(math.isfinite(pt.co.length) for pt in curve.bezier_points)
    for k in ('gear','speed'):
        text=str(expected[k])
        assert any(o['label']==text for o in layer.objects)
    print(car,len(labels),'editable Officina labels at',expected['speed'],'km/h')
for me in bpy.data.meshes:
    assert len(me.uv_layers)>0
    assert all(v.co.length<4 and math.isfinite(v.co.length) for v in me.vertices)
    assert all(me.materials[x.material_index] is not None for x in me.polygons)
print('Camera',sc.camera.name,'Meshes',len(bpy.data.meshes),'Materials',len(bpy.data.materials))
binary=(stage_dir if staged else root/'public'/'models')/'cockpit.bin'
data=gzip.decompress(binary.read_bytes())
assert data[:4]==b'CKP3'
p=4
for idx in range(3):
    axis=struct.unpack_from('<ffff',data,p)
    p+=16
    assert axis[0]<0 and axis[1]>0 and axis[2]<0 and axis[3]<0
    tris=verts=0
    materials=set()
    aomin=255
    for group in range(4):
        n,count=struct.unpack_from('<II',data,p)
        p+=8
        assert n<65536 and count%3==0
        materials.update(data[p+9:p+n*16:16])
        aomin=min(aomin,min(data[p+14:p+n*16:16]))
        p+=n*16
        indices=struct.unpack_from(f'<{count}H',data,p)
        p+=count*2
        assert max(indices)<n and min(indices)>=0
        tris+=count//3
        verts+=n
    assert tris<110000 and {18,20,21,24,25,26,27,42,43,45}.issubset(materials)
    assert min(materials)==0 and max(materials)<=80
    assert materials.isdisjoint({1,10,11,12,39,48,49,51,53,57})
    assert aomin<175
    print(idx,verts,'vertices',tris,'triangles',len(materials),'finishes','min AO',aomin)
assert p==len(data)
print('Readback complete')
