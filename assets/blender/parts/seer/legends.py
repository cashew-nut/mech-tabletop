"""Legendary relics of the Reliquary (card tier 5), for the Seer. Same kit as ../knight/relics.py, with ghost fire instead of flame.

ignis_fatuus(seat)   a pilgrim's crozier for the wrist: a crook of vertebrae, and a caged lantern of ghost fire hanging from it
lacrimosa(seat)      a cannon for the elbow: a great eye in an armillary sphere, weeping down a skeletal telescope

Seat frame: +Z out along the arm, -Y front (up when the arm is level), -X outboard on the left arm. ".fx_" objects are for the screen.
"""
import math

import numpy as np

import arms
import connector as cn
import relics as rl
from body import ARM, MATS, rose_star
from lib import Part, join, loft, move, ngon, revolve, spire, tube
from relics import along, axes, bez, embers, fire, glow, lamp, lancet_poly, loop, prism, ribbon, unit, unit_rows  # noqa: F401

PI = math.pi
ELBOW = ("lacrimosa",)          # these take the elbow cup; the rest take the wrist


def ghost(f):
    def g(seat):
        old, rl.TINT = rl.TINT, "ghost"
        try:
            return f(seat)
        finally:
            rl.TINT = old
    g.__doc__ = f.__doc__
    return g


def lathe(p, name, M, prof, mat, n=8, smooth=20):
    return p.add(name, *M(revolve(prof, n)), mat, bevel=0.05 if n < 16 else 0, smooth=smooth)


def chain(a, b, sag=0.0, link=0.62, r=0.13, down=(0, 0, -1)):
    """Links from a to b, every other one turned a quarter."""
    a, b, down = np.asarray(a, float), np.asarray(b, float), np.asarray(down, float)
    n = max(2, int(np.linalg.norm(b - a) / (link * 1.25)) + 1)
    u = np.linspace(0, 1, n + 1)
    P = a + (b - a) * u[:, None] + down * (4 * sag * u * (1 - u))[:, None]
    out = []
    for i in range(n):
        c, d = (P[i] + P[i + 1]) / 2, unit(P[i + 1] - P[i])
        x = unit(np.cross(d, (0.3, 0.8, 0.52)))
        y = np.cross(d, x)
        w = x if i % 2 else y
        ln = np.linalg.norm(P[i + 1] - P[i]) * 0.72
        t = np.arange(10) / 10 * 2 * PI
        out.append(loop([c + d * ln * math.cos(q) + w * link * 0.42 * math.sin(q) for q in t], r, 5))
    return join(*out)


def tear(h, r):
    """A teardrop crystal hanging from the origin down -Z."""
    return revolve([(0.02, -h * 1.0), (r * 0.62, -h * 0.93), (r, -h * 0.72), (r * 0.72, -h * 0.45), (r * 0.25, -h * 0.16), (0.04, 0)], 8)


def fist(p, up, c, grip):
    """The Seer's own clawed hand closed round a staff through c."""
    out = np.array([0, 0, 1.0])
    side = unit(np.cross(up, out))
    side = side if side[0] < 0 else -side                       # outboard: the back of the hand
    M = axes(c, side, up, out)
    p.add("palm", *M(loft([arms.ngon8(1.3, 1.7, -4.2), arms.ngon8(1.55, 2.2, -3.0), arms.ngon8(1.5, 2.3, -1.2)])), "frame", bevel=0.1, smooth=25)
    b = [np.array([[1.25 + k, y, h] for y, k in ((-w, 0), (-w * 0.5, 0.6), (w * 0.5, 0.6), (w, 0))] + [[0.9, w, h], [0.9, -w, h]]) for w, h in ((1.35, -4.3), (2.1, -3.1), (2.25, -1.0), (1.8, 0.4))]
    p.add("back", *M(loft(b)), "ivory", bevel=0.12, smooth=25)
    p.add("back_spine", *M(tube([(1.92, 0, -4.3), (1.95, 0, -1.0), (1.9, 0, 0.5)], 0.22, 6)), "agold", bevel=0)
    for i in range(4):
        y, R = -1.9 + 1.27 * i, grip + 0.5
        ang = np.radians([18, 72, 128, 196])
        P = [np.array([math.cos(a) * R * k, y, math.sin(a) * R * k]) for a, k in zip(ang, (1.22, 1.18, 1.06, 1.0))]
        P = [np.array([1.45, y, -0.4])] + P
        for k in range(4):
            q0, q1 = P[k], P[k + 1]
            if k < 3:
                p.add(f"bone{i}{k}", *M(tube([q0, q0 * 0.5 + q1 * 0.5, q1], 0.47 - 0.04 * k, 8, taper=[1, 0.82, 1])), "ivory" if k == 0 else "bronze", bevel=0)
            else:
                m = (q0 + q1) / 2 * 1.12
                p.add(f"talon{i}", *M(tube(bez([q0, m, q1 + [0.3, 0, -0.5]], np.linspace(0, 1, 7)), 0.42, 6, taper=np.linspace(1.05, 0.08, 7))), "agold", bevel=0)
            if k:
                p.add(f"knuckle{i}{k}", *M(tube([q0 - [0, 0.5, 0], q0 + [0, 0.5, 0]], 0.56 - 0.04 * k, 10)), "agold", bevel=0)
    u = np.linspace(0, 1, 8)
    p.add("thumb", *M(tube(bez([(0.6, 2.2, -2.2), (-1.2, 2.9, -2.0), (-2.3, 2.6, 0.2), (-1.0, 1.7, 1.9)], u), 0.5, 7, taper=np.interp(u, [0, 0.6, 1], [1, 0.9, 0.1]))), "agold", bevel=0)


