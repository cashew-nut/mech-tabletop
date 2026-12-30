"""Take the existing Paladin (Meshy sculpt, cut into closed parts) and refine it: full-detail solids, real materials instead of the
baked picture, and the shared connector cut in. Runs in the open Blender after run.scene(). SRC holds the STLs and the .blend."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import lib

MATS = ("enamel", "gold", "steel", "crimson", "bone")


def load(folder, names=("arm", "forearm", "hand", "blade")):
    """Bring in the full-detail solids as hi_<name>, 1 unit = 1 mm (project library: models/paladin-composite-polish/stl/)."""
    for k in names:
        bpy.ops.wm.stl_import(filepath=f"{folder}/{k}.stl", global_scale=1.0, use_scene_unit=False, forward_axis="Y", up_axis="Z")
        o = bpy.context.object
        for c in list(o.users_collection):
            c.objects.unlink(o)
        lib.coll("HI").objects.link(o)
        o.name = "hi_" + k


def image_of(ob):
    """The base colour picture of a baked game part, as an array (rows bottom up, as Blender stores them)."""
    for m in ob.data.materials:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and any(l.to_socket.name == "Base Color" or "olor" in l.to_socket.name for l in n.outputs[0].links):
                im = n.image
                a = np.empty(len(im.pixels), np.float32)
                im.pixels.foreach_get(a)
                return a.reshape(im.size[1], im.size[0], -1)[..., :3]
    raise SystemExit("no colour image on " + ob.name)


def colours(points, low):
    """Colour of the baked part at the surface point nearest each query point (world mm)."""
    me = low.data
    me.calc_loop_triangles()
    M = low.matrix_world
    vs = [M @ v.co for v in me.vertices]
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    loops = [tuple(t.loops) for t in me.loop_triangles]
    uv = me.uv_layers.active.data
    img = image_of(low)
    h, w = img.shape[:2]
    tree = BVHTree.FromPolygons(vs, tris)
    out = np.zeros((len(points), 3), np.float32)
    for i, p in enumerate(points):
        q, _, t, _ = tree.find_nearest(Vector(p))
        a, b, c = (vs[k] for k in tris[t])
        u, v, d = b - a, c - a, q - a
        uu, uv_, vv, du, dv = u @ u, u @ v, v @ v, d @ u, d @ v
        den = uu * vv - uv_ * uv_ or 1e-9
        s, r = (vv * du - uv_ * dv) / den, (uu * dv - uv_ * du) / den
        t2 = [uv[k].uv for k in loops[t]]
        x = t2[0] * (1 - s - r) + t2[1] * s + t2[2] * r
        out[i] = img[int(min(max(x[1], 0), 0.9999) * h), int(min(max(x[0], 0), 0.9999) * w)]
    return out


def classify(C):
    """Paint to material index: 0 enamel, 1 gold, 2 steel, 3 crimson, 4 bone."""
    r, g, b = C.T
    top = C.max(1)
    sat = (top - C.min(1)) / (top + 1e-6)
    k = np.zeros(len(C), int)
    k[(top > 0.45) & (sat < 0.22)] = 2
    k[(r > g * 1.12) & (g > b * 1.18) & (r > 0.22)] = 1
    k[(r > 0.25) & (g < r * 0.45)] = 3
    return k


# ---------------------------------------------------------------- paint: the picture becomes masks, the masks become metal
def masks(C):
    """Continuous gold, crimson and bright-steel masks (0..1) from the baked colour."""
    r, g, b = C.T
    st = lambda x, a, z: np.clip((x - a) / (z - a), 0, 1)
    warm = (r - b) / (r + 0.05)
    crimson = st((r - g) / (r + 0.05), 0.45, 0.65) * st(r, 0.16, 0.26)
    gold = st(warm, 0.18, 0.42) * st(r, 0.20, 0.40) * (1 - crimson)
    steel = st(C.max(1), 0.32, 0.50) * (1 - st(warm, 0.14, 0.32)) * (1 - crimson)
    return np.stack([gold, crimson, steel], 1)


def painted():
    """One material that turns the masks back into separate finishes with a crisp edge between them."""
    m = bpy.data.materials.get("PAL sculpt")
    if m:
        return m
    m = bpy.data.materials.new("PAL sculpt")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "masks"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(at.outputs["Color"], sep.inputs[0])
    last = None
    for name, ch in (("enamel", None), ("blade", 2), ("lacquer", 1), ("gold", 0)):
        src = lib.material(name).node_tree
        g = bpy.data.node_groups.get("PAL " + name) or as_group(src, "PAL " + name)
        n = nt.nodes.new("ShaderNodeGroup")
        n.node_tree = g
        if ch is None:
            last = n.outputs[0]
            continue
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.42, 0.58
        nt.links.new(sep.outputs[ch], r.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(r.outputs["Result"], mx.inputs[0])
        nt.links.new(last, mx.inputs[1])
        nt.links.new(n.outputs[0], mx.inputs[2])
        last = mx.outputs[0]
    nt.links.new(last, out.inputs["Surface"])
    return m


def as_group(src, name):
    """Copy a material's nodes into a group with one shader output, so finishes stay defined once, in lib.material."""
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    new = {}
    for n in src.nodes:
        if n.type == "OUTPUT_MATERIAL":
            c = g.nodes.new("NodeGroupOutput")
        else:
            c = g.nodes.new(n.bl_idname)
            if n.type == "MIX":
                c.data_type = n.data_type
            for a, b in zip(n.inputs, c.inputs):
                if hasattr(a, "default_value") and a.type != "SHADER":
                    b.default_value = a.default_value
        new[n.name] = c
    for l in src.links:
        i = list(l.from_node.outputs).index(l.from_socket)
        if l.to_node.type == "OUTPUT_MATERIAL":
            g.links.new(new[l.from_node.name].outputs[i], new[l.to_node.name].inputs[0])
        else:
            j = list(l.to_node.inputs).index(l.to_socket)
            g.links.new(new[l.from_node.name].outputs[i], new[l.to_node.name].inputs[j])
    return g


