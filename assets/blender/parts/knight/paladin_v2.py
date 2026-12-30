"""The hand-built Paladin (no Meshy): blockout, on the shared connector. Run inside Blender, one stage at a time.

    import run; run.stage("legs")      # see run.py

World coordinates, print mm: 1 unit = 1 mm, forward -Y, the walker's left +X. Limbs are written in their own joint frame
(z = 0 at the joint, down the bone is negative); items are written in the connector's seat frame (+Z out of the socket).
"""
import math

import numpy as np
from mathutils import Matrix

import connector as cn
from lib import (Form, Part, box, frame, join, lancet, loft, material, mirror_of, move, ngon, plate, revolve,  # noqa: F401
                 seat_frame, spire, tube)

J = {  # joints, left side
    "pelvis": (0, 0, 50.5), "chest": (0, 0, 63.5), "neck": (0, -2.5, 71.5), "shoulder": (17, 0, 66.5), "elbow": (24, 0.8, 53.6),
    "hip": (9.5, -1, 48), "knee": (12.8, -2.8, 28.6), "ankle": (16.2, -1.4, 8.6),
}
REST_BEND = 20.0                # the elbow at rest; the hinge axis is the upper arm's own X, so barrel and cheeks stay coaxial
ELBOW_SEAT = 4.2                # elbow axis to the H seat
FOREARM = 11.2                  # H seat to the L (wrist) seat
SHOULDER_SEAT = (9.2, 3.6, 76.0)
TILT = Matrix.Translation(J["shoulder"]) @ Matrix.Translation((1.0, 0, 0)) @ Matrix.Rotation(math.radians(-9), 4, "Y")     # the pauldrons lift at the outside


def v(a):
    return np.array(J[a], float) if isinstance(a, str) else np.array(a, float)


def flip(dz):
    """Seat frame (+Z out) into a limb frame whose bone runs down -Z, seat at -dz."""
    return lambda VF: (np.asarray(VF[0]) * [-1, 1, -1] + [0, 0, -dz], VF[1])


def shift(*d):
    return lambda VF: (np.asarray(VF[0]) + np.array(d, float), VF[1])


def bored(form, z1, r, deep, nz=14, n=48, z0=None):
    """A form's solid with a round blind bore in its far (z1) end, to take a socket housing."""
    z0 = form.K[0, 0] if z0 is None else z0
    th = np.arange(n) / n * 2 * math.pi
    rings = [form.raw(th, np.full(n, z)) for z in np.linspace(z0, z1, nz)]
    return loft(rings + [ngon(r, n, z1), ngon(r, n, z1 - deep)])


def disc(r, x0, x1, c=0.25, n=36):
    """A chamfered disc whose axis is X (hinge barrels and caps)."""
    V, F = revolve([(r - c, x0), (r, x0 + c), (r, x1 - c), (r - c, x1)], n)
    return np.stack([V[:, 2], V[:, 1], -V[:, 0]], -1), F


def at(VF, *d):
    return shift(*d)(VF)


# ---------------------------------------------------------------- legs
def hip_dirs():
    return v("knee") - v("hip"), v("ankle") - v("knee")


def thigh():
    d, _ = hip_dirs()
    L = np.linalg.norm(d)
    p = Part("thigh", "LEGS", frame(J["hip"], down=d))
    p.add("ball", *revolve([(3.0 * math.sin(a), -3.0 * math.cos(a)) for a in np.linspace(0.05, math.pi - 0.05, 16)], 32), "steel", bevel=0)
    f = Form([(-L + 3.0, 2.8, 2.9, 0, 0, 0.1), (-15, 3.4, 3.6, 0.1, 0, 0.3), (-9.5, 4.0, 4.3, 0.4, 0.1, 0.5), (-4, 4.1, 4.4, 0.6, 0.1, 0.5),
              (-0.4, 3.3, 3.6, 0.5, 0, 0.2)])
    p.add("frame", *f.solid(off=-0.35), "dark")
    plate(p, "cuisse", f.grid(-66, 62, lambda s: -15.2 + 1.2 * abs(s), lancet(-7.0, 1.4), 0.0), 0.5, trim=0.6)
    plate(p, "outer", f.grid(70, 158, lambda s: -14.8 + 1.8 * abs(s), lancet(-5.0, 1.2), 0.0, nu=16), 0.45, trim=0.5)
    plate(p, "inner", f.grid(-160, -74, -14.2, -4.0, 0.0, nu=16), 0.35, trim=0.4)
    plate(p, "back", f.grid(166, 192, -14.0, -4.0, 0.0, nu=8), 0.4, "steel", trim=0)
    band = Form([(-L + 3.0, 3.1, 3.2), (-L + 4.0, 3.4, 3.6, 0.05, 0, 0.2)])
    p.add("knee_cuff", *band.solid(nz=3), "gold")
    p.add("tongue", *at(disc(2.3, -1.25, 1.25), 0, 0, -L), "steel", bevel=0)
    p.add("tongue_neck", *box(0, 0, -L + 2.4, 2.4, 3.4, 3.2), "steel", bevel=0.15)
    return p


