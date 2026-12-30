"""The old Paladin's left arm on the shared connector: the sculpt is kept, the elbow and the wrist are new.

Measured on the full-detail solids: the gauntlet is a clean tube, radius 3.2 to 3.9, about the axis O + t D. All t below are mm
along that axis in the old model's own pose.
"""
import math

import numpy as np
from mathutils import Matrix

import bpy
import connector as cn
import refine as rf
from lib import Part, box, coll, revolve, seat_frame, frame, tube
from paladin_v2 import at, disc, flip, shift

O, D = np.array([21.5, -4.25, 52.53]), np.array([0.376, -0.322, -0.869])
D = D / np.linalg.norm(D)
ELBOW, SEAT = -2.0, 4.2           # t of the elbow seat; hinge to seat
WRIST = 10.6                      # t of the wrist seat
DROP = 2.5                        # the forearm moves this far down the axis to make room for the hinge
HINGE = ELBOW + DROP - SEAT       # t of the hinge
REST = 16.0                       # rest bend: lifts the blade tip back above the ground
COL = "ARM_V3"
BIG = 80


def spot(t):
    return O + D * t


def native(t):
    """Seat frame at t in the old pose: +Z down the arm, -Y front."""
    return seat_frame(spot(t), D)


def slab(z0, z1):
    return box(0, 0, (z0 + z1) / 2, BIG, BIG, z1 - z0)


def src(k):
    return bpy.data.objects["hi_" + k]


LOW = {"arm": "arm_L", "forearm": "forearm_L", "hand": "hand_L", "blade": "blade_L"}


def low(*k):
    return [bpy.data.objects[LOW[q]] for q in k]


def arm():
    coll(COL)                                   # its own collection, beside the blockout's
    M = frame(spot(HINGE), down=D)              # limb frame: origin on the hinge, up the arm is +Z
    p = Part("v3_arm", COL, M)
    w = rf.boolean(rf.copy_of(src("arm"), M), [slab(-BIG, 3.3)])
    rf.finish(p, "sculpt", w, low("arm"), M)
    for s in (1, -1):
        x0, x1 = (2.85, 3.7) if s > 0 else (-3.7, -2.85)
        p.add(f"cheek{s:+d}", *disc(2.7, x0, x1, 0.2), "enamel", bevel=0)
        p.add(f"fork{s:+d}", *box((x0 + x1) / 2, 0, 2.3, 0.85, 3.8, 3.8), "enamel", bevel=0.15)
        r0, r1 = (3.55, 3.95) if s > 0 else (-3.95, -3.55)
        p.add(f"cheek_rim{s:+d}", *hoop(2.05, 2.72, r0, r1), "gold", bevel=0.05)
        q0, q1 = (3.65, 4.1) if s > 0 else (-4.1, -3.65)
        p.add(f"pin{s:+d}", *disc(1.05, q0, q1, 0.15, 6), "gold", bevel=0)
    p.add("yoke", *box(0, 1.0, 3.9, 7.4, 2.3, 1.5), "enamel", bevel=0.25)
    p.add("yoke_gold", *box(0, 1.0, 3.55, 7.7, 2.6, 0.5), "gold", bevel=0.1)
    return p


def hoop(r0, r1, x0, x1):
    V, F = cn.ring(r0, r1, x0, x1, c=0.1)
    return np.stack([V[:, 2], V[:, 1], -V[:, 0]], -1), F


def knuckle(bend=0.0):
    M = frame(spot(HINGE), down=D) @ Matrix.Rotation(math.radians(-bend - REST), 4, "X")
    p = Part("v3_knuckle", COL, M)
    from lib import join
    p.add("barrel", *join(disc(2.45, -2.75, -2.3, 0.15), disc(2.45, 2.3, 2.75, 0.15)), "steel", bevel=0)
    cn.socket(p, "H", at=flip(SEAT), sleeve=5.7)
    return p


def elbow_seat(k, gap=0.0):
    return k.root.matrix_world @ Matrix.Translation((0, 0, -SEAT - gap)) @ Matrix.Diagonal((-1, 1, -1, 1))


