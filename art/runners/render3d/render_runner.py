#!/usr/bin/env python3
"""Render a rigged, animated runner (Mixamo FBX or GLB) into a game sprite atlas, headless with Blender's bpy.

    python render_runner.py --in jogger_running.fbx --kind jogger --out art/runners3d
    python render_runner.py --in Xbot.glb --action run --kind test --out /tmp/out --frames 16

Needs Python 3.11 with `pip install bpy pillow numpy` (bpy is Blender as a Python module; no GPU needed).

What it does, in order:
  1. imports the file, picks the running action (name contains --action, else the longest one), and scales the
     character to a standard height with its feet on the ground;
  2. camera: orthographic, side view with the runner facing screen-right, turned a little toward the viewer and
     looking slightly down, like the hand-painted runners;
  3. look: flat cel shading (texture colour + one hard light band + soft fill) and a black ink outline
     (inverted hull), to sit next to the painted art;
  4. renders --frames evenly spaced frames over one run cycle (a true cycle, not a ping-pong), on a transparent
     background, and records per frame where the chest is, so the game can pin the race bib to it;
  5. writes <kind>.png (frames left to right) and <kind>.json (cell size, feet pivot, chest point per frame,
     character height in pixels) for the game's runner atlas.
"""
import argparse, json, math, sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

ap = argparse.ArgumentParser()
ap.add_argument('--in', dest='src', required=True)
ap.add_argument('--kind', default='jogger')
ap.add_argument('--out', default='.')
ap.add_argument('--action', default='run')
ap.add_argument('--frames', type=int, default=16)
ap.add_argument('--size', type=int, default=256, help='cell size in pixels')
ap.add_argument('--yaw', type=float, default=28, help='degrees the camera swings toward the runner\'s face')
ap.add_argument('--pitch', type=float, default=14, help='degrees the camera looks down')
ap.add_argument('--outline', type=float, default=0.0, help='3D ink outline (inverted hull) thickness, fraction of character height; 0 = none. Off by default: the hull leaves black creases inside the body that turn to mud at game size; soften_ink.py adds a thin coloured outline afterwards instead')
ap.add_argument('--sun', type=float, default=3.6, help='key light strength; lower it when pale textures (straw, white cloth) burn out')
ap.add_argument('--emit', type=float, default=0.8, help='flat fill strength (keeps shadow sides coloured)')
ap.add_argument('--rim', type=float, default=0.0, help='back light from behind and above; gives a dark character (a black cat) a readable edge')
ap.add_argument('--sat', type=float, default=1.3, help='saturation boost to sit next to the bold painted art')
ap.add_argument('--contrast', type=float, default=1.08)
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--hide', default='', help='comma-separated; meshes whose name contains one of these are not rendered (a speech bubble, a prop)')
ap.add_argument('--f0', type=float, default=None, help='first frame of the cycle, when the clip repeats itself inside its range')
ap.add_argument('--f1', type=float, default=None, help='frame where the cycle starts over (not drawn): the cycle is f0 up to f1')
ap.add_argument('--anim', default=None, help='take the animation from this other FBX (same skeleton, e.g. two Mixamo characters) '
                'instead of the one in --in')
ap.add_argument('--stride', type=float, default=1.0, help='scale the whole motion (every joint swing, the hips travel) around '
                'its average pose: 0.5 turns a big leaping run into a short jog. The game steps the frames by ground covered, '
                'so a slow runner with a long stride plays in slow motion; a smaller stride lets the cycle run near its own speed')
ap.add_argument('--dirs', default='E', help='comma list of screen directions to render, one atlas row each: E, NE, N, SE, S '
                '(the game mirrors them for W, NW, SW). Default E only (the classic side view)')
args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)

HEIGHT = 1.8
out = Path(args.out); out.mkdir(parents=True, exist_ok=True)

# ---------- 1. import ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
src = Path(args.src)
if src.suffix.lower() == '.fbx':
    bpy.ops.import_scene.fbx(filepath=str(src), automatic_bone_orientation=False)
