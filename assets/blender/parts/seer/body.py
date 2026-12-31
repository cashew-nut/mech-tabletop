"""The refined Seer's body in Blender: the full sculpt in real finishes, and the shared connector's cups. Runs headless; see build.py."""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "knight"))
import connector as cn  # noqa: E402
import lib  # noqa: E402
import pose  # noqa: E402
import refine as rf  # noqa: E402
from lib import Part, coll, frame, join, mirror_of, move, revolve, seat_frame, tube  # noqa: E402
from paladin_v2 import disc, flip, shift  # noqa: E402

COL, ARM = "SEER", "SEER_ARM"
WORK = None                                 # the folder with <part>.paint.npz, set by build.py
MATS = ("frame", "agold", "bronze")         # the connector's three metals on a Reliquary walker


def sculpt_material():
    """One material that turns paint.py's masks back into separate finishes with crisp edges, worn as Meshy painted them."""
    m = bpy.data.materials.get("SEER sculpt")
    if m:
        return m
    m = bpy.data.materials.new("SEER sculpt")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, at, sep, wear = N("ShaderNodeOutputMaterial"), N("ShaderNodeAttribute"), N("ShaderNodeSeparateColor"), N("ShaderNodeAttribute")
    at.attribute_name, wear.attribute_name = "masks", "wear"
    L(at.outputs["Color"], sep.inputs[0])
    last = None
    for name, src in (("frame", None), ("agold", sep.outputs[0]), ("cloth", sep.outputs[1]), ("ivory", sep.outputs[2]), ("teal", at.outputs["Alpha"])):
        g = N("ShaderNodeGroup")
        g.node_tree = bpy.data.node_groups.get("SEER " + name) or worn(rf.as_group(lib.material(name).node_tree, "SEER " + name))
        if "Wear" in g.inputs:
            L(wear.outputs["Fac"], g.inputs["Wear"])
        if src is None:
            last = g.outputs[0]
            continue
        r, mx = N("ShaderNodeMapRange"), N("ShaderNodeMixShader")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.40, 0.60
        L(src, r.inputs["Value"])
        L(r.outputs["Result"], mx.inputs[0])
        L(last, mx.inputs[1])
        L(g.outputs[0], mx.inputs[2])
        last = mx.outputs[0]
    L(last, out.inputs["Surface"])
    return m


def worn(g):
    """Give a finish an input that darkens and lightens its colour."""
    b = next(n for n in g.nodes if n.type == "BSDF_PRINCIPLED")
    c = b.inputs["Base Color"]
    if not c.is_linked:
        return g
    g.interface.new_socket("Wear", in_out="INPUT", socket_type="NodeSocketFloat")
    gi, sc = g.nodes.new("NodeGroupInput"), g.nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    g.links.new(c.links[0].from_socket, sc.inputs[0])
    g.links.new(gi.outputs["Wear"], sc.inputs["Scale"])
    g.links.new(sc.outputs[0], c)
    return g


def sculpt(p, name, src, M=None, keep=None, cuts=(), relief=0.03):
    """A painted piece of the sculpt under a part. M: the piece's own move in the world, before it goes into the part's frame."""
    z = np.load(Path(WORK) / f"{src}.paint.npz")
    V, T, K, W = z["V"].astype(float), z["T"], z["K"], z["W"]
    if relief:                                      # the trim stands a hair proud of the plate
        fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        N = np.stack([sum(np.bincount(T[:, i], fn[:, k], len(V)) for i in range(3)) for k in range(3)], 1)
        N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
        V = V + N * (relief * (K[:, 0] - K[:, 2]) * (K[:, 0] + K[:, 2]))[:, None]
    X = np.array(p.root.matrix_world.inverted() @ (M or Matrix()))
    V = V @ X[:3, :3].T + X[:3, 3]
    me = bpy.data.meshes.new(f"{p.name}.{name}")
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(T.size)
    me.loops.foreach_set("vertex_index", T.ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set("loop_start", np.arange(0, T.size, 3, dtype=np.int32))
    me.update(calc_edges=True)
    me.attributes.new("masks", "FLOAT_COLOR", "POINT").data.foreach_set("color", K.astype(np.float32).ravel())
    me.attributes.new("wear", "FLOAT", "POINT").data.foreach_set("value", W.astype(np.float32))
    me.materials.append(sculpt_material())
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(42))
    o = bpy.data.objects.new(me.name, me)
    p.col.objects.link(o)
    o.parent = p.root
    return o


def part(name, src=None):
    coll(COL)
    p = Part("s_" + name, COL, Matrix.Translation(pose.J[JOINT[name]]))
    sculpt(p, "sculpt", src or name)
    return p


JOINT = {"torso": "spine", "pelvis": "pelvis", "helm": "neck", "crown": "head", "back": "chest", "pauldron": "shoulder", "thigh": "hip", "shin": "knee",
         "foot": "ankle"}
SIDED = ("pauldron", "thigh", "shin", "foot")


