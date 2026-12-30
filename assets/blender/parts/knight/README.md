# The hand-built Paladin

Real geometry from scripts, no Meshy: armour plates cut from the surface of each limb's own form, with raised trims, hinges that
turn, and the shared connector (`docs/connector-standard.md`). Status: **blockout**. No filigree, heraldry, wear or cables yet, and
it is not in the game.

| File | What it holds |
| --- | --- |
| `lib.py` | forms, plates, trims, spires, cloth, materials |
| `connector.py` | the socket and the plug, sizes H and L |
| `paladin_v2.py` | the walker and its items, one function per part |
| `run.py` | scene, loadouts, renders, checks |
| `paladin_v2.blend` | the result, saved from Blender |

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