def arcade(p, n=14, r=3.74, z0=10.55, z1=12.05):
    """The gauntlet's cuff: a black hoop with a row of raised lancet arches between two gold rails."""
    from lib import join
    p.add("cuff", *cn.ring(2.6, r, z0, z1 - 0.1), "enamel", bevel=0)
    p.add("cuff_rail", *cn.ring(3.3, r + 0.22, z1 - 0.3, z1), "gold", bevel=0.05)
    bars, half = [], math.pi / n
    foot, spring, top = z1 - 0.3, z1 - 0.75, z0 + 0.2
    for k in range(n):
        c = 2 * half * k
        path = []
        for s in (-1, 1):
            leg = [(c + s * half * 0.84, foot), (c + s * half * 0.84, spring)]
            leg += [(c + s * half * 0.84 * math.cos(q) ** 0.8, spring + (top - spring) * math.sin(q)) for q in np.linspace(0.3, math.pi / 2, 6)]
            path += leg if s < 0 else leg[-2::-1]
        bars.append(tube([(r * math.sin(a), -r * math.cos(a), z) for a, z in path], 0.115, 6))
    p.add("cuff_arches", *join(*bars), "gold", bevel=0)


def forearm(seat):
    M, L = native(ELBOW), WRIST - ELBOW
    p = Part("v3_forearm", COL, seat)
    end = L - 1.3
    w = rf.boolean(rf.copy_of(src("forearm"), M), [slab(-BIG, 0.9), slab(end, BIG), revolve([(1.9, L - 4.3), (1.9, L + 5)], 32)])

    def tidy(K, P):                             # the band under the rail was painted with arches; they are modelled below
        K[(P[:, 2] > 9.0) & (np.hypot(P[:, 0], P[:, 1]) < 3.64)] = 0
        return K
    rf.finish(p, "sculpt", w, low("forearm"), M, touch=tidy)
    arcade(p)
    cn.plug(p, "H", neck=1.5)
    p.add("core", *revolve([(2.9, 1.3), (3.0, 1.8), (3.0, L - 4.6)], 32), "steel", bevel=0)      # fills the tube and the old peg hole
    p.add("crown", *cn.ring(2.75, 3.85, 0.75, 1.5), "gold", bevel=0)              # caps the cut edge
    cn.socket(p, "L", at=shift(0, 0, L), sleeve=4.3)
    return p


def wrist_seat(f, gap=0.0):
    return f.root.matrix_world @ Matrix.Translation((0, 0, WRIST - ELBOW + gap))


def siege_blade(seat):
    """The old hand and blade are one weapon: a housing full of mechanism that clasps the blade."""
    M = native(WRIST)
    p = Part("v3_siege_blade", COL, seat)
    h = rf.boolean(rf.copy_of(src("hand"), M), [slab(-BIG, 1.2), revolve([(3.3, -5), (3.3, 1.9)], 32)])
    rf.finish(p, "housing", h, low("hand"), M)
    b = rf.copy_of(src("blade"), M)

    def edge(K, P):                             # the baked picture shades the blade; it is all one steel
        K[:, 2] = 1 - K[:, 0]
        K[P[:, 2] > 27] = (0, 0, 1)
        return K
    rf.finish(p, "blade", b, low("blade"), M, touch=edge, steel=True)
    cn.plug(p, "L", neck=1.8)
    return p


def fit(item="siege_blade", bend=0.0, gap=0.0, clear=True):
    """The arm with one item: siege_blade, hand (the blockout's) or a relic from relics.py, which may take the elbow instead."""
    import paladin_v2 as pal
    import relics
    for o in list(coll(COL).objects) if clear else []:
        bpy.data.objects.remove(o, do_unlink=True)
    made = [arm(), knuckle(bend)]
    seat = elbow_seat(made[1], gap)
    if item not in relics.ELBOW:
        made.append(forearm(seat))
        seat = wrist_seat(made[2], gap)
    if item == "siege_blade":
        made.append(siege_blade(seat))
    elif hasattr(relics, item):
        made.append(getattr(relics, item)(seat))
    else:
        p = getattr(pal, item)(seat)
        for o in [p.root, *p.root.children]:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll(COL).objects.link(o)
        p.root.name = "v3_" + item
        made.append(p)
    bpy.context.view_layer.update()
    return made
