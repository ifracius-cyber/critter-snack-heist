// Packs src/ (same mapping as sync_to_studio.js / default.project.json) into one .rbxmx Model so the code can reach
// Studio without passing ~1 MB of Luau through execute_luau: upload it as a private Model asset (Open Cloud), then
// LoadAsset it in Studio and swap the folders in (old folders parked in PendingAssets.SyncBackup, never deleted).
// Usage: node tools/sync/code_to_rbxmx.js <out.rbxmx>
const fs = require('fs');
const path = require('path');

const repo = path.resolve(__dirname, '..', '..');
const out = path.resolve(process.argv[2] || path.join(repo, 'Assets', '_sync', 'code.rbxmx'));
const MAP = [
  ['src/ReplicatedStorage/Shared', 'ReplicatedStorage', 'Shared'],
  ['src/ReplicatedStorage/Packages', 'ReplicatedStorage', 'Packages'],
  ['src/ServerScriptService/Server', 'ServerScriptService', 'Server'],
  ['src/StarterPlayer/StarterPlayerScripts/Client', 'StarterPlayerScripts', 'Client'],
];

let ref = 0;
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const cdata = (s) => '<![CDATA[' + s.split(']]>').join(']]]]><![CDATA[>') + ']]>';

function classify(file) {
  if (file.endsWith('.server.luau')) return ['Script', file.slice(0, -12)];
  if (file.endsWith('.client.luau')) return ['LocalScript', file.slice(0, -12)];
  if (file.endsWith('.luau')) return ['ModuleScript', file.slice(0, -5)];
  return null;
}
function item(cls, name, source, kids) {
  let x = `<Item class="${cls}" referent="RBX${ref++}"><Properties><string name="Name">${esc(name)}</string>`;
  if (source !== undefined) x += `<ProtectedString name="Source">${cdata(source)}</ProtectedString>`;
  return x + '</Properties>' + (kids || '') + '</Item>';
}
let files = 0;
function folder(dir, name) {
  let kids = '';
  for (const f of fs.readdirSync(dir).sort()) {
    const full = path.join(dir, f);
    if (fs.statSync(full).isDirectory()) kids += folder(full, f);
    else {
      const c = classify(f);
      if (c) { kids += item(c[0], c[1], fs.readFileSync(full, 'utf8').replace(/\r\n/g, '\n')); files++; }
    }
  }
  return item('Folder', name, undefined, kids);
}

let body = '';
for (const [rel, service, root] of MAP) {
  const dir = path.join(repo, rel);
  if (!fs.existsSync(dir)) continue;
  body += item('Folder', service, undefined, folder(dir, root)); // Model > <Service> > <Root>
}
const xml = '<roblox version="4">' + item('Model', 'CodeSync', undefined, body) + '</roblox>';
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, xml);
console.log(`${files} scripts, ${(xml.length / 1024).toFixed(0)} KB -> ${out}`);
