// Living fire for the legendary relics. Their GLBs carry a mesh with the material "fx_fire" (the Covenant's, orange) or
// "fx_ghostfire" (the Reliquary's, a slow teal witch light): sheets of flame whose
// UVs run along the burning edge (u, in mm) and from its foot to its tips. This swaps in an animated flame shader and lets
// sparks rise from the feet. The clock runs in onBeforeRender, so any view that redraws shows it moving.
import * as THREE from 'three';

/** Colours at a flame's cool edge and hot heart, its brightness, and how fast it burns. */
const FIRES = {
  fx_fire: { cool: [0.85, 0.05, 0.004], hot: [1.0, 0.52, 0.09], spark: [1.0, 0.45, 0.08], power: 2.2, speed: 1.5 },
  fx_ghostfire: { cool: [0.0, 0.16, 0.2], hot: [0.16, 0.95, 0.7], spark: [0.12, 0.95, 0.72], power: 1.5, speed: 0.8 },
};
type Fire = keyof typeof FIRES;
const isFire = (name: string | undefined): name is Fire => !!name && name in FIRES;
const vec = (c: number[]) => new THREE.Vector3(...c);

const seconds = () => (performance.now() / 1000) % 1000;

const NOISE = /* glsl */ `
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }
  float fbm(vec2 p) { return 0.53 * noise(p) + 0.27 * noise(p * 2.1 + 7.3) + 0.13 * noise(p * 4.3 + 3.1) + 0.07 * noise(p * 8.9); }`;

function flameMaterial(kind: Fire) {
  const f = FIRES[kind];
  const m = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uCool: { value: vec(f.cool) }, uHot: { value: vec(f.hot) }, uPower: { value: f.power }, uSpeed: { value: f.speed } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform float uTime, uPower, uSpeed;
      uniform vec3 uCool, uHot;
      varying vec2 vUv;
      ${NOISE}
      void main() {
        float h = 1.0 - vUv.y; // glTF counts v down from the tips
        vec2 p = vec2(vUv.x * 0.6, h * 1.6 - uTime * uSpeed);
        p.x += 0.5 * (noise(p * 1.3 + 11.0) - 0.5);
        float heat = clamp(fbm(p) * 1.9 - (h * 1.15 + 0.12), 0.0, 1.0);
        vec3 col = mix(uCool, uHot, smoothstep(0.0, 0.75, heat));
        gl_FragColor = vec4(col * uPower, min(heat * 2.4, 1.0));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  m.name = kind;
  return m;
}

function sparkMaterial(kind: Fire) {
  const m = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uHeight: { value: 900 }, uSpark: { value: vec(FIRES[kind].spark) } },
    vertexShader: /* glsl */ `
      uniform float uTime, uHeight;
      attribute vec4 seed;
      varying float vLife;
      void main() {
        float s = length(modelMatrix[1].xyz); // item units to world, whatever the view's scale
        vLife = fract(uTime * mix(0.22, 0.5, seed.x) + seed.y);
        vec4 w = modelMatrix * vec4(position, 1.0);
        w.y += s * vLife * mix(2.0, 6.5, seed.z);
        w.xz += s * (seed.xw - 0.5) * vLife * 3.0 + s * 0.25 * vec2(sin(vLife * 9.0 + seed.y * 6.3), cos(vLife * 7.0 + seed.w * 6.3));
        gl_Position = projectionMatrix * viewMatrix * w;
        gl_PointSize = max(1.0, s * mix(0.1, 0.24, seed.w) * sin(3.1416 * vLife) * projectionMatrix[1][1] * uHeight * 0.5 / gl_Position.w);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uSpark;
      varying float vLife;
      void main() {
        float d = length(gl_PointCoord - 0.5) * 2.0;
        float a = (1.0 - smoothstep(0.35, 1.0, d)) * smoothstep(0.0, 0.1, vLife) * (1.0 - vLife);
        gl_FragColor = vec4(uSpark * 2.5, a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  m.name = 'fx_sparks';
  return m;
}

const size = new THREE.Vector2();
/** Keep a material's clock (and the sparks' pixel scale) right for whichever view is drawing. */
const tick: THREE.Object3D['onBeforeRender'] = (renderer, _scene, _camera, _geometry, material) => {
  const u = (material as THREE.ShaderMaterial).uniforms;
  if (!u?.uTime) return;
  u.uTime.value = seconds();
  if (u.uHeight) u.uHeight.value = renderer.getRenderTarget()?.height ?? renderer.getDrawingBufferSize(size).y;
  (material as THREE.ShaderMaterial).uniformsNeedUpdate = true;
};

/** Points along the foot of the flames, `count` of them, the same ones every time. */
function sparks(source: THREE.BufferGeometry, toPart: THREE.Matrix4, count: number) {
  const pos = source.getAttribute('position');
  const uv = source.getAttribute('uv');
  const foot: number[] = [];
  for (let i = 0; i < pos.count; i++) if (uv.getY(i) > 0.99) foot.push(i);
  if (!foot.length) return null;
  const P = new Float32Array(count * 3);
  const S = new Float32Array(count * 4);
  const rnd = (i: number, k: number) => {
    const x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453;
    return x - Math.floor(x);
  };
  for (let i = 0; i < count; i++) {
    const v = foot[Math.floor(rnd(i, 9) * foot.length)];
    new THREE.Vector3(pos.getX(v), pos.getY(v), pos.getZ(v)).applyMatrix4(toPart).toArray(P, i * 3);
    S.set([rnd(i, 1), rnd(i, 2), rnd(i, 3), rnd(i, 4)], i * 4);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(P, 3));
  g.setAttribute('seed', new THREE.BufferAttribute(S, 4));
  return g;
}

/** Light every flame mesh under a part. Marks what it adds with userData.fx, so shadows and exports can leave it out. */
export function kindle(part: THREE.Object3D) {
  const sheets: THREE.Mesh[] = [];
  part.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && isFire((mesh.material as THREE.Material)?.name)) sheets.push(mesh);
  });
  part.updateMatrixWorld(true);
  const fromWorld = part.matrixWorld.clone().invert();
  for (const mesh of sheets) {
    const kind = (mesh.material as THREE.Material).name as Fire;
    mesh.material = flameMaterial(kind);
    mesh.userData.fx = true;
    mesh.renderOrder = 2;
    mesh.onBeforeRender = tick;
    // Compressed parts keep their vertices in a scaled node, so the sparks hang on the part itself, in its own units.
    const g = sparks(mesh.geometry, fromWorld.clone().multiply(mesh.matrixWorld), 70);
    if (!g) continue;
    const points = new THREE.Points(g, sparkMaterial(kind));
    points.name = 'fx_sparks';
    points.userData.fx = true;
    points.frustumCulled = false;
    points.renderOrder = 3;
    points.onBeforeRender = tick;
    points.raycast = () => {};
    part.add(points);
  }
}

/** A copy of a model without its fire: what gets printed or exported. */
export function withoutFire(model: THREE.Object3D) {
  const copy = model.clone(true);
  const gone: THREE.Object3D[] = [];
  copy.traverse((o) => o.userData.fx && gone.push(o));
  for (const o of gone) o.removeFromParent();
  return copy;
}
