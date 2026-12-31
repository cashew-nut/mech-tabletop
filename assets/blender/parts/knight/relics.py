"""Legendary relics of the Iron Covenant: one-off weapons with their own geometry and their own fire (card tier 5).

evensong(seat)   a scythe for the wrist (L plug): a rose window for a head, a stained-glass blade that burns along its edge
dies_irae(seat)  a cannon for the elbow (H plug): a cathedral organ whose pipes are barrels

Everything is in the item's seat frame (+Z out along the arm, -Y front, -X outboard on the left arm). Objects named ".fx_" are
light and fire: they are for the screen only and are never printed or checked for clashes.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import connector as cn
import lib
import refine as rf
from lib import Part, box, join, loft, move, ngon, revolve, spire, tube

COL = "ARM_V3"
PI = math.pi


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def axes(o, x, y, z):
    """Map a solid drawn in (x, y, z) onto three given directions at o."""
    A, o = np.stack([x, y, z]), np.asarray(o, float)
    return lambda VF: (np.asarray(VF[0], float) @ A + o, VF[1])


def along(o, z, x=(0.31, 0.2, 0.93)):
    """Stand something drawn up +Z on a point, facing z."""
    z = unit(z)
    x = unit(np.asarray(x) - z * (np.asarray(x) @ z))
    return axes(o, x, np.cross(z, x), z)


def prism(poly, s0, s1):
    """A flat outline (list of (x, y)) as a slab between two heights."""
    p = np.asarray(poly, float)
    return loft([np.c_[p, np.full(len(p), s0)], np.c_[p, np.full(len(p), s1)]])


def lancet_poly(w, h, n=7, k=0.5):
    """A pointed window: base centre at the origin, tip at (0, h); the straight part is k of the height."""
    side = [(w * math.cos(a) ** 0.85, h * k + h * (1 - k) * math.sin(a)) for a in np.linspace(0, PI / 2, n)]
    return [(-w, 0), (w, 0)] + side + [(-x, y) for x, y in side[-2::-1]][:-1] + [(-w, h * k)]


def loop(pts, r, n=6):
    """Round bar along a closed outline."""
    P = np.asarray(pts, float)
    d = np.linalg.norm(P - np.roll(P, -1, 0), axis=1)
    P = P[d > 1e-4]
    m = len(P)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = unit(np.linalg.svd(P - P.mean(0))[2][2])
    W = np.cross(T, N)
    a = np.arange(n) / n * 2 * PI
    V = (P[:, None] + r * (np.cos(a)[None, :, None] * N + np.sin(a)[None, :, None] * W[:, None])).reshape(-1, 3)
    return V, [(i * n + k, i * n + (k + 1) % n, ((i + 1) % m) * n + (k + 1) % n, ((i + 1) % m) * n + k) for i in range(m) for k in range(n)]


def bez(p, u):
    """Bezier curve through control points at the parameters u."""
    p = [np.asarray(q, float)[None] for q in p]
    u = np.asarray(u, float)[:, None]
    while len(p) > 1:
        p = [a * (1 - u) + b * u for a, b in zip(p, p[1:])]
    return p[0]


def ribbon(path, side, w, t=0.35):
    """A strip of cloth: path, the direction of its width at each point, half width per point."""
    P, S = np.asarray(path, float), np.asarray(side, float)
    T = np.gradient(P, axis=0)
    N = np.cross(T, S)
    N /= np.linalg.norm(N, axis=1)[:, None]
    w = np.broadcast_to(w, len(P))[:, None]
    return loft([np.array([a - s * k - n * t / 2, a + s * k - n * t / 2, a + s * k + n * t / 2, a - s * k + n * t / 2]) for a, s, k, n in zip(P, S, w, N)])


# ---------------------------------------------------------------- light and fire
LOOP = 96                      # frames; the embers repeat after this many
TINT = "ember"                 # which fire light() makes: a faction's relics set this before they build (../seer/legends.py: "ghost")
# per fire: sparks, glass dark and bright, hot dark and bright, flame foot and heart, lamp
TINTS = {"ember": ((1, 0.36, 0.02), (0.70, 0.02, 0.002), (1, 0.36, 0.015), (1, 0.22, 0.008), (1, 0.50, 0.05), (0.8, 0.05, 0.001), (1, 0.46, 0.03), (1, 0.36, 0.08)),
         "ghost": ((0.06, 1, 0.72), (0.0, 0.05, 0.07), (0.01, 0.62, 0.50), (0.0, 0.20, 0.24), (0.04, 0.95, 0.70), (0.0, 0.10, 0.20), (0.05, 1.0, 0.66), (0.10, 1, 0.78))}


def _seconds(nt):
    v = nt.nodes.new("ShaderNodeValue")
    d = v.outputs[0].driver_add("default_value").driver
    d.type, d.expression = "SCRIPTED", "frame / 24"
    return v.outputs[0]


def light(name):
    """Glowing materials: glass (lit panes), hot (an edge or bore at furnace heat), fire (the flame sheet), ember (sparks)."""
    full = "RELIC " + ("" if TINT == "ember" else TINT + " ") + name
    k = 1.0 if TINT == "ember" else 0.42              # teal burns out to mint long before orange does
    spark, glass0, glass1, hot0, hot1, fire0, fire1 = [(*c, 1) for c in TINTS[TINT][:7]]
    m = bpy.data.materials.get(full)
    if m:
        return m
    m = bpy.data.materials.new(full)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, em = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission")
    if name == "ember":
        em.inputs[0].default_value, em.inputs[1].default_value = spark, 9 * k
        L(em.outputs[0], out.inputs[0])
        return m
    tc, noise, ramp = N("ShaderNodeTexCoord"), N("ShaderNodeTexNoise"), N("ShaderNodeValToRGB")
    noise.noise_dimensions = "4D"
    sec = _seconds(nt)
    speed = N("ShaderNodeMath")
    speed.operation = "MULTIPLY"
    L(sec, speed.inputs[0])
    L(speed.outputs[0], noise.inputs["W"])
    el = ramp.color_ramp.elements
    if name in ("glass", "hot"):
        speed.inputs[1].default_value = 0.6
        L(tc.outputs["Object"], noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = 0.35 if name == "glass" else 0.6
        el[0].position, el[1].position = 0.32, 0.68
        el[0].color, el[1].color = (glass0, glass1) if name == "glass" else (hot0, hot1)
        em.inputs[1].default_value = k * (2.2 if name == "glass" else 5.0)
        L(noise.outputs["Fac"], ramp.inputs[0])
        L(ramp.outputs[0], em.inputs[0])
        L(em.outputs[0], out.inputs[0])
        return m
    # fire: a sheet whose UV runs along the edge (x, in mm) and away from it (y, 0 at the edge to 1)
    speed.inputs[1].default_value = 0.9
    uv, sep, com = N("ShaderNodeUVMap"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeCombineXYZ")
    L(uv.outputs[0], sep.inputs[0])

    def math_(op, a, b=None):
        q = N("ShaderNodeMath")
        q.operation = op
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                q.inputs[i].default_value = s
            else:
                L(s, q.inputs[i])
        return q.outputs[0]
    L(math_("MULTIPLY", sep.outputs[0], 0.55), com.inputs[0])
    L(math_("SUBTRACT", math_("MULTIPLY", sep.outputs[1], 1.3), math_("MULTIPLY", sec, 1.5)), com.inputs[1])
    L(com.outputs[0], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 1.0, 4
    noise.inputs["Distortion"].default_value = 0.6
    heat = math_("SUBTRACT", math_("MULTIPLY", noise.outputs["Fac"], 1.75), math_("ADD", math_("MULTIPLY", sep.outputs[1], 1.05), 0.12))
    heat = math_("MAXIMUM", heat, 0.0)
    el[0].position, el[1].position = 0.0, 0.75
    el[0].color, el[1].color = fire0, fire1
    L(heat, ramp.inputs[0])
    L(ramp.outputs[0], em.inputs[0])
    em.inputs[1].default_value = 3.4 * k
    clear, mix = N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")
    L(math_("MINIMUM", math_("MULTIPLY", heat, 2.2), 1.0), mix.inputs[0])
    L(clear.outputs[0], mix.inputs[1])
    L(em.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs[0])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return m


def glow(p, name, VF, mat="glass"):
    o = p.add(name, *VF, "enamel", bevel=0)
    o.data.materials.clear()
    o.data.materials.append(light(mat))
    return o


def _fx(p, name, me):
    o = bpy.data.objects.new(f"{p.name}.fx_{name}", me)
    p.col.objects.link(o)
    o.parent = p.root
    o.visible_shadow = False
    return o


def fire(p, name, base, out, height):
    """A sheet of flame standing on the line `base`, leaning along `out`, `height` mm tall (each per point)."""
    B, O = np.asarray(base, float), np.asarray(out, float)
    H = np.broadcast_to(height, len(B))
    k = 7
    V = np.concatenate([B + O * (H * j / (k - 1))[:, None] for j in range(k)])
    n = len(B)
    F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(k - 1) for i in range(n - 1)]
    me = bpy.data.meshes.new(f"{p.name}.fx_{name}")
    me.from_pydata([tuple(map(float, q)) for q in V], [], F)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(B, axis=0), axis=1))]
    uv = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        j, i = divmod(lp.vertex_index, n)
        uv.data[lp.index].uv = (run[i], j / (k - 1))
    me.materials.append(light("fire"))
    me.shade_smooth()
    return _fx(p, name, me)


def embers(p, name, line, count=60, rise=11.0, drift=3.0, size=0.17, seed=0):
    """Sparks that leave a line of points and rise in world space, on a loop."""
    me = bpy.data.meshes.new(f"{p.name}.fx_{name}")
    me.from_pydata([tuple(map(float, q)) for q in line], [(i, i + 1) for i in range(len(line) - 1)], [])
    o = _fx(p, name, me)
    up = p.root.matrix_world.to_3x3().inverted() @ Vector((0, 0, 1))
    g = bpy.data.node_groups.new("EMBERS " + o.name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes.new, g.links.new
    i, out = N("NodeGroupInput"), N("NodeGroupOutput")
    c, pts = N("GeometryNodeMeshToCurve"), N("GeometryNodeCurveToPoints")
    pts.inputs["Count"].default_value = count
    L(i.outputs[0], c.inputs[0])
    L(c.outputs[0], pts.inputs[0])

    def rnd(a, b, s, kind="FLOAT"):
        r = N("FunctionNodeRandomValue")
        r.data_type = kind
        q = [x for x in r.inputs if x.enabled]
        q[0].default_value, q[1].default_value = a, b
        [x for x in r.inputs if x.name == "Seed"][0].default_value = s + seed
        return [x for x in r.outputs if x.enabled][0]

    def m(op, a, b=0.0):
        q = N("ShaderNodeMath")
        q.operation = op
        for k, s in enumerate((a, b)):
            if isinstance(s, (int, float)):
                q.inputs[k].default_value = s
            else:
                L(s, q.inputs[k])
        return q.outputs[0]

    def scale(v, f):
        q = N("ShaderNodeVectorMath")
        q.operation = "SCALE"
        if isinstance(v, (tuple, Vector)):
            q.inputs[0].default_value = v
        else:
            L(v, q.inputs[0])
        L(f, q.inputs["Scale"])
        return q.outputs[0]

    def add(a, b):
        q = N("ShaderNodeVectorMath")
        L(a, q.inputs[0])
        L(b, q.inputs[1])
        return q.outputs[0]
    sec = N("GeometryNodeInputSceneTime").outputs["Frame"]
    turns = m("ROUND", rnd(1, 2.4, 3))
    life = m("FRACT", m("ADD", m("MULTIPLY", m("DIVIDE", sec, float(LOOP)), turns), rnd(0, 1, 1)))
    sway = m("SINE", m("ADD", m("MULTIPLY", life, 7.0), rnd(0, 6.28, 5)))
    move_ = add(scale(tuple(up), m("MULTIPLY", life, rnd(rise * 0.35, rise, 2))), scale(rnd((-drift,) * 3, (drift,) * 3, 4, "FLOAT_VECTOR"), life))
    move_ = add(move_, scale(rnd((-0.5,) * 3, (0.5,) * 3, 7, "FLOAT_VECTOR"), sway))
    sp = N("GeometryNodeSetPosition")
    L(pts.outputs[0], sp.inputs[0])
    L(move_, sp.inputs["Offset"])
    ico = N("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value, ico.inputs["Subdivisions"].default_value = size, 1
    inst = N("GeometryNodeInstanceOnPoints")
    L(sp.outputs[0], inst.inputs["Points"])
    L(ico.outputs[0], inst.inputs["Instance"])
    L(m("MULTIPLY", m("SINE", m("MULTIPLY", life, PI)), rnd(0.35, 1.0, 6)), inst.inputs["Scale"])
    mat = N("GeometryNodeSetMaterial")
    mat.inputs["Material"].default_value = light("ember")
    L(inst.outputs[0], mat.inputs[0])
    L(mat.outputs[0], out.inputs[0])
    o.modifiers.new("Embers", "NODES").node_group = g
    return o


def lamp(p, name, at, power, r=1.0, colour=None):
    d = bpy.data.lights.new(f"{p.name}.fx_{name}", "POINT")
    d.energy, d.color, d.shadow_soft_size = power, colour or TINTS[TINT][7], r
    o = _fx(p, name, d)
    o.location = at
    return o


# ---------------------------------------------------------------- Evensong, the scythe
def fist(p, up, c, grip=1.15):
    """A closed gauntlet round a haft: c is the haft's centre, `up` its direction (across the arm)."""
    out = np.array([0, 0, 1.0])
    side = np.cross(up, out)                    # +side is outboard on the left arm when up is -Y
    side = side if side[0] < 0 else -side
    M = axes(c, side, up, out)
    p.add("palm", *M(box(0.1, 0, -2.35, 3.0, 4.9, 2.6)), "dark", bevel=0.3)
    p.add("wrist", *revolve([(1.9, 0.6), (2.0, 1.2), (1.5, c[2] - 2.6)], 32), "steel", bevel=0)
    p.add("handplate", *M(box(1.85, 0, -2.3, 0.7, 5.2, 3.2, 0.8)), "enamel", bevel=0.2)
    p.add("handplate_gold", *M(box(2.0, 0, -3.55, 0.75, 5.5, 0.45)), "gold", bevel=0.12)
    R = grip + 0.62
    for i in range(4):
        y = -1.95 + 1.3 * i
        for k, (a0, a1) in enumerate(((-28, 38), (44, 112), (118, 190))):
            q = np.radians(np.linspace(a0, a1, 4))
            rings = []
            for a in q:
                d = np.array([math.cos(a), 0, math.sin(a)])
                rings.append(np.array([d * (R + s) + [0, y + t, 0] for s, t in ((-0.55, -0.55), (0.55, -0.55), (0.55, 0.55), (-0.55, 0.55))]))
            p.add(f"finger{i}{k}", *M(loft(rings)), "enamel", bevel=0.14)
        for a in (41, 115):
            d = np.array([math.cos(math.radians(a)), 0, math.sin(math.radians(a))]) * (R + 0.1)
            p.add(f"knuckle{i}{a}", *M(tube([d + [0, y - 0.6, 0], d + [0, y + 0.6, 0]], 0.62, 10)), "gold", bevel=0)
    q = np.radians(np.linspace(200, 285, 5))
    p.add("thumb", *M(tube([np.array([math.cos(a) * (R + 0.35), 2.2 - 0.5 * i, math.sin(a) * (R + 0.35)]) for i, a in enumerate(q)], 0.72, 8, taper=[0.8, 1, 1, 1, 1])), "enamel", bevel=0)


