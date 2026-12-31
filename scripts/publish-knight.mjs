// Publish a refined walker's light models (assets/blender/parts/knight/game.py, seer/light.py) into the game, without Blender.
//   node scripts/publish-knight.mjs DIR [paladin|seer]      then the compress-parts.mjs line it prints, then node scripts/item-bounds.mjs
// Body parts keep their names (kit/covenant_<part>_paladin.glb). Items are stored at scout scale (the web grows them by the
// frame's own scale), with their origin where they plug in: the wrist, the elbow (the relics, which bring their own bent
// forearm) or the shoulder socket. The Seer's elbow and wrist moved, so its skeleton is written from data/model-kit.json too.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';

const src = resolve(process.argv[2] ?? '.');
const PARTS = resolve('apps/web/public/parts');
const WALKERS = {
  paladin: {
    faction: 'covenant',
    itemScale: 1.7,
    kit: ['pelvis', 'torso', 'helm', 'back', 'pauldron', 'pauldron_r', 'arm', 'forearm', 'hand', 'thigh', 'shin', 'foot'],
    items: ['lance', 'missile-rack', 'evensong', 'dies-irae'],
  },
  seer: {
    faction: 'reliquary',
    itemScale: 1.2,
    kit: ['pelvis', 'torso', 'helm', 'crown', 'back', 'pauldron', 'arm', 'forearm', 'hand', 'thigh', 'shin', 'foot'],
    items: ['arc-cannon', 'kinetic-claws', 'hellfire-missiles', 'ignis-fatuus', 'lacrimosa'],
    frame: ['reliquary_frame_striker', 'reliquary/striker'],
  },
};
const cls = process.argv[3] ?? 'paladin';
const { faction, itemScale: ITEM_SCALE, kit: KIT, items: ITEMS, frame } = WALKERS[cls];
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const manifestPath = join(PARTS, 'manifest.json');
const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
const written = [];

async function publish(key, name, file, scale) {
  const doc = await io.read(join(src, `${key}.glb`));
  const scene = doc.getRoot().getDefaultScene();
  const root = doc.createNode(name);
  for (const n of scene.listChildren()) {
    scene.removeChild(n);
    root.addChild(n);
  }
  scene.addChild(root);
  // "fx_..." is the web's cue to light the flames (apps/web/src/model/fire.ts), so it keeps its name.
  for (const mat of doc.getRoot().listMaterials()) if (!mat.getName().startsWith('fx_')) mat.setName(`hull_${name}_livery`);
  if (scale !== 1)
    for (const mesh of doc.getRoot().listMeshes())
      for (const prim of mesh.listPrimitives()) {
        const pos = prim.getAttribute('POSITION');
        for (let i = 0; i < pos.getCount(); i++) pos.setElement(i, pos.getElement(i, []).map((c) => c / scale));
      }
  await io.write(join(PARTS, file), doc);
  written.push(`apps/web/public/parts/${file}`);
}

for (const k of KIT) {
  if (!existsSync(join(src, `${k}.glb`))) continue;
  const name = `${faction}_${k === 'pauldron_r' ? 'pauldron-right' : k}_${cls}`;
  await publish(k, name, `kit/${name}.glb`, 1);
  manifest.kit[name] = `kit/${name}.glb`;
}
for (const k of ITEMS) {
  if (!existsSync(join(src, `${k}.glb`))) continue;
  const name = `item_${k}@${cls}`;
  await publish(k, name, `${name}.glb`, ITEM_SCALE);
  manifest.items[`${k}@${cls}`] = `${name}.glb`;
}
if (frame) {
  const [file, tune] = frame;
  const { joints, mounts } = JSON.parse(readFileSync(resolve('data/model-kit.json'), 'utf8')).frameTunes[tune];
  const path = join(PARTS, 'kit', `${file}.glb`);
  const doc = await io.read(path);
  const nodes = new Map(doc.getRoot().listNodes().map((n) => [n.getName(), n]));
  const gltf = ([x, y, z]) => [x, z, -y];
  for (const [side, s] of [['L', 1], ['R', -1]])
    for (const [child, parent] of [['elbow', 'shoulder'], ['wrist', 'elbow']]) {
      const [a, b] = [joints[child], joints[parent]];
      nodes.get(`joint_${child}_${side}`).setTranslation(gltf([s * (a[0] - b[0]), a[1] - b[1], a[2] - b[2]]));
    }
  for (const [mount, [, off]] of Object.entries(mounts)) nodes.get(mount)?.setTranslation(gltf(off));
  await io.write(path, doc);
}
for (const kind of ['items', 'kit']) manifest[kind] = Object.fromEntries(Object.entries(manifest[kind]).sort(([a], [b]) => (a < b ? -1 : 1)));
writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`);
console.log(`node scripts/compress-parts.mjs ${written.join(' ')}`);
