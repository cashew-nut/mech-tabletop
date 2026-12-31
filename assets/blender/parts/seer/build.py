"""Headless driver (Blender 5.3 as the `bpy` module). Everything is rebuilt from WORK in about a minute; nothing is kept but what you ask for.

    ~/bvenv/bin/python build.py WORK body                            # the walker, saved as WORK/seer.blend
    ~/bvenv/bin/python build.py WORK shot OUT.jpg LEFT,RIGHT,SH_L,SH_R BEND_L,BEND_R PX SAMPLES x,y,z,dist,yaw,pitch [...]
    ~/bvenv/bin/python build.py WORK check                           # closed shells, and parts that touch, for every loadout
    ~/bvenv/bin/python build.py WORK bake OUT NAME [...]             # light game copies (light.py)
"""
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "knight")]
import run  # noqa: E402
import body  # noqa: E402
import arms  # noqa: E402


def studio():
    sc = run.scene()
    sc.render.engine, sc.cycles.device, sc.cycles.use_denoising = "CYCLES", "CPU", True
    sc.cycles.max_bounces = 5
    return sc


def shots(out, views, px=700, samples=24, cols=3):
    from PIL import Image
    sc, cam, ims = bpy.context.scene, bpy.context.scene.camera, []
    sc.cycles.samples = samples
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.image_settings.file_format = "PNG"
    for i, (x, y, z, d, yaw, pitch) in enumerate(views):
        r = Euler((math.radians(90 - pitch), 0, math.radians(yaw)))
        cam.rotation_euler, cam.location = r, Vector((x, y, z)) + r.to_matrix() @ Vector((0, 0, d))
        sc.render.filepath = f"/tmp/shot{os.getpid()}_{i}.png"
        bpy.ops.render.render(write_still=True)
        ims.append(Image.open(sc.render.filepath).convert("RGB"))
    w = min(cols, len(ims))
    sheet = Image.new("RGB", (px * w, px * -(-len(ims) // w)))
    for i, im in enumerate(ims):
        sheet.paste(im, (px * (i % w), px * (i // w)))
    sheet.save(out, quality=92)


def main(work, what, *a):
    body.WORK = str(Path(work) / "seer")
    blend = str(Path(work) / "seer.blend")
    if what == "body":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        studio()
        body.body()
        bpy.ops.wm.save_as_mainfile(filepath=blend, compress=False)
        return
    bpy.ops.wm.open_mainfile(filepath=blend)
    studio()
    if what == "shot":
        out, load, bend, px, n, *views = a
        items = [q or None for q in load.split(",")]
        arms.fit(items[0], items[1], items[2:], bend=tuple(map(float, bend.split(","))))
        shots(out, [tuple(map(float, v.split(","))) for v in views], int(px), int(n))
    elif what == "check":
        arms.check()
    elif what == "bake":
        import light
        for k in a[1:]:
            print(light.bake(k, a[0]), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