def rose(p, M, r=4.6, t=1.0, petals=8, name="rose"):
    """A rose window: gold rim and tracery on both faces, lit glass between."""
    p.add(name + "_rim", *M(cn.ring(r - 0.75, r, -t, t, c=0.25)), "gold", bevel=0)
    p.add(name + "_step", *M(cn.ring(r - 1.05, r - 0.7, -t * 0.72, t * 0.72, c=0.1)), "enamel", bevel=0)
    glow(p, name + "_glass", M(revolve([(r - 0.8, -0.28), (r - 0.8, 0.28)], 48)))
    bars = []
    for f in (1, -1):
        z = f * 0.42
        for k in range(petals):
            a = 2 * PI * k / petals
            e, s = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
            half = math.tan(PI / petals)
            poly = [(-half * 1.15 * 0.98, 1.15), (half * 1.15 * 0.98, 1.15)] + [(half * (r - 1.9) * math.cos(b) * 0.95, r - 1.9 + 0.85 * math.sin(b)) for b in np.linspace(0, PI, 7)]
            bars.append(loop([e * y + s * x + [0, 0, z] for x, y in poly], 0.17, 6))
    p.add(name + "_tracery", *M(join(*bars)), "gold", bevel=0)
    p.add(name + "_boss", *M(revolve([(0.2, -t - 0.25), (0.95, -t + 0.15), (1.2, -0.3), (1.2, 0.3), (0.95, t - 0.15), (0.2, t + 0.25)], 8)), "gold", bevel=0)


