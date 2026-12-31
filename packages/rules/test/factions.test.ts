import { describe, expect, it } from 'vitest';
import { applyAction, distance, getWalker, previewAttack, type GameState } from '../src';
import { duel, walker } from './helpers';

const act = (s: GameState, ...actions: Parameters<typeof applyAction>[1][]) =>
  actions.reduce((st, a) => applyAction(st, a).state, s);

/** One attacker against a Scavenger 1 hex in front of it; the target faces `facing`. */
const melee = (attacker: ReturnType<typeof walker>, fillers: string, facing: 0 | 3, seed = 1) => {
  const s = duel(
    [attacker, walker('F1', fillers), walker('F2', fillers)],
    [walker('Target', 'scavenger'), walker('B2', 'scavenger'), walker('B3', 'scavenger')],
    [
      [{ col: 4, row: 6, facing: 0 }, { col: 0, row: 0 }, { col: 1, row: 0 }],
      [{ col: 5, row: 6, facing }, { col: 15, row: 11 }, { col: 14, row: 11 }],
    ],
    seed,
  );
  return act(s, { type: 'activate', walkerId: 's0w0' });
};

describe('faction weapons', () => {
  it('gives the Lance +1 die on a charge of 2 or more hexes', () => {
    const s = melee(walker('Knight', 'lancer', { armLeft: ['lance'] }), 'lancer', 3);
    const lance = getWalker(s, 's0w0').items[0];
    expect(previewAttack(s, lance.uid, 's1w0')).toMatchObject({ ok: true, dice: 2 });
    getWalker(s, 's0w0').lastMoveDistance = 2;
    expect(previewAttack(s, lance.uid, 's1w0')).toMatchObject({ ok: true, dice: 3 });
  });

  it('lets Kinetic Claws crit on 5s from behind', () => {
    const crits = (facing: 0 | 3) => {
      let n = 0;
      for (let seed = 1; seed <= 300; seed++) {
        const s = melee(walker('Hush', 'wraith', { armLeft: ['kinetic-claws'] }), 'wraith', facing, seed);
        const claws = getWalker(s, 's0w0').items[0];
        const { events } = applyAction(s, { type: 'fire', itemUid: claws.uid, targetId: 's1w0' });
        n += events.filter((e) => e.type === 'critical').length;
      }
      return n;
    };
    // Facing 0 turns the target's back to the Wraith: twice the crit faces.
    expect(crits(0)).toBeGreaterThan(crits(3) * 1.5);
  });

  it('carries Evensong into a second adjacent enemy only when it cuts something off', () => {
    let reaped = 0;
    let held = 0;
    for (let seed = 1; seed <= 60; seed++) {
      const s = duel(
        [walker('Knight', 'paladin', { armLeft: ['evensong'] }), walker('F1', 'lancer'), walker('F2', 'lancer')],
        [walker('Target', 'scavenger'), walker('Beside', 'scavenger'), walker('Far', 'scavenger')],
        [
          [{ col: 4, row: 6, facing: 0 }, { col: 0, row: 0 }, { col: 1, row: 0 }],
          [{ col: 5, row: 6, facing: 3 }, { col: 4, row: 5 }, { col: 15, row: 11 }],
        ],
        seed,
      );
      const on = act(s, { type: 'activate', walkerId: 's0w0' });
      const { state, events } = applyAction(on, { type: 'fire', itemUid: getWalker(on, 's0w0').items[0].uid, targetId: 's1w0' });
      const t = getWalker(state, 's1w0');
      const swings = events.filter((e) => e.type === 'fire').map((e) => e.targetId);
      const cut = t.destroyed || t.destroyedLocations.length > 0;
      expect(swings).toEqual(cut ? ['s1w0', 's1w1'] : ['s1w0']);
      if (cut) reaped++;
      else held++;
      expect(getWalker(state, 's1w2').armour).toEqual(getWalker(on, 's1w2').armour);
    }
    expect(reaped).toBeGreaterThan(0);
    expect(held).toBeGreaterThan(0);
  });

  it('draws the target of Ignis Fatuus one hex in when it hits, and never into the attacker', () => {
    const moved = (col: number) => {
      const seen = new Set<string>();
      for (let seed = 1; seed <= 30; seed++) {
        const s = duel(
          [walker('Seer', 'seer', { armLeft: ['ignis-fatuus'] }), walker('F1', 'wraith'), walker('F2', 'wraith')],
          [walker('Target', 'brute'), walker('B2', 'scavenger'), walker('B3', 'scavenger')],
          [
            [{ col: 4, row: 6, facing: 0 }, { col: 0, row: 0 }, { col: 1, row: 0 }],
            [{ col, row: 6, facing: 3 }, { col: 15, row: 11 }, { col: 14, row: 11 }],
          ],
          seed,
        );
        const on = act(s, { type: 'activate', walkerId: 's0w0' });
        const before = getWalker(on, 's1w0');
        const { state, events } = applyAction(on, { type: 'fire', itemUid: getWalker(on, 's0w0').items[0].uid, targetId: 's1w0' });
        const from = getWalker(state, 's0w0').pos;
        const step = distance(from, before.pos) - distance(from, getWalker(state, 's1w0').pos);
        const hit = events.some((e) => e.type === 'roll' && !e.text.includes(': 0 hit'));
        seen.add(`${hit ? 'hit' : 'miss'} ${step}`);
      }
      return [...seen].sort();
    };
    expect(moved(7)).toEqual(['hit 1', 'miss 0']);
    expect(moved(5)).toEqual(['hit 0', 'miss 0']);
  });

  it('fires the Carapace Gun from the arm', () => {
    const s = melee(walker('Warden', 'sentinel', { armLeft: ['carapace-gun'] }), 'lancer', 3);
    const gun = getWalker(s, 's0w0').items[0];
    expect(gun.location).toBe('armLeft');
    expect(previewAttack(s, gun.uid, 's1w0')).toMatchObject({ ok: true, dice: 2 });
  });
});