def lantern(p, M, r=2.7, h=6.4, name="lantern"):
    """A six-sided reliquary cage on M (origin at the hook, +Z up): roof, lancet sides, a floor with a drop. Returns the flame's foot."""
    z1, z0 = -3.4, -3.4 - h                                     # eaves and floor
    p.add(name + "_roof", *M(loft([ngon(r * 1.16, 6, z1 - 0.25), ngon(r * 1.2, 6, z1 + 0.1), ngon(r * 0.62, 6, z1 + 1.15), ngon(r * 0.40, 6, z1 + 1.9), ngon(0.32, 6, -0.7), ngon(0.2, 6, -0.4)])), "frame", bevel=0.05, smooth=20)
    p.add(name + "_floor", *M(loft([ngon(0.08, 6, z0 - 3.4), ngon(0.5, 6, z0 - 2.0), ngon(0.28, 6, z0 - 1.55), ngon(r * 0.55, 6, z0 - 0.75), ngon(r * 1.05, 6, z0 - 0.1), ngon(r * 1.05, 6, z0 + 0.3), ngon(r * 0.8, 6, z0 + 0.4)])), "frame", bevel=0.05, smooth=20)
    bars, pins, tips = [], [], []
    for z, k in ((z1 - 0.1, 1.24), (z0 + 0.12, 1.10)):
        bars.append(loop(ngon(r * k, 6, z), 0.24))
    for z, k in ((z1 + 1.15, 0.66), (z1 + 1.9, 0.45)):
        bars.append(loop(ngon(r * k, 6, z), 0.15))
    bars.append(loop([(0.62 * math.cos(a), 0, 0.12 + 0.62 * math.sin(a)) for a in np.arange(14) / 14 * 2 * PI], 0.17))
    C = ngon(r, 6, 0.0)
    for k in range(6):
        a, b = C[k], C[(k + 1) % 6]
        bars.append(tube([a + [0, 0, z0], a + [0, 0, z1]], 0.23, 6))
        bars.append(tube([a * 1.16 + [0, 0, z1 + 0.1], a * 0.62 + [0, 0, z1 + 1.15], a * 0.1 + [0, 0, -0.6]], 0.14, 6))
        mid, s = (a + b) / 2, unit(b - a)
        w = np.linalg.norm(b - a) / 2 * 0.80
        poly = lancet_poly(w, h * 0.92, 7, 0.55)
        n = unit(mid)
        bars.append(loop([mid + s * x + [0, 0, z0 + 0.35 + y] for x, y in poly], 0.12))
        bars.append(tube([mid + [0, 0, z0 + 0.35], mid + [0, 0, z0 + 0.35 + h * 0.52]], 0.09, 5))
        bars.append(loop([mid + s * 0.52 * math.cos(t) + [0, 0, z0 + h * 0.64 + 0.52 * math.sin(t)] for t in np.arange(12) / 12 * 2 * PI], 0.09))
        bd, gd = spire(2.5, 0.42, 6, cross=False)
        W = along(a * 1.14 + [0, 0, z1 - 0.1], (0, 0, 1), n)
        pins.append(W(bd))
        tips.append(W(gd))
        tips.append(move(tear(1.5, 0.26), at=a * 1.1 + [0, 0, z0 - 0.1]))
    p.add(name + "_cage", *M(join(*bars)), "agold", bevel=0)
    p.add(name + "_pins", *M(join(*pins)), "frame", bevel=0)
    p.add(name + "_pins_gold", *M(join(*tips)), "agold", bevel=0)
    # the light itself: a seed of ghost glass on a gold calyx
    zc = z0 + 0.4
    p.add(name + "_calyx", *M(join(revolve([(1.0, zc), (0.5, zc + 0.5), (0.9, zc + 1.0), (0.3, zc + 1.1)], 8))), "agold", bevel=0)
    glow(p, name + "_seed", M(revolve([(0.35, zc + 0.95), (1.05, zc + 1.7), (1.25, zc + 2.5), (0.85, zc + 3.7), (0.32, zc + 4.7), (0.03, zc + 5.4)], 12)), "hot")
    return zc