# ---------------------------------------------------------------- the cup: the shared L socket, dressed as a reliquary
CUP = [(0.10, -6.6), (0.42, -5.9), (0.30, -5.5), (0.62, -4.9), (1.35, -3.95), (1.93, -2.75), (1.98, -1.55), (2.3, -1.15), (2.3, -0.25), (2.05, 0)]


def cup(p, at, name="cup", profile=CUP, foot=True):
    """An L socket in an eight-sided gilt chalice: ivory lancets between gold ribs, the standard band and studs at the mouth."""
    prof = profile if foot else [q for q in profile if q[1] > -5.2]
    cn.socket(p, "L", at=at, name=name, profile=prof, mats=MATS)
    ribs, arches, panes = [], [], []
    zz = np.linspace(-1.42, max(-5.0, prof[0][1]), 10)
    rr = np.interp(-zz, [-z for r, z in prof[::-1]], [r for r, z in prof[::-1]])
    for k in range(8):
        a = (k + 0.5) * math.pi / 4
        ribs.append(tube([(r * 1.02 * math.sin(a), -r * 1.02 * math.cos(a), z) for r, z in zip(rr, zz)], 0.17, 6))
        a = k * math.pi / 4
        e, s, n = np.array([math.sin(a), -math.cos(a), 0]), np.array([math.cos(a), math.sin(a), 0]), 9
        q = np.linspace(0, math.pi / 2, n)          # a pointed arch, foot at the band, tip down the cup
        side = [(0.50 * math.cos(t) ** 0.85, -1.62 - 0.55 - 0.95 * math.sin(t)) for t in q]
        pts = [(-0.50, -1.62), (0.50, -1.62)] + side + [(-x, z) for x, z in side[-2::-1]]
        R = lambda z: np.interp(-z, -zz, rr)
        arches.append(closed([e * (R(z) * 1.0 + 0.05) + s * x + [0, 0, z] for x, z in pts], 0.085))
        inner = [(x * 0.95, z) for x, z in pts]
        panes.append(slab([e * (R(z) + 0.02) + s * x + [0, 0, z] for x, z in inner], e, 0.16))
    p.add(name + "_ribs", *at(join(*ribs)), "agold", bevel=0)
    p.add(name + "_arches", *at(join(*arches)), "agold", bevel=0)
    p.add(name + "_panes", *at(join(*panes)), "ivory", bevel=0)


def closed(P, r, n=6):
    from relics import loop
    return loop(P, r, n)


def slab(P, e, t):
    """A flat outline pushed `t` along e, both ways."""
    P = np.asarray(P, float)
    return lib.loft([P - np.asarray(e) * t, P + np.asarray(e) * t * 0.2])


# ---------------------------------------------------------------- arms
def hinge(b=0.0):
    """The forearm's frame at the elbow: -Z runs down the forearm, turned `b` degrees forward of rest."""
    return frame(pose.HINGE, down=pose.D) @ Matrix.Rotation(math.radians(-b - pose.REST), 4, "X")


def bent(b=0.0):
    """World move that takes the sculpt's straight forearm to the bent one."""
    return hinge(b) @ frame(pose.HINGE, down=pose.D).inverted()


def arm():
    p = Part("s_arm", ARM, frame(pose.HINGE, down=pose.D))
    sculpt(p, "sculpt", "arm")
    for s in (1, -1):
        x0, x1 = (0.95, 1.5) if s > 0 else (-1.5, -0.95)
        p.add(f"cheek{s:+d}", *disc(1.35, x0, x1, 0.12, 32), "bronze", bevel=0)
        r0, r1 = (1.42, 1.62) if s > 0 else (-1.62, -1.42)
        V, F = cn.ring(1.0, 1.36, r0, r1, c=0.06)
        p.add(f"rim{s:+d}", np.stack([V[:, 2], V[:, 1], -V[:, 0]], -1), F, "agold", bevel=0)
        star = rose_star(0.98, 0.42)
        V, F = star
        p.add(f"star{s:+d}", np.stack([V[:, 2] * 0.5 + s * 1.5, V[:, 1], -V[:, 0]], -1), F, "agold", bevel=0)
    p.add("yoke", *lib.box(0, 0.15, 1.45, 3.0, 1.7, 0.9), "bronze", bevel=0.2)
    return p


def rose_star(r, t, n=8):
    """The Reliquary's compass star, flat on z = 0, long points on the axes."""
    a = np.arange(2 * n) / (2 * n) * 2 * math.pi
    R = np.where(np.arange(2 * n) % 2, 0.30 * r, np.where(np.arange(2 * n) % 4 == 0, r, 0.66 * r))
    ring = np.stack([R * np.sin(a), -R * np.cos(a), 0 * a], 1)
    top = ring * [0.04, 0.04, 1] + [0, 0, t]
    return lib.loft([ring - [0, 0, t * 0.4], ring, top])


