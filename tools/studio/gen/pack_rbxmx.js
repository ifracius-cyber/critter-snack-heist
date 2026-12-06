// Pack Luau files into an .rbxmx (Folder of ModuleScripts) so big data/tool modules can be uploaded as a Model asset
// and loaded in Studio with InsertService:LoadAsset instead of pasting them through the MCP.
// node tools/studio/gen/pack_rbxmx.js <out.rbxmx> <FolderName> <file.luau> [...]
const fs = require('fs'), path = require('path');
const [out, folder, ...files] = process.argv.slice(2);
let ref = 0;
const item = (cls, name, src) => `<Item class="${cls}" referent="RBX${ref++}"><Properties><string name="Name">${name}</string>` +
  (src !== undefined ? `<ProtectedString name="Source"><![CDATA[${src.replace(/]]>/g, ']]]]><![CDATA[>')}]]></ProtectedString>` : '') + `</Properties>`;
let x = '<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" version="4">' + item('Folder', folder);
for (const f of files) x += item('ModuleScript', path.basename(f).replace(/\.luau?$/, ''), fs.readFileSync(f, 'utf8')) + '</Item>';
x += '</Item></roblox>';
fs.writeFileSync(out, x);
console.log('wrote', out, x.length);