def shin():
    d0, d = hip_dirs()
    L = np.linalg.norm(d)
    p = Part("shin", "LEGS", frame(J["knee"], down=d))
    for x0, x1, r, m in ((1.4, 3.0, 2.4, "steel"), (-3.0, -1.4, 2.4, "steel"), (3.0, 4.1, 2.7, "enamel"), (-4.1, -3.0, 2.7, "enamel"), (4.1, 4.5, 1.7, "gold"), (-4.5, -4.1, 1.7, "gold")):
        p.add(f"hinge{x0:+.0f}{m}", *disc(r, x0, x1), m, bevel=0)
    f = Form([(-L - 0.3, 4.5, 4.8, 0, -0.2, 0.7), (-L + 2.6, 3.4, 3.7, 0, 0.1, 0.6), (-12, 3.6, 4.1, 0, 0.5, 0.7), (-7, 4.2, 4.9, 0.1, 0.9, 0.9),
              (-3.6, 3.7, 4.3, 0, 0.5, 0.6), (-1.6, 2.8, 3.0, 0, 0, 0.2)])
    p.add("frame", *f.solid(z1=-2.7, off=-0.35, nz=20), "dark")
    plate(p, "greave", f.grid(-72, 72, lambda s: -L + 0.6 - 0.8 * (1 - abs(s)), lancet(-6.2, 2.4), 0.0, nv=20), 0.55, trim=0.6)
    plate(p, "calf_out", f.grid(80, 172, -L + 0.8, lancet(-5.2, 2.4), 0.0, nu=16, nv=20), 0.5, trim=0.5)
    plate(p, "calf_in", f.grid(-172, -80, -L + 0.8, lancet(-5.2, 2.4), 0.0, nu=16, nv=20), 0.45, trim=0.45)
    k = Form([(-7.5, 3.3, 4.0, 0, 0.2, 1.5), (-3, 4.3, 4.6, 0, -0.1, 1.9), (0.5, 4.4, 4.6, 0, -0.3, 2.1), (4.8, 3.6, 3.9, 0, -0.2, 1.3)])
    plate(p, "poleyn", k.grid(-68, 68, lambda s: -2.6 - 4.4 * (1 - abs(s) ** 1.2), lancet(1.2, 3.2, 1.3), 0.45), 0.65, trim=0.7, trim_h=0.3)
    plate(p, "poleyn_boss", k.grid(-22, 22, lambda s: -1.0 - 2.6 * (1 - abs(s)), lancet(0.6, 2.0), 1.1, nu=12, nv=10), 0.4, "lacquer", trim=0.4)
    wing = Form([(-3, 4.9, 3.6), (0, 5.1, 3.4), (3, 4.8, 3.2)])
    plate(p, "poleyn_wing", wing.grid(68, 132, lambda s: -0.6 - 2.0 * (1 - abs(s)), lancet(0.6, 1.8), 0.0, nu=12, nv=10), 0.5, trim=0.45)
    return p


def foot():
    a = v("ankle")
    m = np.eye(4)                       # local +Z forward along the ground, local -Y up, turned out 15 degrees
    c, s = math.cos(math.radians(15)), math.sin(math.radians(15))
    m[:3, 2], m[:3, 1] = (s, -c, 0), (0, 0, -1)
    m[:3, 0] = np.cross(m[:3, 1], m[:3, 2])
    m[:3, 3] = (a[0], a[1], 0)
    p = Part("foot", "LEGS", Matrix(m.tolist()))

    def ground(VF):
        V = np.array(VF[0])
        V[:, 1] = np.minimum(V[:, 1], 0)
        return V, VF[1]
    f = Form([(-5.4, 2.0, 3.0), (-3, 3.2, 5.6), (0.2, 3.6, 6.4), (4, 3.9, 4.9, 0, 0, 0.3), (8, 3.6, 3.3, 0, 0, 0.5), (11, 2.4, 2.1, 0, 0, 0.5), (13.4, 0.5, 0.8, 0, 0, 0.2)])
    p.add("sole", *ground(f.solid(off=-0.3, nz=22)), "dark")
    for i, (z0, z1) in enumerate(((9.0, 12.9), (6.4, 9.6), (3.8, 7.0), (1.4, 4.4))):     # lames, toe first, each over the next
        P, N = f.grid(-80, 80, lambda s: z0 - 0.7 * (1 - abs(s)), lancet(z1, 0.35), 0.08 * i, nu=20, nv=6)
        plate(p, f"lame{i}", (P, N), 0.45, trim=0.42, trim_h=0.18)
    plate(p, "heel", f.grid(-82, 82, -5.0, -1.6, 0.0, nu=20, nv=8), 0.45, trim=0.5)
    up = Form([(0, 2.2, 2.2), (9, 2.0, 2.0)])
    V, F = up.solid(z0=0, z1=6.6)
    p.add("ankle", np.stack([V[:, 0], -V[:, 2] - 4.0, V[:, 1]], -1), F, "steel")
    return p


