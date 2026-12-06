// Critter clips -> Roblox KeyframeSequence .rbxmx files (uploaded as Animation assets through Open Cloud).
// node tools/studio/gen/write_anim_rbxmx.js <anim_poses.json> <rig_frames.json> <outDir> [clip ...]
//   anim_poses.json : assets/blender/dump_anim_poses.py (joint rotations in the parent-aligned rest frame, Blender axes)
//   rig_frames.json : read from the imported Studio template (tools/studio/CritterRigFrames.luau):
//                     { P: [9] Blender->Roblox axis matrix, joints: { <name>: { parent: <pose parent>, J: [9] } } }
//                     J = rest world rotation of the joint frame (Motor6D: Part0.CFrame*C0, Bone: WorldCFrame).
// Pose CFrame (= Motor6D.Transform / Bone.Transform) = J^T (P R P^T) J, position J^T (P t).
const fs = require('fs'), path = require('path');
const [posesPath, framesPath, outDir, ...only] = process.argv.slice(2);
const poses = JSON.parse(fs.readFileSync(posesPath, 'utf8'));
const rig = JSON.parse(fs.readFileSync(framesPath, 'utf8'));
const PRIO = { Idle: 0, Movement: 1, Action: 2, Action2: 3, Action3: 4, Action4: 5, Core: 1000 };
const mul = (a, b) => { const r = new Array(9).fill(0); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) for (let k = 0; k < 3; k++) r[i * 3 + j] += a[i * 3 + k] * b[k * 3 + j]; return r; };
const tr = (a) => [a[0], a[3], a[6], a[1], a[4], a[7], a[2], a[5], a[8]];
const mv = (a, v) => [0, 1, 2].map(i => a[i * 3] * v[0] + a[i * 3 + 1] * v[1] + a[i * 3 + 2] * v[2]);
const P = rig.P, PT = tr(P);
const f = (x) => (Math.abs(x) < 1e-7 ? 0 : +x.toFixed(6));
let ref = 0;
function cf(name, R, t) {
  return `<CoordinateFrame name="${name}"><X>${f(t[0])}</X><Y>${f(t[1])}</Y><Z>${f(t[2])}</Z>` +
    `<R00>${f(R[0])}</R00><R01>${f(R[1])}</R01><R02>${f(R[2])}</R02><R10>${f(R[3])}</R10><R11>${f(R[4])}</R11>` +
    `<R12>${f(R[5])}</R12><R20>${f(R[6])}</R20><R21>${f(R[7])}</R21><R22>${f(R[8])}</R22></CoordinateFrame>`;
}
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// children map of the pose tree
const kids = {};
for (const [n, j] of Object.entries(rig.joints)) (kids[j.parent] = kids[j.parent] || []).push(n);
fs.mkdirSync(outDir, { recursive: true });
const names = only.length ? only : Object.keys(poses.clips);
const index = {};
for (const name of names) {
  const cl = poses.clips[name];
  if (!cl) { console.error('missing clip', name); continue; }
  const keyed = new Set(Object.keys(cl.frames[0].bones));
  // only joints that exist on the rig; keep ancestors so the tree is connected
  const need = new Set(['HumanoidRootPart']);
  for (const b of keyed) { let n = b; while (n && rig.joints[n] && !need.has(n)) { need.add(n); n = rig.joints[n].parent; } }
  const poseXml = (n, fr) => {
    let R = [1, 0, 0, 0, 1, 0, 0, 0, 1], t = [0, 0, 0], w = 0;
    const v = fr.bones[n];
    if (v && rig.joints[n]) {
      const J = rig.joints[n].J, JT = tr(J);
      R = mul(JT, mul(mul(P, mul(v.slice(0, 9), PT)), J));
      t = mv(JT, mv(P, v.slice(9, 12)));
      w = 1;
    }
    let x = `<Item class="Pose" referent="RBX${ref++}"><Properties><string name="Name">${esc(n)}</string>${cf('CFrame', R, t)}` +
      `<float name="Weight">${w}</float><token name="EasingStyle">0</token><token name="EasingDirection">0</token></Properties>`;
    for (const c of (kids[n] || [])) if (need.has(c)) x += poseXml(c, fr);
    return x + '</Item>';
  };
  let x = `<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" version="4"><Item class="KeyframeSequence" referent="RBX${ref++}">` +
    `<Properties><string name="Name">critter_${esc(name)}</string><bool name="Loop">${cl.loop}</bool>` +
    `<token name="Priority">${PRIO[cl.priority] ?? 2}</token></Properties>`;
  for (const fr of cl.frames) {
    x += `<Item class="Keyframe" referent="RBX${ref++}"><Properties><string name="Name">Keyframe</string>` +
      `<float name="Time">${f(fr.f / poses.fps)}</float></Properties>` + poseXml('HumanoidRootPart', fr);
    for (const m of cl.markers) if (m.frame === fr.f) x += `<Item class="KeyframeMarker" referent="RBX${ref++}"><Properties>` +
      `<string name="Name">${esc(m.name)}</string><string name="Value">${esc(m.value ?? '')}</string></Properties></Item>`;
    x += '</Item>';
  }
  x += '</Item></roblox>';
  const p = path.join(outDir, `critter_${name}.rbxmx`);
  fs.writeFileSync(p, x);
  index[name] = { file: p, bytes: x.length, frames: cl.frames.length };
}
fs.writeFileSync(path.join(outDir, 'index.json'), JSON.stringify(index, null, 1));
console.log('wrote', Object.keys(index).length, 'clips to', outDir);
