// Builds a rig folder's mesh.json from its paintings (paint/<bone>.png), as the Studio's Save does, for the checks
// that make rigs outside the Studio (tools\SCModKit\preview_vs_kit.py --mesh):
//   MESH_FOLDER=<rig folder> npx vitest run meshFromFolder        writes mesh.json, names it in skin.json
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { inflateSync } from "node:zlib";
import { it } from "vitest";
import { toBase64 } from "./masks";
import { meshJson, meshOf } from "./mesh";
import type { RigModel } from "./rig";

const FOLDER = process.env.MESH_FOLDER;

// a one-colour PNG's alpha, as the Studio's core and the checks write them: 8-bit RGBA, unfiltered rows
function alphaOf(png: Buffer): { w: number; h: number; alpha: Uint8Array } {
  let p = 8, w = 0, h = 0;
  const idat: Buffer[] = [];
  while (p < png.length) {
    const len = png.readUInt32BE(p), kind = png.toString("ascii", p + 4, p + 8), body = png.subarray(p + 8, p + 8 + len);
    if (kind === "IHDR") {
      w = body.readUInt32BE(0);
      h = body.readUInt32BE(4);
      if (body[8] !== 8 || body[9] !== 6) throw new Error("not an 8-bit RGBA PNG");
    }
    if (kind === "IDAT") idat.push(body);
    p += 12 + len;
  }
  const raw = inflateSync(Buffer.concat(idat)), alpha = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    if (raw[y * (4 * w + 1)] !== 0) throw new Error("a filtered PNG row: not one this tool reads");
    for (let x = 0; x < w; x++) alpha[y * w + x] = raw[y * (4 * w + 1) + 1 + 4 * x + 3];
  }
  return { w, h, alpha };
}

it.runIf(!!FOLDER)("writes the rig's mesh.json", () => {
  const skinPath = join(FOLDER!, "skin.json");
  const skin = JSON.parse(readFileSync(skinPath, "utf-8"));
  const bones = Object.keys(skin.skin);
  const paint: Record<string, string> = {};
  for (const b of bones) {
    const f = join(FOLDER!, "paint", `${b}.png`);
    if (existsSync(f)) paint[b] = toBase64(alphaOf(readFileSync(f)).alpha);
  }
  const model = { size: skin.size, skin: bones.map((bone) => ({ bone, x: 0, y: 0, r: 1, s: null })), paint } as unknown as RigModel;
  const mesh = meshOf(model);
  if (!mesh) throw new Error("no painting in paint/: no mesh");
  writeFileSync(join(FOLDER!, "mesh.json"), meshJson(mesh));
  skin.mesh = "mesh.json";
  writeFileSync(skinPath, JSON.stringify(skin, null, 1));
});