# ---------------------------------------------------------------- body
def pelvis():
    p = Part("pelvis", "BODY", Matrix.Translation(J["pelvis"]), J["pelvis"])
    f = Form([(43.4, 1.6, 2.4, 0, -0.4, 0.6), (46, 3.6, 3.8, 0, -0.3, 0.6), (49.5, 6.2, 4.8, 0, 0, 0.6), (52.4, 7.2, 5.2, 0, 0, 0.6), (54.6, 6.4, 4.8, 0, 0, 0.4)])
    p.add("hull", *f.solid(), "dark")
    b = Form([(52.0, 7.6, 5.6, 0, 0, 0.7), (54.2, 7.4, 5.4, 0, 0, 0.7)])
    p.add("belt", *b.solid(), "enamel", bevel=0.2)
    for z in (51.9, 53.9):
        g = Form([(z, 7.85, 5.85, 0, 0, 0.75), (z + 0.55, 7.8, 5.8, 0, 0, 0.75)])
        p.add(f"belt_gold{z:.0f}", *g.solid(nz=2), "gold")
    for s in (1, -1):
        p.add(f"hip{s:+d}", *at(disc(3.3, 3.5, 6.6), 0, -1, 48) if s > 0 else at(disc(3.3, -6.6, -3.5), 0, -1, 48), "steel", bevel=0)
    sk = Form([(37, 17.4, 9.3, 0, -0.8), (43, 16.8, 9.0, 0, -0.7), (49, 13.3, 7.9, 0, -0.3), (53.6, 7.9, 5.8)])
    for s in (1, -1):
        def g(a, b):
            return (a, b) if s > 0 else (-b, -a)
        t = "L" if s > 0 else "R"
        plate(p, "tasset_front" + t, sk.grid(*g(27, 64), lambda q: 43.0 - 4.2 * (1 - abs(q) ** 1.3), 52.8, 0.0, nu=16), 0.6, trim=0.6)
        plate(p, "tasset_side" + t, sk.grid(*g(69, 112), lambda q: 41.6 - 4.4 * (1 - abs(q) ** 1.3), 52.8, 0.0, nu=16), 0.6, trim=0.6)
        plate(p, "tasset_back" + t, sk.grid(*g(117, 153), lambda q: 43.6 - 3.6 * (1 - abs(q) ** 1.3), 52.8, 0.0, nu=16), 0.6, trim=0.6)
    plate(p, "tabard", cloth(lambda u, w: (3.9 * u * (1 + 0.10 * w), -7.0 - 1.0 * w - (0.25 + 0.7 * w) * 0.5 * math.sin(u * 5.5 + 1.0), 53.0 - 29.5 * w),
                             hem=lambda u: 0.90 + 0.10 * (1 - abs(u)) + 0.02 * math.sin(u * 23)), 0.5, "crimson", trim=0.4, trim_h=0.12)
    plate(p, "tabard_back", cloth(lambda u, w: (-4.2 * u * (1 + 0.15 * w), 6.6 + 1.6 * w + (0.3 + 0.8 * w) * 0.5 * math.sin(u * 6.0), 52.6 - 26 * w),
                                  hem=lambda u: 0.92 + 0.06 * math.sin(u * 9) + 0.03 * math.sin(u * 27)), 0.5, "crimson", trim=0.4, trim_h=0.12)
    bk = Form([(45, 8, 7.0, 0, -0.3, 1.0), (55, 8, 6.4, 0, 0, 1.0)])
    plate(p, "buckle", bk.grid(-31, 31, lambda q: 51.2 - 4.4 * (1 - abs(q) ** 1.2), lancet(53.4, 1.6), 0.6, nu=16), 0.7, "enamel", trim=0.6, trim_h=0.3)
    return p


def cloth(fn, hem=None, nu=20, nv=26):
    """Grid of a hanging cloth: fn(u in -1..1, w in 0..1) gives a point; hem(u) is where w ends."""
    u, w = np.linspace(-1, 1, nu + 1), np.linspace(1, 0, nv + 1)
    P = np.array([[fn(a, b * (hem(a) if hem else 1)) for b in w] for a in u], float)
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    return P, N / np.linalg.norm(N, axis=-1)[..., None]


