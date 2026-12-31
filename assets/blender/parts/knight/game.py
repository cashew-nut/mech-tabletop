"""Light game copies of the refined Paladin and its weapons: decimate, unwrap, bake the full-detail look into textures, write GLBs.

    import game; game.bake_part("helm", OUT)          # or game.PARTS keys; runs inside the open file, Cycles bakes on the GPU

Each GLB is in kit mm (print size / 1.5) with its origin on its kit joint, the layout scripts/publish-knight.mjs expects.
The sources are only read: every copy made here lives in the hidden-from-render collection GAME.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix

import arm_v3 as limb
import body_v3 as body
import lib

PS = 1.5
COL = "GAME"
# kit joints, print mm (data/model-kit.json frameTunes covenant/titan x 1.5), left side
J = {"pelvis": (0, 0, 50.5), "spine": (0, 0, 55.5), "chest": (0, 0, 63.5), "head": (0, -5, 74.5), "shoulder": (17, 0, 66.5), "elbow": (22.5, 0, 53.5),
     "wrist": (27.5, -2.5, 40), "hip": (9.5, -1, 48), "knee": (10.5, -2.5, 28.5), "ankle": (11.5, -2.5, 8.5)}
# part: (roots, joint, triangles, texture px)
PARTS = {
    "pelvis": (["v3_pelvis"], "pelvis", 7000, 1024), "torso": (["v3_torso"], "spine", 12000, 1024), "helm": (["v3_helm"], "head", 4500, 1024),
    "back": (["v3_back"], "chest", 5500, 1024), "pauldron": (["v3_pauldron"], "shoulder", 7500, 1024),
    "pauldron_r": (["v3_pauldron_r"], "shoulder_R", 9000, 1024), "thigh": (["v3_thigh"], "hip", 3500, 1024), "shin": (["v3_shin"], "knee", 4200, 1024),
    "foot": (["v3_foot"], "ankle", 2500, 512), "arm": (["v3_arm"], "shoulder", 3000, 512),
}
CHANNELS = ("color", "rough", "metal", "glow", "normal", "ao")


def joint(name):
    p = np.array(J[name.removesuffix("_R")], float)
    return p * [-1, 1, 1] if name.endswith("_R") else p


def _channel(nt, ch, seen):
    """Turn every shader of a copied node tree into an emission of one channel. Mix shaders then blend the channel by itself."""
    for n in list(nt.nodes):
        if n.type == "GROUP" and n.node_tree:
            key = n.node_tree.name
            if key not in seen:
                seen[key] = n.node_tree.copy()
                _channel(seen[key], ch, seen)
            n.node_tree = seen[key]
        elif n.type in ("BSDF_PRINCIPLED", "EMISSION"):
            e = nt.nodes.new("ShaderNodeEmission")
            src, val = None, None
            if n.type == "EMISSION":
                if ch == "glow":
                    src, val = n.inputs["Color"], None
                else:
                    val = {"color": 0.02, "rough": 0.6, "metal": 0.0}[ch]
            elif ch == "glow":
                val = tuple(n.inputs["Emission Color"].default_value)[:3] if n.inputs["Emission Strength"].default_value > 0 else 0.0
            else:
                src = n.inputs[{"color": "Base Color", "rough": "Roughness", "metal": "Metallic"}[ch]]
            if src is not None and src.is_linked:
                nt.links.new(src.links[0].from_socket, e.inputs["Color"])
            else:
                v = src.default_value if src is not None else val
                v = tuple(v)[:3] if hasattr(v, "__len__") else (v, v, v)
                e.inputs["Color"].default_value = (*v, 1)
            for link in list(n.outputs[0].links):
                nt.links.new(e.outputs[0], link.to_socket)


def _swap(mats, ch):
    """Copies of the materials that emit one channel. Returns them with the node groups made on the way."""
    seen, out = {}, []
    for m in mats:
        c = m.copy()
        for link in list(c.node_tree.links):          # no bump, no displacement: colour only
            if link.to_node.type == "OUTPUT_MATERIAL" and link.to_socket.name == "Displacement":
                c.node_tree.links.remove(link)
        _channel(c.node_tree, ch, seen)
        out.append(c)
    return out, list(seen.values())


def gather(roots, at, skip=("magnet", ".fx_"), cols=("BODY_V3", "ARM_V3")):
    """One mesh of everything under the roots, moved so that `at` (print mm) is the origin."""
    c = lib.coll(COL)
    parts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for r in roots:
        root = next(o for k in cols for o in bpy.data.collections[k].objects if o.type == "EMPTY" and o.name == r)
        for o in root.children:
            if o.type != "MESH" or any(s in o.name[len(r):] for s in skip):
                continue
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
            M = o.matrix_world
            me.transform(Matrix.Translation([-float(q) for q in at]) @ M)
            if M.determinant() < 0:
                me.flip_normals()
            q = bpy.data.objects.new("g", me)
            c.objects.link(q)
            parts.append(q)
    with bpy.context.temp_override(active_object=parts[0], object=parts[0], selected_objects=parts, selected_editable_objects=parts):
        bpy.ops.object.join()
    for slot in parts[0].material_slots:             # window reveals: the cutters had no material of their own
        if slot.material is None:
            slot.material = lib.material("dark")
    return parts[0]


def light_copy(hi, tris, px):
    lo = hi.copy()
    lo.data = hi.data.copy()
    lib.coll(COL).objects.link(lo)
    lo.data.materials.clear()
    n = sum(len(f.vertices) - 2 for f in lo.data.polygons)
    w = lo.modifiers.new("w", "WELD")
    w.merge_threshold = 0.004
    m = lo.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = min(1.0, tris / n), True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(lo.evaluated_get(dg))
    lo.modifiers.clear()
    old, lo.data = lo.data, me
    bpy.data.meshes.remove(old)
    for a in list(me.uv_layers):
        me.uv_layers.remove(a)
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    me.uv_layers.new(name="UVMap")
    me.shade_smooth()
    vl = bpy.context.view_layer
    for o in vl.objects.selected:
        o.select_set(False)
    vl.objects.active = lo
    lo.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0, area_weight=0.2, correct_aspect=True)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin_method="FRACTION", margin=2.5 / px, rotate=True, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    return lo


AO = 48                                              # ambient occlusion samples: the slow channel on a CPU


def _bake(hi, lo, ch, px, reach):
    sc = bpy.context.scene
    img = bpy.data.images.new(f"game_{ch}", px, px, alpha=False, float_buffer=False, is_data=ch != "color" and ch != "glow")
    t = bpy.data.materials.new("game_target")
    t.use_nodes = True
    n = t.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = img
    t.node_tree.nodes.active = n
    lo.data.materials.clear()
    lo.data.materials.append(t)
    keep, groups = list(hi.data.materials), []
    if ch in ("color", "rough", "metal", "glow"):
        new, groups = _swap(keep, ch)
        for i, m in enumerate(new):
            hi.data.materials[i] = m
    vl = bpy.context.view_layer
    for o in vl.objects.selected:
        o.select_set(False)
    hi.select_set(True)
    lo.select_set(True)
    vl.objects.active = lo
    sc.cycles.samples = {"ao": AO, "normal": 8}.get(ch, 4)
    bpy.ops.object.bake(type={"normal": "NORMAL", "ao": "AO"}.get(ch, "EMIT"), use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=reach * 2.5,
                        margin=6, margin_type="EXTEND", use_clear=True)
    if groups or ch in ("color", "rough", "metal", "glow"):
        for i, m in enumerate(keep):
            c = hi.data.materials[i]
            hi.data.materials[i] = m
            bpy.data.materials.remove(c)
        for g in groups:
            bpy.data.node_groups.remove(g)
    lo.data.materials.clear()
    bpy.data.materials.remove(t)
    return img


def _px(img):
    a = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def _shrink(img, px):
    if img.size[0] > px:
        img.scale(px, px)
    return img


def finish(hi, lo, name, px, out, reach=0.35, orm_px=512, glow_px=512, normal_px=1024, extra=(), power=1.0):
    """Bake the channels, build the glTF material and write out/<name>.glb. `extra`: more objects for the same file."""
    sc = bpy.context.scene
    engine, sc.render.engine = sc.render.engine, "CYCLES"
    sc.cycles.device = "CPU" if bpy.app.background else "GPU"
    try:
        im = {ch: _bake(hi, lo, ch, px, reach) for ch in CHANNELS}
    finally:
        sc.render.engine = engine
    orm = np.ones((px, px, 4), np.float32)
    orm[..., 0], orm[..., 1], orm[..., 2] = 0.35 + 0.65 * _px(im["ao"])[..., 0], _px(im["rough"])[..., 0], _px(im["metal"])[..., 0]
    oi = bpy.data.images.new("game_orm", px, px, is_data=True)
    oi.pixels.foreach_set(orm.ravel())
    lit = _px(im["glow"])[..., :3].max() > 0.05
    m = bpy.data.materials.new(f"hull_{name}_livery")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(img):
        img.pack()                                   # the colour space was set when it was made: setting it now would wipe the bake
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        return t
    nt.links.new(tex(im["color"]).outputs[0], b.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex(_shrink(oi, orm_px)).outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], b.inputs["Roughness"])
    nt.links.new(sep.outputs[2], b.inputs["Metallic"])
    g = bpy.data.node_groups.get("glTF Material Output")
    if not g:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = nt.nodes.new("ShaderNodeGroup")
    gn.node_tree = g
    nt.links.new(sep.outputs[0], gn.inputs[0])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(_shrink(im["normal"], normal_px)).outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if lit:
        nt.links.new(tex(_shrink(im["glow"], glow_px)).outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = power
    lo.data.materials.append(m)
    lo.name = lo.data.name = name
    for o in bpy.context.view_layer.objects.selected:
        o.select_set(False)
    for o in (lo, *extra):
        o.data.transform(Matrix.Scale(1 / PS, 4))
        o.select_set(True)
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=f, export_format="GLB", use_selection=True, use_active_scene=True, export_yup=True, export_apply=False, export_animations=False,
                              export_image_format="AUTO", export_extras=False)
    return {"file": f, "kb": os.path.getsize(f) // 1024, "tris": len(lo.data.polygons), "from": len(hi.data.polygons), "lit": bool(lit)}


def bake_part(k, out):
    roots, j, tris, px = PARTS[k]
    hi = gather(roots, joint(j))
    lo = light_copy(hi, tris, px)
    return finish(hi, lo, k, px, out)


# weapon: (what arm_v3.fit takes, elbow bend, roots baked together, origin, triangles, texture px). Relics bring their own bent arm, so
# they are held in a pose the straight arm of the game body does not have.
ITEMS = {
    "forearm": ("hand", 0, ["v3_knuckle", "v3_forearm"], "elbow", 4500, 1024),
    "hand": ("hand", 0, ["v3_hand"], "wrist", 2500, 512),
    "lance": ("siege_blade", 0, ["v3_siege_blade"], "wrist", 3500, 1024),
    "evensong": ("evensong", 45, ["v3_knuckle", "v3_forearm", "v3_evensong"], "elbow", 16000, 2048),
    "dies-irae": ("dies_irae", 40, ["v3_knuckle", "v3_dies_irae"], "elbow", 16000, 2048),
}


def flames(root, at, col="ARM_V3", name="fx_fire"):
    """The flame sheets of a relic as one mesh, UVs kept (x: mm along the edge, y: 0 at the edge to 1 at the tips)."""
    r = next(o for o in bpy.data.collections[col].objects if o.type == "EMPTY" and o.name == root)
    parts = []
    for o in r.children:
        if ".fx_" in o.name and o.type == "MESH" and len(o.data.polygons):
            q = o.copy()
            q.data = o.data.copy()
            q.parent = None
            q.matrix_world = Matrix.Identity(4)
            q.data.transform(Matrix.Translation([-float(v) for v in at]) @ o.matrix_world)
            lib.coll(COL).objects.link(q)
            parts.append(q)
    if not parts:
        return None
    if len(parts) > 1:
        with bpy.context.temp_override(active_object=parts[0], object=parts[0], selected_objects=parts, selected_editable_objects=parts):
            bpy.ops.object.join()
    q = parts[0]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    q.data.materials.clear()
    q.data.materials.append(m)
    q.name = q.data.name = name
    return q


def bake_item(k, out):
    item, bend, roots, j, tris, px = ITEMS[k]
    limb.fit(item, bend)
    at = joint(j)
    hi = gather(roots, at)
    lo = light_copy(hi, tris, px)
    fx = flames(roots[-1], at)
    return finish(hi, lo, k, px, out, extra=[fx] if fx else [], power=2.0 if fx else 1.0)


def bake_rack(out):
    seat = body.shoulder_seat(0.0)
    at = seat[0] if isinstance(seat, tuple) else np.array(seat.translation)
    hi = gather(["v3_missile_rack"], at)
    return {**finish(hi, light_copy(hi, 7000, 1024), "missile-rack", 1024, out), "seat": [round(float(v), 3) for v in at]}
