"""The shared connector: one shape, two sizes. See docs/connector-standard.md.

Seat frame: origin at the centre of the seat, +Z out of the socket towards the item, -Y to the walker's front.
The body always has the socket, the item (weapon, hand, forearm) always has the plug.
"""
import math

from lib import TAU, join, loft, move, ngon, revolve
import numpy as np

CLEAR = 0.10       # per side, peg to hole
GAP = 0.20         # air under the peg tip, so the seat faces touch first
POCKET = 0.05      # magnet pocket slack, per side and in depth

# af: peg across flats. peg: length. collar: outside diameter at the seat. magnet: diameter x thickness (stock discs).
SIZES = {
    "H": dict(af=3.8, peg=2.8, collar=5.8, magnet=(3.0, 1.0), use="elbow: anything that replaces a forearm"),
    "L": dict(af=2.8, peg=2.4, collar=4.6, magnet=(2.0, 1.0), use="wrist and shoulder: hands, blades, launchers"),
}


def depth(size):
    """Seat to the bottom of the magnet pocket."""
    s = SIZES[size]
    return s["peg"] + GAP + s["magnet"][1] + POCKET


def walls(size):
    s = SIZES[size]
    corner = (s["af"] / 2 + CLEAR) / math.cos(math.pi / 8)
    return dict(socket_wall=round(s["collar"] / 2 - corner, 3), peg_wall=round(s["af"] / 2 - s["magnet"][0] / 2 - POCKET, 3),
                depth=round(depth(size), 2))


def _bore(outer, inner):
    """A closed solid with a blind bore: outer rings from the bottom up to the mouth, then inner rings back down."""
    return loft(outer + inner)


def socket(part, size, at=None, sleeve=None, name="socket", floor=0.6, foot=0.94, profile=None, mats=("steel", "gold", "dark")):
    """The socket fitting, seat at z=0, bored down -Z. `sleeve`: how far the housing runs below the seat. A faction may give the housing its
    own outline (`profile`: radius, z from the bottom up to the mouth) and metals (housing, band, studs); the bore never changes."""
    s = SIZES[size]
    R, h = s["collar"] / 2, s["af"] / 2 + CLEAR
    mr, D = s["magnet"][0] / 2 + POCKET, depth(size)
    L = max(sleeve or 0, D + floor)
    n = 32
    out = [ngon(R * foot * 0.8, n, -L), ngon(R * foot, n, -L + 0.5), ngon(R * foot, n, -1.5), ngon(R, n, -1.15), ngon(R, n, -0.25), ngon(R - 0.25, n, 0)]
    if profile:
        out = [ngon(r, n, z) for r, z in profile]

    def octa(af, z):          # the octagon carried on 32 points, so the bore lofts cleanly from the round mouth
        a = np.arange(n) / n * TAU
        k = (a + math.pi / 8) % (TAU / 8) - math.pi / 8
        r = af / np.cos(k)
        return np.stack([r * np.sin(a), -r * np.cos(a), np.full(n, float(z))], -1)
    bore = [octa(h + 0.22, 0), octa(h, -0.22), octa(h, -s["peg"] - GAP), ngon(mr, n, -s["peg"] - GAP), ngon(mr, n, -D)]
    at = at or (lambda VF: VF)
    part.add(name, *at(_bore(out, bore)), mats[0], bevel=0, smooth=30)
    # the visible signature: a gold band under the seat with eight studs, one per index position, and a front mark
    gold = [ring(R - 0.15, R + 0.32, -1.30, -0.42)]
    part.add(name + "_band", *at(join(*gold)), mats[1], bevel=0.08)
    studs = [move(revolve([(0.20, 0), (0.20, 0.16), (0.12, 0.24)], 8), rot=(90, 0, 0), at=(0, -R - 0.26, -0.86))]
    st = []
    for k in range(8):
        a = k * TAU / 8
        c, q = math.cos(a), math.sin(a)
        V, F = studs[0]
        st.append((np.stack([V[:, 0] * c - V[:, 1] * q, V[:, 0] * q + V[:, 1] * c, V[:, 2]], -1), F))
    part.add(name + "_studs", *at(join(*st)), mats[2], bevel=0)
    part.add(name + "_magnet", *at(move(revolve([(mr - POCKET, 0), (mr - POCKET, s["magnet"][1])], 32), at=(0, 0, -D + 0.02))), "magnet", bevel=0.05)
    return L


def ring(r0, r1, z0, z1, n=48, c=0.14):
    """A closed chamfered hoop."""
    prof = [(r0, z0), (r1 - c, z0), (r1, z0 + c), (r1, z1 - c), (r1 - c, z1), (r0, z1)]
    m = len(prof)
    a = np.arange(n) / n * TAU
    V = np.array([[r * math.sin(t), -r * math.cos(t), z] for t in a for r, z in prof])
    F = [(i * m + q, i * m + (q + 1) % m, ((i + 1) % n) * m + (q + 1) % m, ((i + 1) % n) * m + q) for i in range(n) for q in range(m)]
    return V, F


def plug(part, size, at=None, neck=1.2, name="plug", mirror_z=False, mats=("steel",)):
    """The plug fitting: a flange on the seat (z=0 upwards to `neck`) and the octagon peg below it, magnet flush in its tip."""
    s = SIZES[size]
    R, h = s["collar"] / 2, s["af"] / 2
    mr, L, n = s["magnet"][0] / 2 + POCKET, s["peg"], 32

    def octa(af, z):
        a = np.arange(n) / n * TAU
        k = (a + math.pi / 8) % (TAU / 8) - math.pi / 8
        r = af / np.cos(k)
        return np.stack([r * np.sin(a), -r * np.cos(a), np.full(n, float(z))], -1)
    at = at or (lambda VF: VF)
    pocket = s["magnet"][1] + POCKET
    rings = [ngon(R * 0.92, n, neck), ngon(R, n, neck - 0.3), ngon(R, n, 0.25), ngon(R - 0.25, n, 0), octa(h, 0),
             octa(h, -L + 0.25), octa(h - 0.2, -L), ngon(mr, n, -L), ngon(mr, n, -L + pocket)]
    part.add(name, *at(loft(rings)), mats[0], bevel=0, smooth=30)
    part.add(name + "_magnet", *at(move(revolve([(mr - POCKET, 0), (mr - POCKET, s["magnet"][1])], 32), at=(0, 0, -L + 0.02))), "magnet", bevel=0.05)
