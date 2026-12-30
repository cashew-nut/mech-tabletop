"""The rest of the old Paladin in real materials, on the shared connector. Limbs come from arm_v3."""
import math

import numpy as np
from mathutils import Matrix

import bpy
import arm_v3 as limb
import connector as cn
import refine as rf
from lib import Part, box, coll, join, mirror_of, move, revolve, tube

COL = "BODY_V3"
LOW = {"torso": ["torso.001"], "back": ["back"], "helm": ["helm.001"], "pauldron": ["pauldron_L"], "pauldron_r": ["pauldron_r"],
       "pelvis": ["pelvis.002"], "pod": ["pod_L"], "thigh": ["thigh_L"], "shin": ["shin_L"], "foot": ["foot_L"]}
MIRRORED = ("thigh", "shin", "foot")


def part(name, source=None, cut=(), touch=None, **kw):
    """One body part, in the walker's own coordinates."""
    coll(COL)
    p = Part("v3_" + name, COL, Matrix.Translation(bpy.data.objects[LOW[name][0]].matrix_world.translation))
    M = p.root.matrix_world.copy()
    w = rf.boolean(rf.copy_of(bpy.data.objects["hi_" + (source or name)], M), cut)
    rf.finish(p, "sculpt", w, [bpy.data.objects[q] for q in LOW[name]], M, touch=touch, **kw)
    return p


# ---------------------------------------------------------------- torso: the shared socket on each shoulder
SHOULDER = (8.0, 4.0, 77.8)                     # the seat the fitted game items already use
LIFT = 1.0                                      # the pod rises this much to make room for its collar


def torso():
    base = np.array(bpy.data.objects["torso.001"].matrix_world.translation)
    seats = [np.array([s * SHOULDER[0], *SHOULDER[1:]]) - base for s in (1, -1)]
    bore = [(2.05, -4.45), (2.05, -1.45), (3.7, -1.45), (3.7, 4.0)]

    def bare(K, P):                             # the pedestals are new metal: no paint to read
        for c in seats:
            K[(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) < 4.2) & (P[:, 2] > c[2] - 6.3)] = 0
        return K
    p = part("torso", source="torso_hardpoints", soften=4, cut=[move(revolve(bore, 32), at=c) for c in seats], touch=bare)
    for c, n in zip(seats, ("socketL", "socketR")):
        cn.socket(p, "L", at=limb.shift(*c), sleeve=4.3, name=n)
    return p


def shoulder_seat(gap=0.0):
    return Matrix.Translation(SHOULDER) @ Matrix.Translation((0, 0, gap))


def missile_rack(seat):
    """The old model's own missile pod, on an L plug."""
    M = Matrix.Translation(SHOULDER) @ Matrix.Translation((0, 0, -LIFT))
    p = Part("v3_missile_rack", COL, seat)
    w = rf.boolean(rf.copy_of(bpy.data.objects["hi_pod"], M), [limb.slab(-limb.BIG, 0.9), box(3.65 - 8.0 - 5, 4.5, 3.0, 10, 14, 5)])
    rf.finish(p, "sculpt", w, [bpy.data.objects["pod_L"]], M)
    cn.plug(p, "L", neck=1.6)
    return p


# ---------------------------------------------------------------- helm: a modelled faceplate in the old hood
YAW, SIDE = math.radians(-6), 1.52              # the head is turned a little to its right
FWD = np.array([math.sin(YAW), -math.cos(YAW), 0.0])
RGT = np.array([math.cos(YAW), math.sin(YAW), 0.0])
FACE0 = np.array([0.7, -4.0, 0.0]) + RGT * SIDE


