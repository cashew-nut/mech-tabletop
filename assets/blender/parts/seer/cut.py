"""Body joints and arm cuts of the refined Seer (step 3 of 4; numpy + manifold3d, no Blender).

    ~/bvenv/bin/python cut.py WORK        # reads WORK/parts and WORK/kit (split.py, joints.py with MODEL=seraph), writes WORK/seer

The sculpt's limbs stay as they are. Each one gets connector size S inside it (docs/connector-standard.md): an octagon peg, a 1 x 1 mm
magnet each side and a slim gunmetal boss that only shows where the limb is thinner than the boss. The upper arm ends at the sculpt's own
elbow hub; the forearm keeps its tendons between the two cups that ../seer/body.py builds. Faces cut here carry UV (-1, -1), bosses (-3, -3).
"""
import sys
from itertools import product
from pathlib import Path

import manifold3d as mf
import numpy as np

import pose

AF, PEG, CLEAR, GAP, MAG, BOSS = 2.0, 1.8, 0.1, 0.2, (0.5, 1.0), 1.5
CAP, STEEL = (-1.0, -1.0), (-3.0, -3.0)


def load(path):
    d = np.load(path)
    return mf.Manifold(mf.Mesh(vert_properties=d["P"].astype(np.float32), tri_verts=d["T"].astype(np.uint32),
                               merge_from_vert=d["mf"].astype(np.uint32), merge_to_vert=d["mt"].astype(np.uint32)))


def save(m, path):
    q = m.to_mesh()
    np.savez(path, P=np.asarray(q.vert_properties), T=np.asarray(q.tri_verts), mf=np.asarray(q.merge_from_vert), mt=np.asarray(q.merge_to_vert))


def tag(m, uv):
    return m.set_properties(2, lambda p, old: uv)


def place(m, centre, axis):
    """Local +z onto `axis` at `centre`; a flat of the octagon stays towards the front."""
    z = np.asarray(axis, float) / np.linalg.norm(axis)
    y = np.array([0, 1.0, 0]) if abs(z[1]) < 0.8 else np.array([0, 0, 1.0])
    y = y - z * (y @ z)
    y /= np.linalg.norm(y)
    return m.transform(np.stack([np.cross(y, z), y, z, np.asarray(centre, float)], 1).tolist())


def rod(r, z0, z1, n=40, turn=0.0):
    return mf.Manifold.cylinder(z1 - z0, r, -1.0, n).rotate((0, 0, turn)).translate((0, 0, z0))


def octagon(af, z0, z1):
    return rod(af / 2 / np.cos(np.pi / 8), z0, z1, 8, 22.5)


def joint(parts, child, parent, centre, axis, mirrored=False, root=2.2, boss=BOSS):
    """`axis` runs from the child into the parent; the seat is at `centre`. mirrored: a centre part takes the right side's hole as well."""
    deep = PEG + GAP + MAG[1] + 0.05
    at = lambda m, uv: tag(place(m, centre, axis), uv)
    cone = lambda r0, r1, z0, z1: mf.Manifold.cylinder(z1 - z0, r0, r1, 40).translate((0, 0, z0))
    male = at(rod(boss, -0.45, 0) + cone(0.35, boss, -root, -0.45), STEEL) + at(octagon(AF, -0.5, PEG), STEEL) - at(rod(MAG[0] + 0.05, PEG - MAG[1] - 0.05, PEG + 1), CAP)
    shell = at(rod(boss, 0, PEG + GAP + 0.1) + cone(boss, 0.7, PEG + GAP + 0.1, deep + 0.5), STEEL)
    hole = at(octagon(AF + 2 * CLEAR, -0.01, PEG + GAP) + rod(MAG[0] + 0.05, 0, deep), CAP)
    room = at(rod(boss + 0.03, -root - 0.5, 0), CAP)                  # the parent leaves the child's boss free, and the other way round
    away = at(rod(boss + 0.03, 0, deep + 1), CAP)
    flip = lambda m: m.mirror((1, 0, 0))
    for side in ((lambda m: m, flip) if mirrored else (lambda m: m,)):
        parts[parent] = parts[parent] - side(room) + side(shell) - side(hole)
    parts[child] = parts[child] - away + male