@ghost
def ignis_fatuus(seat, lean=10.0, turn=20.0, low=30.0, high=13.0):
    p = Part("s_ignis_fatuus", ARM, seat)
    cn.plug(p, "L", neck=1.0, mats=MATS)
    a, b = math.radians(lean), math.radians(turn)
    up = np.array([-math.sin(a), -math.cos(a), 0.0])
    out = np.array([0, 0, 1.0])
    inb = np.cross(up, out)
    inb = inb if inb[0] > 0 else -inb
    c = np.array([0, 0, 5.2])
    fist(p, up, c, 0.95)
    fwd = out * math.cos(b) + inb * math.sin(b)
    H = axes(c, fwd, np.cross(up, fwd), up)                     # +Z up the staff, +X the way the crook leans
    # the staff: fluted black iron, gold bound, ending in a long spike
    zz = np.linspace(-low, high, 40)
    p.add("staff", *H(loft([ngon(0.92, 8, z, turn=z * 0.045) for z in zz])), "frame", bevel=0, smooth=20)
    hel = np.linspace(0, 1, 100)
    for k, (z0, z1, n) in enumerate(((-low + 2, -8, 3.0), (6.5, high - 1.5, 1.4))):
        for s in (0, PI):
            p.add(f"vine{k}{s:.0f}", *H(tube([(0.95 * math.cos(2 * PI * n * u + s), 0.95 * math.sin(2 * PI * n * u + s), z0 + (z1 - z0) * u) for u in hel], 0.17, 6)), "agold", bevel=0)
    for z, r in ((-low + 1, 1.5), (-8, 1.4), (-3.2, 1.4), (3.4, 1.4), (6, 1.4), (high - 0.8, 1.6)):
        p.add(f"band{z:.0f}", *H(join(cn.ring(0.7, r, z - 0.35, z + 0.35, c=0.15), cn.ring(0.7, r - 0.28, z - 0.75, z + 0.75, c=0.12))), "agold", bevel=0)
    p.add("ferrule", *H(loft([ngon(1.15, 8, -low + 1.6), ngon(1.35, 8, -low + 0.3), ngon(0.75, 8, -low - 1.4), ngon(0.05, 8, -low - 6.5)])), "agold", bevel=0.04, smooth=20)
    # the knop: a compass star each side of a little shrine
    kz = high + 1.6
    p.add("knop", *H(loft([ngon(0.9, 8, kz - 2.4), ngon(1.9, 8, kz - 1.3), ngon(1.9, 8, kz + 1.3), ngon(1.0, 8, kz + 2.4)])), "ivory", bevel=0.08, smooth=20)
    p.add("knop_gold", *H(join(cn.ring(1.2, 2.1, kz - 1.5, kz - 1.05), cn.ring(1.2, 2.1, kz + 1.05, kz + 1.5))), "agold", bevel=0)
    for s in (1, -1):
        W = axes((0, s * 1.72, kz), (1, 0, 0), (0, 0, s * 1.0), (0, s * 1.0, 0))
        p.add(f"knop_star{s:+d}", *H(W(rose_star(2.2, 0.5))), "agold", bevel=0)
    # the crook: a spine curling over and in on itself. Drawn in the plane (x forward, z up).
    t = np.linspace(0, 1, 400)
    ang = PI + 0.0 - t * 1.62 * PI * 1.0
    cx, cz, R = 7.4, kz + 9.0, 7.4
    rad = R * (1 - 0.42 * np.clip((t - 0.45) / 0.55, 0, 1) ** 1.3)
    curl = np.c_[cx + rad * np.cos(ang), 0 * t, cz + rad * np.sin(ang)]
    stem = bez([(0, 0, kz + 2.0), (0, 0, kz + 5), (cx - R, 0, cz - 3.0), (cx - R, 0, cz)], np.linspace(0, 1, 60))[:-1]
    path = np.concatenate([stem, curl])
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    at = lambda s: np.array([np.interp(s, run, path[:, k]) for k in range(3)])
    tot, step, s, k = run[-1], 1.22, 0.4, 0
    vert, proc, core = [], [], []
    while s < tot - 0.6:
        f = 1 - 0.55 * s / tot
        o, d = at(s), unit(at(s + 0.05) - at(s - 0.05))
        n = np.array([-d[2], 0, d[0]])                          # away from the curl's middle
        W = axes(o, (0, 1, 0), n, d)
        L = step * 0.80
        vert.append(W(loft([ngon(q * f, 8, z, squash=1.05) for q, z in ((0.80, -L / 2), (1.12, -L * 0.36), (0.74, 0), (1.12, L * 0.36), (0.80, L / 2))])))
        if k % 1 == 0:                                          # each vertebra's thorn, longest at the crown of the crook
            h = (1.1 + 2.5 * math.exp(-((s / tot - 0.50) / 0.22) ** 2)) * f ** 0.4
            proc.append(W(tube(bez([(0, 0.7 * f, 0), (0, 0.8 + 0.6 * h, 0.1), (0, 0.8 + h, 0.75 * f)], np.linspace(0, 1, 6)), 0.36 * f + 0.05, 6, taper=[1.15, 0.9, 0.7, 0.5, 0.28, 0.06])))
            for y in (1, -1):
                proc.append(W(tube([(y * 0.7 * f, 0, 0), (y * 1.45 * f, -0.25 * f, 0.35)], 0.24 * f, 5, taper=[1, 0.2])))
        step_f = step * (0.62 + 0.38 * f)
        s += step_f
        k += 1
    p.add("spine", *H(join(*vert)), "ivory", bevel=0, smooth=28)
    p.add("spine_core", *H(tube(path[::6], 0.62, 8, taper=np.linspace(1, 0.45, len(path[::6])))), "frame", bevel=0)
    p.add("thorns", *H(join(*proc)), "agold", bevel=0)
    end = path[-1]
    d = unit(path[-1] - path[-6])
    p.add("tip", *H(along(end, d, (0, 1, 0))(revolve([(0.5, -0.5), (0.85, 0.1), (0.5, 0.6), (0.75, 1.0), (0.05, 2.6)], 8))), "agold", bevel=0)
    # the lantern hangs plumb from the inside of the crook
    hang = np.array([cx + 0.2, 0, cz + R * 0.86 - 1.0])
    drop = hang - [0, 0, 2.2]
    p.add("hook", *H(loop([hang + [0.55 * math.cos(q), 0, 0.1 + 0.75 * math.sin(q)] for q in np.arange(14) / 14 * 2 * PI], 0.17)), "agold", bevel=0)
    p.add("chain", *H(chain(hang - [0, 0, 0.5], drop + [0, 0, 0.6])), "agold", bevel=0)
    L = lambda VF: H(move(VF, at=drop))
    foot = lantern(p, L)
    # prayer strips and a crimson pennon from the knop
    v = np.linspace(0, 1, 24)
    for i, (ln, ph, w, m, off) in enumerate(((13, 0.0, 1.25, "cloth", -1.3), (10, 1.9, 0.62, "bone", -1.9), (7.5, 3.0, 0.55, "bone", -0.8))):
        P = [np.array([off - 3.2 * q ** 1.2 - 0.6 * math.sin(6 * q + ph), (i - 1) * 0.9 + 0.8 * math.sin(4.4 * q + ph) * q, kz - 1.8 - ln * q]) for q in v]
        sd = np.array([unit((0.35 * math.sin(5 * q + ph), 1, 0)) for q in v])
        p.add(f"strip{i}", *H(ribbon(P, sd, w * np.interp(v, [0, 0.1, 0.85, 1], [0.6, 1, 1, 0.12 if i == 0 else 0.8]))), m, bevel=0)
    # screen only: the ghost fire
    q = np.linspace(0, 2 * PI, 30)
    ring = np.c_[np.cos(q), np.sin(q), 0 * q]
    pt = lambda P: L((np.asarray(P, float), []))[0]
    dirs = lambda D: np.asarray(D) @ np.stack([fwd, np.cross(up, fwd), up])
    for j, (r, z, h, sp) in enumerate(((0.9, 1.1, 7.4, 0.02), (1.75, 0.6, 5.6, 0.10))):
        fire(p, f"wisp{j}", pt(ring * r + [0, 0, foot + z]), dirs(unit_rows(ring * sp + [0, 0, 1.0])), h)
    embers(p, "sparks", pt(ring * 1.8 + [0, 0, foot + 2]), 70, rise=15, drift=4, seed=60)
    lamp(p, "flame_light", pt([[0, 0, foot + 2.6]])[0], 2600, 1.4)
    lamp(p, "crook_light", pt([[0, -3.6, foot + 6]])[0], 500, 1.0)
    return p


