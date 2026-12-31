# The refined Seer

The Paladin's treatment (`../knight`) for the Reliquary's Seer, built entirely without a screen: Blender 5.3 as the `bpy` module on a
CPU. It goes back to the full Gilded Seraphim sculpt (3 million triangles) rather than the voxel copy the composite Seer
(`../composite/seer.py`) was made from, so the filigree survives. The plain ball joints are gone: the parts meet along the sculpt's
own lines, on small hidden octagon pegs with magnets. What swaps sits on the shared connector (`docs/connector-standard.md`), size L
throughout, in chalice cups with ivory lancets.

| File | Does |
| --- | --- |
| `../composite/seraph.py` | how `split.py` divides the full sculpt (`MODEL=seraph`) |
| `pose.py` | joints, hinge and seats, print mm. No Blender |
| `cut.py` | elbow, wrist and body joints, and the room the parts leave each other (manifold3d) |
| `paint.py` | masks from the source's own texture and shape: gold ribs, ivory plate, crimson cloth, teal glow, wear |
| `old_items.py` | the Kinetic Claws and Hellfire Missiles as they were, on L plugs |
| `body.py`, `arms.py` | the walker; hands, spear, claws, launcher, `fit()`, `check()` |
| `legends.py` | the legendary relics: Ignis Fatuus (crozier with a caged ghost light) and Lacrimosa (the weeping gun) |
| `light.py` | light game copies, about a minute each and 1.5 GB (a relic); three at once fit in 16 GB |
| `build.py` | the driver |

## Rebuild

    pip install bpy numpy scipy pillow scikit-image manifold3d            # Python 3.13; here ~/bvenv
    PY=~/bvenv/bin/python; S=assets/blender/parts/seer; C=assets/blender/parts/composite; W=~/seer/work
    $PY assets/blender/parts/meshy/cut.py extract SERAPHIM.glb $W         # project folder: Meshy_AI_The_Gilded_Seraphim_...glb.zip
    MODEL=seraph $PY $C/split.py $W && MODEL=seraph $PY $C/joints.py $W   # 3 minutes
    $PY $S/cut.py $W && $PY $S/paint.py $W && $PY $S/old_items.py $W ITEMS # ITEMS: project folder models/seer-polish
    $PY $S/build.py $W body
    $PY $S/build.py $W check
    $PY $S/build.py $W shot out.jpg ignis_fatuus,lacrimosa,hellfire,hellfire 55,50 900 24 0,0,40,130,-25,6
    $PY $S/build.py $W bake OUT torso pelvis ...                          # names: PARTS and ITEMS in light.py
    node scripts/publish-knight.mjs OUT seer                              # then the lines it prints

Pictures: `docs/seer-v2/legendary.jpg`, `refined.jpg` and `in-game.jpg`.

## Known gaps

- Not test-printed. The torso and pelvis have 23 and 37 pinched open edges a slicer will close.
- Where the back meets the right pauldron, the arm its pauldron and the crown the torso, hair-thin slivers of the sculpt (no measurable
  volume) still touch. No item touches the body in any loadout `check` tries.
