// Encode a UTF-8 text file into a lossless RGB PNG (3 bytes per pixel, alpha 255; first 4 bytes = length, big endian)
// so Studio can read it back with EditableImage:ReadPixelsBuffer (tools/studio/LoadTextPng snippet in ImportCrumbtonIsland.luau).
// node tools/studio/gen/text_to_png.js <in.txt> <out.png>
const fs = require('fs'), zlib = require('zlib');
const [inp, out] = process.argv.slice(2);
const data = fs.readFileSync(inp);
const payload = Buffer.concat([Buffer.from([data.length >>> 24, (data.length >>> 16) & 255, (data.length >>> 8) & 255, data.length & 255]), data]);
const W = 256, px = Math.ceil(payload.length / 3), H = Math.ceil(px / W);
const raw = Buffer.alloc(H * (1 + W * 4));
for (let y = 0; y < H; y++) { raw[y * (1 + W * 4)] = 0; for (let x = 0; x < W; x++) { const i = (y * W + x) * 3, o = y * (1 + W * 4) + 1 + x * 4;
  raw[o] = payload[i] || 0; raw[o + 1] = payload[i + 1] || 0; raw[o + 2] = payload[i + 2] || 0; raw[o + 3] = 255; } }
const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
const crc = b => { let c = 0xffffffff; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(W, 0); ihdr.writeUInt32BE(H, 4); ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
fs.writeFileSync(out, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
console.log(out, W + 'x' + H, data.length);