else:
    bpy.ops.import_scene.gltf(filepath=str(src))
scene = bpy.context.scene
arm = next((o for o in scene.objects if o.type == 'ARMATURE'), None)
meshes = [o for o in scene.objects if o.type == 'MESH']
# keep only meshes driven by the armature; props, probes or stray helper meshes in the file are hidden
skinned = [o for o in meshes if o.parent == arm or any(md.type == 'ARMATURE' for md in o.modifiers)] if arm else []
for o in meshes:
    if o not in skinned: o.hide_render = True; o.hide_set(True)
meshes = skinned
_hide = [h.strip().lower() for h in args.hide.split(',') if h.strip()]
for o in list(meshes):
    if any(h in o.name.lower() for h in _hide): o.hide_render = True; o.hide_set(True); meshes.remove(o)
if not arm or not meshes: sys.exit('need an armature and at least one mesh')
def action_fcurves(act):
    if getattr(act, 'fcurves', None) is not None: return list(act.fcurves)
    out = []   # Blender 4.4+: layered actions
    for L in getattr(act, 'layers', []):
        for st in L.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out


if args.anim:   # borrow the clip: import the other file, keep its actions, drop its objects
    before = set(bpy.data.actions); keep = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(Path(args.anim)), automatic_bone_orientation=False)
    src_arm = next(o for o in scene.objects if o.type == 'ARMATURE' and o not in keep)
    def hips_h(a):
        b = next((b for b in a.data.bones if b.name.lower().endswith('hips')), a.data.bones[0]); return max(1e-6, b.head_local.length)
    loc_k = hips_h(arm) / hips_h(src_arm)   # bone location keys are in armature units: rescale to this skeleton's size
    for o in list(scene.objects):
        if o not in keep: bpy.data.objects.remove(o, do_unlink=True)
    for a_ in list(before): bpy.data.actions.remove(a_)
    for a_ in bpy.data.actions:
        for fc in action_fcurves(a_):
            if fc.data_path.endswith('.location'):
                for kp in fc.keyframe_points: kp.co.y *= loc_k; kp.handle_left.y *= loc_k; kp.handle_right.y *= loc_k
                fc.update()
    print(f'animation taken from {Path(args.anim).name} (hips travel x{loc_k:.3g} for this skeleton)')
actions = list(bpy.data.actions)
if not actions: sys.exit('no animation in the file')
pick = [a for a in actions if args.action.lower() in a.name.lower()] or sorted(actions, key=lambda a: a.frame_range[1] - a.frame_range[0])[-1:]
act = pick[0]
arm.animation_data_create(); arm.animation_data.action = act
if hasattr(arm.animation_data, 'action_slot') and getattr(act, 'slots', None):
    try: arm.animation_data.action_slot = act.slots[0]
    except Exception: pass
f0, f1 = act.frame_range
if args.f0 is not None: f0 = args.f0
if args.f1 is not None: f1 = args.f1
print(f'action "{act.name}" frames {f0:.0f}-{f1:.0f} ({len(actions)} actions in file)')



