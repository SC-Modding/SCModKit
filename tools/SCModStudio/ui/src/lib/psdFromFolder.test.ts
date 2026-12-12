// Brings a PSD into a rig folder as SC Mod Studio's Bring in a PSD does (psd.ts reads it, psdimport.ts turns its
// layers into pieces, art and fills; the rows as guessed from the layers' names), for the checks that make rigs outside
// the Studio (tools\SCModKit\check_1_4_5\pieces_check.py):
//   PSD_IMPORT={"rig": folder, "psd": file, "picture": name, "out": file} npx vitest run psdFromFolder
// writes the files the import gives and skin.json's "cuts" (the pieces form, as the Studio saves it), and what it did
// (the rows and the files) as JSON in "out".
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { deflateSync } from "node:zlib";
import { it } from "vitest";

import { readPsd } from "./psd";
import { applyImport, importRows } from "./psdimport";
import { cutsToSave, type RigModel } from "./rig";

const JOB = process.env.PSD_IMPORT ? JSON.parse(process.env.PSD_IMPORT) as { rig: string; psd: string; picture: string; out: string } : null;

// an 8-bit RGBA PNG, unfiltered rows
function png(w: number, h: number, rgba: Uint8ClampedArray): Buffer {
  const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
  const crc = (b: Buffer) => { let c = -1; for (const v of b) c = crcT[(c ^ v) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
  const chunk = (t: string, d: Buffer) => {
    const b = Buffer.alloc(12 + d.length);
    b.writeUInt32BE(d.length, 0);
    b.write(t, 4, "latin1");
    d.copy(b, 8);
    b.writeUInt32BE(crc(b.subarray(4, 8 + d.length)), 8 + d.length);
    return b;
  };
  const raw = Buffer.alloc(h * (1 + w * 4));
  for (let y = 0; y < h; y++) Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (1 + w * 4) + 1);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw)),
                        chunk("IEND", Buffer.alloc(0))]);
}

it.runIf(!!JOB)("brings the PSD into the rig", () => {
  const { rig, psd: file, picture } = JOB!;
  const skinPath = join(rig, "skin.json");
  const skin = JSON.parse(readFileSync(skinPath, "utf-8"));
  const sk = JSON.parse(readFileSync(join(rig, "skeleton.json"), "utf-8"));
  const bones = Object.keys(skin.skin);
  const model = {
    size: skin.size, bones: sk.bones.map((b: { name: string; parent?: string }) => ({ name: b.name, parent: b.parent ?? null, px: 0, py: 0, used: [] })),
    skin: bones.map((bone) => ({ bone, x: skin.skin[bone][0], y: skin.skin[bone][1], r: skin.skin[bone][2], s: null })),
    painted: bones.filter((b) => existsSync(join(rig, "paint", `${b}.png`))),
    root_floor: null, pin: {}, locked: null, cuts: skin.cuts ?? { pieces: [] },
  } as unknown as RigModel;
  const psd = readPsd(new Uint8Array(readFileSync(file)));
  const rows = importRows(psd, model, picture);
  if ("refused" in rows) throw new Error(rows.refused);
  const { model: out, files } = applyImport(model, picture, rows, psd);
  for (const f of files) {
    const path = join(rig, ...f.name.split("/"));
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, png(f.w, f.h, f.rgba));
  }
  skin.cuts = cutsToSave(out);
  writeFileSync(skinPath, JSON.stringify(skin, null, 1));
  writeFileSync(JOB!.out, JSON.stringify({ rows: rows.map((r) => [r.layerName, r.role, r.piece, r.bone]), files: files.map((f) => f.name) }));
});
