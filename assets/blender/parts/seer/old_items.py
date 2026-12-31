"""The Kinetic Claws and the Hellfire launcher (Meshy, 2026-10-31), off their old round pegs and onto the shared L plug.

    ~/bvenv/bin/python old_items.py WORK ITEMS      # ITEMS: models/seer-polish in the project library (stl/, glb/)

Cuts away the old half ball or collar and writes WORK/seer/<item>.paint.npz in the item's seat frame. The colours come from the baked
game models.
"""
import struct
import sys
from pathlib import Path

import bpy
import manifold3d as mf
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "knight")]
import lib  # noqa: E402
import paint  # noqa: E402
import refine as rf  # noqa: E402

# item: old seat, its outward axis, how much of the old root goes, how far the rest moves out
ITEMS = {"kinetic-claws": ((14.811, -2.691, 25.972), (0.2456, -0.6189, -0.746), 0.95, 0.9),
         "hellfire-missiles": ((9.5, 3.5, 51.778), (0, 0, 1), 0.75, 0.55)}


def main(work, items):
    for k, (seat, out, cut, lift) in ITEMS.items():
        b = (Path(items) / "stl" / f"{k}.stl").read_bytes()
        n = struct.unpack("<I", b[80:84])[0]
        tri = np.frombuffer(b[84:], np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), n)["v"].reshape(-1, 3)
        V, inv = np.unique(tri, axis=0, return_inverse=True)
        X = np.array(lib.seat_frame(seat, out).inverted())
        V = V @ X[:3, :3].T + X[:3, 3]
        F = inv.reshape(-1, 3)
        F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        me = mf.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32))
        m = mf.Manifold(me)
        m = m - mf.Manifold.cube((60, 60, 40)).translate((-30, -30, cut - 40))
        ps = [p for p in m.decompose() if p.volume() > 0.4]
        q = mf.Manifold.batch_boolean(ps, mf.OpType.Add).to_mesh()
        V, F = np.asarray(q.vert_properties, float), np.asarray(q.tri_verts).astype(np.int64)
        for _ in range(6):
            n = len(V)
            V, F, _u = rf.split(V, F, lambda a, b: np.linalg.norm(V[a] - V[b], axis=1) > 0.16)
            if len(V) == n:
                break
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(Path(items) / "glb" / f"{k}.glb"))
        low = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
        lo = np.array([low.matrix_world @ v.co for v in low.data.vertices]) * 1.5
        X2 = X[:3, :3]
        lo = lo @ X2.T                              # the game model is in walker axes with its origin on the wrist or seat
        full = (np.unique(tri, axis=0) @ X2.T + X[:3, 3])
        move = (full.min(0) + full.max(0) - lo.min(0) - lo.max(0)) / 2
        print(k, "size", (full.max(0) - full.min(0)).round(2), (lo.max(0) - lo.min(0)).round(2), "moved", move.round(2))
        low.data.vertices.foreach_set("co", (lo + move).astype(np.float32).ravel())
        low.data.update()
        low.matrix_world = Matrix()
        C = rf.colours(V, low)
        V, F, K, W = paint.finish(k, V, F, C, np.zeros(len(V), bool))
        V = V + [0, 0, lift]
        np.savez(Path(work) / "seer" / f"{k}.paint.npz", V=V.astype(np.float32), T=F.astype(np.int32), K=K.astype(np.float32), W=W.astype(np.float32))
        print(k, len(F), "gold/crimson/ivory/teal", (K > 0.5).mean(0).round(3), "box", V.min(0).round(1), V.max(0).round(1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