def torso():
    p = Part("torso", "BODY", Matrix.Translation(J["chest"]), J["chest"])
    for i, z in enumerate((54.4, 55.8, 57.2)):
        w = Form([(z, 5.0 + 0.25 * i, 4.1 + 0.15 * i, 0, 0, 0.4), (z + 0.65, 5.5 + 0.25 * i, 4.5 + 0.15 * i, 0, 0, 0.5), (z + 1.3, 5.0 + 0.25 * i, 4.1 + 0.15 * i, 0, 0, 0.4)])
        p.add(f"waist{i}", *w.solid(nz=5), "steel" if i % 2 else "dark")
    f = Form([(57.6, 5.0, 4.2, 0, 0, 0.6), (60, 6.5, 5.1, 0, -0.3, 1.3), (64, 9.3, 6.2, 0, -0.5, 2.1), (68, 11.5, 6.6, 0, -0.3, 2.0), (70.4, 9.8, 5.9, 0, 0.1, 0.9), (71.8, 6.4, 4.8, 0, 0.2, 0)])
    p.add("hull", *f.solid(off=-0.3, nz=22), "dark")
    for s in (1, -1):
        def g(a, b):
            return (a, b) if s > 0 else (-b, -a)
        t = "L" if s > 0 else "R"
        plate(p, "pectoral" + t, f.grid(*g(21, 82), lambda q: 62.4 - 1.4 * (1 - s * q) / 2, lambda q: 70.7 - 1.6 * (1 + s * q) / 2, 0.0), 0.7, trim=0.65, trim_h=0.28)
        plate(p, "flank" + t, f.grid(*g(26, 118), lambda q: 58.4, lambda q: 61.4 - 1.2 * (1 - s * q) / 2 + 1.0 * (1 + s * q) / 2, 0.0), 0.5, trim=0.45)
        plate(p, "back" + t, f.grid(*g(122, 176), 59.0, 71.4, 0.0), 0.6, trim=0.55)
        p.add("shoulder_axle" + t, *at(disc(2.8, 8.0, 14.2) if s > 0 else disc(2.8, -14.2, -8.0), 0, 0, 66.5), "steel", bevel=0)
    win = (lambda q: 60.2 - 1.4 * (1 - abs(q)), lancet(64.0, 4.6, 1.15))
    plate(p, "window", f.grid(-15, 15, *win, 0.05, nu=16), 0.12, "glow", trim=0.7, trim_h=0.55)
    P, N = f.grid(-15, 15, *win, 0.35, nu=16)
    arc = []                         # three small lancets over two mullions
    for i in range(17):
        j = 8.0 + 3.2 * (1 - abs(((i * 3 / 16) % 1) * 2 - 1)) ** 0.7 if i < 16 else 8.0
        k = int(j)
        arc.append(P[i, k] * (1 - j + k) + P[i, k + 1] * (j - k))
    p.add("tracery", *join(tube(arc, 0.17, 6), tube(P[5, :9], 0.2, 6), tube(P[11, :9], 0.2, 6), tube(P[8, 11:], 0.17, 6)), "gold", bevel=0)
    plate(p, "plackart", f.grid(-24, 24, lambda q: 58.4 - 1.0 * (1 - abs(q)), lambda q: 59.8 - 1.5 * (1 - abs(q)) + 0.4, 0.2, nu=12, nv=6), 0.6, trim=0.4)
    c = Form([(70.6, 9.0, 6.6, 0, -0.2, 1.2), (72.6, 6.6, 5.9, 0, -0.6, 1.2), (74.6, 5.6, 5.6, 0, -0.7, 0.9), (77.4, 6.2, 6.0, 0, -0.5, 0.5)])
    plate(p, "gorget_front", c.grid(-74, 74, lambda q: 70.8 - 1.8 * (1 - abs(q) ** 1.2), lambda q: 71.6 + 1.3 * abs(q), 0.25), 0.55, trim=0.5)
    plate(p, "gorget_back", c.grid(82, 278, lambda q: 71.0, lambda q: 73.6 + 3.2 * (1 - abs(q) ** 2.2), 0.1, nu=32), 0.55, trim=0.55)
    # reliquary pack: a chapel wall on the back, two tall spires and a lancet arch behind the helm
    pk = Form([(58.5, 4.6, 2.4, 0, 8.2, 0, 5), (61, 6.0, 3.0, 0, 8.4, 0, 5), (72, 6.2, 3.0, 0, 8.4, 0, 5), (74, 5.0, 2.4, 0, 8.3, 0, 5)])
    p.add("pack", *pk.solid(), "enamel", bevel=0.25)
    for z in (61.2, 71.4):
        g_ = Form([(z, 6.35, 3.2, 0, 8.4, 0, 5), (z + 0.7, 6.35, 3.2, 0, 8.4, 0, 5)])
        p.add(f"pack_gold{z:.0f}", *g_.solid(nz=2), "gold")
    for s in (1, -1):
        b, g_ = spire(22, 1.85)
        d = (s * 5.0, 9.0, 72.4)
        p.add(f"spire{s:+d}", *move(b, at=d), "enamel", bevel=0.06)
        p.add(f"spire_gold{s:+d}", *move(g_, at=d), "gold", bevel=0)
    arch = [(-3.5, 72.5)] + [(-3.5 + 3.5 * (1 - math.cos(a)), 79 + 8.6 * math.sin(a) ** 0.9) for a in np.linspace(0, math.pi / 2, 9)]
    path = [(x, 7.6, z) for x, z in arch] + [(-x, 7.6, z) for x, z in arch[-2::-1]]
    p.add("arch", *tube(path, 0.55, 8), "gold", bevel=0)
    inn = [(x * 0.72, 7.6, 72.5 + (z - 72.5) * 0.86) for x, _, z in path]
    mid = [tube(inn, 0.3, 6), tube([(0, 7.6, 72.5), (0, 7.6, 85)], 0.32, 6)]
    a = np.linspace(0, 2 * math.pi, 25)
    mid += [tube([(1.35 * math.sin(t), 7.6, 80.4 + 1.35 * math.cos(t)) for t in a], 0.24, 6)]
    for sx in (-1, 1):
        mid.append(tube([(sx * 1.25, 7.6, 72.5), (sx * 1.25, 7.6, 77.0), (sx * 0.65, 7.6, 78.4), (0, 7.6, 79.1)], 0.22, 6))
    p.add("arch_tracery", *join(*mid), "gold", bevel=0)
    x, y, z = SHOULDER_SEAT
    for s in (1, -1):
        cn.socket(p, "L", at=shift(s * x, y, z), sleeve=6.2, name="hard" + ("L" if s > 0 else "R"))
    return p