def evensong(seat, lean=12.0, turn=35.0, low=35.0, high=30.0):
    """lean: tips the haft outboard so that it stands upright on the bent arm. turn: swings the blade from forward to inboard."""
    p = Part("v3_evensong", COL, seat)
    cn.plug(p, "L", neck=1.0)
    a, b = math.radians(lean), math.radians(turn)
    up = np.array([-math.sin(a), -math.cos(a), 0.0])
    out = np.array([0, 0, 1.0])
    inb = np.cross(up, out)
    inb = inb if inb[0] > 0 else -inb
    c = np.array([0, 0, 5.4])
    fist(p, up, c)
    fwd = out * math.cos(b) + inb * math.sin(b)
    nrm = np.cross(fwd, up)
    H = axes(c, fwd, nrm * -1, up)               # haft frame: +Z up the haft, origin in the fist
    # haft: a slow-twisting octagon, bound in gold, with a wrapped grip above the hand
    zz = np.linspace(-low, high, 46)
    p.add("haft", *H(loft([ngon(1.12 if -9 < z < 16 else 1.0, 8, z, turn=z * 0.03) for z in zz])), "enamel", bevel=0, smooth=20)
    hel = np.linspace(0, 1, 90)
    for k, (z0, z1, n) in enumerate(((-31.5, -10, 3.2), (15.5, 27.5, 2.0))):
        for s in (0, PI):
            p.add(f"vine{k}{s:.0f}", *H(tube([(1.06 * math.cos(2 * PI * n * u + s), 1.06 * math.sin(2 * PI * n * u + s), z0 + (z1 - z0) * u) for u in hel], 0.2, 6)), "gold", bevel=0)
    p.add("wrap", *H(tube([(1.18 * math.cos(2 * PI * 9 * u), 1.18 * math.sin(2 * PI * 9 * u), 4.2 + 9.8 * u) for u in np.linspace(0, 1, 200)], 0.42, 6)), "crimson", bevel=0)
    for z, r in ((-32, 1.7), (-10, 1.6), (-3.4, 1.55), (3.5, 1.55), (14.6, 1.65), (28, 1.9)):
        p.add(f"band{z:.0f}", *H(cn.ring(0.8, r, z - 0.45, z + 0.45, c=0.18)), "gold", bevel=0)
    p.add("ferrule", *H(loft([ngon(1.25, 8, -low + 2.6), ngon(1.5, 8, -low + 1), ngon(0.9, 8, -low - 1.5), ngon(0.08, 8, -low - 6.5)])), "blade", bevel=0.05, smooth=20)
    # head: the rose window in the plane of the blade, a spire above it
    hc = c + up * (high + 4.2)
    R = axes(hc, fwd, up, np.cross(fwd, up))
    rose(p, R)
    p.add("socket_head", *H(loft([ngon(1.3, 8, high - 2.5), ngon(2.0, 8, high - 1.0), ngon(1.5, 8, high + 0.4)])), "gold", bevel=0.06, smooth=20)
    body, gold = spire(11, 1.5, 8)
    S = along(hc + up * 4.3, up, fwd)
    p.add("spire", *S(body), "enamel", bevel=0)
    p.add("spire_gold", *S(gold), "gold", bevel=0)
    # blade, drawn in the plane (x forward, y up) with the window's centre as origin
    u = np.linspace(0, 1, 44)
    spine = bez([(2.6, 4.4), (15, 12.5), (31, 9.0), (39, -9.5)], u)
    edge = bez([(3.6, -3.6), (13, 3.2), (27, 2.6), (39, -9.5)], u)
    thick = np.interp(u, [0, 0.1, 0.8, 1], [0.95, 0.85, 0.5, 0.07])

    def ring(i):
        s, e, t = spine[i], edge[i], thick[i]
        q = [(0, 0.55), (0.1, 1), (0.66, 0.8), (0.99, 0.10)]
        P = [np.r_[s + (e - s) * k, t * w] for k, w in q]
        return np.array(P + [x * [1, 1, -1] for x in P[::-1]])
    blade = p.add("blade", *R(loft([ring(i) for i in range(len(u))])), "blade", bevel=0, smooth=14)
    # black enamel body, bright cutting bevel
    blade.data.materials.append(lib.material("enamel"))
    So, Eo = (R((np.c_[q, 0 * u], []))[0] for q in (spine, edge))
    for f in blade.data.polygons:
        q = np.array(f.center)
        ds, de = np.linalg.norm(So - q, axis=1).min(), np.linalg.norm(Eo - q, axis=1).min()
        f.material_index = 0 if de < 0.55 * ds else 1
    cuts, frames, panes = [], [], []
    at = lambda C, k: np.array([np.interp(k, u, C[:, j]) for j in (0, 1)])
    for k, w, h in ((0.135, 1.2, 4.5), (0.235, 1.12, 4.3), (0.332, 1.0, 3.9), (0.425, 0.88, 3.4), (0.515, 0.74, 2.9), (0.60, 0.6, 2.3)):
        s, e = at(spine, k), at(edge, k)
        y = unit(s - e)
        x = np.array([y[1], -y[0]])
        o = e + (s - e) * 0.30
        poly = [o + x * m + y * n for m, n in lancet_poly(w, h)]
        t = np.interp(k, u, thick)
        cuts.append(R(prism(poly, -3, 3)))
        big = [o + x * m * 1.12 + y * (n * 1.04 - 0.1) for m, n in lancet_poly(w, h)]
        panes.append(R(prism(big, -t * 0.42, t * 0.42)))
        for f in (1, -1):
            frames.append(R(loop([np.r_[q, f * t * 0.92] for q in poly], 0.2)))
            frames.append(R(tube([np.r_[o + y * 0.05, f * t * 0.72], np.r_[o + y * h * 0.93, f * t * 0.72]], 0.13, 6)))
    rf.boolean(blade, cuts)
    blade.data.shade_smooth()
    blade.data.set_sharp_from_angle(angle=math.radians(14))
    glow(p, "panes", join(*panes))
    p.add("tracery", *join(*frames), "gold", bevel=0)
    # gilded spine with a cathedral roofline of pinnacles
    back = np.c_[spine, np.zeros(len(u))]
    p.add("spine", *R(tube(back[:-2], 1.0, 8, taper=np.interp(u[:-2], [0, 0.9, 1], [1, 0.55, 0.2]))), "gold", bevel=0)
    T = np.gradient(spine, axis=0)
    pins, tips = [], []
    for k in np.linspace(0.13, 0.80, 9):
        t = unit(at(T, k))
        n = np.array([-t[1], t[0]])
        o = np.r_[at(spine, k) + n * 0.4, 0]
        bd, gd = spire(4.6 - 3.0 * k, 0.75 - 0.35 * k, 6, cross=False)
        W = along(o, np.r_[n, 0], np.r_[t, 0])
        pins.append(R(W(bd)))
        tips.append(R(W(gd)))
    p.add("pinnacles", *join(*pins), "enamel", bevel=0)
    p.add("pinnacles_gold", *join(*tips), "gold", bevel=0)
    # the burning edge
    E = np.c_[edge, np.zeros(len(u))]
    glow(p, "hot_edge", R(tube((E + np.c_[unit_rows(edge - spine) * 0.02, np.zeros(len(u))])[1:], 0.24, 6, taper=np.interp(u[1:], [0, 0.9, 1], [1, 0.8, 0.3]))), "hot")
    # three swept feathers balance the blade
    for i, (ang, ln) in enumerate(((168, 13.5), (190, 11.5), (212, 9.0))):
        q = math.radians(ang)
        d = np.array([math.cos(q), math.sin(q)])
        n = np.array([-d[1], d[0]])
        v = np.linspace(0, 1, 12)
        mid = d * 4.0 + d * (ln * v)[:, None] - n * (1.9 * v ** 2)[:, None]
        half = np.interp(v, [0, 0.25, 0.8, 1], [0.8, 1.25, 0.6, 0.03])
        rings = [np.array([np.r_[m + n * w, 0], np.r_[m, 0.42 * (1.05 - s)], np.r_[m - n * w, 0], np.r_[m, -0.42 * (1.05 - s)]]) for m, w, s in zip(mid, half, v)]
        p.add(f"feather{i}", *R(loft(rings)), "blade", bevel=0, smooth=12)
        p.add(f"quill{i}", *R(tube([np.r_[m, 0] for m in mid[:9]], 0.46, 6, taper=np.linspace(1, 0.35, 9))), "gold", bevel=0)
    # crimson streamers from the neck of the haft
    for i, (ln, ph, w) in enumerate(((19, 0.0, 1.35), (15, 1.7, 1.05))):
        v = np.linspace(0, 1, 26)
        path = [c + up * (high - 3.2 - 0.9 * ln * k) - fwd * (1.0 + 5.2 * k ** 0.8 + 0.9 * math.sin(6 * k + ph)) + nrm * ((i - 0.5) * 1.2 + 1.3 * math.sin(4.5 * k + ph) * k) for k in v]
        sd = np.array([unit(nrm + 0.5 * fwd * math.sin(5 * k + ph)) for k in v])
        p.add(f"streamer{i}", *ribbon(path, sd, w * np.interp(v, [0, 0.1, 0.85, 1], [0.6, 1, 1, 0.15])), "crimson", bevel=0)
    # screen only: flame along the edge, sparks, and the light they throw
    world = lambda Q: R((Q, []))[0]
    o2 = unit_rows(edge - spine)
    fire(p, "flame", world(E), (np.c_[o2, 0 * u] @ np.stack([fwd, up, np.cross(fwd, up)])), np.interp(u, [0, 0.15, 0.7, 1], [1.5, 3.6, 4.6, 2.5]))
    embers(p, "sparks", world(E), 90, rise=15, drift=4)
    lamp(p, "rose_light", hc + np.cross(fwd, up) * 3, 900)
    lamp(p, "rose_light2", hc - np.cross(fwd, up) * 3, 900)
    lamp(p, "edge_light", world(E[24:25] + [0, -2.5, 0])[0], 1500, 2.0)
    return p


