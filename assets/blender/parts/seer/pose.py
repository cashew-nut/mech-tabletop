"""Where the refined Seer's joints and seats are. Print mm (1.5x), forward -Y, the walker's left +X; right side mirrored. No Blender."""
import numpy as np


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


PS = 1.5                                    # print mm per kit mm
J = {"pelvis": (0, 2.469, 33.197), "spine": (0, 2.469, 35.666), "chest": (0, 3.086, 43.071), "neck": (0, 1.543, 51.249), "head": (0, 0.926, 52.946),
     "shoulder": (7.406, 4.937, 48.935), "hip": (4.475, 2.469, 32.889), "knee": (7.097, 2.006, 21.471), "ankle": (10.337, 0.926, 9.129),
     "elbow0": (10.5, 6.6, 40.4)}
# The arm hangs in the sculpt's own line; the forearm turns at the sculpt's elbow hub. t runs down the forearm from the hinge.
HINGE = np.array(J["elbow0"], float)
D = unit((4.4, -4.0, -16.4))
ELBOW, WRIST = 4.7, 17.3                    # the elbow seat (in the upper cup), the wrist seat
ARM_END = 1.0                               # the upper arm stops this far above the hinge
REST = 25.0                                 # the forearm's bend at rest: the Seer's reaching stoop
# The Hellfire sconce: a cup on the front of each pauldron. Seat, +Z up.
SHOULDER = np.array([9.4, 3.4, 52.9])
# The sculpt's lance (it was couched under the right arm): its axis and where the part that is kept starts.
_a, _b = np.array([-10.65, 0.62, 38.44]), np.array([-32.56, -18.5, 6.04])
SPEAR = {"dir": unit(_b - _a), "root": _a + unit(_b - _a) * 20.0}


def spot(t):
    return HINGE + D * t


def bend(d, deg):
    """Turn a direction about the elbow's hinge (as body.hinge() does): forward by `deg`."""
    z = -D
    y = np.array([0, 1.0, 0]) - z * z[1]
    x = np.cross(y / np.linalg.norm(y), z)
    t = np.radians(-deg)
    return d * np.cos(t) + np.cross(x, d) * np.sin(t) + x * (x @ d) * (1 - np.cos(t))