def helm():
    p = Part("helm", "BODY", Matrix.Translation(J["neck"]), v("neck") - [0, 0, 1.3])
    f = Form([(71.0, 1.2, 1.3, 0, -4.8, 1.2), (72.8, 2.4, 2.6, 0, -4.1, 1.9), (75, 3.1, 3.4, 0, -3.5, 2.1), (76.6, 3.3, 3.8, 0, -3.1, 1.7),
              (78.8, 3.0, 3.6, 0, -2.8, 1.1), (80.6, 2.0, 2.6, 0, -2.4, 0.6), (82.2, 0.4, 0.6, 0, -2.0, 0.2)], k=0.70)
    p.add("neck", *Form([(68.0, 2.2, 2.2, 0, -2.4), (73.0, 2.0, 2.0, 0, -2.6)]).solid(), "steel")
    p.add("core", *f.solid(off=-0.45, nz=20), "dark")
    for s in (1, -1):
        g = (9, 60) if s > 0 else (-60, -9)
        plate(p, "eye" + ("L" if s > 0 else "R"), f.grid(*g, lambda q: 75.0 + 0.25 * (1 + s * q), lambda q: 75.7 + 0.25 * (1 + s * q), -0.35, nu=10, nv=3), 0.12, "glow", trim=0, bevel=0)
    plate(p, "visor", f.grid(-74, 74, lambda q: 71.4 + 1.5 * abs(q), lambda q: 74.95 + 0.55 * abs(q), 0.0, nu=28), 0.42, trim=0.42)
    plate(p, "skull", f.grid(-98, 98, lambda q: 75.72 + 0.6 * abs(q) - 1.1 * max(0, 1 - abs(q) * 7), 81.6, 0.0, nu=36), 0.45, trim=0.42)
    plate(p, "nape", f.grid(101, 259, lambda q: 73.0, 81.6, 0.0, nu=28), 0.4, trim=0.4)
    plate(p, "cheekL", f.grid(77, 99, 72.8, 76.0, 0.0, nu=8, nv=8), 0.36, trim=0.3)
    plate(p, "cheekR", f.grid(-99, -77, 72.8, 76.0, 0.0, nu=8, nv=8), 0.36, trim=0.3)
    for i, a in enumerate((-34, -25, -16, 16, 25, 34)):
        z = np.linspace(72.9 + 0.02 * abs(a), 74.3, 4)
        p.add(f"breath{i}", *tube(f.pt(np.full(4, math.radians(a)), z, 0.36)[0], 0.15, 6), "glow", bevel=0)
    zf = np.linspace(75.2, 82.0, 14)
    front, back = f.pt(np.zeros(14), zf, 0.5)[0], f.pt(np.full(14, math.pi), zf, 0.45)[0]
    crest = np.concatenate([front, back[::-1][:10]])
    p.add("crest", *tube(crest, 0.40, 6, taper=np.interp(np.arange(24), [0, 8, 14, 23], [0.6, 1.1, 1.25, 0.5])), "gold", bevel=0)
    b, g = spire(4.4, 0.62, 6)
    p.add("finial", *join(move(g, at=(0, -2.0, 81.7)), move(b, at=(0, -2.0, 81.7))), "gold", bevel=0)
    return p


def pauldron():
    p = Part("pauldron", "ARMS", TILT, J["shoulder"])
    f = Form([(58.0, 7.0, 6.8, 18.4), (61, 8.6, 8.0, 18.2), (64, 8.6, 8.2, 17.7, 0, 0.3), (67.5, 7.9, 7.9, 17.0, 0, 0.3), (71, 6.3, 6.4, 16.2), (73.4, 4.2, 4.4, 15.5), (75.2, 1.4, 1.6, 15.0)])
    p.add("ball", *at(revolve([(3.7 * math.sin(a), -3.7 * math.cos(a)) for a in np.linspace(0.05, math.pi - 0.05, 16)], 32), 17, 0, 66.5), "steel", bevel=0)
    plate(p, "liner", f.grid(-30, 210, 66.5, 74.6, -0.35, nu=36, nv=10), 0.3, "dark", trim=0)
    plate(p, "lame2", f.grid(24, 156, lambda q: 59.4 - 1.5 * (1 - abs(q)), 61.6, -1.3, nu=32, nv=6), 0.45, trim=0.45)
    plate(p, "lame1", f.grid(-8, 188, lambda q: 61.3 - 2.0 * (1 - abs(q)), 63.8, -0.8, nu=32, nv=6), 0.5, trim=0.45)
    sk = Form([(58, 9.6, 8.6, 18.6), (61, 9.4, 8.6, 18.3), (64, 8.7, 8.4, 17.8, 0, 0.2), (68.6, 7.4, 7.5, 16.8, 0, 0.2)])
    plate(p, "skirt", sk.grid(-36, 216, lambda q: 63.6 - 3.4 * abs(math.cos(q * 1.5 * math.pi)) ** 1.6 * (1 - 0.4 * abs(q)), 68.4, 0.0, nu=52, nv=12), 0.6, trim=0.7, trim_h=0.3)
    plate(p, "dome", f.grid(-36, 216, lambda q: 67.4 - 1.6 * (1 - abs(q) ** 1.1), 75.0, 0.55, nu=44, nv=16), 0.7, trim=0.8, trim_h=0.35)
    plate(p, "panel", sk.grid(62, 118, lambda q: 62.2 - 1.6 * (1 - abs(q)), 65.6, 0.6, nu=16, nv=8), 0.18, "lacquer", trim=0.45, trim_h=0.25)
    for i, a in enumerate((8, 172)):
        q, n = f.pt(np.full(12, math.radians(a)), np.linspace(66.6, 74.4, 12), 1.3)
        p.add(f"rib{i}", *tube(q, 0.38, 6), "gold", bevel=0)
    b, g = spire(8.4, 0.85, 8)
    p.add("pinnacle", *move(b, at=(16.4, 0, 73.9)), "enamel", bevel=0)
    p.add("pinnacle_gold", *move(g, at=(16.4, 0, 73.9)), "gold", bevel=0)
    return p