def face_fit():
    """Depth of the old face as a smooth, left-right even surface: d(x, z), x from the nose line."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    me = bpy.data.objects["hi_helm"].data
    t = BVHTree.FromPolygons([q.co for q in me.vertices], [tuple(q.vertices) for q in me.polygons])
    pts = []
    for x in np.arange(-1.9, 1.91, 0.1):
        for z in np.arange(72.2, 77, 0.15):
            h = t.ray_cast(Vector(FACE0 + RGT * x + FWD * 20 + [0, 0, z]), Vector(-FWD))[0]
            if h:
                pts.append((x, z, (np.array(h) - FACE0) @ FWD))
    P = np.array(pts)

    def basis(x, z):
        z, x = (z - 74.5) / 2.5, (x / 2.2) ** 2
        return np.stack([z ** 0, z, z * z, x, x * z, x * x], -1)
    A, d, w = basis(P[:, 0], P[:, 1]), P[:, 2], np.ones(len(P), bool)
    for _ in range(10):
        q = np.linalg.lstsq(A[w], d[w], rcond=None)[0]
        r = np.abs(A @ q - d)
        w = r < np.percentile(r, 75)

    def depth(x, z):                            # below the cheeks the old face caves in: carry the good part straight down
        x, z = np.asarray(x, float), np.asarray(z, float)
        return basis(x, np.maximum(z, 73.6)) @ q - 0.07 * np.maximum(73.6 - z, 0)
    return depth


def face_width(z):
    return np.interp(z, [71.3, 71.7, 72.3, 73.5, 75.0, 76.0, 76.6, 77.0, 77.2], [1.05, 1.45, 1.75, 1.9, 1.92, 1.72, 1.32, 0.8, 0.3])


def helm():
    d = face_fit()
    base = np.array(bpy.data.objects["helm.001"].matrix_world.translation)

    def pt(x, z, off):
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        return FACE0 + x[..., None] * RGT + (d(x, z) + off)[..., None] * FWD + z[..., None] * np.array([0, 0, 1.0]) - base

    def panel(z0, z1, left, right, back, front, nz=14, nx=18):
        """A slab that follows the face between two heights; left and right are x as functions of z (or numbers)."""
        zz = np.linspace(z0, z1, nz)
        l, r = [np.broadcast_to(f(zz) if callable(f) else f, zz.shape) for f in (left, right)]
        X = l[:, None] + (r - l)[:, None] * np.linspace(0, 1, nx)
        Z = np.repeat(zz[:, None], nx, 1)
        V = np.concatenate([pt(X, Z, front).reshape(-1, 3), pt(X, Z, back).reshape(-1, 3)])
        N, i = nz * nx, lambda a, b: a * nx + b
        F = [(i(a, b), i(a, b + 1), i(a + 1, b + 1), i(a + 1, b)) for a in range(nz - 1) for b in range(nx - 1)]
        F += [tuple(N + q for q in f[::-1]) for f in F]
        loop = [i(0, b) for b in range(nx)] + [i(a, nx - 1) for a in range(1, nz)] + [i(nz - 1, b) for b in range(nx - 2, -1, -1)] + [i(a, 0) for a in range(nz - 2, 0, -1)]
        F += [(loop[k], N + loop[k], N + loop[(k + 1) % len(loop)], loop[(k + 1) % len(loop)]) for k in range(len(loop))]
        return V, F
    w = face_width
    inner = lambda s, k=0.0: (lambda z: s * (w(z) - k))
    well = panel(72.9, 77.05, inner(-1, 0.1), inner(1, 0.1), -0.75, 4.0)
    chin = panel(70.9, 73.0, lambda z: -2.6 + 0 * z, lambda z: 2.6 + 0 * z, -0.75, 4.0)
    p = part("helm", cut=[well, chin])
    p.add("mask_upper", *panel(75.24, 77.2, inner(-1), inner(1), -0.9, 0.10), "enamel", bevel=0.05)
    p.add("mask_lower", *panel(71.3, 74.74, inner(-1), inner(1), -0.9, 0.10), "enamel", bevel=0.05)
    bars = [(72.6 + 0.14 * abs(k - 1), 73.95, s * (0.70 + 0.40 * k)) for k in range(3) for s in (1, -1)]
    for i, (a, b, x) in enumerate(bars):            # breathing slots: a gold frame round a dark inlay
        p.add(f"slot{i}", *panel(a - 0.08, b + 0.08, x - 0.16, x + 0.16, -0.1, 0.16, 6, 3), "gold", bevel=0)
        p.add(f"slot_dark{i}", *panel(a, b, x - 0.09, x + 0.09, -0.05, 0.175, 6, 3), "dark", bevel=0)
    p.add("eye_well", *panel(74.6, 75.4, inner(-1, 0.05), inner(1, 0.05), -0.95, -0.55), "dark", bevel=0)
    for s, n in ((1, "L"), (-1, "R")):
        a, b = sorted((s * 0.42, s * 1.5))
        p.add("eye" + n, *panel(74.88, 75.10, a, b, -0.65, -0.34, 4, 10), "glow", bevel=0)
    p.add("brow", *panel(75.22, 75.66, inner(-1, -0.03), inner(1, -0.03), -0.3, 0.34, 4), "gold", bevel=0.07)
    p.add("cheek", *panel(74.32, 74.76, inner(-1, -0.03), inner(1, -0.03), -0.3, 0.34, 4), "gold", bevel=0.07)
    p.add("nasal", *panel(71.25, 77.05, lambda z: -0.3 + 0 * z, lambda z: 0.3 + 0 * z, -0.4, 0.42, 24, 5), "gold", bevel=0.08)
    zz = np.concatenate([np.linspace(71.3, 77.2, 40), np.linspace(77.2, 71.3, 40)])
    edge = pt(np.concatenate([w(zz[:40]), -w(zz[40:])]), zz, 0.06)
    p.add("mask_rim", *closed_tube(edge, 0.13), "gold", bevel=0)
    return p


def closed_tube(P, r, n=8):
    """Round bar around a closed loop in the face."""
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    U = FWD - (T @ FWD)[:, None] * T
    U /= np.linalg.norm(U, axis=1)[:, None]
    W = np.cross(T, U)
    a = np.arange(n) / n * 2 * math.pi
    V = (P[:, None] + r * (np.cos(a)[None, :, None] * U[:, None] + np.sin(a)[None, :, None] * W[:, None])).reshape(-1, 3)
    m = len(P)
    return V, [(i * n + k, i * n + (k + 1) % n, ((i + 1) % m) * n + (k + 1) % n, ((i + 1) % m) * n + k) for i in range(m) for k in range(n)]


# ---------------------------------------------------------------- the long cape on the right shoulder
def drape(V, clear=5.0, reach=3.6):
    """Hang the cape outside the arm: it used to pass through it. Worked in the resting elbow's frame, where +X is outboard."""
    base = np.array(bpy.data.objects["pauldron_r"].matrix_world.translation)
    K = np.array(limb.frame(limb.spot(limb.HINGE), down=limb.D) @ Matrix.Rotation(math.radians(-limb.REST), 4, "X"))
    Q = ((V + base) * [-1, 1, 1] - K[:3, 3]) @ K[:3, :3]
    x, y, z = Q.T
    want = np.sqrt(np.maximum(clear ** 2 - y * y, 0))
    zone = (np.abs(y) < clear) & (z < 3.4) & (z > -16) & (x > -2.5)
    need = np.where(zone, np.maximum(want - x, 0), 0)
    idx = np.flatnonzero(need > 0.02)
    if len(idx) > 1500:
        idx = idx[np.argsort(-need[idx])][:: len(idx) // 1500]
    out = need.copy()
    for i in idx:                                   # a smooth swell that is at least the need everywhere
        out = np.maximum(out, need[i] * np.exp(-(((Q - Q[i]) ** 2).sum(1)) / (2 * reach ** 2)))
    Q = Q + np.stack([out, 0 * out, 0 * out], 1)
    return (Q @ K[:3, :3].T + K[:3, 3]) * [-1, 1, 1] - base


# ---------------------------------------------------------------- the whole walker
def body():
    for o in list(coll(COL).objects):
        bpy.data.objects.remove(o, do_unlink=True)
    torso(), helm()
    part("back", cut=[box(1.0 - 0, 0.75 - 2.5, 77.45 - 63.5, 4.6, 5.0, 1.3)])      # a hidden lip that cut into the hood
    part("pelvis", cloth=lambda P: np.ones(len(P), bool))
    part("pauldron", cloth=lambda P: P[:, 0] > 5.5)
    part("pauldron_r", cloth=lambda P: P[:, 0] < 0, shape=drape)
    for n in MIRRORED:
        mirror_of(part(n))


def fit(left="siege_blade", right="siege_blade", shoulders=("missile_rack", "missile_rack"), bend=(0, 0), gap=0.0):
    """Both arms and shoulders with a loadout. The right side is the left one mirrored."""
    for o in list(coll(limb.COL).objects) + [o for o in coll(COL).objects if o.name.startswith("v3_missile_rack")]:
        bpy.data.objects.remove(o, do_unlink=True)
    flip = Matrix.Diagonal((-1, 1, 1, 1))
    if right:
        for p in limb.fit(right, bend[1], gap, clear=False):
            for o in [p.root, *p.root.children]:
                o.name = "R_" + o.name
            p.root.matrix_world = flip @ p.root.matrix_world
    if left:
        limb.fit(left, bend[0], gap, clear=False)
    if any(shoulders):
        p = missile_rack(shoulder_seat(gap))
        if shoulders[1]:
            mirror_of(p)
        if not shoulders[0]:
            for o in [*p.root.children, p.root]:
                bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()


def retire(*names):
    """Put replaced source parts out of sight (they stay in the file: the colours are read from them)."""
    done = bpy.data.collections.get("KNIGHT_DONE")
    if not done:
        done = bpy.data.collections.new("KNIGHT_DONE")
        bpy.context.scene.collection.children.link(done)
        done.hide_render = done.hide_viewport = True
    for n in names:
        o = bpy.data.objects[n]
        for c in list(o.users_collection):
            c.objects.unlink(o)
        done.objects.link(o)


NEST = [{"helm", "torso"}, {"back", "torso"}, {"pelvis", "torso"}, {"pauldron", "torso"}, {"pauldron_r", "torso"}, {"arm", "pauldron"},
        {"arm", "pauldron_r"}, {"thigh", "pelvis"}, {"thigh", "shin"}, {"shin", "foot"}, {"arm", "knuckle"}]     # joints that sit inside each other


def touching(nested=False):
    """Parts whose surfaces cross, over the whole walker: {"a x b": triangles}. nested=True lists the joints instead."""
    import re
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    P = {}
    for c in (COL, limb.COL):
        for root in [o for o in bpy.data.collections[c].objects if o.type == "EMPTY"]:
            V, T = [], []
            for o in [q for q in root.children if ".fx_" not in q.name]:
                M, n = np.array(o.matrix_world), len(V)
                a = np.empty(len(o.data.vertices) * 3)
                o.data.vertices.foreach_get("co", a)
                V.extend((a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]).tolist())
                T.extend(tuple(q + n for q in f.vertices) for f in o.data.polygons)
            P[root.name] = BVHTree.FromPolygons(V, T)
    base = lambda n: re.sub(r"(_R)?(\.\d+)?$", "", n.replace("R_", "", 1) if n.startswith("R_") else n).replace("v3_", "")
    out, k = {}, sorted(P)
    for i, a in enumerate(k):
        for b in k[i + 1:]:
            if ({base(a), base(b)} in NEST) == nested:
                h = len(P[a].overlap(P[b]))
                if h:
                    out[f"{a} x {b}"] = h
    return out
