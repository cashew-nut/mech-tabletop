"""Hard-surface helpers for the hand-built walkers (runs inside Blender; numpy only).

Everything is print mm (1 Blender unit = 1 mm), forward is -Y, the walker's left is +X, up is +Z. Sided parts are built
for the left. A part is an Empty (its origin is the joint or the connector seat) with closed component meshes under it.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

TAU = 2 * math.pi


# ---------------------------------------------------------------- scene
def coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def wipe(col):
    for o in list(col.objects):
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if d and not d.users and isinstance(d, bpy.types.Mesh):
            bpy.data.meshes.remove(d)


class Part:
    """A swappable part: an Empty at its origin, and the components under it. `mat` places the part in the world."""

    def __init__(self, name, col, mat=None, off=(0, 0, 0)):
        self.name, self.col, self.off = name, coll(col, coll("PALADIN")), np.array(off, float)
        for o in [o for o in self.col.objects if o.name == name or o.name.startswith(name + ".")]:
            d = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if d and not d.users:
                bpy.data.meshes.remove(d)
        self.root = bpy.data.objects.new(name, None)
        self.root.empty_display_size = 1.5
        self.col.objects.link(self.root)
        self.root.matrix_world = mat or Matrix()
        self.n = 0

    def add(self, name, V, F, mat, bevel=0.12, smooth=35, seg=2):
        me = bpy.data.meshes.new(f"{self.name}.{name}")
        me.from_pydata([tuple(map(float, v)) for v in np.asarray(V) - self.off], [], [tuple(map(int, f)) for f in F])
        me.validate()
        me.update()
        fix_normals(me)
        me.materials.append(material(mat))
        ob = bpy.data.objects.new(me.name, me)
        self.col.objects.link(ob)
        ob.parent = self.root
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(smooth))
        if bevel:
            m = ob.modifiers.new("Bevel", "BEVEL")
            m.width, m.segments, m.limit_method, m.angle_limit = bevel, seg, "ANGLE", math.radians(smooth)
            m.harden_normals = True
            m.use_clamp_overlap = True
        self.n += 1
        return ob


def fix_normals(me):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def mirror_of(part, name=None, skip=()):
    """The right-hand copy: linked meshes under an Empty scaled -1 in X about the walker's centre plane."""
    name = name or part.name + "_R"
    for o in [o for o in part.col.objects if o.name == name or o.name.startswith(name + ".")]:
        bpy.data.objects.remove(o, do_unlink=True)
    r = bpy.data.objects.new(name, None)
    part.col.objects.link(r)
    r.empty_display_size = 1.5
    r.matrix_world = Matrix.Diagonal((-1, 1, 1, 1)) @ part.root.matrix_world
    for o in part.root.children:
        if any(k in o.name for k in skip):
            continue
        c = o.copy()
        c.name = o.name.replace(part.name, name, 1)
        part.col.objects.link(c)
        c.parent = r
        c.matrix_parent_inverse = o.matrix_parent_inverse
    return r


def frame(origin, down=None, up=None, back=(0, 1, 0)):
    """Limb frame at `origin`: local -Z runs along `down` (or +Z along `up`), local +Y is as near `back` as it can be."""
    z = -np.array(down, float) if down is not None else np.array(up, float)
    z /= np.linalg.norm(z)
    y = np.array(back, float)
    y -= z * (y @ z)
    y /= np.linalg.norm(y)
    x = np.cross(y, z)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, origin
    return Matrix(m.tolist())


def seat_frame(origin, out, back=(0, 1, 0)):
    """Connector frame: +Z out of the socket towards the item, -Y to the walker's front."""
    return frame(origin, up=out, back=back)


