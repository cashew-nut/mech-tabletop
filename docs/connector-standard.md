# Connector standard (draft 1)

One joint for everything that swaps: hands, blades, launchers and whole forearms. Modelled in
`assets/blender/parts/knight/connector.py`, used on the refined Paladin and the refined Seer. **Not test-printed yet.**
All sizes are print mm at our 1.5x scale (a Titan is about 75 mm to the shoulders and helm).

## The rules

1. **The body has the socket, the item has the plug.** Always, so any item meets any body.
2. **The peg is an octagon.** It keys the item and lets it turn in eight 45 degree steps. No D-flat.
3. **A disc magnet sits flush in the peg tip and another at the bottom of the socket.** Fit every pair the same way round
   (mark one pole), or items will push off.
4. **The flange rests on the seat, not on the peg tip.** There is 0.2 mm of air under the peg.
5. **Every socket wears the same collar**: gunmetal seat, a proud band, eight studs (one for each step). Factions may recolour
   the band and the studs; the sizes stay.
6. **Hinges belong to the body.** The elbow barrel turns in the upper arm's clevis and carries the socket, so a weapon never
   needs a hinge of its own.
7. **Faction lock is a rule, not a shape.** Every plug fits every socket of its size; `faction` in `data/equipment.json` decides
   what may be fielded.

## Two sizes

| | **H** (heavy) | **L** (light) |
| --- | --- | --- |
| Used at | elbow of a heavy frame: anything that replaces a forearm | wrist and shoulder: hands, blades, launchers. Also the elbow of a slim frame (the Seer) |
| Peg, across flats x length | 3.8 x 2.8 | 2.8 x 2.4 |
| Socket hole, across flats x depth | 4.0 x 3.0 | 3.0 x 2.6 |
| Collar (seat) diameter | 5.8 | 4.6 |
| Magnet (stock disc) | 3 x 1 | 2 x 1 |
| Total depth below the seat, with magnet pocket | 4.05, plus a 0.6 floor | 3.65, plus a 0.6 floor |
| Thinnest wall, socket / peg | 0.74 / 0.35 | 0.68 / 0.35 |

Clearance is 0.1 mm a side; magnet pockets are 0.05 mm over on radius and depth.

A frame picks one size for its elbow, so a relic that replaces the forearm is built for its own walker anyway.

Body parts that come apart but never swap (arm to torso, shin to thigh) use a hidden **S** peg on the Seer: octagon 2.0 across flats x
1.8, 1 x 1 magnet, no collar (`seer/cut.py`).

## Frames

Seat frame: origin at the centre of the seat, **+Z out of the socket** towards the item, **-Y to the walker's front**.
Items are modelled in this frame for the walker's left; the right is the mirror. On an arm (+Z points down the limb)
outboard is -X; on a shoulder (+Z up) outboard is +X.

## Room an item must leave

- Below the seat an item has nothing but its peg, except an outboard guard that stays 5 mm or more from the axis (the forearm's elbow fin).
- The first 0.9 mm above the seat stays inside the collar diameter, so the collar is always visible.
- On the Paladin's shoulder, the box from the seat: 4 mm either side, 9.7 mm forward, 3 mm back. Behind that are the spires.
- The Paladin's elbow bends from rest to 60 degrees with any item. At 90 the forearm meets the pauldron.

## Checked so far (blockout)

| Walker | Connector | Result |
| --- | --- | --- |
| Paladin | siege blade and hand at the wrist, lance at the elbow (blockout only, since dropped), Missile Rack on both shoulders | no contact with the body in any loadout tried, at 0, 30 and 60 degrees of elbow bend |
| Seer | L at the elbow, the wrist and both shoulders: hand, Arc Spear, Kinetic Claws, Ignis Fatuus, Lacrimosa, Hellfire Missiles | no contact with the body in any of the five loadouts tried, at rest and at 45 to 55 degrees of elbow bend |

"No contact" means no crossing surfaces between an item and the body (`run.clashes()`), with items lifted 0.03 mm so resting faces
do not count.