def main(work):
    work = Path(work)
    out = work / "seer"
    out.mkdir(exist_ok=True)
    parts = {k: load(work / "kit" / f"{k}.npz")
             for k in ("torso", "pelvis", "helm", "crown", "back", "pauldron", "arm", "forearm", "thigh", "shin", "foot", "spear")}
    up = lambda a, b: np.subtract(pose.J[b], pose.J[a])
    # the elbow and wrist: planes square to the bones
    H, D, U = pose.HINGE, pose.D, pose.unit(up("elbow0", "shoulder"))
    parts["arm"] = tag_cut(parts["arm"], U, U @ H + pose.ARM_END)
    f = tag_cut(parts["forearm"], D, D @ pose.spot(pose.ELBOW) + 0.9)
    f = tag_cut(f, -D, -(D @ pose.spot(pose.WRIST) - 1.6))
    # the wrist cup's bore runs through the tendons' ends
    parts["forearm"] = f - tag(place(rod(3.0, -5, 0.9), pose.spot(pose.ELBOW), D) + place(rod(1.8, -4.0, 3), pose.spot(pose.WRIST), D), CAP)
    # the wing gives way to the elbow cup, however far the arm is bent
    for b in range(-5, 65, 5):
        d = pose.bend(D, pose.REST + b)
        parts["pauldron"] = parts["pauldron"] - tag(place(rod(2.75, 0.4, pose.ELBOW + 0.9), H, d), CAP)
    # and to the hinge and its yoke; the wing lies along the upper arm, so leave a hair of air between them, and between back and right wing
    hub = place(rod(1.85, -1.95, 1.95), H, (1, 0, 0)) + mf.Manifold.sphere(2.15, 48).translate(tuple(H + U * 1.3))
    parts["pauldron"] = apart(parts["pauldron"] - tag(hub, CAP), parts["arm"])
    cup = tag(place(rod(3.0, -1.7, 1.0), pose.SHOULDER, (0, 0, 1)), CAP)       # the launcher socket's rim (body.py)
    parts["back"] = apart(parts["back"] - cup - cup.mirror((1, 0, 0)), parts["pauldron"].mirror((1, 0, 0)))
    s = pose.SPEAR
    parts["spear"] = tag_cut(parts["spear"], s["dir"], s["dir"] @ s["root"])
    joint(parts, "arm", "torso", (7.0, 5.0, 48.55), (-1, 0, 0), True, root=0.9)
    joint(parts, "pauldron", "torso", (5.4, 7.82, 51.0), (0, -1, 0), True, root=2.4, boss=1.35)
    joint(parts, "back", "torso", (0.55, 10.2, 50.3), (0, -0.1, -1), root=1.6)
    joint(parts, "thigh", "pelvis", pose.J["hip"], up("knee", "hip"), True)
    joint(parts, "shin", "thigh", pose.J["knee"], up("knee", "hip"))
    joint(parts, "foot", "shin", pose.J["ankle"], up("ankle", "knee"))
    for k, m in parts.items():
        ps = sorted(m.decompose(), key=lambda p: -p.volume())
        keep = [p for p in ps if p.volume() > (0.35 if k in ("forearm", "spear") else 1.0)]
        m = mf.Manifold.batch_boolean(keep, mf.OpType.Add) if len(keep) > 1 else keep[0]
        save(m, out / f"{k}.npz")
        print(f"{k:9s} {m.num_tri():7d} tris  pieces {[round(p.volume(), 2) for p in keep]}  dropped {round(sum(p.volume() for p in ps) - sum(p.volume() for p in keep), 2)} mm3")


def apart(m, other, air=0.08):
    other = tag(other, CAP)
    for v in [(0, 0, 0), *np.concatenate([np.eye(3), -np.eye(3)]) * air, *(np.array(list(product((-1, 1), repeat=3))) * air * 0.58)]:
        m = m - other.translate(tuple(v))
    return m


def tag_cut(m, n, d):
    """Keep the side of the plane n.p = d that n points to; the new face is a cap."""
    n = np.asarray(n, float)
    slab = tag(place(rod(80, -160, 0, 24), n * d / (n @ n), n), CAP)
    return m - slab


if __name__ == "__main__":
    main(sys.argv[1])