if abs(args.stride - 1) > 1e-6:
    # every channel moves toward its own average over the clip by the same factor: rotations by slerp toward the mean
    # rotation, locations (the hips travel included, so the root motion shrinks with the stride) linearly
    from collections import defaultdict
    from mathutils import Quaternion, Euler
    chans = defaultdict(dict)
    for fc in action_fcurves(act):
        owner, _, prop = fc.data_path.rpartition('.'); chans[(owner, prop)][fc.array_index] = fc   # owner '' = the object itself
    def keyed(fcs): return sorted({kp.co.x for fc in fcs.values() for kp in fc.keyframe_points})
    def write(fcs, frames, vals):
        for i, fc in fcs.items():
            m = {f: v[i] for f, v in zip(frames, vals)}
            for kp in fc.keyframe_points:
                y = m.get(kp.co.x)
                if y is None: continue
                d = y - kp.co.y; kp.co.y = y; kp.handle_left.y += d; kp.handle_right.y += d
            fc.update()
    K = args.stride
    def qscale(mean, q, k):   # rotate from the mean pose by k times the angle to q (k > 1 exaggerates; slerp only does 0..1)
        d = mean.rotation_difference(q); axis, ang = d.to_axis_angle()
        if ang > math.pi: ang -= 2 * math.pi
        return mean @ Quaternion(axis, ang * k)
    for (owner, prop), fcs in chans.items():
        frames = keyed(fcs)
        if prop == 'rotation_quaternion' and len(fcs) == 4:
            qs = [Quaternion([fcs[i].evaluate(f) for i in range(4)]) for f in frames]
            for j in range(1, len(qs)):
                if qs[j].dot(qs[j - 1]) < 0: qs[j].negate()
            acc = Vector((0, 0, 0, 0))
            for q in qs: acc += Vector(q)
            mean = Quaternion(acc).normalized()
            write(fcs, frames, [qscale(mean, q, K) for q in qs])
        elif prop == 'rotation_euler' and len(fcs) == 3:
            qs = [Euler([fcs[i].evaluate(f) for i in range(3)]).to_quaternion() for f in frames]
            acc = Vector((0, 0, 0, 0))
            for q in qs: acc += Vector(q) * (1 if q.dot(qs[0]) >= 0 else -1)
            mean = Quaternion(acc).normalized(); prev = Euler([fcs[i].evaluate(frames[0]) for i in range(3)]); eul = []
            for q in qs:
                e = qscale(mean, q, K).to_euler('XYZ', prev); eul.append(e); prev = e
            write(fcs, frames, eul)
        elif prop == 'location':
            for i, fc in fcs.items():
                vals = [fc.evaluate(f) for f in frames]; mu = sum(vals) / len(vals)
                write({i: fc}, frames, [[mu + (v - mu) * K] * 3 for v in vals])
    bpy.context.view_layer.update()
    print(f'motion scaled to {K:.2f} of the original (--stride)')


def world_bbox():
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for m in meshes:
        ev = m.evaluated_get(dg); me = ev.to_mesh()
        for v in me.vertices:
            p = ev.matrix_world @ v.co
            lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
        ev.to_mesh_clear()
    return lo, hi


# normalise: standard height, feet on the ground, centred (measured over the whole cycle)
lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for i in range(8):
    scene.frame_set(int(f0 + (f1 - f0) * i / 8))
    a, b = world_bbox(); lo = Vector(map(min, lo, a)); hi = Vector(map(max, hi, b))
k = HEIGHT / max(1e-6, hi.z - lo.z)
root = bpy.data.objects.new('root', None); scene.collection.objects.link(root)
for o in scene.objects:
    if o.parent is None and o is not root: o.parent = root
root.scale = (k, k, k)
root.location = (-(lo.x + hi.x) / 2 * k, -(lo.y + hi.y) / 2 * k, -lo.z * k)
bpy.context.view_layer.update()

# root motion: if the hips travel forward over the cycle (clip exported without "In Place"), cancel the straight-line
# drift frame by frame, keeping the bob and sway; also centre on the hips rather than the bounding box
hips = next((b for b in arm.pose.bones if b.name.lower().endswith('hips')), None) or arm.pose.bones[0]
def hips_xy(t):
    scene.frame_set(int(t), subframe=t - int(t)); w = arm.matrix_world @ hips.head; return Vector((w.x, w.y))
h0, h1 = hips_xy(f0), hips_xy(f1)
drift = h1 - h0
base_loc = root.location.copy()
def place(t):
    frac = (t - f0) / max(1e-6, f1 - f0)
    off = -(h0 + drift * frac)
    root.location = (base_loc.x + off.x, base_loc.y + off.y, base_loc.z)
    bpy.context.view_layer.update()
print(f'hips drift over the cycle: {drift.length:.2f} m' + (' (root motion removed)' if drift.length > 0.02 else ''))

