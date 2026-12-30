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
arm_v3.fit("siege_blade")                     # or "hand", "evensong", "dies_irae"; bend= and gap= as in run.fit
run.clashes(col="ARM_V3"); run.closed("ARM_V3")
```

`body_v3.py` does the rest of the walker the same way: L sockets on both shoulders (at 8.0, 4.0, 77.8, the seat the fitted game
items already use), the old missile pod as the Missile Rack on an L plug, a modelled faceplate in the old hood, and the right
shoulder's long cape hung outside the arm (it used to pass through it). Pictures: `docs/paladin-v2/refined.jpg`, `refined-loadouts.jpg`.

```python
import body_v3
refine.load("<folder>", ("torso_hardpoints", "back", "helm", "pauldron", "pauldron_r", "pelvis", "pod", "thigh", "shin", "foot"))
body_v3.body()                                # torso_hardpoints is under items/stl/ in the library
body_v3.fit("evensong", "dies_irae", ("missile_rack", None), bend=(45, 40))
body_v3.fit(gap=0.03); body_v3.touching()     # {} when no two parts touch; touching(True) lists the nested joints
```

Checked with `touching()`, both racks on: blade, hand and both relics are clear at 0 to 45 degrees of bend. At 60 the left
forearm just meets the shoulder armour. About 2.4 million faces: the game needs a lighter version. Not printed.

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

## The game's copies (`game.py`)

`game.bake_part(name, OUT)`, `game.bake_item(name, OUT)` and `game.bake_rack(OUT)` make a light copy of each piece: decimated to the
game's budgets, unwrapped, with colour, roughness, metal, glow, normals and occlusion baked from the full-detail one, in kit mm on
its kit joint. Then, from the repo root:

```sh
node scripts/publish-knight.mjs OUT      # into apps/web/public/parts and the manifest; prints the compress line to run next
node scripts/item-bounds.mjs
```

The relics bring their own bent forearm (the game body's arm hangs straight), so they take the elbow and hide the forearm and hand.
Their flames are a mesh with the material `fx_fire`, which `apps/web/src/model/fire.ts` animates.

## Legendary relics (`relics.py`)

One-off weapons with their own geometry and fire, for card tier 5. Covenant only, like every Covenant weapon.

- **Evensong**, a scythe on the wrist (L plug): rose window head, stained-glass blade, burning edge.
- **Dies Irae**, an organ cannon on the elbow (H plug, it replaces the forearm): five pipes over one bore, a chapel for a breech.

Objects named `.fx_` (flame, sparks, lamps) are for the screen only: not printed, not checked for clashes. The sparks repeat every
96 frames; the flame does not loop yet. The bloom is a compositor setting saved in the .blend, not in this code. The amber glow
is a deliberate exception to the style bible, which keeps it to the visor and chest. Picture: `docs/paladin-v2/legendary.jpg`. Neither weapon has card data yet, and the
thin pinnacles and tracery have not been checked for printing.

The forearm lance is dropped from the line-up; only the blockout (`paladin_v2.py`, `run.py`) still has it.
