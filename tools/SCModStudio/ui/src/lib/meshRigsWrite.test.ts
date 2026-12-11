// Writes the mesh step's two acceptance rigs to disk for the game's frame-cost run (tools\SCModKit\check_mesh):
// MESH_RIGS_TO=<folder> npx vitest run meshRigsWrite. Each rig twice: <name> (with mesh.json) and <name>_grid (none).
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { it } from "vitest";
import { hairLock, skinOf, sleeveHard } from "./fixtures/meshRigs";
import { mapsJson, mapsOf } from "./maps";
import { meshJson, meshOf } from "./mesh";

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
    }
  }
});