# ground speed from the feet: with the drift removed, the foot that is on the ground sweeps backward at the speed the
# runner covers ground. That (not the hips drift: part of every stride is spent in the air) is what the game must step the
# frames by, or the feet slide. Toe joints, each judged against its own lowest point, so a raised heel still counts.
_bn = lambda b: b.name.lower().replace('mixamorig:', '')
feet = [b for b in arm.pose.bones if 'toe' in _bn(b) and 'end' not in _bn(b)] or \
       [b for b in arm.pose.bones if 'foot' in _bn(b)]   # Mixamo LeftToeBase, or Toe.L / foot_l on other rigs
foot_cycle = None
if feet:   # in-place clips too: the planted foot still sweeps backward; characters face -Y (see "facing" below)
    N = 96; d_hat = drift.normalized() if drift.length > 0.02 else Vector((0, -1, 0)); pos = []
    for j in range(N + 1):
        t = f0 + (f1 - f0) * j / N; scene.frame_set(int(t), subframe=t - int(t)); place(t)
        pos.append([(arm.matrix_world @ b.head) for b in feet])
    moved = 0.0; span = 0
    for b in range(len(feet)):
        zmin = min(row[b].z for row in pos)
        for j in range(N):
            a0, a1 = pos[j][b], pos[j + 1][b]
            if max(a0.z, a1.z) < zmin + 0.015 * HEIGHT:
                moved += -(Vector((a1.x - a0.x, a1.y - a0.y)).dot(d_hat)); span += 1
    if span:
        foot_cycle = moved / span * N
        print(f'planted foot sweeps {foot_cycle:.2f} m per cycle, hips travel {drift.length:.2f} m '
              f'(the game steps frames by the foot: cycle {foot_cycle / HEIGHT:.3f} body heights)')

# facing: the direction the hips move toward over a step is unreliable for in-place clips, so use the rest pose:
# glTF / Mixamo characters face -Y in Blender. The camera's right vector must point the same way.
face = Vector((0, -1, 0))

# ---------- 2. camera ----------
cam_data = bpy.data.cameras.new('cam'); cam_data.type = 'ORTHO'
cam = bpy.data.objects.new('cam', cam_data); scene.collection.objects.link(cam); scene.camera = cam
pitch, D = math.radians(args.pitch), 10
side = Vector((-1, 0, 0))                     # looking from -X: screen-right is -Y, the way the runner faces
target = Vector((0, 0, HEIGHT * 0.5))
# screen direction -> how far the runner is turned away from the viewer (degrees; 0 = pure side view facing right).
# The side view keeps its classic --yaw turn toward the viewer; the turn fades out toward straight up / down.
DIR_A = {'E': 0, 'NE': 45, 'N': 90, 'SE': -45, 'S': -90}
DIRS = [d.strip().upper() for d in args.dirs.split(',') if d.strip()]
if any(d not in DIR_A for d in DIRS): sys.exit('--dirs takes E, NE, N, SE, S')
def turn(d): a = DIR_A[d]; return a - args.yaw * math.cos(math.radians(a)) ** 2
def set_view(d):
    # orbit the camera (and the lights with it, so the light keeps coming from the same side of the screen)
    yaw = math.radians(-turn(d))
    dirv = (side * math.cos(yaw) + face * math.sin(yaw)).normalized()
    cam.location = target + dirv * D * math.cos(pitch) + Vector((0, 0, D * math.sin(pitch)))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    rz = yaw - math.radians(args.yaw)
    for ob, v in LIGHTS: ob.rotation_euler = (Matrix.Rotation(rz, 3, 'Z') @ v * -1).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    return math.sin(yaw) > 0.2   # the viewer sees the runner's chest (so the race bib shows)
LIGHTS = []
cam_data.ortho_scale = HEIGHT * 1.45
scene.render.resolution_x = scene.render.resolution_y = args.size
scene.render.film_transparent = True