@ghost
def lacrimosa(seat):
    """Top is -Y (up when the arm is level)."""
    p = Part("s_lacrimosa", ARM, seat)
    cn.plug(p, "L", neck=1.0, mats=MATS)
    I = lambda VF: VF                                           # noqa: E741
    lathe(p, "root", I, [(2.0, 0.9), (1.45, 1.6), (1.35, 2.2), (2.1, 3.1), (2.5, 3.6), (2.0, 4.3), (1.1, 4.7)], "frame")
    p.add("root_gold", *join(cn.ring(1.2, 1.75, 1.55, 1.95), cn.ring(1.8, 2.8, 3.3, 3.75)), "agold", bevel=0)
    # the eye, looking down the barrel, in a calyx of ivory lids
    E, r = np.array([0, 0, 11.0]), 2.9
    th = np.linspace(0.02, PI - 0.02, 26)
    p.add("eye_white", *move(revolve([(r * math.sin(q), -r * math.cos(q)) for q in th], 40), at=E), "ivory", bevel=0, smooth=60)
    z = lambda k: math.sqrt(max((r + 0.04) ** 2 - k * k, 0))
    eye = np.linspace(2.35, 0.05, 12)
    glow(p, "iris", move(revolve([(2.35, z(2.35) - 0.5)] + [(k, z(k)) for k in eye], 40), at=E), "hot")
    p.add("iris_rim", *move(cn.ring(2.22, 2.62, z(2.45) - 0.28, z(2.45) + 0.18), at=E), "agold", bevel=0)
    fib = [tube([E + [k * math.cos(a), k * math.sin(a), z(k) + 0.02] for k in np.linspace(1.35 if j % 2 else 0.95, 2.3, 6)], 0.075, 5, taper=np.linspace(0.4, 1.3, 6)) for j, a in enumerate(np.arange(36) * PI / 18)]
    p.add("iris_fibres", *join(*fib), "frame", bevel=0)
    p.add("pupil", *move(rose_star(1.75, 0.28, 8), at=E + [0, 0, r - 0.14]), "frame", bevel=0)
    veins = []
    for k in range(16):                                         # gold rays from the iris over the white
        a = k * PI / 8
        q = np.linspace(0.95, 0.95 + (0.75 if k % 2 else 1.25), 9)
        veins.append(tube([E + (r + 0.02) * np.array([math.sin(u) * math.cos(a + 0.12 * math.sin(6 * u)), math.sin(u) * math.sin(a + 0.12 * math.sin(6 * u)), math.cos(u)]) for u in q], 0.12, 5, taper=np.linspace(1, 0.2, 9)))
    p.add("veins", *join(*veins), "agold", bevel=0)
    # the armillary: three rings round the eye, each tilted, the widest graduated like an instrument
    def band(R, w, t, M, name, mat="agold", ticks=0):
        p.add(name, *M(join(cn.ring(R - t, R, -w, w, n=72, c=0.08), cn.ring(R - t * 0.3, R + 0.14, -w, -w * 0.62, n=72, c=0.05), cn.ring(R - t * 0.3, R + 0.14, w * 0.62, w, n=72, c=0.05))), mat, bevel=0)
        if ticks:
            p.add(name + "_ticks", *M(join(*[tube([(R * math.cos(a), R * math.sin(a), -w * 0.55), (R * math.cos(a), R * math.sin(a), w * (0.55 if j % 3 else 0.0))], 0.09, 5) for j, a in enumerate(np.arange(ticks) / ticks * 2 * PI)])), "frame", bevel=0)
    tilt = lambda x, y: axes(E, *np.stack([unit((1, 0, -x)), unit(np.cross(unit((x, y, 1)), unit((1, 0, -x)))), unit((x, y, 1))]))
    band(5.9, 0.62, 0.42, axes(E, (0, 0, 1), (0, 1, 0), (-1, 0, 0)), "meridian", ticks=48)        # upright, in line with the arm
    band(5.1, 0.36, 0.34, tilt(0.55, 0.45), "ecliptic", ticks=36)
    band(4.35, 0.30, 0.30, tilt(-0.75, 0.35), "horizon")
    M0 = axes(E, (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    pins, tips = [], []
    for k in range(12):                                         # the crown's spikes round the meridian, clear of the arm and the barrel
        a = k * PI / 6 + PI / 12
        d = np.array([0, math.sin(a), math.cos(a)])
        if abs(d[2]) > 0.8:
            continue
        ln = 4.6 if abs(d[1]) > 0.9 else 2.7
        W = along(E + d * 5.8, d, (1, 0, 0))
        pins.append(W(revolve([(0.34, 0), (0.52, 0.5), (0.30, 0.9), (0.42, 1.25), (0.26, 1.6), (0.03, ln)], 8)))
        tips.append(W(cn.ring(0.1, 0.66, 0.35, 0.62, n=16, c=0.06)))
    p.add("spikes", *join(*pins), "agold", bevel=0)
    p.add("spikes_ring", *join(*tips), "bronze", bevel=0)
    jewel = []
    for (R, M, a) in ((5.1, tilt(0.55, 0.45), 0.6), (5.1, tilt(0.55, 0.45), 3.4), (4.35, tilt(-0.75, 0.35), 2.0), (4.35, tilt(-0.75, 0.35), 5.0)):
        jewel.append(M(move(revolve([(0.05, -0.62), (0.56, -0.2), (0.56, 0.2), (0.05, 0.62)], 8), at=(R * math.cos(a), R * math.sin(a), 0))))
    glow(p, "jewels", join(*jewel))
    # four ribs carry the eye: from the root, round the sphere, into the barrel's throat
    ribs, rg = [], []
    for k in range(4):
        a = PI / 4 + k * PI / 2
        d = np.array([math.cos(a), math.sin(a), 0])
        P = bez([d * 1.9 + [0, 0, 3.6], d * 5.4 + [0, 0, 4.8], d * 5.2 + [0, 0, 16.0], d * 2.4 + [0, 0, 18.6]], np.linspace(0, 1, 26))
        ribs.append(tube(P, 0.52, 8, taper=np.interp(np.linspace(0, 1, 26), [0, 0.5, 1], [1.1, 0.8, 1.1])))
        for j in (4, 9, 16, 21):
            t = unit(P[j + 1] - P[j - 1])
            rg.append(along(P[j], t, d)(cn.ring(0.2, 0.72, -0.2, 0.2, n=16, c=0.06)))
    p.add("ribs", *join(*ribs), "ivory", bevel=0)
    p.add("ribs_gold", *join(*rg), "agold", bevel=0)
    # the telescope: three drawn tubes of open lancet work, a lens in each collar
    tubes = ((18.2, 25.2, 2.5), (25.2, 31.4, 2.02), (31.4, 36.8, 1.58))
    bars, coll_g, coll_d, lens = [], [], [], []
    for z0, z1, R in tubes:
        coll_d.append(cn.ring(R - 0.35, R + 0.42, z0 - 0.75, z0 + 0.75, n=8 * 5, c=0.12))
        coll_g += [cn.ring(R - 0.2, R + 0.62, z0 - 0.95, z0 - 0.6, c=0.08), cn.ring(R - 0.2, R + 0.62, z0 + 0.6, z0 + 0.95, c=0.08)]
        lens.append(move(revolve([(R - 0.3, -0.16), (R * 0.6, -0.4), (0.05, -0.5), ][::-1] + [(R - 0.3, 0.16)], 32), at=(0, 0, z0)))
        for k in range(8):
            a = k * PI / 4 + PI / 8
            d = np.array([math.cos(a), math.sin(a), 0])
            bars.append(tube([d * R + [0, 0, z0], d * R + [0, 0, z1]], 0.25 if k % 2 else 0.32, 6))
            a2 = k * PI / 4
            e, s = np.array([math.cos(a2), math.sin(a2), 0]), np.array([-math.sin(a2), math.cos(a2), 0])
            w = R * math.tan(PI / 8) * 0.86
            bars.append(loop([e * R * math.cos(PI / 8) + s * x + [0, 0, z0 + 1.0 + y] for x, y in lancet_poly(w, (z1 - z0) * 0.72, 6, 0.6)], 0.11))
    p.add("barrel", *join(*bars), "agold", bevel=0)
    p.add("barrel_collars", *join(*coll_d), "frame", bevel=0)
    p.add("barrel_gold", *join(*coll_g), "agold", bevel=0)
    glow(p, "lenses", join(*lens))
    glow(p, "ray", revolve([(0.62, 14.2), (0.42, 20), (0.34, 36.4)], 12), "hot")
    # the muzzle: a small halo of thorns, like the Seer's own crown
    z1 = 36.8
    p.add("mouth", *revolve([(1.5, z1 - 0.9), (2.0, z1 - 0.3), (2.3, z1 + 0.7), (2.05, z1 + 1.1), (1.55, z1 + 0.9), (1.2, z1 - 0.2), (1.2, z1 - 0.7)], 40), "bronze", bevel=0, smooth=30)
    halo = [move(cn.ring(3.35, 3.8, -0.26, 0.26, n=60, c=0.1), at=(0, 0, z1 + 0.3))]
    for k in range(16):
        a = k * PI / 8
        d = np.array([math.cos(a), math.sin(a), 0])
        o = d * 3.6 + [0, 0, z1 + 0.3]
        ln = (2.9, 1.1, 1.9, 1.1)[k % 4]
        halo.append(along(o, unit(d + [0, 0, 0.35]), (0, 0, 1))(revolve([(0.2, 0), (0.36, 0.35), (0.2, 0.7), (0.03, 0.7 + ln)], 8)))
        if k % 2 == 0:
            halo.append(tube([d * 1.9 + [0, 0, z1 + 0.3], d * 3.5 + [0, 0, z1 + 0.3]], 0.2, 6))
    p.add("halo", *join(*halo), "agold", bevel=0)
    glow(p, "mouth_fire", move(revolve([(1.15, 0), (0.9, 0.22), (0.05, 0.3)], 28), at=(0, 0, z1 - 0.4)), "hot")
    # it weeps: crystal tears on chains below the meridian and the barrel
    tears, links = [], []
    for y, zc, drop, h, w in ((5.7, 9.2, 2.6, 2.7, 0.72), (6.0, 11.0, 4.6, 3.4, 0.9), (5.7, 12.8, 1.7, 2.3, 0.62), (3.0, 25.2, 1.9, 2.2, 0.55), (2.5, 31.4, 1.2, 1.8, 0.46)):
        top = np.array([0, y, zc])
        links.append(chain(top, top + [0, drop, 0], down=(0, 1, 0), link=0.5, r=0.1))
        W = axes(top + [0, drop, 0], (1, 0, 0), (0, 0, 1), (0, -1, 0))
        tears.append(W(tear(h, w)))
        links.append(W(revolve([(w * 0.55, -h * 0.34), (w * 0.62, -h * 0.26), (0.12, 0.05)], 8)))
    glow(p, "tears", join(*tears))
    p.add("tear_chains", *join(*links), "agold", bevel=0)
    # screen only
    q = np.linspace(0, 2 * PI, 36)
    ring = np.c_[np.cos(q), np.sin(q), 0 * q]
    fire(p, "gaze", ring * 1.0 + [0, 0, z1], unit_rows(ring * 0.10 + [0, 0, 1.0]), 8.5)
    fire(p, "aura", E + ring * 2.5 + [0, 0, 1.5], unit_rows(ring * 0.75 + [0, 0, 1.0]), 3.4)
    embers(p, "sparks", ring * 3.4 + [0, 0, z1 + 0.5], 50, rise=12, drift=5, seed=80)
    embers(p, "sparks2", E + ring * 5, 40, rise=9, drift=3, seed=90)
    lamp(p, "eye_light", E + [0, 0, 4.6], 1700, 1.0)
    lamp(p, "mouth_light", (0, 0, z1 + 3.5), 1500, 1.0)
    lamp(p, "tear_light", (0, 12.5, 11), 500, 1.0)
    return p
