#!/usr/bin/env node
/**
 * Writes the flat PWA icons (public/icons/*.png) with Node built-ins only:
 * a clay #C8502D square with the JagaRupa mark (white photo frame, teal guard
 * block, clay dot), same geometry as components/seller/brand-mark.tsx.
 * Maskable keeps the mark inside the safe zone. 4x supersampled edges.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { deflateSync } from "node:zlib";

const BRAND = [0xc8, 0x50, 0x2d];
const TEAL = [0x0e, 0x7c, 0x7b];
const WHITE = [0xff, 0xff, 0xff];
const OUT = "public/icons";

const CRC_TABLE = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body));
  return Buffer.concat([len, body, crc]);
}

function png(size, pixel) {
  const raw = Buffer.alloc((size * 3 + 1) * size);
  for (let y = 0; y < size; y++) {
    const row = y * (size * 3 + 1);
    raw[row] = 0;
    for (let x = 0; x < size; x++) {
      const [r, g, b] = pixel(x, y);
      raw[row + 1 + x * 3] = r;
      raw[row + 2 + x * 3] = g;
      raw[row + 3 + x * 3] = b;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8;
  ihdr[9] = 2;
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw, { level: 9 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

function inRoundRect(x, y, x0, y0, x1, y1, r) {
  if (x < x0 || x > x1 || y < y0 || y > y1) return false;
  const cx = Math.min(Math.max(x, x0 + r), x1 - r);
  const cy = Math.min(Math.max(y, y0 + r), y1 - r);
  return (x - cx) ** 2 + (y - cy) ** 2 <= r * r;
}

/** Color at a point of the 32-unit mark box (see brand-mark.tsx). */
function markColor(x, y) {
  if (inRoundRect(x, y, 17, 19, 23, 25, 1.5)) return TEAL;
  if ((x - 13.5) ** 2 + (y - 13.5) ** 2 <= 1.75 ** 2) return BRAND;
  const frame = inRoundRect(x, y, 9, 9, 23, 23, 1.5);
  const notch = x >= 15.5 && y >= 17;
  return frame && !notch ? WHITE : BRAND;
}

/** Full-bleed icon; `scale` shrinks the mark around the box center. */
function icon(size, scale) {
  const S = 4;
  return png(size, (px, py) => {
    const acc = [0, 0, 0];
    for (let sy = 0; sy < S; sy++) {
      for (let sx = 0; sx < S; sx++) {
        const u = ((px + (sx + 0.5) / S) / size) * 32;
        const v = ((py + (sy + 0.5) / S) / size) * 32;
        const c = markColor(16 + (u - 16) / scale, 17 + (v - 16) / scale);
        acc[0] += c[0];
        acc[1] += c[1];
        acc[2] += c[2];
      }
    }
    return acc.map((n) => Math.round(n / (S * S)));
  });
}

mkdirSync(OUT, { recursive: true });
writeFileSync(join(OUT, "icon-192.png"), icon(192, 1.25));
writeFileSync(join(OUT, "icon-512.png"), icon(512, 1.25));
writeFileSync(join(OUT, "maskable-512.png"), icon(512, 1));
console.log("Wrote public/icons/icon-192.png, icon-512.png, maskable-512.png");
