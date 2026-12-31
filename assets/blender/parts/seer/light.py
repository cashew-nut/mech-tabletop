"""Light game copies of the refined Seer and its weapons, baked with the Paladin's baker (../knight/game.py).

    ~/bvenv/bin/python build.py WORK bake OUT NAME [...]      # names: PARTS and ITEMS below

Each GLB is in kit mm with its origin on its kit joint, as scripts/publish-knight.mjs expects. Faces nobody can see from outside the part
(the inside of the torso, sockets under a cap) are dropped before unwrapping, so the texture goes to what shows.
"""
import importlib.util
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import arms
import body as bd
import pose

# loaded by path: "game" is too common a name to import
_s = importlib.util.spec_from_file_location("knight_game", Path(__file__).resolve().parent.parent / "knight" / "game.py")
kg = importlib.util.module_from_spec(_s)
_s.loader.exec_module(kg)
kg.AO = 20                                             # on a cloud CPU; the texture averages the grain

COLS = (bd.COL, bd.ARM)
# name: (roots, origin, triangles, texture px)
PARTS = {
    "pelvis": (["s_pelvis"], "pelvis", 8000, 1024), "torso": (["s_torso"], "spine", 11000, 1024), "helm": (["s_helm"], "head", 3200, 512),
    "crown": (["s_crown"], "head", 3600, 512), "back": (["s_back"], "chest", 5200, 1024), "pauldron": (["s_pauldron"], "shoulder", 5200, 1024),
    "thigh": (["s_thigh"], "hip", 2600, 512), "shin": (["s_shin"], "knee", 2800, 512), "foot": (["s_foot"], "ankle", 2400, 512),
}
# name: (item fitted, bend, roots, origin, triangles, texture px). The relics bring their own bent arm below the elbow.
ITEMS = {
    "arm": ("hand", 0, ["s_arm"], "shoulder", 1800, 512), "forearm": ("hand", 0, ["s_knuckle", "s_forearm"], "elbow", 5000, 1024),
    "hand": ("hand", 0, ["s_hand"], "wrist", 2600, 512), "arc-cannon": ("arc_spear", 0, ["s_arc_spear"], "wrist", 4000, 1024),
    "kinetic-claws": ("kinetic_claws", 0, ["s_kinetic_claws"], "wrist", 4500, 1024),
    "ignis-fatuus": ("ignis_fatuus", 55, ["s_knuckle", "s_forearm", "s_ignis_fatuus"], "elbow", 17000, 2048),
    "lacrimosa": ("lacrimosa", 50, ["s_knuckle", "s_lacrimosa"], "elbow", 16000, 2048),
}


def joint(name):
    if name == "elbow":
        return pose.HINGE
    if name == "wrist":
        bpy.context.view_layer.update()
        return np.array(bpy.data.objects["s_forearm"].matrix_world @ Vector((0, 0, pose.WRIST - pose.ELBOW)))
    return np.array(pose.J[name], float)


def unseen(me, rays=28):
    """Faces from which no ray gets out: the inside of the part."""
    me.calc_loop_triangles()
    t = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons])
    i = np.arange(rays) + 0.5
    ph, th = np.arccos(1 - 2 * i / rays), math.pi * (1 + 5 ** 0.5) * i
    D = [Vector(d) for d in np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)]
    out = []
    for f in me.polygons:
        n, c = f.normal, f.center
        o = c + n * 0.03
        if not any(d.dot(n) > 0.08 and t.ray_cast(o, d)[0] is None for d in D):
            out.append(f.index)
    return out


def cull(hi, tris):
    """A decimated copy of `hi` without its hidden faces: what light_copy() then thins to the budget."""
    import bmesh
    lo = hi.copy()
    lo.data = hi.data.copy()
    hi.users_collection[0].objects.link(lo)
    n = sum(len(f.vertices) - 2 for f in lo.data.polygons)
    w = lo.modifiers.new("w", "WELD")
    w.merge_threshold = 0.004
    m = lo.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = min(1.0, tris * 3.0 / n), True
    me = bpy.data.meshes.new_from_object(lo.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    lo.modifiers.clear()
    lo.data = me
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    gone = [bm.faces[i] for i in unseen(me)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(me)
    bm.free()
    return lo, len(gone)


def bake(k, out):
    if k == "hellfire-missiles":
        arms.fit("hand", "hand", ("hellfire", None))
        roots, at, tris, px = ["s_hellfire"], pose.SHOULDER, 4500, 1024
    elif k in ITEMS:
        item, bend, roots, j, tris, px = ITEMS[k]
        at = None
        if j == "wrist":
            arms.fit("hand", None)
            at = joint("wrist")
        arms.fit(item, None, bend=(bend, 0))
        at = joint(j) if at is None else at
    else:
        roots, j, tris, px = PARTS[k]
        at = joint(j)
    hi = kg.gather(roots, at, cols=COLS)
    fx = kg.flames(roots[-1], at, col=bd.ARM, name="fx_ghostfire") if k in ("ignis-fatuus", "lacrimosa") else None
    for o in list(bpy.data.objects):                   # only the piece itself: the rest of the walker would fill the memory
        if o not in (hi, fx):
            bpy.data.objects.remove(o)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    shell, gone = cull(hi, tris)
    lo = kg.light_copy(shell, tris, px)
    bpy.data.objects.remove(shell)
    r = kg.finish(hi, lo, k, px, out, reach=0.25, extra=[fx] if fx else [], power=2.0 if fx else 1.4)
    return {**r, "hidden": gone, "origin": [round(float(v), 3) for v in at]}