# ---------- 3. look: cel shading + ink outline ----------
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'; scene.cycles.samples = args.samples
try: scene.cycles.use_denoising = True
except Exception: pass
scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'
scene.world = bpy.data.worlds.new('w'); scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[1].default_value = 0.0
sun_d = bpy.data.lights.new('sun', 'SUN'); sun_d.energy = args.sun; sun_d.angle = math.radians(2)
sun = bpy.data.objects.new('sun', sun_d); scene.collection.objects.link(sun)
sun.rotation_euler = (Vector((0.35, -0.55, 1.0)) * -1).to_track_quat('-Z', 'Y').to_euler()   # from front-left, above
LIGHTS.append((sun, Vector((0.35, -0.55, 1.0))))
if args.rim > 0:   # from behind the runner, opposite the camera, so it only lights the far edges
    rim_d = bpy.data.lights.new('rim', 'SUN'); rim_d.energy = args.rim; rim_d.angle = math.radians(2)
    rim = bpy.data.objects.new('rim', rim_d); scene.collection.objects.link(rim)
    rim.rotation_euler = (Vector((0.9, 0.35, 0.6)) * -1).to_track_quat('-Z', 'Y').to_euler()
    LIGHTS.append((rim, Vector((0.9, 0.35, 0.6))))


def base_color_source(mat, nt):
    """The node socket (or colour) that fed the original Base Color, so the texture survives."""
    for n in mat.node_tree.nodes if mat and mat.use_nodes else []:
        if n.type == 'BSDF_PRINCIPLED':
            inp = n.inputs['Base Color']
            if inp.is_linked: return inp.links[0].from_socket
            return tuple(inp.default_value)
    return (0.8, 0.8, 0.8, 1.0)


def cel(mat):
    src = base_color_source(mat, None)
    nt = mat.node_tree; nodes = nt.nodes
    for n in list(nodes):
        if n.type in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'): nodes.remove(n)
    outn = nodes.new('ShaderNodeOutputMaterial')
    toon = nodes.new('ShaderNodeBsdfToon'); toon.inputs['Size'].default_value = 0.85; toon.inputs['Smooth'].default_value = 0.05
    emit = nodes.new('ShaderNodeEmission'); emit.inputs['Strength'].default_value = args.emit   # flat fill so shadow sides keep their colour
    add = nodes.new('ShaderNodeAddShader')
    if isinstance(src, tuple):
        toon.inputs['Color'].default_value = src; emit.inputs['Color'].default_value = src
    else:
        nt.links.new(src, toon.inputs['Color']); nt.links.new(src, emit.inputs['Color'])
    nt.links.new(toon.outputs[0], add.inputs[0]); nt.links.new(emit.outputs[0], add.inputs[1]); nt.links.new(add.outputs[0], outn.inputs['Surface'])


ink = bpy.data.materials.new('ink'); ink.use_nodes = True
nt = ink.node_tree; nt.nodes.clear()
o_ = nt.nodes.new('ShaderNodeOutputMaterial'); mix = nt.nodes.new('ShaderNodeMixShader'); geo = nt.nodes.new('ShaderNodeNewGeometry')
tr = nt.nodes.new('ShaderNodeBsdfTransparent'); em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.012, 0.008, 0.006, 1); em.inputs['Strength'].default_value = 1
# inverted hull: the shell's normals point inward, so its near side is back-facing (let it through) and only its far side,
# peeking out around the silhouette, is front-facing (draw it as ink)
nt.links.new(geo.outputs['Backfacing'], mix.inputs[0]); nt.links.new(em.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], o_.inputs['Surface'])

done = set()   # across all meshes: a material shared by two meshes (hat brim and crown) must be converted once, or the
               # second pass finds no Principled node and falls back to plain grey