def knuckle(b=0.0):
    p = Part("s_knuckle", ARM, hinge(b))
    p.add("barrel", *disc(1.2, -0.9, 0.9, 0.1, 32), "frame", bevel=0)
    # a neck with two gold thorns down onto the cup's foot
    p.add("neck", *revolve([(1.0, -1.2), (0.72, -0.6), (0.72, 0.2)], 24), "bronze", bevel=0)
    short = [(0.85, -4.5), (1.38, -3.85), (1.93, -2.75), (1.98, -1.55), (2.3, -1.15), (2.3, -0.25), (2.05, 0)]
    cup(p, flip(pose.ELBOW), profile=short)
    return p


def elbow_seat(k, gap=0.0):
    return k.root.matrix_world @ Matrix.Translation((0, 0, -pose.ELBOW - gap)) @ Matrix.Diagonal((-1, 1, -1, 1))


def native(t):
    return seat_frame(pose.spot(t), pose.D)


def forearm(seat):
    p = Part("s_forearm", ARM, seat)
    sculpt(p, "sculpt", "forearm", seat @ native(pose.ELBOW).inverted())
    cn.plug(p, "L", neck=1.1, mats=MATS)
    L = pose.WRIST - pose.ELBOW
    p.add("crown", *cn.ring(1.7, 2.12, 0.95, 1.35), "agold", bevel=0)
    p.add("root", *revolve([(2.0, 1.0), (1.75, 1.6), (0.8, 2.6)], 8), "bronze", bevel=0.05, smooth=20)
    p.add("spindle", *revolve([(0.55, 1.2), (0.55, L - 4.5)], 12), "frame", bevel=0)      # carries the wrist cup between the tendons
    cup(p, shift(0, 0, L), profile=[(0.55, -5.2), (0.75, -4.6), (1.38, -3.85), (1.93, -2.75), (1.98, -1.55), (2.3, -1.15), (2.3, -0.25), (2.05, 0)])
    return p


def wrist_seat(f, gap=0.0):
    return f.root.matrix_world @ Matrix.Translation((0, 0, pose.WRIST - pose.ELBOW + gap))


def shoulder_seat(gap=0.0):
    return Matrix.Translation(pose.SHOULDER) @ Matrix.Translation((0, 0, gap))


# ---------------------------------------------------------------- the whole walker
def body():
    for o in list(coll(COL).objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for n in ("torso", "pelvis", "helm", "crown", "back", "pauldron", "thigh", "shin", "foot"):
        p = part(n)
        if n == "back":
            bridge(p)
        if n == "pauldron":
            cup(p, shift(*(pose.SHOULDER - np.array(pose.J["shoulder"]))))
            finial(p)
        if n in SIDED:
            mirror_of(p)


def finial(p):
    """The back of the pauldron's peg (cut.py) is a plain cone: cap it with a gilt ogive."""
    c = np.array([5.4, 7.82, 51.0]) - pose.J["shoulder"]
    at = lambda VF: (np.stack([VF[0][:, 0], VF[0][:, 2], -VF[0][:, 1]], 1) + c, VF[1])       # +z turned to the walker's back
    og = [(1.36, 0.5), (1.32, 1.0), (1.12, 1.6), (0.78, 2.25), (0.42, 2.8)]
    ribs = []
    for k in range(8):
        a = (k + 0.5) * math.pi / 4
        ribs.append(tube([(r * 1.0 * math.sin(a), r * 1.0 * math.cos(a), z) for r, z in og], 0.13, 6))
    p.add("finial_panes", *at(revolve([(1.0, 0.3), *og, (0.2, 2.9)], 8, turn=math.pi / 8)), "ivory", bevel=0)
    p.add("finial_ribs", *at(join(*ribs, revolve([(1.2, 0.3), (1.52, 0.36), (1.52, 0.66), (1.2, 0.72)], 24),
                                  revolve([(0.2, 2.6), (0.5, 2.7), (0.5, 2.85), (0.24, 2.98), (0.42, 3.2), (0.42, 3.32), (0.05, 3.9)], 12))), "agold", bevel=0)


def bridge(p):
    """The two rear towers are tied by a thin strut (split.py's design()); dress it as a cresting of open lancets."""
    a, b = np.array([-5.75, 6.45, 52.9]), np.array([-0.2, 9.75, 52.3])
    o = np.array(p.root.matrix_world.translation)
    d = (b - a) / np.linalg.norm(b - a)
    from relics import lancet_poly, loop
    out, gold = [], []
    n = 3
    L = np.linalg.norm(b - a)
    for k in range(n):
        c = a + d * L * (k + 0.5) / n
        gold.append(loop([c + d * x + np.array([0, 0, 0.62 + y]) for x, y in lancet_poly(L / n * 0.44, 1.7, 7, 0.4)], 0.17))
    gold.append(tube([a, b], 0.2, 6))
    out.append(tube([a + [0, 0, 0.1], b + [0, 0, 0.1]], 0.55, 8))
    gold += [tube([a + [0, 0, 0.62], b + [0, 0, 0.62]], 0.2, 6), tube([a + [0, 0, -0.45], b + [0, 0, -0.45]], 0.2, 6)]
    p.add("bridge", *shift(*-o)(join(*out)), "frame", bevel=0)
    p.add("bridge_gold", *shift(*-o)(join(*gold)), "agold", bevel=0)