# ---------------------------------------------------------------- materials
def material(name):
    m = bpy.data.materials.get("PAL " + name)
    if m:
        return m
    spec = {   # colour, metallic, roughness, coat, noise strength
        "enamel": ((0.018, 0.018, 0.022), 0.55, 0.40, 0.25, 0.5),
        "gold": ((0.60, 0.33, 0.10), 1.0, 0.30, 0.0, 0.45),
        "steel": ((0.11, 0.108, 0.11), 1.0, 0.38, 0.0, 0.5),
        "dark": ((0.022, 0.021, 0.022), 0.9, 0.50, 0.0, 0.3),
        "blade": ((0.50, 0.50, 0.53), 1.0, 0.36, 0.0, 0.25),
        "crimson": ((0.19, 0.0032, 0.006), 0.0, 0.85, 0.0, 0.6),
        "lacquer": ((0.20, 0.005, 0.010), 0.3, 0.32, 0.5, 0.5),
        "bone": ((0.62, 0.52, 0.42), 0.0, 0.7, 0.0, 0.4),
        "glow": ((0.02, 0.004, 0.0), 0.0, 0.9, 0.0, 0.0),
        "magnet": ((0.55, 0.56, 0.60), 1.0, 0.15, 0.0, 0.0),
        # the Reliquary: aged gold, bone-white plate, blue-black frame metal, banner cloth, teal soul-light
        "agold": ((0.50, 0.345, 0.17), 1.0, 0.34, 0.0, 0.6),
        "bronze": ((0.17, 0.115, 0.06), 1.0, 0.40, 0.0, 0.5),
        "ivory": ((0.56, 0.475, 0.36), 0.0, 0.42, 0.25, 0.5),
        "frame": ((0.020, 0.024, 0.030), 0.8, 0.42, 0.0, 0.4),
        "cloth": ((0.13, 0.006, 0.010), 0.0, 0.85, 0.0, 0.6),
        "teal": ((0.004, 0.06, 0.055), 0.0, 0.3, 0.0, 0.0),
        "clay": ((0.30, 0.30, 0.32), 0.0, 0.6, 0.0, 0.0),
    }[name]
    (r, g, b), metal, rough, coat, noise = spec
    m = bpy.data.materials.new("PAL " + name)
    m.use_nodes = True
    m.diffuse_color = (r ** 0.6, g ** 0.6, b ** 0.6, 1)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    if name == "glow":
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.07, 0.004, 1)
        bsdf.inputs["Emission Strength"].default_value = 1.6
    if name == "teal":
        bsdf.inputs["Emission Color"].default_value = (0.012, 0.50, 0.40, 1)
        bsdf.inputs["Emission Strength"].default_value = 1.8
    if noise:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        big = nt.nodes.new("ShaderNodeTexNoise")
        big.inputs["Scale"].default_value = 0.45
        big.inputs["Detail"].default_value = 8
        big.inputs["Roughness"].default_value = 0.65
        nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.inputs["From Min"].default_value, rmap.inputs["From Max"].default_value = 0.3, 0.7
        rmap.inputs["To Min"].default_value = rough - 0.10 * noise
        rmap.inputs["To Max"].default_value = min(rough + 0.34 * noise, 1)
        nt.links.new(big.outputs["Fac"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        a, bb = [s for s in mix.inputs if s.type == "RGBA"][:2]
        lo = 1 - 0.8 * noise
        a.default_value = (r * lo, g * lo * 0.95, b * lo * 0.95, 1)
        bb.default_value = (min(r * 1.35, 1), min(g * 1.35, 1), min(b * 1.35, 1), 1)
        nt.links.new(big.outputs["Fac"], mix.inputs["Factor"])
        nt.links.new([o for o in mix.outputs if o.type == "RGBA"][0], bsdf.inputs["Base Color"])
    return m


# ---------------------------------------------------------------- basic solids
def loft(rings):
    """Closed solid through rings (each N x 3, same N), capped at both ends."""
    n = len(rings[0])
    V = np.concatenate(rings)
    F = []
    for i in range(len(rings) - 1):
        for j in range(n):
            k = (j + 1) % n
            F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    F.append(tuple(range(n - 1, -1, -1)))
    F.append(tuple((len(rings) - 1) * n + j for j in range(n)))
    return V, F


def ngon(r, n=32, z=0.0, turn=0.0, af=False, squash=1.0):
    """Regular polygon ring of circumradius r (or across-flats r*2 with af), flats facing the axes when af."""
    if af:
        r, turn = r / math.cos(math.pi / n), math.pi / n
    a = np.arange(n) / n * TAU + turn
    return np.stack([r * np.sin(a), -r * squash * np.cos(a), np.full(n, float(z))], -1)


def revolve(profile, n=40, **kw):
    """profile: (r, z) pairs, bottom to top; both ends capped."""
    return loft([ngon(max(r, 1e-3), n, z, **kw) for r, z in profile])


def box(cx, cy, cz, sx, sy, sz, taper=1.0):
    r = []
    for s, z in ((1, cz - sz / 2), (taper, cz + sz / 2)):
        r.append(np.array([[cx - sx / 2 * s, cy - sy / 2 * s, z], [cx + sx / 2 * s, cy - sy / 2 * s, z],
                           [cx + sx / 2 * s, cy + sy / 2 * s, z], [cx - sx / 2 * s, cy + sy / 2 * s, z]]))
    return loft(r)


def move(VF, rot=None, at=(0, 0, 0), scale=None):
    """rot: XYZ euler in degrees; then translate."""
    V, F = VF
    V = np.array(V, float)
    if scale is not None:
        V = V * np.array(scale)
    if rot is not None:
        from mathutils import Euler
        R = np.array(Euler([math.radians(a) for a in rot]).to_matrix())
        V = V @ R.T
    return V + np.array(at, float), F


def join(*items):
    Vs, Fs, k = [], [], 0
    for V, F in items:
        Vs.append(np.asarray(V, float))
        Fs += [tuple(i + k for i in f) for f in F]
        k += len(V)
    return np.concatenate(Vs), Fs


def sweep(path, prof, inward, normal, closed=True):
    """Sweep a profile [(a, b), ...] along a path: point + a * inward + b * normal, inward already mitred."""
    path, inward, normal = map(np.asarray, (path, inward, normal))
    n, m = len(path), len(prof)
    V = np.concatenate([[path[i] + a * inward[i] + b * normal[i] for a, b in prof] for i in range(n)])
    F = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for q in range(m):
            r = (q + 1) % m
            F.append((i * m + q, i * m + r, j * m + r, j * m + q))
    if not closed:
        F.append(tuple(range(m)))
        F.append(tuple((n - 1) * m + q for q in range(m - 1, -1, -1)))
    return V, F


def tube(path, r, n=8, closed=False, taper=None):
    """Round bar along a polyline (rotation-minimising frame), r in mm, optional taper list per point."""
    P = np.asarray(path, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None] + 1e-12
    u = np.cross(T[0], [0.31, 0.77, 0.55])
    u /= np.linalg.norm(u)
    rings = []
    for i in range(len(P)):
        u = u - T[i] * (u @ T[i])
        u /= np.linalg.norm(u)
        w = np.cross(T[i], u)
        rr = r * (taper[i] if taper is not None else 1)
        a = np.arange(n) / n * TAU
        rings.append(P[i] + rr * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    return loft(rings)


# ---------------------------------------------------------------- forms: a limb or body as a stack of cross-sections
def pchip(x, y, q):
    x, y = np.asarray(x, float), np.asarray(y, float)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    q = np.clip(np.asarray(q, float), x[0], x[-1])
    i = np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2)
    t = (q - x[i]) / h[i]
    return ((1 + 2 * t) * (1 - t) ** 2 * y[i] + t * (1 - t) ** 2 * h[i] * m[i]
            + t * t * (3 - 2 * t) * y[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])


class Form:
    """Cross-sections keyed by z: (z, half width, half depth, x centre, y centre, front keel, squareness).

    theta 0 is the front (-Y), 90 degrees is +X (outboard on a left limb). The keel pushes a crease out at the front.
    Plates are cut from the form's own surface, so armour always follows the body underneath it.
    """

    def __init__(self, keys, linear=False, back_keel=0.0, k=0.69):
        self.k = k      # facet: forged flats at the front, sides and corners (squareness 3 and up is a plain rounded box)
        K = np.array(sorted([tuple(k) + (0, 0, 0, 2.4)[len(k) - 3:] for k in keys]), float)
        self.K, self.linear, self.bk = K, linear, back_keel

    def at(self, z):
        f = (lambda i: np.interp(z, self.K[:, 0], self.K[:, i])) if self.linear else (
            lambda i: pchip(self.K[:, 0], self.K[:, i], z))
        return [f(i) for i in range(1, 7)]

    def snap(self, th, ends=True):
        """Move the nearest samples onto the facet corners, so creases run straight."""
        th = np.array(th, float)
        if self.K[:, 6].max() >= 3:
            return th
        a = math.atan2(self.k, 1 - self.k)
        half = abs(th[1] - th[0]) * 0.51
        for c in (0, a, TAU / 4 - a, math.pi - a, TAU / 4 + a, math.pi, -a, a - TAU / 4, a - math.pi, -TAU / 4 - a, math.pi + a, 1.5 * math.pi - a, TAU - a, 1.5 * math.pi + a):
            i = int(np.argmin(np.abs(th - c)))
            if abs(th[i] - c) <= half and (not ends or 0 < i < len(th) - 1):
                th[i] = c
        return th

    def raw(self, th, z):
        th, z = np.broadcast_arrays(np.asarray(th, float), np.asarray(z, float))
        w, d, x0, y0, keel, p = self.at(z)
        s, c = np.sin(th), np.cos(th)
        if self.K[:, 6].max() >= 3:
            x = np.sign(s) * np.abs(s) ** (2 / p)
            y = -np.sign(c) * np.abs(c) ** (2 / p)
        else:
            q = 1 / np.maximum(np.maximum(np.abs(s), np.abs(c)), (np.abs(s) + np.abs(c)) * self.k)
            x, y = s * q, -c * q
        k = np.maximum(0, 1 - np.abs(x) * 1.15)
        y = y * d - np.where(c > 0, keel * k, 0) + np.where(c < 0, self.bk * k, 0)
        return np.stack([x0 + x * w, y0 + y, z], -1)

    def pt(self, th, z, off=0.0):
        e = 1e-3
        P = self.raw(th, z)
        a = self.raw(np.asarray(th) + 0.04, z) - self.raw(np.asarray(th) - 0.04, z)
        zc = np.clip(np.asarray(z, float), self.K[0, 0] + e * 20, self.K[-1, 0] - e * 20)
        b = self.raw(th, zc + e * 10) - self.raw(th, zc - e * 10)
        n = np.cross(a, b)
        n /= np.linalg.norm(n, axis=-1)[..., None] + 1e-12
        return P + n * np.asarray(off)[..., None] if np.ndim(off) else P + n * off, n

    def solid(self, z0=None, z1=None, nz=14, n=48, off=0.0):
        z0 = self.K[0, 0] if z0 is None else z0
        z1 = self.K[-1, 0] if z1 is None else z1
        th = self.snap(np.arange(n) / n * TAU, ends=False)
        zs = [z for z in self.K[:, 0] if z0 <= z <= z1] if self.linear else np.linspace(z0, z1, nz)
        return loft([self.pt(th, np.full(n, z), off)[0] if off else self.raw(th, np.full(n, z)) for z in zs])

    def grid(self, t0, t1, lo, hi, off, nu=24, nv=14):
        """Surface patch: theta t0..t1 (degrees), z from lo(s) to hi(s), s running -1..1 across it."""
        s = np.linspace(-1, 1, nu + 1)
        L = np.array([lo(q) if callable(lo) else lo for q in s], float)
        H = np.array([hi(q) if callable(hi) else hi for q in s], float)
        T0 = np.radians(t0(np.linspace(0, 1, nv + 1)) if callable(t0) else np.full(nv + 1, float(t0)))
        T1 = np.radians(t1(np.linspace(0, 1, nv + 1)) if callable(t1) else np.full(nv + 1, float(t1)))
        v = np.linspace(0, 1, nv + 1)
        z = L[:, None] + (H - L)[:, None] * v[None]
        th = T0[None] + (T1 - T0)[None] * ((s + 1) / 2)[:, None]
        if not callable(t0) and not callable(t1):
            th = np.repeat(self.snap(th[:, 0])[:, None], nv + 1, 1)
        return self.pt(th, z, off)


def lancet(base, tip, k=1.4):
    """An edge that rises to a gothic point at the middle: base at the sides, base+tip at the centre."""
    return lambda s: base + tip * (1 - abs(s) ** k)


def plate(part, name, grid, t=0.5, mat="enamel", trim=0.55, trim_h=0.22, trim_mat="gold", bevel=0.1):
    """An armour plate from a surface patch (points, normals): a solid of thickness t with a proud trim round its edge."""
    P, N = grid
    nu, nv = P.shape[0], P.shape[1]
    top = P + N * t
    V = np.concatenate([top.reshape(-1, 3), P.reshape(-1, 3)])
    k = nu * nv
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
            F += [(a, b, c, d), (k + d, k + c, k + b, k + a)]
    ring = [i * nv for i in range(nu)] + [(nu - 1) * nv + j for j in range(1, nv)] + \
        [i * nv + nv - 1 for i in range(nu - 2, -1, -1)] + [j for j in range(nv - 2, 0, -1)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        F.append((b, a, k + a, k + b))
    ob = part.add(name, V, F, mat, bevel=bevel, smooth=28)
    if trim:
        part.add(name + "_trim", *rim(top.reshape(-1, 3)[ring], N.reshape(-1, 3)[ring], trim, trim_h, t), trim_mat, bevel=0.07)
    return ob


def rim(path, nrm, w, h, t, inset=-0.12):
    """A raised border strip that follows a closed edge, mitred at the corners."""
    P, N = np.asarray(path, float), np.asarray(nrm, float)
    keep = np.linalg.norm(P - np.roll(P, 1, 0), axis=1) > 1e-4
    P, N = P[keep], N[keep]
    seg = np.roll(P, -1, 0) - P
    seg /= np.linalg.norm(seg, axis=1)[:, None]
    side = np.cross(N, seg)
    side /= np.linalg.norm(side, axis=1)[:, None]
    prev = np.roll(side, 1, 0)
    m = side + prev
    m /= np.maximum(1 + (side * prev).sum(1), 0.28)[:, None]
    cen = P.mean(0)
    if ((cen - P) * m).sum() < 0:
        m = -m
    prof = [(inset, -t * 0.8), (inset, h * 0.55), (inset + 0.12, h), (w - 0.14, h), (w, h * 0.45), (w, -t * 0.5)]
    return sweep(P, prof, m, N)


# ---------------------------------------------------------------- gothic furniture
def spire(h, r, n=8, cross=True):
    """A cathedral pinnacle standing on z=0: plinth, shaft with collars, crocketed cone, finial. Returns (enamel, gold)."""
    s = [ngon(q * r, n, z * h, turn=math.pi / n) for q, z in
         ((1.0, 0), (1.0, 0.05), (0.76, 0.09), (0.76, 0.36), (0.95, 0.40), (0.95, 0.43), (0.70, 0.45), (0.10, 0.93))]
    body = loft(s)
    gold = [move(revolve([(1.12 * r, 0), (1.12 * r, 0.03 * h), (0.9 * r, 0.05 * h)], n), at=(0, 0, 0.05 * h)),
            move(revolve([(0.85 * r, 0), (1.15 * r, 0.02 * h), (1.15 * r, 0.05 * h), (0.8 * r, 0.075 * h)], n), at=(0, 0, 0.375 * h)),
            move(revolve([(0.62 * r, 0), (0.62 * r, 0.02 * h), (0.5 * r, 0.03 * h)], n), at=(0, 0, 0.56 * h)),
            move(revolve([(0.14 * r, 0), (0.42 * r, 0.02 * h), (0.42 * r, 0.035 * h), (0.16 * r, 0.055 * h),
                          (0.16 * r, 0.09 * h), (0.02, 0.17 * h)], 10), at=(0, 0, 0.86 * h))]
    for k in range(4):                                # corner ribs: they carry the print and catch the light
        a = k * TAU / 4 + TAU / 8
        d = np.array([math.sin(a), -math.cos(a), 0])
        gold.append(tube([d * 0.80 * r + [0, 0, 0.1 * h], d * 0.80 * r + [0, 0, 0.38 * h]], 0.13 * r + 0.08, 6))
        gold.append(tube([d * 0.72 * r + [0, 0, 0.45 * h], d * 0.14 * r + [0, 0, 0.9 * h]], 0.09 * r + 0.08, 6))
    return body, join(*gold)


# ---------------------------------------------------------------- viewport (moves only to show the work)
def look(target, dist, yaw=30, pitch=12, shading=None):
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                sp = a.spaces.active
                r = sp.region_3d
                from mathutils import Euler
                r.view_perspective = "PERSP"
                r.view_rotation = Euler((math.radians(90 - pitch), 0, math.radians(yaw))).to_quaternion()
                r.view_location, r.view_distance = Vector(target), dist
                sp.clip_start, sp.clip_end = 0.1, 5000
                if shading:
                    sp.shading.type = shading
                a.tag_redraw()
