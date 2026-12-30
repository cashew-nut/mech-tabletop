"""Drive the build inside an open Blender, one visible stage at a time: `run.stage("legs")`. See README.md."""
import importlib
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import connector  # noqa: E402
import lib  # noqa: E402
import paladin_v2 as pal  # noqa: E402

for _m in (lib, connector, pal):
    importlib.reload(_m)

P = {}


def scene():
    """A scene of our own, so whatever the file already holds is left alone. Dark studio, one ground disc."""
    sc = bpy.data.scenes.get("Paladin") or bpy.data.scenes.new("Paladin")
    bpy.context.window.scene = sc
    sc.render.engine = "BLENDER_EEVEE"
    sc.unit_settings.system, sc.unit_settings.scale_length, sc.unit_settings.length_unit = "METRIC", 0.001, "MILLIMETERS"
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Punchy"
    w = bpy.data.worlds.get("Paladin studio")
    if not w:
        w = bpy.data.worlds.new("Paladin studio")
        w.use_nodes = True
        nt = w.node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
        bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", "studio.exr"), check_existing=True)
        nt.links.new(env.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = 0.55
        dark = nt.nodes.new("ShaderNodeBackground")
        dark.inputs[0].default_value, dark.inputs[1].default_value = (0.030, 0.034, 0.045, 1), 1
        lp, mx = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
        nt.links.new(bg.outputs[0], mx.inputs[1])
        nt.links.new(dark.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
    sc.world = w
    c = lib.coll("STAGE")
    if not c.objects:
        import math
        for name, loc, size, power, col in (("Key", (-70, -110, 130), 60, 210000, (1.0, 0.86, 0.68)), ("Rim", (80, 90, 110), 50, 260000, (0.62, 0.74, 1.0)),
                                            ("Fill", (110, -80, 50), 80, 50000, (1.0, 0.9, 0.8))):
            L = bpy.data.lights.new(name, "AREA")
            L.size, L.energy, L.color = size, power, col
            o = bpy.data.objects.new(name, L)
            o.location = loc
            from mathutils import Vector
            o.rotation_euler = (Vector((0, 0, 45)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            c.objects.link(o)
        V, F = lib.revolve([(33, -3), (35, -2.4), (35, -0.6), (34, 0)], 96)
        me = bpy.data.meshes.new("plinth")
        me.from_pydata([tuple(map(float, q)) for q in V], [], F)
        me.materials.append(lib.material("dark"))
        c.objects.link(bpy.data.objects.new("plinth", me))
        cam = bpy.data.objects.new("Camera Paladin", bpy.data.cameras.new("Camera Paladin"))
        cam.data.lens, cam.data.clip_start, cam.data.clip_end = 70, 1, 5000
        c.objects.link(cam)
        sc.camera = cam
    return sc


def rebuild(**kw):
    """Everything again from the scripts (materials too). Only touches our own collection."""
    for m in [m for m in bpy.data.materials if m.name.startswith("PAL ")]:
        bpy.data.materials.remove(m)
    for o in list(lib.coll("PALADIN").all_objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [me for me in bpy.data.meshes if not me.users]:
        bpy.data.meshes.remove(me)
    bpy.data.objects["plinth"].data.materials.clear()
    bpy.data.objects["plinth"].data.materials.append(lib.material("dark"))
    body()
    fit(**kw)


def shot(path, target, dist, yaw, pitch, res=(1400, 1600), lens=70, samples=48):
    from mathutils import Euler, Vector
    import math
    sc = bpy.context.scene
    cam = sc.camera
    r = Euler((math.radians(90 - pitch), 0, math.radians(yaw)))
    cam.rotation_euler = r
    cam.location = Vector(target) + r.to_matrix() @ Vector((0, 0, dist))
    cam.data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *res, 100
    sc.eevee.taa_render_samples = samples
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG" if path.endswith("png") else "JPEG"
    bpy.ops.render.render(write_still=True)


SIDES = ("thigh", "shin", "foot", "pauldron", "arm")
LOADOUT = {"L": "hand", "R": "siege_blade"}          # what is fitted below the elbow or at the wrist, per side


def show(root, on):
    for o in [root, *root.children]:
        o.hide_set(not on)
        o.hide_render = not on


def body(parts=("thigh", "shin", "foot", "pelvis", "torso", "helm", "pauldron", "arm", "cape")):
    for n in parts:
        P[n] = getattr(pal, n)()
        if n in SIDES:
            lib.mirror_of(P[n])
        if n == "cape":
            lib.mirror_of(P[n])
            show(P[n].root, False)
    bpy.app.driver_namespace["P"] = P


def mirror_matrix(m):
    f = Matrix.Diagonal((-1, 1, 1, 1))
    return f @ m


def fit(left="hand", right="siege_blade", shoulders=(None, None), bend=(0, 0), gap=0.0):
    """Build the arms with a loadout. `left`/`right`: hand or siege_blade (wrist, on a forearm), or lance (elbow).
    gap lifts every item off its seat a hair, so clashes() does not count faces that rest on each other."""
    import re
    for o in [o for o in bpy.data.objects if re.match(r"(knuckle|forearm|hand|siege_blade|lance|missile_rack)(_[LR])?(\.|$)", o.name)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for side, item, b in (("L", left, bend[0]), ("R", right, bend[1])):
        made = [pal.knuckle(b)]
        seat = pal.elbow_seat(made[0], gap)
        if item == "lance":
            made.append(pal.lance(seat))
        else:
            fore = pal.forearm(seat)
            made += [fore, getattr(pal, item)(pal.wrist_seat(fore, gap))] if item else [fore]
        for q in made:
            place(q, side)
    for side, item in zip("LR", shoulders):
        if item:
            place(getattr(pal, item)(Matrix.Translation(pal.SHOULDER_SEAT) @ Matrix.Translation((0, 0, gap))), side)


def place(part, side):
    """Rename a freshly built left part for its side; the right side is the same part mirrored about the centre plane."""
    for o in [part.root, *part.root.children]:
        o.name = o.name.replace(part.name, f"{part.name}_{side}", 1)
    if side == "R":
        part.root.matrix_world = mirror_matrix(part.root.matrix_world)


MATES = {("thigh", "pelvis"), ("thigh", "shin"), ("shin", "foot"), ("arm", "pauldron"), ("arm", "knuckle"), ("pauldron", "torso"), ("pelvis", "torso"), ("helm", "torso"),
         ("cape", "pauldron")}      # joints that nest by design; everything else must not touch


def clashes(mates=False, col="PALADIN"):
    """Pairs of parts whose surfaces cross, with the crossing triangle count and a spot. The connectors are included."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    trees = {}
    for root in [o for o in bpy.data.collections[col].all_objects if o.type == "EMPTY" and not o.hide_render]:
        for o in root.children:
            if o.type != "MESH" or o.hide_render:
                continue
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            me.calc_loop_triangles()
            vs = [o.matrix_world @ q.co for q in me.vertices]
            trees.setdefault(root.name, []).append((o.name, vs, BVHTree.FromPolygons(vs, [tuple(t.vertices) for t in me.loop_triangles])))
            e.to_mesh_clear()
    out, names = {}, sorted(trees)

    def base(n):
        return n[:-2] if n[-2:] in ("_L", "_R") else n
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if ((base(a), base(b)) in MATES or (base(b), base(a)) in MATES) != mates:
                continue
            for na, va, ta in trees[a]:
                for nb, _, tb in trees[b]:
                    hit = ta.overlap(tb)
                    if hit:
                        out[f"{na} x {nb}"] = len(hit)
    return out


def closed(col="PALADIN"):
    """Components that are not a closed shell (edges without exactly two faces), before modifiers. Should be empty."""
    import bmesh
    bad = {}
    for me in {o.data for o in bpy.data.collections[col].all_objects if o.type == "MESH"}:
        bm = bmesh.new()
        bm.from_mesh(me)
        n = sum(1 for e in bm.edges if len(e.link_faces) != 2)
        z = sum(1 for f in bm.faces if f.calc_area() < 1e-7)
        bm.free()
        if n or z:
            bad[me.name] = (n, z)
    return bad
