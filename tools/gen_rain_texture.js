// Generates assets/vfx/weather/rain_streak.png (32x128 RGBA): a soft white vertical streak used by the
// EnvironmentController rain emitter (D15). Pure node (zlib), no deps. Run: node tools/gen_rain_texture.js
const fs = require('fs'), zlib = require('zlib'), path = require('path');
const W = 32, H = 128;
const raw = Buffer.alloc((W * 4 + 1) * H);
for (let y = 0; y < H; y++) {
  raw[y * (W * 4 + 1)] = 0;
  const v = y / (H - 1);
  const along = Math.min(1, v / 0.25) * Math.min(1, (1 - v) / 0.15); // fade in at top, out at bottom
  for (let x = 0; x < W; x++) {
    const d = Math.abs(x + 0.5 - W / 2) / (W / 2);
    const across = Math.max(0, 1 - d / 0.28);
    const a = Math.round(255 * Math.pow(across, 1.4) * along);
    const o = y * (W * 4 + 1) + 1 + x * 4;
    raw[o] = 255; raw[o + 1] = 255; raw[o + 2] = 255; raw[o + 3] = a;
  }
}
const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc = b => { let c = -1; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(W, 0); ihdr.writeUInt32BE(H, 4); ihdr[8] = 8; ihdr[9] = 6;
const png = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
const out = path.join(__dirname, '..', 'assets', 'vfx', 'weather', 'rain_streak.png');
fs.writeFileSync(out, png); console.log('wrote', out, png.length, 'bytes');
