// Writes the mesh step's two acceptance rigs to disk for the game's frame-cost run (tools\SCModKit\check_mesh):
// MESH_RIGS_TO=<folder> npx vitest run meshRigsWrite. Each rig twice: <name> (with mesh.json) and <name>_grid (none),
// each with its painting as paint/<bone>.png (white, the paint in its alpha, as the core writes it: rigs stage 2 cuts
// by it).
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { deflateSync } from "node:zlib";
import { join } from "node:path";
import { it } from "vitest";
import { hairLock, skinOf, sleeveHard } from "./fixtures/meshRigs";
import { mapsJson, mapsOf } from "./maps";
import { meshJson, meshOf } from "./mesh";
import { fromBase64, paintSize } from "./paint";

// a w x h PNG, white, the alpha given (filter 0 rows)
function alphaPng(w: number, h: number, alpha: Uint8Array): Buffer {
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc = (b: Buffer) => {
    let c = 0xffffffff;
    for (const x of b) c = crcTable[(c ^ x) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const chunk = (kind: string, body: Buffer) => {
    const len = Buffer.alloc(4), sum = Buffer.alloc(4), kb = Buffer.from(kind, "ascii");
    len.writeUInt32BE(body.length);
    sum.writeUInt32BE(crc(Buffer.concat([kb, body])));
    return Buffer.concat([len, kb, body, sum]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr.set([8, 6, 0, 0, 0], 8);
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) raw.set([255, 255, 255, alpha[y * w + x]], y * (w * 4 + 1) + 1 + x * 4);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

const TO = process.env.MESH_RIGS_TO;
const BASE = JSON.parse(readFileSync(new URL("../../../sidecar/tests/data/testing_rig_sleeve/skin.json", import.meta.url), "utf-8"));

it.runIf(!!TO)("writes the acceptance rigs", () => {
  for (const r of [sleeveHard(), hairLock()]) {
    const sk = skinOf(r.model);
    for (const withMesh of [true, false]) {
      const dir = join(TO!, withMesh ? r.name : `${r.name}_grid`);
      mkdirSync(dir, { recursive: true });
      const skin: Record<string, unknown> = { size: sk.size, skin: sk.skin, dabs: sk.dabs, maps: "maps.json" };
      if (BASE.root_floor !== undefined) skin.root_floor = BASE.root_floor;
      if (withMesh) skin.mesh = "mesh.json";
      writeFileSync(join(dir, "skeleton.json"), JSON.stringify(r.skeleton, null, 1));
      writeFileSync(join(dir, "skin.json"), JSON.stringify(skin, null, 1));
      writeFileSync(join(dir, "maps.json"), mapsJson(mapsOf(r.model)!));
      if (withMesh) writeFileSync(join(dir, "mesh.json"), meshJson(meshOf(r.model)!));
      const [pw, ph] = paintSize(r.model.size[0], r.model.size[1]);
      mkdirSync(join(dir, "paint"), { recursive: true });
      for (const [bone, text] of Object.entries(r.model.paint ?? {})) writeFileSync(join(dir, "paint", `${bone}.png`), alphaPng(pw, ph, fromBase64(text)));
    }
  }
});
