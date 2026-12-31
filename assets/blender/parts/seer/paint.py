"""Read the sculpt's painted colour and turn it into finishes (step 4 of 4; needs no Blender scene).

    ~/bvenv/bin/python paint.py WORK      # WORK/seer/<part>.npz -> WORK/seer/<part>.paint.npz: V, T and per vertex K, W

Meshy painted plate and trim the same gilt. The faction board has bone-white plate inside gold trim, and the sculpt's shape tells the two
apart: plate is broad and smooth, trim is a thin raised rib. So gilt that is flat over PLATE_R, on the parts that wear plate, becomes
ivory, and the rest gold. K: gold, crimson, ivory, teal (0..1; frame metal is what is left). W: wear, the paint's light and dark
within its own finish (1 is average).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "knight"))
from refine import split  # noqa: E402

PLATE_R = {"torso": 0.5, "helm": 0.24, "thigh": 0.32, "arm": 0.32, "shin": 0.32}      # mm, 0.42 elsewhere
EDGE = 0.14
# which gilt may turn ivory, per part: a function of the vertices (print mm)
PLATES = {"torso": lambda P: P[:, 1] < 4.5, "helm": lambda P: np.ones(len(P), bool), "pauldron": lambda P: P[:, 2] > 47.5, "pelvis": lambda P: (P[:, 1] < 3) & (np.abs(P[:, 0]) > 2.6) & (P[:, 2] > 28),
          "thigh": lambda P: np.ones(len(P), bool), "shin": lambda P: np.ones(len(P), bool), "arm": lambda P: P[:, 2] < 47.2}


def ramp(x, a, b):
    return np.clip((x - a) / (b - a), 0, 1)


def smooth(E, K, n, rounds):
    deg = np.bincount(E.ravel(), minlength=n)[:, None]
    for _ in range(rounds):
        S = np.stack([np.bincount(E[:, 0], K[E[:, 1], c], n) + np.bincount(E[:, 1], K[E[:, 0], c], n) for c in range(K.shape[1])], 1)
        K = (K * 2 + S) / (2 + deg)
    return K


def paint(name, P, T, tex):
    for _ in range(6):                                          # broad plates have big triangles: too few points to hold paint
        m = len(P)
        P, T, _u = split(P, T, lambda a, b: np.linalg.norm(P[a, :3] - P[b, :3], axis=1) > EDGE)
        if len(P) == m:
            break
    _, first, inv = np.unique(P[:, :3], axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    V, F = P[first, :3].astype(np.float64), inv[T]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    n = len(V)
    # each vertex takes the paint of any corner that has some
    uv = P[:, 3:5]
    real = uv[:, 0] >= 0
    h, w = tex.shape[:2]
    c = tex[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]
    cnt = np.bincount(inv, real, n)
    C = np.stack([np.bincount(inv, c[:, k] * real, n) for k in range(3)], 1) / np.maximum(cnt, 1)[:, None]
    return finish(name, V, F, C, cnt == 0)


def finish(name, V, F, C, bare):
    """Colour to finishes. bare: vertices with no paint of their own (cut faces, designed solids)."""
    n = len(V)
    r, g, b = C.T
    L = C @ [0.3, 0.55, 0.15]
    red = ramp((r - g) / (r + 0.05), 0.42, 0.60) * ramp(r, 0.14, 0.24)
    teal = ramp(np.minimum(g, b) - r, 0.03, 0.10) * ramp(L, 0.22, 0.32)
    gilt = ramp(L, 0.19, 0.27) * (1 - red) * (1 - teal)
    N = np.zeros((n, 3))
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3):
        for k in range(3):
            N[:, k] += np.bincount(F[:, i], fn[:, k], n)
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
    plate = np.zeros(n)
    q = np.flatnonzero(gilt > 0.05)
    R = PLATE_R.get(name, 0.42)
    area = np.linalg.norm(fn, axis=1)                       # even samples over the surface, about 48 in reach of each point
    pick = np.random.default_rng(0).choice(len(F), int(area.sum() / 2 * 15 / R ** 2), p=area / area.sum())
    S, SN = V[F[pick]].mean(1), fn[pick] / area[pick][:, None]
    near = cKDTree(S).query(V[q], k=52, distance_upper_bound=R, workers=-1)[1]
    ok = near < len(S)
    nn = SN[np.where(ok, near, 0)] * ok[..., None]
    same = (nn * N[q][:, None]).sum(2) > 0                  # not the far side of a thin plate
    flat = np.linalg.norm((nn * same[..., None]).sum(1), axis=1) / np.maximum((ok & same).sum(1), 1)
    flat = ramp(flat, 0.90, 0.95)
    if name in PLATES:
        plate[q] = flat * PLATES[name](V[q]) * (L[q] > 0.36)
    gilt[q] *= 1 - flat * (1 - ramp(L[q], 0.30, 0.38))      # broad and dim: a wing's skin or a robe, not gilding
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    plate = smooth(E, plate[:, None], n, 14)[:, 0]
    plate = ramp(plate, 0.42, 0.58)
    K = np.stack([gilt * (1 - plate), red, gilt * plate, teal], 1)
    K[bare] = 0
    K = smooth(E, K, n, 3)
    W = np.ones(n)
    for k in range(3):                                          # light and dark inside each finish
        m = K[:, k] > 0.6
        if m.sum() > 50:
            W[m] = np.clip((L[m] / np.percentile(L[m], 62)) ** 1.6, 0.22, 1.35)
    W = smooth(E, W[:, None], n, 2)[:, 0]
    return V, F, K, W


def main(work, only=None):
    d = Path(work)
    tex = np.asarray(Image.open(d / "tex_0.jpg").convert("RGB"), np.float32) / 255
    for f in sorted((d / "seer").glob("*.npz")):
        k = f.name[:-4]
        if k.endswith(".paint") or (only and k not in only):
            continue
        z = np.load(f)
        V, T, K, W = paint(k, z["P"], z["T"], tex)
        np.savez(d / "seer" / f"{k}.paint.npz", V=V.astype(np.float32), T=T.astype(np.int32), K=K.astype(np.float32), W=W.astype(np.float32))
        print(k, len(T), "gold/crimson/ivory/teal", (K > 0.5).mean(0).round(3), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
