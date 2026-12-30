// Publish the refined Paladin's light models (assets/blender/parts/knight/game.py) into the game, without Blender.
//   node scripts/publish-knight.mjs DIR      then the compress-parts.mjs line it prints, then node scripts/item-bounds.mjs
// Body parts keep their names (kit/covenant_<part>_paladin.glb). Items are stored at scout scale (the web grows them by the
// titan's 1.7), with their origin where they plug in: the wrist (lance), the elbow (the relics, which bring their own bent
// forearm) or the shoulder socket (missile-rack).
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';

const src = resolve(process.argv[2] ?? '.');
const PARTS = resolve('apps/web/public/parts');
const ITEM_SCALE = 1.7;
const KIT = ['pelvis', 'torso', 'helm', 'back', 'pauldron', 'pauldron_r', 'arm', 'forearm', 'hand', 'thigh', 'shin', 'foot'];
const ITEMS = ['lance', 'missile-rack', 'evensong', 'dies-irae'];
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
  // "fx_fire" is the web's cue to light the flames (apps/web/src/model/fire.ts), so it keeps its name.
  for (const mat of doc.getRoot().listMaterials()) if (mat.getName() !== 'fx_fire') mat.setName(`hull_${name}_livery`);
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
  const name = `covenant_${k === 'pauldron_r' ? 'pauldron-right' : k}_paladin`;
  await publish(k, name, `kit/${name}.glb`, 1);
  manifest.kit[name] = `kit/${name}.glb`;
}
for (const k of ITEMS) {
  if (!existsSync(join(src, `${k}.glb`))) continue;
  const name = `item_${k}@paladin`;
  await publish(k, name, `${name}.glb`, ITEM_SCALE);
  manifest.items[`${k}@paladin`] = `${name}.glb`;
}
for (const kind of ['items', 'kit']) manifest[kind] = Object.fromEntries(Object.entries(manifest[kind]).sort(([a], [b]) => (a < b ? -1 : 1)));
writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`);
console.log(`node scripts/compress-parts.mjs ${written.join(' ')}`);
