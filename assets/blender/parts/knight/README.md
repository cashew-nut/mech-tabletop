# The hand-built Paladin

Real geometry from scripts, no Meshy: armour plates cut from the surface of each limb's own form, with raised trims, hinges that
turn, and the shared connector (`docs/connector-standard.md`). Status: **superseded as a body**. Luke asked for
the existing, more detailed Paladin to be refined instead, so its body stays and the connector work moves onto it (below). Nothing
here is in the game yet.

## Refining the existing Paladin

`refine.py` takes the closed full-detail solids of the old model, cuts them, and turns the baked colour picture into masks for real
materials (gold is also raised 0.07 mm). `arm_v3.py` is the first limb: the left arm with a new elbow hinge, an H connector at the
elbow and an L at the wrist. Before, after and pulled apart: `docs/paladin-v2/arm-refined.jpg`; swaps: `arm-swaps.jpg`.

```python
import refine, arm_v3
refine.load("<folder with arm.stl, forearm.stl, hand.stl, blade.stl>")   # library: models/paladin-composite-polish/stl/
# the baked game parts (arm_L, forearm_L, hand_L, blade_L ...) must be in the file too, for the colours: collection KNIGHT_SRC
arm_v3.fit("siege_blade")                     # or "hand", "lance"; bend= and gap= as in run.fit
run.clashes(col="ARM_V3"); run.closed("ARM_V3")
```

`body_v3.py` does the rest of the walker the same way: L sockets on both shoulders (at 8.0, 4.0, 77.8, the seat the fitted game
items already use), the old missile pod as the Missile Rack on an L plug, a modelled faceplate in the old hood, and the right
shoulder's long cape hung outside the arm (it used to pass through it). Pictures: `docs/paladin-v2/refined.jpg`, `refined-loadouts.jpg`.

```python
import body_v3
refine.load("<folder>", ("torso_hardpoints", "back", "helm", "pauldron", "pauldron_r", "pelvis", "pod", "thigh", "shin", "foot"))
body_v3.body()                                # torso_hardpoints is under items/stl/ in the library
body_v3.fit("lance", "siege_blade", ("missile_rack", None), bend=(40, 0))
body_v3.fit(gap=0.03); body_v3.touching()     # {} when no two parts touch; touching(True) lists the nested joints
```

Checked with `touching()`, both racks on: blade/hand, hand/lance and lance/blade (left/right) are clear at 0, 30 and 45 degrees of
bend. At 60 the forearm or lance meets the left shoulder armour. About 2.4 million faces: the game needs a lighter version. Not printed.

`paladin_refine.blend` holds all of this with the sources (about 100 MB, git-ignored, on Luke's Mac).

## The blockout

| File | What it holds |
| --- | --- |
| `lib.py` | forms, plates, trims, spires, cloth, materials |
| `connector.py` | the socket and the plug, sizes H and L |
| `paladin_v2.py` | the walker and its items, one function per part |
| `run.py` | scene, loadouts, renders, checks |
| `refine.py`, `arm_v3.py`, `body_v3.py` | refining the existing model |
| `paladin_v2.blend` | the blockout, saved from Blender |

It runs inside an open Blender (5.3), so the build can be watched:

```python
import sys; sys.path.insert(0, ".../assets/blender/parts/knight")
import run
run.scene()                                   # its own scene, "Paladin"; the rest of the file is left alone
run.rebuild(left="lance", right="siege_blade", shoulders=("missile_rack", None), bend=(55, 0))
run.fit("hand", "siege_blade")                # swap items only
run.fit("lance", "hand", gap=0.03); run.clashes()     # {} when nothing touches; clashes(True) lists the nested joints
run.closed()                                  # {} when every component is a closed shell
```

Units are print mm (1.5x). Forward is -Y, the walker's left is +X. Each part is an Empty at its joint or connector seat with its
components under it. Components overlap inside a part and still need a union before printing. The stance is wider than the
`covenant/titan` joints in `data/model-kit.json`; those must be retuned when it goes into the game.