def cape():
    """Built on the left like everything else and shown mirrored only: the art has it on the walker's right shoulder."""
    p = Part("cape", "ARMS", TILT, J["shoulder"])

    sk = Form([(58, 9.6, 8.6, 18.6), (61, 9.4, 8.6, 18.3), (64, 8.7, 8.4, 17.8, 0, 0.2), (68.6, 7.4, 7.5, 16.8, 0, 0.2)])

    def fn(u, w):
        k = (u + 1) / 2
        q, n = sk.pt(math.radians(206 - 84 * k), 65.6, 1.75)
        hem = np.array([15.0 + 22.0 * k, 17.5 - 2.5 * k, 26.0 + 5.0 * k])
        out = n * [1, 1, 0] * 1.5 * min(1, w * 5)
        q = q + out + (hem - q - out) * w ** 1.12
        q[1] += (0.05 + 1.5 * w) * math.sin(k * 11 + w * 2.2) * min(1, w * 3) + 1.2 * math.sin(math.pi * w)
        q[0] += 1.6 * math.sin(w * 3.0) + 0.5 * w * math.cos(k * 11)
        return q
    P, N = cloth(fn, hem=lambda u: 0.94 + 0.05 * math.sin(u * 7) + 0.045 * math.sin(u * 19 + 1), nu=48, nv=34)
    plate(p, "cloth", (P, N), 0.6, "crimson", trim=0.5, trim_h=0.12)
    p.add("rail", *tube(P[:, -1] + [0, 0, 0.1], 0.55, 8), "gold", bevel=0)
    return p


# ---------------------------------------------------------------- arms
def arm():
    d = v("elbow") - v("shoulder")
    L = np.linalg.norm(d)
    p = Part("arm", "ARMS", frame(J["shoulder"], down=d))
    f = Form([(-10.9, 2.5, 2.4), (-8, 3.0, 3.0, 0.1), (-4, 3.1, 3.2, 0.1), (-1, 2.5, 2.6)])
    p.add("frame", *f.solid(), "dark")
    plate(p, "rerebrace", f.grid(12, 168, lambda q: -9.9 - 0.0, -4.0, 0.05, nu=24), 0.5, trim=0.5)
    plate(p, "inner", f.grid(-160, -20, -9.6, -4.0, 0.05, nu=20), 0.35, "steel", trim=0)
    for s in (1, -1):              # the clevis: two cheeks that carry the elbow barrel
        x0, x1 = (2.85, 3.75) if s > 0 else (-3.75, -2.85)
        p.add(f"cheek{s:+d}", *at(disc(2.75, x0, x1), 0, 0, -L), "enamel", bevel=0)
        p.add(f"fork{s:+d}", *box((x0 + x1) / 2, 0, -L + 2.9, 0.9, 4.0, 4.6, 1.0), "enamel", bevel=0.2)
        y0, y1 = (3.7, 4.05) if s > 0 else (-4.05, -3.7)
        p.add(f"cap{s:+d}", *at(disc(1.95, y0, y1, 0.12), 0, 0, -L), "gold", bevel=0)
        z0, z1 = (4.0, 4.35) if s > 0 else (-4.35, -4.0)
        p.add(f"pin{s:+d}", *at(disc(0.9, z0, z1, 0.12), 0, 0, -L), "steel", bevel=0)
    p.add("yoke", *box(0, 0, -L + 4.6, 7.5, 4.4, 1.3), "enamel", bevel=0.25)
    p.add("yoke_gold", *box(0, 0, -L + 5.25, 7.8, 4.7, 0.5), "gold", bevel=0.1)
    return p


def knuckle(bend=0.0):
    """The elbow's moving half: the barrel in the clevis and the H socket. It turns about the elbow; bend in degrees, forwards."""
    m = frame(J["elbow"], down=v("elbow") - v("shoulder")) @ Matrix.Rotation(math.radians(-bend - REST_BEND), 4, "X")
    p = Part("knuckle", "ARMS", m)
    p.add("barrel", *join(disc(2.45, -2.75, -2.3, 0.15), disc(2.45, 2.3, 2.75, 0.15)), "steel", bevel=0)
    cn.socket(p, "H", at=flip(ELBOW_SEAT), sleeve=5.7)
    return p


def elbow_seat(p, gap=0.0):
    return p.root.matrix_world @ Matrix.Translation((0, 0, -ELBOW_SEAT - gap)) @ Matrix.Diagonal((-1, 1, -1, 1))


def forearm(seat):
    p = Part("forearm", "ARMS", seat)          # seat frame: +Z towards the hand, outboard is -X
    cn.plug(p, "H", neck=1.3)
    f = Form([(0.9, 2.7, 2.7), (2.2, 3.5, 3.6), (5, 3.9, 4.1), (8.4, 3.6, 3.8), (10.1, 3.0, 3.1), (10.7, 2.6, 2.6)])
    p.add("frame", *bored(f, 10.7, 2.2, 4.0), "dark")
    vf = Form([(-3.2, 5.7, 4.6), (1.5, 4.5, 4.5), (5, 4.4, 4.6), (9, 3.9, 4.1), (10.6, 3.6, 3.7)])
    plate(p, "vambrace", vf.grid(-158, -22, lambda q: 1.4 - 4.0 * (1 - abs(q) ** 1.1), lambda q: 9.9, 0.0, nu=28, nv=16), 0.6, trim=0.6, trim_h=0.28)
    plate(p, "inner", vf.grid(22, 158, 1.8, 9.6, -0.2, nu=24, nv=10), 0.45, trim=0.45)
    plate(p, "front", vf.grid(-16, 16, lancet(2.6, -1.0), 9.2, -0.2, nu=10, nv=10), 0.45, "lacquer", trim=0.4)
    plate(p, "rear", vf.grid(164, 196, lancet(2.6, -1.0), 9.2, -0.2, nu=10, nv=10), 0.45, "lacquer", trim=0.4)
    p.add("cuff", *cn.ring(2.5, 4.0, 9.7, 10.5), "gold", bevel=0)
    cn.socket(p, "L", at=shift(0, 0, FOREARM), sleeve=4.3)
    return p


