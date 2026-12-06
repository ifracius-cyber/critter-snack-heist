// Writes uploaded critter asset ids into the repo:
//   - src/ReplicatedStorage/Shared/Config/Critters.luau  Critters.Clips (base clips + "<clip>_<species>" variants)
//   - assets/asset_ids.json  "characters" (rig models + texture images) and "animations" (clip -> id)
// Usage: node tools/studio/gen/fill_critter_ids.js <anim_ids.json>
// anim_ids.json is a flat {clipKey: "assetId"} map (clipKey = rbxmx name minus "critter_"); "_failed" is skipped.
const fs = require('fs');
const path = require('path');

const repo = path.resolve(__dirname, '..', '..', '..');
const ids = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const clips = Object.fromEntries(Object.entries(ids).filter(([k, v]) => !k.startsWith('_') && /^\d+$/.test(String(v))));

// Critters.luau: rebuild the Clips table, keeping the base-clip order of the existing table.
const cfgPath = path.join(repo, 'src/ReplicatedStorage/Shared/Config/Critters.luau');
let cfg = fs.readFileSync(cfgPath, 'utf8');
const eol = cfg.includes('\r\n') ? '\r\n' : '\n';
const m = cfg.match(/Critters\.Clips = \{([\s\S]*?)\} :: \{ \[string\]: string \}/);
if (!m) throw new Error('Critters.Clips table not found');
const SPECIES = ['squirrel', 'raccoon', 'hamster', 'redpanda'];
const isVariant = (k) => SPECIES.some((s) => k.endsWith('_' + s));
const baseOrder = [...m[1].matchAll(/([a-z0-9_]+) = "/g)].map((x) => x[1]).filter((k) => !isVariant(k));
const lines = [];
for (const base of baseOrder) {
  const row = [`${base} = "${clips[base] ? 'rbxassetid://' + clips[base] : ''}"`];
  for (const s of SPECIES) if (clips[`${base}_${s}`]) row.push(`${base}_${s} = "rbxassetid://${clips[`${base}_${s}`]}"`);
  lines.push('\t' + row.join(', ') + ',');
}
const unknown = Object.keys(clips).filter((k) => !baseOrder.includes(k) && !baseOrder.some((b) => SPECIES.some((s) => k === `${b}_${s}`)));
if (unknown.length) console.warn('clips not in the base table (skipped):', unknown.join(' '));
cfg = cfg.replace(m[0], 'Critters.Clips = {' + eol + lines.join(eol) + eol + '} :: { [string]: string }');
fs.writeFileSync(cfgPath, cfg);

// asset_ids.json
const aPath = path.join(repo, 'assets/asset_ids.json');
const a = JSON.parse(fs.readFileSync(aPath, 'utf8'));
a.characters_note = 'Critter rigs (Model, one per species x outfit FBX) and their textures (Image ids; Decal id in decal). ' +
  'Built into ServerStorage.CritterRigs by tools/studio/BuildCritterRigs.luau. Uploaded 2026-12-06, creator 1165289534.';
a.characters = {
  rigs: {
    Squirrel: { civilian: 88476765113513, bandit: 111729423045774, ranger: 108536830217865, baker: 78517446857979, cashier: 134595542141071, cook: 100436146503141 },
    Raccoon: { civilian: 131316226361351, bandit: 118648104607889, ranger: 72818747595395, baker: 103847858364166, cashier: 135403707353439, cook: 98744273211194 },
    Hamster: { civilian: 123771302140968, bandit: 129656435721946, ranger: 76041197040518, baker: 87842609418510, cashier: 110269216350164, cook: 74246246153432 },
    RedPanda: { civilian: 118685995011626, bandit: 115332587904231, ranger: 73101431366860, baker: 77561134281472, cashier: 75244590453252, cook: 99772425449056 },
  },
  textures: {
    Squirrel: { color: 91036043484520, normal: 83592601570362, roughness: 89487871881036, decal: { color: 84286640291370, normal: 102423892836436, roughness: 106079320395240 } },
    Raccoon: { color: 97363761421693, normal: 128579189462233, roughness: 136396000186882, decal: { color: 129798730669353, normal: 71880139028702, roughness: 131169788826235 } },
    Hamster: { color: 112738732122901, normal: 133814421787385, roughness: 74808028076809, decal: { color: 131233788500790, normal: 79432455502591, roughness: 123783957764557 } },
    RedPanda: { color: 83535461443452, normal: 106460023865657, roughness: 104628479523695, decal: { color: 114253913201367, normal: 84784920111568, roughness: 100431548436293 } },
    Atlas: { color: 133608267833798, normal: 124324047032396, roughness: 127215803136984, metalness: 88384999170531, decal: { color: 86593019878837, normal: 73359002633492, roughness: 103142861171380, metalness: 81366051692873 } },
  },
};
a.animations_note = 'Critter Animation assets (KeyframeSequence from assets/blender/out/characters/anim/anim_poses.json via ' +
  'tools/studio/gen/write_anim_rbxmx.js). Base clips posed on the Raccoon rig; "<clip>_<species>" are species variants.';
a.animations = Object.fromEntries(Object.entries(clips).sort().map(([k, v]) => [k, Number(v)]));
fs.writeFileSync(aPath, JSON.stringify(a, null, 2) + '\n');
console.log(`Clips: ${Object.keys(clips).length} ids written`);
