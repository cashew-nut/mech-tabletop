"""The refined Seer's cut (MODEL=seraph): the same labels and joints as seer.py, straight from the full Meshy Gilded Seraphim.

seer.py hides every limb joint in a designed ball knuckle and housing. They hold big pegs, but they replaced the sculpt's own
elbows, knees and ankles with plain cans. Here the cuts are the same planes and nothing is added, so every part keeps the sculpt's
full surface and UVs. The pegs come from ../seer/cut.py:
a small one hidden in each limb, and the shared connector (../knight/connector.py) at the elbow and wrist. See ../seer/README.md.
"""
import seer as _s
from seer import *  # noqa: F401,F403

NAME = "seraph"
del extra_solids  # noqa: F821  (no designed knuckles in the figure)
_s.STRUT = (0.32, 0.45)
_s.true_knuckles = lambda solid, mf: solid
_s.seat_spear = lambda solid, mf: solid
design, label_points, prepare = _s.design, _s.label_points, _s.prepare

# joints.py only pegs the torso, helm and crown. ../seer/cut.py gives the other joints the small body connector, and the elbow and wrist
# the shared one.
TREE = {k: v if k in ("pelvis", "torso", "helm", "crown") else (*v[:2], None) for k, v in _s.TREE.items()}
HELD, KNUCKLES = {}, {"helm": _s.KNUCKLES["helm"]}
