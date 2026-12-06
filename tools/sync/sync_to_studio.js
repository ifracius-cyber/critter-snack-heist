// Stopgap sync of src/ into an open Roblox Studio place through the Studio MCP
// (until Rojo + its Studio plugin are installed). Mirrors default.project.json:
//   src/ReplicatedStorage/Shared   -> ReplicatedStorage.Shared
//   src/ReplicatedStorage/Packages -> ReplicatedStorage.Packages
//   src/ServerScriptService/Server -> ServerScriptService.Server
//   src/StarterPlayer/StarterPlayerScripts/Client -> StarterPlayer.StarterPlayerScripts.Client
// Rojo naming: *.server.luau = Script, *.client.luau = LocalScript, *.luau = ModuleScript.
// Each mapped root folder is replaced wholesale (same as a fresh Rojo sync).
//
// Usage: node tools/sync/sync_to_studio.js <outDir>
// Writes <outDir>/sync_<n>.luau chunks; run each with the Studio MCP execute_luau tool (Edit datamodel).
const fs = require('fs');
const path = require('path');

const repo = path.resolve(__dirname, '..', '..');
const outDir = path.resolve(process.argv[2] || path.join(repo, 'tools', 'sync', 'out'));
fs.mkdirSync(outDir, { recursive: true });

const MAP = [
  ['src/ReplicatedStorage/Shared', ['ReplicatedStorage'], 'Shared'],
  ['src/ReplicatedStorage/Packages', ['ReplicatedStorage'], 'Packages'],
  ['src/ServerScriptService/Server', ['ServerScriptService'], 'Server'],
  ['src/StarterPlayer/StarterPlayerScripts/Client', ['StarterPlayer', 'StarterPlayerScripts'], 'Client'],
];

function luaList(a) { return "{" + a.map((x) => JSON.stringify(x)).join(", ") + "}"; }

function longString(s) {
  let eq = '';
  while (s.includes(']' + eq + ']')) eq += '=';
  return '[' + eq + '[\n' + s + ']' + eq + ']';
}

function classify(file) {
  if (file.endsWith('.server.luau')) return ['Script', file.slice(0, -'.server.luau'.length)];
  if (file.endsWith('.client.luau')) return ['LocalScript', file.slice(0, -'.client.luau'.length)];
  if (file.endsWith('.luau')) return ['ModuleScript', file.slice(0, -'.luau'.length)];
  return null;
}

const entries = [];
function walk(dir, instPath) {
  for (const name of fs.readdirSync(dir).sort()) {
    const full = path.join(dir, name);
    if (fs.statSync(full).isDirectory()) {
      entries.push({ parent: instPath, name, className: 'Folder' });
      walk(full, instPath.concat(name));
    } else {
      const c = classify(name);
      if (!c) continue;
      entries.push({ parent: instPath, name: c[1], className: c[0], source: fs.readFileSync(full, 'utf8') });
    }
  }
}

const header = `
local function resolve(pathArr)
  local inst: Instance = game:GetService(pathArr[1])
  for i = 2, #pathArr do
    local nxt = inst:FindFirstChild(pathArr[i])
    if not nxt then nxt = Instance.new("Folder"); nxt.Name = pathArr[i]; nxt.Parent = inst end
    inst = nxt
  end
  return inst
end
local function put(parentPath, name, className, source)
  local parent = resolve(parentPath)
  local inst = Instance.new(className)
  inst.Name = name
  if source then (inst :: any).Source = source end
  inst.Parent = parent
end
`;

const chunks = [];
let cur = '';
let count = 0;
function flush() { if (cur) { chunks.push(header + cur + `\nreturn "ok ${count}"\n`); cur = ''; } }

for (const [srcRel, parentPath, rootName] of MAP) {
  const srcDir = path.join(repo, srcRel);
  if (!fs.existsSync(srcDir)) continue;
  entries.length = 0;
  walk(srcDir, parentPath.concat(rootName));
  cur += `do local p = resolve(${luaList(parentPath)}); local old = p:FindFirstChild(${JSON.stringify(rootName)}); if old then local ss = game:GetService("ServerStorage"); local pa = ss:FindFirstChild("PendingAssets") or Instance.new("Folder", ss); pa.Name = "PendingAssets"; local bk = pa:FindFirstChild("SyncBackup") or Instance.new("Folder", pa); bk.Name = "SyncBackup"; old.Name = old.Name .. "_" .. p.Name .. "_" .. os.time(); old.Parent = bk end; local f = Instance.new("Folder"); f.Name = ${JSON.stringify(rootName)}; f.Parent = p end\n`;
  for (const e of entries) {
    const line = `put(${luaList(e.parent)}, ${JSON.stringify(e.name)}, ${JSON.stringify(e.className)}, ${e.source !== undefined ? longString(e.source) : 'nil'})\n`;
    if (cur.length + line.length > 90000) flush();
    cur += line;
    count++;
  }
}
flush();
chunks.forEach((c, i) => fs.writeFileSync(path.join(outDir, `sync_${i + 1}.luau`), c));
console.log(`${count} instances in ${chunks.length} chunks -> ${outDir}`);
