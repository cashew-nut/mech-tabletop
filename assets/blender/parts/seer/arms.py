"""What the Seer carries: the clawed hand, the arc spear, the kinetic claws and the Hellfire launcher, all on the shared L plug.

Seat frame of a wrist item: +Z out along the arm, -Y front, -X outboard on the left arm. Right side items are the left ones mirrored.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix

import body as bd
import connector as cn
import lib
import pose
from body import ARM, MATS
from lib import Part, box, coll, join, loft, move, revolve, tube


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------- the hand: long clawed fingers
def finger(p, name, root, out, curl, bones, r, turn=(0, 1, 0)):
    """A clawed finger: `bones` lengths, bent `curl` degrees more at each knuckle about `turn`, gold knuckles, a long talon."""
    q, d, ax = np.asarray(root, float), unit(out), unit(turn)
    pts = [q]
    ca = [curl] * (len(bones) + 1) if np.isscalar(curl) else curl
    for i, ln in enumerate(bones):
        d = rot(ax, ca[i]) @ d
        e = q + d * ln
        w = r * (1 - 0.14 * i)
        if i < len(bones) - 1:
            n = unit(np.cross(d, ax))
            prof = [(0.75, 0.0), (1.0, 0.18), (0.78, 0.55), (0.92, 0.9), (0.7, 1.0)]
            p.add(f"{name}_bone{i}", *loft([ring4(q + d * ln * t, ax, n, w * k, w * k * 1.1) for k, t in prof]), "bronze" if i else "ivory", bevel=0.05, smooth=30)
        else:                                       # the talon, bowed inward
            u = np.linspace(0, 1, 9)
            bow = unit(rot(ax, 90) @ d)
            path = [q + d * ln * t + bow * ln * 0.22 * t ** 2 for t in u]
            p.add(f"{name}_talon", *tube(path, w * 0.95, 6, taper=np.interp(u, [0, 0.12, 0.5, 1], [0.8, 1.05, 0.62, 0.05])), "agold", bevel=0, smooth=50)
        V, F = revolve([(w * 0.7, -w * 1.15), (w * 1.12, -w * 0.8), (w * 1.12, w * 0.8), (w * 0.7, w * 1.15)], 14)
        A = np.stack([unit(np.cross(ax, d)), d, ax])
        p.add(f"{name}_knuckle{i}", V @ A + q, F, "agold", bevel=0)
        q = e
        pts.append(q)
    return pts


def rot(ax, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, tuple(ax)))


def ring4(c, a, b, w, h, n=8):
    t = (np.arange(n) + 0.5) / n * 2 * math.pi
    return c + np.cos(t)[:, None] * np.asarray(a) * w + np.sin(t)[:, None] * np.asarray(b) * h


def palm(p, z=1.0):
    """The back of the hand: a coffin-shaped ivory plate with a gold spine over a dark palm."""
    f = [ngon8(1.55, 1.5, z), ngon8(1.35, 1.95, z + 1.5), ngon8(1.15, 2.05, z + 3.4), ngon8(0.95, 1.9, z + 4.1)]
    p.add("palm", *loft(f), "frame", bevel=0.1, smooth=25)
    b = [np.array([[-1.35 - k, y, h] for y, k in ((-w, 0), (-w * 0.5, 0.55), (w * 0.5, 0.55), (w, 0))] + [[-0.9, w, h], [-0.9, -w, h]])
         for w, h in ((1.3, z + 0.1), (1.95, z + 1.3), (2.0, z + 3.0), (1.5, z + 4.3))]
    p.add("back", *loft(b), "ivory", bevel=0.12, smooth=25)
    p.add("back_spine", *tube([(-1.95, 0, z + 0.1), (-1.98, 0, z + 3.0), (-1.85, 0, z + 4.4)], 0.2, 6), "agold", bevel=0)
    for s in (1, -1):
        p.add(f"back_rim{s:+d}", *tube([(-1.38, s * 1.32, z + 0.1), (-1.40, s * 1.97, z + 1.3), (-1.40, s * 2.02, z + 3.0), (-1.45, s * 1.5, z + 4.35)], 0.17, 6), "agold", bevel=0)


def ngon8(a, b, z):
    t = (np.arange(8) + 0.5) / 8 * 2 * math.pi
    return np.stack([a * np.sin(t), -b * np.cos(t), np.full(8, float(z))], 1)


def hand(seat):
    p = Part("s_hand", ARM, seat)
    cn.plug(p, "L", neck=1.0, mats=MATS)
    palm(p, 0.9)
    for i, (y, ln, c) in enumerate(((-1.55, 0.92, 9), (-0.52, 1.06, 6), (0.52, 1.02, 8), (1.5, 0.86, 13))):
        fan = rot((1, 0, 0), -y * 5) @ np.array([-0.10, 0, 1.0])
        finger(p, f"f{i}", (-0.6, y, 4.9), fan, [2, c + 8, c + 12, c + 10], [2.5 * ln, 2.1 * ln, 3.4 * ln], 0.46)
    finger(p, "thumb", (0.3, -1.75, 2.6), (0.35, -0.75, 0.75), [0, 16, 18], [1.9, 2.9], 0.5, turn=(0.5, 0.55, 0.3))
    return p


# ---------------------------------------------------------------- the sculpt's own lance
def arc_spear(seat):
    """The Seraphim's spear from its crossguard down, straight on from the wrist."""
    p = Part("s_arc_spear", ARM, seat)
    cn.plug(p, "L", neck=1.0, mats=MATS)
    s = pose.SPEAR
    M = seat @ Matrix.Translation((0, 0, 2.2)) @ lib.seat_frame(s["root"], s["dir"], back=(0.3, 1, 0)).inverted()
    bd.sculpt(p, "sculpt", "spear", M)
    p.add("ferrule", *revolve([(2.0, 0.9), (1.75, 1.6), (1.55, 2.6), (1.72, 3.1), (1.72, 3.5), (1.3, 3.9)], 8), "bronze", bevel=0.06, smooth=20)
    p.add("ferrule_gold", *join(cn.ring(1.3, 1.95, 2.55, 3.0), cn.ring(1.2, 1.88, 3.35, 3.6)), "agold", bevel=0)
    return p