def wrist_seat(fore, gap=0.0):
    return fore.root.matrix_world @ Matrix.Translation((0, 0, FOREARM + gap))


# ---------------------------------------------------------------- items
def hand(seat):
    p = Part("hand", "ITEMS", seat)            # back of the hand is outboard (-X), the thumb is to the front (-Y)
    cn.plug(p, "L", neck=1.0)
    pf = Form([(0.8, 1.7, 1.9, 0, 0, 0, 3), (2.2, 1.5, 2.6, 0, 0, 0, 4), (5.2, 1.3, 2.7, 0, 0, 0, 4)])
    p.add("palm", *pf.solid(nz=6), "dark")
    bf = Form([(0.9, 2.1, 2.6, 0, 0, 0, 3), (3, 1.9, 2.9, 0, 0, 0, 3.4), (5.8, 1.6, 2.9, 0, 0, 0, 3.4)])
    plate(p, "back", bf.grid(-142, -38, 1.0, lancet(4.8, 0.7), 0.0, nu=16, nv=8), 0.4, trim=0.4)
    for i in range(4):
        y, a, q = -2.0 + 1.33 * i, 8 + 3 * i, np.array([-0.1, 0, 5.3])
        for k, (ln, w) in enumerate(((2.5, 1.12), (1.9, 1.02), (1.6, 0.9))):
            t = math.radians(a)
            c = box(0, 0, ln / 2, w * 1.05, w, ln - 0.12, 0.86 if k < 2 else 0.45)
            p.add(f"finger{i}{k}", *move(c, rot=(0, a, 0), at=(q[0], y, q[2])), "enamel" if k else "steel", bevel=0.14)
            if k:
                p.add(f"joint{i}{k}", *move((lambda D: (np.stack([D[0][:, 2], D[0][:, 0], D[0][:, 1]], -1), D[1]))(disc(0.56 - 0.06 * k, -0.52, 0.52, 0.1, 16)), at=(q[0], y, q[2])), "gold", bevel=0)
            q = q + np.array([math.sin(t), 0, math.cos(t)]) * ln
            a += 24
    q, a = np.array([0.4, -2.5, 2.6]), 38
    for k, (ln, w) in enumerate(((2.2, 1.15), (1.8, 0.95))):
        c = box(0, 0, ln / 2, w, w, ln, 0.8)
        p.add(f"thumb{k}", *move(c, rot=(a, 12, 0), at=q), "enamel", bevel=0.14)
        q = q + np.array([0.2, -math.sin(math.radians(a)), math.cos(math.radians(a))]) * ln
        a -= 30
    return p


def siege_blade(seat):
    p = Part("siege_blade", "ITEMS", seat)     # edges to front and back
    cn.plug(p, "L", neck=1.2)
    h = Form([(0.9, 2.2, 2.2), (2.6, 2.7, 3.3, 0, 0, 0, 3), (6.5, 2.4, 3.7, 0, 0, 0, 3), (9.2, 1.7, 3.0, 0, 0, 0, 3)])
    p.add("housing", *h.solid(), "dark")
    for s in (-90, 90):
        plate(p, f"cheek{s:+d}", h.grid(s - 52, s + 52, lancet(2.2, -0.8), lancet(7.6, 4.4, 1.2), 0.0, nu=16), 0.5, trim=0.5, trim_h=0.25)

    def sec(z, w, t):
        y = np.array([-1, -0.62, -0.18, 0.18, 0.62, 1, 0.62, 0.18, -0.18, -0.62]) * w
        x = np.array([0, 0.8, 0.52, 0.52, 0.8, 0, -0.8, -0.52, -0.52, -0.8]) * t
        return np.stack([x, y, np.full(10, float(z))], -1)
    p.add("blade", *loft([sec(6, 2.3, 1.1), sec(12, 2.7, 1.15), sec(20, 2.35, 1.0), sec(30, 1.75, 0.8), sec(35.5, 1.15, 0.6), sec(39, 0.12, 0.12)]), "blade", bevel=0.05, smooth=12)
    for s in (1, -1):              # the gilded guard runs down both edges, a third of the blade
        g = loft([np.array([[-0.9, s * 2.4, 5], [0.9, s * 2.4, 5], [0.9, s * 4.2, 5], [-0.9, s * 4.2, 5]], float),
                  np.array([[-0.8, s * 2.5, 10], [0.8, s * 2.5, 10], [0.55, s * 4.0, 10], [-0.55, s * 4.0, 10]], float),
                  np.array([[-0.5, s * 2.2, 16], [0.5, s * 2.2, 16], [0.3, s * 3.2, 16], [-0.3, s * 3.2, 16]], float),
                  np.array([[-0.12, s * 2.0, 22], [0.12, s * 2.0, 22], [0.1, s * 2.3, 22], [-0.1, s * 2.3, 22]], float)])
        p.add(f"guard{s:+d}", *g, "gold", bevel=0.12)
        p.add(f"spine{s:+d}", *tube([(s * 0.6, 0, 11), (s * 0.62, 0, 18), (s * 0.45, 0, 27)], 0.42, 6, taper=[1, 0.9, 0.1]), "gold", bevel=0)
    p.add("collar", *Form([(9.0, 1.75, 3.4, 0, 0, 0, 3), (10.0, 1.6, 3.3, 0, 0, 0, 3)]).solid(nz=2), "gold")
    return p