for m in meshes:
    if not m.data.materials: m.data.materials.append(bpy.data.materials.new('base'))
    for mat in m.data.materials:
        if mat and mat.name not in done:
            if not mat.use_nodes: mat.use_nodes = True
            cel(mat); done.add(mat.name)
    if args.outline <= 0: continue
    n = len(m.data.materials)
    for _ in range(n): m.data.materials.append(ink)
    sol = m.modifiers.new('ink', 'SOLIDIFY')
    ws = max(1e-9, m.matrix_world.to_scale().x)   # FBX from Mixamo comes in at 1/100 scale; convert the world thickness to mesh units
    sol.thickness = args.outline * HEIGHT / ws
    sol.offset = 1.0; sol.use_flip_normals = True; sol.use_rim = False; sol.material_offset = n

# ---------- 4. render the cycle ----------
chest_bone = next((b for b in arm.pose.bones if b.name.lower().endswith(('spine2', 'chest', 'upperchest'))), None) \
    or next((b for b in arm.pose.bones if 'spine' in b.name.lower()), None)
tmp = out / f'.{args.kind}_frames'
tmp.mkdir(exist_ok=True)
N = args.frames
rows, dir_meta = [], []
for d in DIRS:
    bib = set_view(d); frames, chest = [], []
    for i in range(N):
        t = f0 + (f1 - f0) * i / N
        place(t); scene.frame_set(int(t), subframe=t - int(t))
        p = tmp / f'{d}_{i:02d}.png'; scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        frames.append(p)
        if chest_bone:
            w = arm.matrix_world @ chest_bone.head
            c = world_to_camera_view(scene, cam, w); chest.append([round(c.x * args.size, 1), round((1 - c.y) * args.size, 1)])
        print(f'{d} frame {i + 1}/{N}', flush=True)
    rows.append(frames)
    # fwd: how far "forward" points across the screen, relative to the classic side view (moves the bib to the chest front)
    dir_meta.append({'dir': d, 'a': DIR_A[d], 'bib': bib, 'fwd': round(math.cos(math.radians(turn(d))) / math.cos(math.radians(args.yaw)), 3), 'chest': chest})

set_view(DIRS[0]); place(f0); feet = world_to_camera_view(scene, cam, Vector((0, 0, 0)))
pivot = [round(feet.x * args.size, 1), round((1 - feet.y) * args.size, 1)]

# ---------- 5. atlas ----------
from PIL import Image, ImageEnhance


def punch(im):   # bolder colour, like the painted runners; alpha untouched
    a = im.getchannel('A'); rgb = ImageEnhance.Contrast(ImageEnhance.Color(im.convert('RGB')).enhance(args.sat)).enhance(args.contrast)
    rgb.putalpha(a); return rgb


sheet = Image.new('RGBA', (args.size * N, args.size * len(rows)), (0, 0, 0, 0))
top = args.size
for r, frames in enumerate(rows):
    for i, p in enumerate(frames):
        im = punch(Image.open(p).convert('RGBA'))
        sheet.paste(im, (i * args.size, r * args.size))
        bb = im.getbbox()
        if bb and r == 0: top = min(top, bb[1])   # height from the first (side) row, so the game scale stays put
sheet.save(out / f'{args.kind}.png', optimize=True)
meta = {'kind': args.kind, 'cw': args.size, 'ch': args.size, 'frames': N, 'pivot': pivot, 'chest': dir_meta[0]['chest'],
        'hpx': round(pivot[1] - top, 1), 'source': src.name, 'action': act.name}
if DIRS != ['E']: meta['dirs'] = dir_meta   # rows are these directions, top to bottom
if foot_cycle and foot_cycle > 0.05 * HEIGHT: meta['cycle'] = round(foot_cycle / HEIGHT, 3)
elif drift.length > 0.02: meta['cycle'] = round(drift.length / HEIGHT, 3)   # ground covered per cycle, in body heights: the game steps frames by this so feet don't slide
(out / f'{args.kind}.json').write_text(json.dumps(meta, indent=1))
for frames in rows:
    for p in frames: p.unlink()
tmp.rmdir()
print('wrote', out / f'{args.kind}.png', 'and .json; character height', meta['hpx'], 'px; feet at', pivot)