def make(item, seat):
    import legends
    f = globals().get(item) or getattr(legends, item)
    return f(seat)


def fit(left="hand", right="hand", shoulders=(None, None), bend=(0, 0), gap=0.0):
    """Both arms and shoulders with a loadout. The right side is the left one mirrored."""
    import legends
    for o in list(coll(ARM).objects):
        bpy.data.objects.remove(o, do_unlink=True)
    flip = Matrix.Diagonal((-1, 1, 1, 1))
    for side, item, b in (("R", right, bend[1]), ("L", left, bend[0])):
        made = [bd.arm(), bd.knuckle(b)]
        seat = bd.elbow_seat(made[1], gap)
        if item not in legends.ELBOW:
            made.append(bd.forearm(seat))
            seat = bd.wrist_seat(made[2], gap)
        if item:
            made.append(make(item, seat))
        if side == "R":
            mirror(made, flip)
    for side, item in zip("RL", tuple(shoulders)[::-1]):
        if item:
            q = make(item, bd.shoulder_seat(gap))
            if side == "R":
                mirror([q], flip)
    bpy.context.view_layer.update()


def mirror(made, flip):
    for p in made:
        for o in [p.root, *p.root.children]:
            o.name = "R_" + o.name
        p.root.matrix_world = flip @ p.root.matrix_world


def kinetic_claws(seat):
    p = Part("s_kinetic_claws", ARM, seat)
    cn.plug(p, "L", neck=1.0, mats=MATS)
    bd.sculpt(p, "sculpt", "kinetic-claws", seat, relief=0)
    p.add("cuff", *revolve([(2.02, 0.9), (1.9, 1.5), (1.5, 2.4)], 8), "bronze", bevel=0.05, smooth=20)
    p.add("cuff_gold", *cn.ring(1.5, 2.1, 1.0, 1.4), "agold", bevel=0)
    return p


def hellfire(seat):
    p = Part("s_hellfire", ARM, seat)
    cn.plug(p, "L", neck=1.0, mats=MATS)
    bd.sculpt(p, "sculpt", "hellfire-missiles", seat, relief=0)
    p.add("cradle", *revolve([(1.95, 0.9), (1.55, 1.4), (1.35, 2.2)], 8), "bronze", bevel=0.05, smooth=20)
    p.add("cradle_gold", *cn.ring(1.3, 2.05, 0.95, 1.3), "agold", bevel=0)
    return p


# ---------------------------------------------------------------- checks
NEST = [{"helm", "torso"}, {"back", "torso"}, {"pelvis", "torso"}, {"pauldron", "torso"}, {"arm", "torso"}, {"thigh", "pelvis"}, {"thigh", "shin"},
        {"shin", "foot"}, {"arm", "knuckle"}, {"crown", "helm"}]     # joints that sit inside each other


def trees():
    import re
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    P = {}
    for c in (bd.COL, ARM):
        for root in [o for o in bpy.data.collections[c].objects if o.type == "EMPTY"]:
            V, T, n = [], [], 0
            for o in [q for q in root.children if q.type == "MESH" and ".fx_" not in q.name]:
                M, me = np.array(o.matrix_world), o.data
                me.calc_loop_triangles()
                a, t = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int)
                me.vertices.foreach_get("co", a)
                me.loop_triangles.foreach_get("vertices", t)
                V.append(a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
                T.append(t.reshape(-1, 3) + n)
                n += len(me.vertices)
            P[root.name] = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(T).tolist())
    base = lambda k: re.sub(r"(_R)?(\.\d+)?$", "", k.replace("R_", "", 1) if k.startswith("R_") else k).replace("s_", "", 1)
    return P, base


def check():
    """Every loadout, items lifted 0.03 mm: pairs of parts that cross, against the bare body's own. And open shells."""
    import bmesh
    first, known = True, {}
    ITEMS = {"hand", "arc_spear", "kinetic_claws", "ignis_fatuus", "lacrimosa", "hellfire", "forearm", "knuckle"}
    for left, right, sh, bend in (("hand", "hand", None, (0, 0)), ("arc_spear", "kinetic_claws", "hellfire", (0, 0)), ("ignis_fatuus", "lacrimosa", "hellfire", (55, 50)),
                                  ("lacrimosa", "ignis_fatuus", "hellfire", (50, 55)), ("arc_spear", "arc_spear", "hellfire", (45, 45))):
        fit(left, right, (sh, sh), bend, gap=0.03)
        P, base = trees()
        k, out = sorted(P), {}
        for i, a in enumerate(k):
            for b in k[i + 1:]:
                if {base(a), base(b)} in NEST or not ({base(a), base(b)} & ITEMS or first):
                    continue
                h = len(P[a].overlap(P[b]))
                if h:
                    out[f"{a} x {b}"] = h
        print("LOADOUT", left, right, sh, bend, out or "clear", flush=True)
        first = False
        bad = {}
        for me in {o.data for o in [*coll(ARM).objects, *(coll(bd.COL).objects if left == "hand" else ())] if o.type == "MESH" and ".fx_" not in o.name}:
            bm = bmesh.new()
            bm.from_mesh(me)
            n = sum(1 for e in bm.edges if len(e.link_faces) != 2)
            bm.free()
            if n:
                bad[me.name] = n
        print("  open edges", bad or "none", flush=True)
