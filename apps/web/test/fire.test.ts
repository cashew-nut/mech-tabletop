import * as THREE from 'three';
import { describe, expect, it } from 'vitest';
import { kindle, withoutFire } from '../src/model/fire';

const relic = (fire = 'fx_fire') => {
  const part = new THREE.Group();
  part.add(new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial({ name: 'hull_item_evensong@paladin_livery' })));
  const flame = new THREE.Mesh(new THREE.PlaneGeometry(4, 2, 8, 4), new THREE.MeshStandardMaterial({ name: fire }));
  flame.scale.setScalar(3); // as compress-parts.mjs leaves it
  part.add(flame);
  return part;
};

describe('relic fire', () => {
  it('lights only the flame mesh and lets sparks rise from it', () => {
    const part = relic();
    kindle(part);
    const [body, flame, points] = part.children as THREE.Mesh[];
    expect((body.material as THREE.Material).type).toBe('MeshStandardMaterial');
    expect(flame.material).toBeInstanceOf(THREE.ShaderMaterial);
    expect(points).toBeInstanceOf(THREE.Points);
    expect(points.geometry.getAttribute('seed').count).toBe(70);
    // sparks start on the foot of the flames, in the part's own units even when the flame mesh is scaled
    expect(points.geometry.getAttribute('position').getY(0)).toBeCloseTo(3);
  });

  it("burns the Reliquary's flames teal", () => {
    const part = relic('fx_ghostfire');
    kindle(part);
    const flame = (part.children[1] as THREE.Mesh).material as THREE.ShaderMaterial;
    expect(flame.name).toBe('fx_ghostfire');
    expect(flame.uniforms.uHot.value.y).toBeGreaterThan(flame.uniforms.uHot.value.x);
  });

  it('leaves the fire out of exports without putting it out on screen', () => {
    const part = relic();
    kindle(part);
    expect(withoutFire(part).children).toHaveLength(1);
    expect(part.children).toHaveLength(3);
  });
});
