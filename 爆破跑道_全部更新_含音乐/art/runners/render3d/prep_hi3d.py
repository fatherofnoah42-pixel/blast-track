#!/usr/bin/env python3
"""Make a Hi3D (or other AI-generated) FBX small enough for Mixamo's auto-rigger.

    python art/runners/render3d/prep_hi3d.py --in Hi3D_export.fbx --out jogger_for_mixamo.fbx [--faces 30000] [--height 1.75]

Hi3D exports are very dense (about 2 million faces) and carry four 8K PBR textures, so Mixamo rejects the upload.
This: applies the export's parent transform (so the character stands up), scales it to --height metres with the feet
on the ground, decimates to --faces (UVs kept), keeps only the base-colour texture at 2048 px (the game's cel shading
doesn't use the normal / roughness maps), and writes a single-mesh binary FBX with the texture embedded.
Also writes <out>_front.png / _side.png previews so you can check the pose (A-pose, facing the camera) before uploading.
Needs Python 3.11 with `pip install bpy`.
"""
import argparse, os, sys
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument('--in', dest='src', required=True); ap.add_argument('--out', required=True)
ap.add_argument('--faces', type=int, default=30000); ap.add_argument('--height', type=float, default=1.75)
ap.add_argument('--tex', type=int, default=2048)
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=a.src)
sc = bpy.context.scene
meshes = [o for o in sc.objects if o.type == 'MESH']
if not meshes: sys.exit('no mesh in ' + a.src)
for o in sc.objects: o.select_set(o in meshes)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if len(meshes) > 1: bpy.ops.object.join()
me = bpy.context.view_layer.objects.active; me.name = me.data.name = 'character'
for o in list(sc.objects):
    if o is not me: bpy.data.objects.remove(o)

# base-colour image of each material
keep = set()
for mat in me.data.materials:
    if not (mat and mat.use_nodes): continue
    nt = mat.node_tree
    for n in nt.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            l = n.inputs['Base Color'].links
            if l and l[0].from_node.type == 'TEX_IMAGE': keep.add(l[0].from_node.image)
            for s in ('Metallic', 'Roughness', 'Normal', 'Alpha'):
                if s in n.inputs:
                    for lk in list(n.inputs[s].links): nt.links.remove(lk)
    for n in list(nt.nodes):
        if n.type == 'TEX_IMAGE' and n.image not in keep: nt.nodes.remove(n)
for im in list(bpy.data.images):
    if im not in keep: bpy.data.images.remove(im)
for im in keep:
    if max(im.size) > a.tex: im.scale(a.tex, a.tex)
    im.pack()

# height, feet on the ground, centred
d = me.dimensions
up = max(range(3), key=lambda i: d[i])
if up != 2: print(f'warning: tallest axis is {"XYZ"[up]}, not Z; the export may be lying down')
k = a.height / d.z
me.scale = (k, k, k); bpy.ops.object.transform_apply(scale=True)
bb = [me.matrix_world @ Vector(c) for c in me.bound_box]
lo = Vector([min(v[i] for v in bb) for i in range(3)]); hi = Vector([max(v[i] for v in bb) for i in range(3)])
me.location -= Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)); bpy.ops.object.transform_apply(location=True)

n0 = len(me.data.polygons)
if n0 > a.faces:
    dec = me.modifiers.new('dec', 'DECIMATE'); dec.ratio = a.faces / n0; dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='dec')
print(f'faces {n0} -> {len(me.data.polygons)}, height {me.dimensions.z:.2f} m, textures {[tuple(i.size) for i in keep]}')

bpy.ops.export_scene.fbx(filepath=a.out, object_types={'MESH'}, path_mode='COPY', embed_textures=True,
                         apply_unit_scale=True, add_leaf_bones=False, mesh_smooth_type='FACE')

# previews
sc.render.engine = 'CYCLES'; sc.cycles.samples = 8; sc.cycles.device = 'CPU'
sc.render.resolution_x, sc.render.resolution_y = 300, 420
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background']; bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 1.2
sc.view_settings.view_transform = 'Standard'
cd = bpy.data.cameras.new('c'); cd.type = 'ORTHO'; cd.ortho_scale = a.height * 1.2
cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
base = os.path.splitext(a.out)[0]
for name, pos in (('front', (0, -6, a.height / 2)), ('side', (6, 0, a.height / 2))):
    cam.location = pos; cam.rotation_euler = (Vector((0, 0, a.height / 2)) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'{base}_{name}.png'; bpy.ops.render.render(write_still=True)
print('wrote', a.out, os.path.getsize(a.out) // 1024, 'KB')