# ---------------------------------------------------------------- solids
def temp(VF, name="cut"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in VF[0]], [], [tuple(map(int, f)) for f in VF[1]])
    lib.fix_normals(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def boolean(ob, cutters, op="DIFFERENCE"):
    for VF in cutters:
        c = temp(VF)
        m = ob.modifiers.new("b", "BOOLEAN")
        m.operation, m.object, m.solver = op, c, "MANIFOLD"
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        if not len(me.polygons):                    # the quick solver refuses a solid with pinched edges; the exact one takes it
            bpy.data.meshes.remove(me)
            m.solver = "EXACT"
            dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        old, ob.data = ob.data, me
        bpy.data.meshes.remove(old)
        d = c.data
        bpy.data.objects.remove(c)
        bpy.data.meshes.remove(d)
    return ob


def copy_of(src, M=None, keep=None):
    """A working copy of a source solid, vertices taken into the frame `M` (a world matrix)."""
    o = bpy.data.objects.new("work", src.data.copy())
    bpy.context.scene.collection.objects.link(o)
    o.data.transform((M.inverted() if M else Matrix()) @ src.matrix_world)
    o.data.materials.clear()
    return o


def pieces(me):
    """Number of separate shells, and their sizes."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    seen, out = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        st, n = [v], 0
        seen.add(v)
        while st:
            q = st.pop()
            n += 1
            for e in q.link_edges:
                w = e.other_vert(q)
                if w not in seen:
                    seen.add(w)
                    st.append(w)
        out.append(n)
    bm.free()
    return sorted(out, reverse=True)


def drop_crumbs(ob, least=60):
    """Remove loose shells smaller than `least` vertices (slivers a cut leaves behind)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen, kill = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        st, grp = [v], [v]
        seen.add(v)
        while st:
            for e in st.pop().link_edges:
                for w in e.verts:
                    if w not in seen:
                        seen.add(w)
                        st.append(w)
                        grp.append(w)
        if len(grp) < least:
            kill += grp
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def heal(me, rounds=8):
    """Make a solid closed again: drop the few faces around open, pinched or zero-area spots and refill the hole."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="FIXED", ngon_method="EAR_CLIP")
    bmesh.ops.dissolve_degenerate(bm, dist=2e-3, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    for _ in range(rounds):
        bad = {v for e in bm.edges if len(e.link_faces) != 2 for v in e.verts} | {v for v in bm.verts if not v.is_manifold}
        if not bad:
            break
        bmesh.ops.delete(bm, geom=list(bad), context="VERTS")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
        r = bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=0)
        bmesh.ops.triangulate(bm, faces=r["faces"])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def densify(me, edge, rounds=8):
    """Split every edge longer than `edge` at its middle. Both faces on an edge use the same middle, so a closed solid stays closed."""
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = [tuple(p) for p in V.reshape(-1, 3)]
    T = [tuple(p.vertices) for p in me.polygons]
    for _ in range(rounds):
        P, mid, out = np.array(V), {}, []

        def m(a, b):
            k = (a, b) if a < b else (b, a)
            if k not in mid:
                if np.linalg.norm(P[a] - P[b]) <= edge:
                    mid[k] = None
                else:
                    mid[k] = len(V)
                    V.append(tuple((P[a] + P[b]) / 2))
            return mid[k]
        for a, b, c in T:
            ab, bc, ca = m(a, b), m(b, c), m(c, a)
            n = (ab is not None) + (bc is not None) + (ca is not None)
            if n == 0:
                out.append((a, b, c))
                continue
            if n == 3:
                out += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
                continue
            while ab is None or (n == 2 and bc is None):        # turn it so ab (and bc) are the split ones
                a, b, c, ab, bc, ca = b, c, a, bc, ca, ab
            if n == 1:
                out += [(a, ab, c), (ab, b, c)]
            else:
                out += [(ab, b, bc), (a, ab, bc), (a, bc, c)]
        if len(out) == len(T):
            break
        T = out
    me.clear_geometry()
    me.from_pydata(V, [], T)


def finish(part, name, ob, lows, M, relief=0.07, edge=0.28, touch=None, steel=True):
    """Refine a cut sculpt: even out the triangles, read the paint off the baked part, raise the gold, hand it to the part."""
    import bmesh
    drop_crumbs(ob)
    heal(ob.data)
    densify(ob.data, edge)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    P = [M @ v.co for v in bm.verts]
    best, C = None, None
    for low in lows:                                # nearest of the baked parts that this piece came from
        d = dist_to(P, low)
        c = colours(P, low)
        if best is None:
            best, C = d, c
        else:
            m = d < best
            C[m], best = c[m], np.minimum(d, best)
    K = masks(C)
    if not steel:                                   # baked highlights on dark plate are not bare metal
        K[:, 2] = 0
    bm.verts.index_update()
    nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    for _ in range(2):                              # settle the picture's noise without moving its edges
        K = np.array([(K[i] * 2 + K[n].sum(0)) / (2 + len(n)) for i, n in enumerate(nb)])
    if touch:                                       # corrections by hand: touch(masks, local points)
        K = touch(K, np.array([v.co[:] for v in bm.verts]))
    if relief:
        g = np.clip((K[:, 0] - 0.40) / 0.25, 0, 1)
        for v, q in zip(bm.verts, g):
            v.co += v.normal * relief * float(q)
    bm.to_mesh(ob.data)
    bm.free()
    me = ob.data
    a = me.attributes.new("masks", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([K, np.ones((len(K), 1))], 1).ravel().astype(np.float32))
    me.materials.clear()
    me.materials.append(painted())
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(38))
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    ob.name = me.name = f"{part.name}.{name}"
    part.col.objects.link(ob)
    ob.parent = part.root
    return ob


def dist_to(P, low):
    me = low.data
    me.calc_loop_triangles()
    t = BVHTree.FromPolygons([low.matrix_world @ v.co for v in me.vertices], [tuple(q.vertices) for q in me.loop_triangles])
    return np.array([t.find_nearest(p)[3] for p in P])