def lance(seat):
    p = Part("lance", "ITEMS", seat)
    cn.plug(p, "H", neck=1.3)
    h = Form([(0.9, 2.7, 2.7), (2.4, 3.5, 3.5), (8.5, 3.3, 3.3), (10, 2.8, 2.8)])
    p.add("housing", *h.solid(), "dark")
    for k in range(4):
        a = 45 + 90 * k
        plate(p, f"stave{k}", h.grid(a - 34, a + 34, lancet(2.2, -0.6), 9.0, 0.0, nu=12, nv=10), 0.45, trim=0.42)
        t = math.radians(90 * k)
        c = np.array([math.sin(t), -math.cos(t), 0]) * 3.55
        p.add(f"ram{k}", *tube([c + [0, 0, 2.4], c + [0, 0, 6.2]], 0.52, 10), "steel", bevel=0)
        p.add(f"rod{k}", *tube([c + [0, 0, 6.2], c * 0.97 + [0, 0, 11]], 0.28, 8), "blade", bevel=0)
    bell = revolve([(2.4, 9.6), (3.4, 10.0), (4.9, 12.2), (5.9, 15.2), (5.5, 15.4), (4.4, 13.0), (2.6, 12.2)], 48)
    p.add("vamplate", *bell, "enamel", bevel=0)
    p.add("vamplate_rim", *cn.ring(5.3, 6.2, 14.7, 15.6), "gold", bevel=0)
    for k in range(8):
        t = math.radians(45 * k + 22.5)
        d = np.array([math.sin(t), -math.cos(t), 0])
        p.add(f"bell_rib{k}", *tube([d * 3.3 + [0, 0, 9.8], d * 4.95 + [0, 0, 12.1], d * 5.95 + [0, 0, 15.0]], 0.24, 6), "gold", bevel=0)

    def star(r, z, q=0.80, n=16):
        a = np.arange(n) / n * 2 * math.pi + z * 0.035
        rr = np.where(np.arange(n) % 2, r * q, r)
        return np.stack([rr * np.sin(a), -rr * np.cos(a), np.full(n, float(z))], -1)
    p.add("shaft", *loft([star(2.5, 12), star(2.6, 16)] + [star(2.6 - 1.75 * (z - 16) / 26, z) for z in range(18, 43, 2)]), "enamel", bevel=0.06, smooth=20)
    for z, r in ((16.4, 2.75), (25, 2.2), (33.5, 1.65), (41.6, 1.12)):
        p.add(f"ring{z:.0f}", *cn.ring(r - 0.7, r + 0.22, z, z + 0.9), "gold", bevel=0)
    p.add("tip", *loft([ngon(0.95, 4, 41.8), ngon(1.25, 4, 43.6), ngon(0.75, 4, 48), ngon(0.06, 4, 53)]), "blade", bevel=0.06)
    return p


def missile_rack(seat):
    p = Part("missile_rack", "ITEMS", seat)    # launches forward (-Y)
    cn.plug(p, "L", neck=1.2)
    p.add("post", *revolve([(1.9, 0.9), (1.9, 1.6), (2.6, 2.4), (2.6, 3.0)], 32), "steel", bevel=0)
    y0, y1, w, z0, z1 = -9.4, 2.7, 3.7, 2.9, 8.7

    def gable(y, g=0.0):
        a, b = w + g, z0 - g
        return np.array([[-a + 0.6, y, b], [a - 0.6, y, b], [a, y, b + 0.6], [a, y, z1 + g], [0, y, z1 + 2.3 + g * 1.4], [-a, y, z1 + g], [-a, y, b + 0.6]], float)
    p.add("box", *loft([gable(y0), gable(y1)]), "enamel", bevel=0.15)
    for i, y in enumerate((y0 - 0.25, -2.6, y1 - 0.65)):
        p.add(f"frame{i}", *loft([gable(y, 0.32), gable(y + 0.9, 0.32)]), "gold", bevel=0.12)
    k = np.array([0.86, 1, 0.80])
    face = gable(y0 - 0.45) * k + [0, 0, 0.2 * (z0 + z1) / 2]
    p.add("face", *loft([face, face + [0, 0.4, 0]]), "enamel", bevel=0.08)
    bores, noses, bands = [], [], []
    for x in (-2.3, 0, 2.3):
        for z in (4.4, 7.1):
            def lay(VF):
                V, F = VF
                return np.stack([V[:, 0] + x, -V[:, 2] - 0.8, V[:, 1] + z], -1), F
            bores.append(lay(revolve([(1.08, 8.3), (1.08, 9.5), (0.9, 9.55), (0.9, 8.4)], 20)))
            noses.append(lay(revolve([(0.76, 8.4), (0.76, 9.7), (0.62, 10.5), (0.34, 11.2), (0.04, 11.7)], 16)))
            bands.append(lay(revolve([(0.82, 9.75), (0.82, 9.95)], 16)))
    p.add("tubes", *join(*bores), "dark", bevel=0)
    p.add("missiles", *join(*noses), "blade", bevel=0)
    p.add("missile_bands", *join(*bands), "crimson", bevel=0)
    for s in (1, -1):
        p.add(f"side{s:+d}", *box(s * (w + 0.05), -0.2, 5.8, 0.5, 3.0, 3.6), "lacquer", bevel=0.12)
        for y in (y0 + 0.3, y1 - 0.3):
            b, g = spire(4.0, 0.55, 8)
            p.add(f"pin{s:+d}{y:.0f}", *move(b, at=(s * (w - 0.1), y, z1 + 0.2)), "enamel", bevel=0)
            p.add(f"ping{s:+d}{y:.0f}", *move(g, at=(s * (w - 0.1), y, z1 + 0.2)), "gold", bevel=0)
    return p