# ---------------------------------------------------------------- Dies Irae, the organ cannon
def dies_irae(seat):
    """Top is -Y (up when the arm is level). A chapel for a breech, five organ pipes over one great bore."""
    p = Part("v3_dies_irae", COL, seat)
    cn.plug(p, "H", neck=1.4)
    p.add("neck", *loft([ngon(2.7, 8, 1.2), ngon(3.2, 8, 2.2), ngon(3.2, 8, 4.4)]), "steel", bevel=0.1, smooth=20)
    p.add("neck_gold", *cn.ring(2.2, 3.55, 2.6, 3.4), "gold", bevel=0)

    # the chapel: gabled hall, ridge along the arm
    def hall(z, w=3.9, y0=3.4, y1=-2.6, peak=-6.6):
        return np.array([[-w + 0.7, y0, z], [w - 0.7, y0, z], [w, y0 - 0.7, z], [w, y1, z], [0, peak, z], [-w, y1, z], [-w, y0 - 0.7, z]], float)
    nave = p.add("nave", *loft([hall(4.0, 3.3, 2.9, -2.1, -5.6), hall(4.8), hall(17.0), hall(17.8, 3.4, 3.0, -2.2, -5.8)]), "enamel", bevel=0.15)
    for z in (4.9, 8.95, 13.0, 17.05):
        a, b = hall(z - 0.35), hall(z + 0.35)
        k = np.array([1.075, 1.06, 1])
        p.add(f"rib{z:.0f}", *loft([a * k, b * k]), "gold", bevel=0.12)
    p.add("ridge", *tube([(0, -6.75, 4.6), (0, -6.75, 17.4)], 0.42, 8), "gold", bevel=0)
    pins, tips = [], []
    for z in (4.9, 8.95, 13.0, 17.05):
        for x, y, h, r in ((0, -6.9, 4.6, 0.7), (3.95, -2.8, 3.4, 0.55), (-3.95, -2.8, 3.4, 0.55)):
            b, g = spire(h, r, 6, cross=False)
            W = along((x, y, z), (0, -1, 0), (0, 0, 1))
            pins.append(W(b))
            tips.append(W(g))
    p.add("pinnacles", *join(*pins), "enamel", bevel=0)
    p.add("pinnacles_gold", *join(*tips), "gold", bevel=0)
    cuts, panes, bars = [], [], []
    for s in (1, -1):                               # three lit windows a side
        for z in (6.95, 11.0, 15.05):
            W = axes((s * 3.9, 2.0, z), (0, 0, 1), (0, -1, 0), (s, 0, 0))
            poly = lancet_poly(1.12, 4.3)
            cuts.append(W(prism(poly, -0.8, 1.0)))
            panes.append(W(prism([(x * 1.03, y * 1.02 - 0.05) for x, y in poly], -0.75, -0.42)))
            bars += [W(loop([np.r_[q, 0.05] for q in poly], 0.2)), W(tube([(0, 0, -0.25), (0, 4.0, -0.25)], 0.14, 6)),
                     W(tube([(-1.05, 1.9, -0.25), (1.05, 1.9, -0.25)], 0.14, 6))]
    rf.boolean(nave, cuts)
    nave.data.set_sharp_from_angle(angle=math.radians(30))
    glow(p, "panes", join(*panes))
    p.add("tracery", *join(*bars), "gold", bevel=0)

    # the great bore and its muzzle
    bore = lambda R, r, z0, z1, deep, n=32: revolve([(R, z0), (R, z1 - 0.2), (R - 0.2, z1), (r + 0.12, z1), (r, z1 - 0.15), (r, z1 - deep)], n)
    p.add("great", *move(bore(2.15, 1.5, 17.5, 41.0, 9.0), at=(0, 1.0, 0)), "steel", bevel=0, smooth=30)
    p.add("great_flutes", *join(*[tube([(1.98 * math.cos(a), 1.0 + 1.98 * math.sin(a), 20.0), (1.98 * math.cos(a), 1.0 + 1.98 * math.sin(a), 38.0)], 0.27, 6) for a in np.arange(12) * PI / 6]), "enamel", bevel=0)
    p.add("bell", *move(revolve([(2.0, 37.6), (2.35, 38.2), (2.7, 40.0), (3.5, 42.6), (3.75, 43.2), (3.45, 43.5), (3.1, 43.0), (2.3, 41.0), (1.6, 40.6), (1.6, 38.0)], 40), at=(0, 1.0, 0)), "gold", bevel=0, smooth=30)
    glow(p, "great_fire", move(revolve([(1.46, 33.4), (1.46, 33.9)], 28), at=(0, 1.0, 0)), "hot")
    glow(p, "great_lining", move(cn.ring(1.36, 1.56, 32.6, 40.4, n=32, c=0.05), at=(0, 1.0, 0)), "hot")
    crown = []
    for k in range(8):                              # a crown of thorns at the mouth
        a = 2 * PI * k / 8 + PI / 8
        d = np.array([math.cos(a), math.sin(a), 0])
        o = np.array([0, 1.0, 0])
        crown.append(tube([o + d * 2.5 + [0, 0, 39.0], o + d * 3.9 + [0, 0, 41.6], o + d * 4.5 + [0, 0, 44.4], o + d * 4.15 + [0, 0, 47.2]], 0.5, 6, taper=[0.8, 1, 0.7, 0.08]))
    p.add("crown", *join(*crown), "blade", bevel=0)

    # the organ: five speaking pipes, longest in the middle
    pipes = ((0, -3.9, 38.0, 1.28), (2.55, -2.75, 33.0, 1.12), (-2.55, -2.75, 33.0, 1.12), (4.35, -0.55, 28.0, 0.98), (-4.35, -0.55, 28.0, 0.98))
    mouths, lips, hot = [], [], []
    for i, (x, y, z1, R) in enumerate(pipes):
        z0 = 16.5 if abs(x) < 4 else 15.0
        o = p.add(f"pipe{i}", *move(bore(R, R - 0.36, z0, z1, 5.0, 24), at=(x, y, 0)), "gold" if i in (0, 3, 4) else "steel", bevel=0, smooth=30)
        d = unit((x, y - 1.0, 0))                   # each pipe's mouth faces away from the great bore
        t = np.cross([0, 0, 1.0], d)
        W = axes((x, y, z0 + 5.5), t, (0, 0, 1), d)
        poly = lancet_poly(R * 0.55, 3.4)
        rf.boolean(o, [W(prism(poly, R * 0.45, R + 1))])
        o.data.set_sharp_from_angle(angle=math.radians(30))
        mouths.append(W(prism([(q * 0.97, h) for q, h in poly], R * 0.30, R * 0.52)))
        lips.append(W(loop([(q, h, math.sqrt(max((R + 0.02) ** 2 - q * q, 0))) for q, h in poly], 0.13)))
        hot.append(move(revolve([(R - 0.37, z1 - 4.6), (R - 0.37, z1 - 4.2)], 20), at=(x, y, 0)))
        for z in (z0 + 4.2, z1 - 0.9):
            p.add(f"pipe_band{i}{z:.0f}", *move(cn.ring(R - 0.2, R + 0.26, z - 0.35, z + 0.35, n=28, c=0.1), at=(x, y, 0)), "gold" if i not in (0, 3, 4) else "enamel", bevel=0)
    glow(p, "mouths", join(*mouths))
    p.add("lips", *join(*lips), "gold", bevel=0)
    glow(p, "pipe_fire", join(*hot), "hot")

    # two pointed arches tie the pipes to the bore, with flying buttresses back to the chapel
    for z, n in ((25.6, "a"), (31.5, "b")):
        w = 5.6 if n == "a" else 4.1
        arch = [(w * math.cos(q) ** 0.9, -0.4 - (5.6 if n == "a" else 5.9) * math.sin(q)) for q in np.linspace(0, PI / 2, 9)]
        out = [(w * 0.62, 3.6), (w, 1.6)] + arch + [(-x, y) for x, y in arch[-2::-1]] + [(-w, 1.6), (-w * 0.62, 3.6)]
        p.add(f"tie_{n}", *prism(out, z - 0.45, z + 0.45), "enamel", bevel=0.12)
        p.add(f"tie_gold_{n}", *join(*[loop([np.r_[q, z + f * 0.45] for q in out], 0.24) for f in (1, -1)]), "gold", bevel=0)
    fly = []
    for s in (1, -1):
        for y0, y1, z1 in ((-2.6, -1.8, 25.4), (2.2, 1.8, 25.4)):
            fly.append(tube(bez([(s * 4.0, y0, 13.2), (s * 7.4, y0 * 1.15, 17.5), (s * 6.6, y1, 22.5), (s * 5.4, y1, z1)], np.linspace(0, 1, 14)), 0.46, 8))
    p.add("buttresses", *join(*fly), "gold", bevel=0)

    # below: the bellows drum, a parchment seal and a crimson pennant
    p.add("drum", *axes((0, 4.6, 10.9), (0, 1, 0), (0, 0, 1), (1, 0, 0))(revolve([(2.2, -2.6), (2.6, -2.2), (2.6, 2.2), (2.2, 2.6)], 32)), "lacquer", bevel=0)
    for x in (-2.1, 0, 2.1):
        p.add(f"drum_band{x:.0f}", *axes((x, 4.6, 10.9), (0, 1, 0), (0, 0, 1), (1, 0, 0))(cn.ring(2.0, 2.85, -0.3, 0.3)), "gold", bevel=0)
    v = np.linspace(0, 1, 24)
    for i, (z, ln, w, m) in enumerate(((21.0, 15.0, 1.7, "crimson"), (22.9, 10.0, 0.95, "bone"))):
        path = [(0.4 * math.sin(4 * k + i), 2.7 + ln * k, z - 3.2 * k * k + 0.7 * math.sin(5.5 * k + i)) for k in v]
        p.add(f"pennant{i}", *ribbon(path, [unit((1, 0, 0.25 * math.sin(5 * k + i))) for k in v], w * np.interp(v, [0, 0.8, 1], [1, 1, 0.12]), 0.35), m, bevel=0)

    # screen only
    a = np.linspace(0, 2 * PI, 40)
    c = np.c_[np.cos(a), np.sin(a), 0 * a]
    for j, (r, h, sp) in enumerate(((1.2, 13.0, 0.10), (2.4, 7.5, 0.30))):
        fire(p, f"breath{j}", c * r + [0, 1.0, 41.0], unit_rows(c * sp + [0, 0, 1.0]), h)
    for i, (x, y, z1, R) in enumerate(pipes):
        fire(p, f"tongue{i}", c * R * 0.55 + [x, y, z1 - 0.8], unit_rows(c * 0.08 + [0, 0, 1.0]), 5.0)
    embers(p, "sparks", c * 2.6 + [0, 1.0, 42.5], 80, rise=17, drift=6, seed=20)
    embers(p, "sparks2", [(x, y, z1) for x, y, z1, R in sorted(pipes)], 40, rise=11, drift=3, seed=40)
    lamp(p, "muzzle_light", (0, 1.0, 46), 5000, 1.5)
    lamp(p, "nave_light", (6.5, 0, 11), 1300)
    lamp(p, "nave_light2", (-6.5, 0, 11), 1300)
    return p


def unit_rows(v):
    return v / (np.linalg.norm(v, axis=1)[:, None] + 1e-9)


ELBOW = ("dies_irae",)          # these take the elbow socket; the rest take the wrist
