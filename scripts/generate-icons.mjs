#!/usr/bin/env node
/**
 * Writes the flat PWA icons (public/icons/*.png) with Node built-ins only:
 * a brand #037EC5 square with a white framed-picture mark (same shape as
 * components/seller/brand-mark.tsx). Maskable keeps the mark in the safe zone.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { deflateSync } from "node:zlib";

const BRAND = [0x03, 0x7e, 0xc5];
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

/** Mark geometry in a 32-unit box, scaled by `markSize` and centered. */
function icon(size, markFraction) {
  const mark = size * markFraction;
  const origin = (size - mark) / 2;
  const u = mark / 16;
  return png(size, (px, py) => {
    const x = (px + 0.5 - origin) / u;
    const y = (py + 0.5 - origin) / u;
    const inOuter = x >= 0 && x <= 16 && y >= 0 && y <= 16;
    const inInner = x >= 2.5 && x <= 13.5 && y >= 2.5 && y <= 13.5;
    const frame = inOuter && !inInner;
    const picture = x >= 4 && x <= 12 && y >= 7 && y <= 12;
    return frame || picture ? WHITE : BRAND;
  });
}

mkdirSync(OUT, { recursive: true });
writeFileSync(join(OUT, "icon-192.png"), icon(192, 0.5));
writeFileSync(join(OUT, "icon-512.png"), icon(512, 0.5));
writeFileSync(join(OUT, "maskable-512.png"), icon(512, 0.4));
console.log("Wrote public/icons/icon-192.png, icon-512.png, maskable-512.png");
