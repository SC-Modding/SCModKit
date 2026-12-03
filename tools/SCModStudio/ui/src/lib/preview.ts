// A picture edit (scmk.json's pictures.edit) shown with CSS on the game's picture, for the preview. Close to what
// the game draws, not its exact maths: Ren'Py adds brightness where CSS multiplies, and a tint is a multiply layer.

export interface Edit {
  brightness?: number;
  saturation?: number;
  contrast?: number;
  tint?: string;
  flip?: string;
  crop?: number[];
  layer?: string;
  layer_opacity?: number;
  opacity?: number;
}

export interface EditCss {
  filter: string;
  transform: string;
  opacity: string;
  viewBox: string;     // object-view-box, for the crop (needs the picture's size)
  tint: string;        // a colour laid over with mix-blend-mode: multiply
}

const FLIPS: Record<string, string> = { horizontal: "scale(-1, 1)", vertical: "scale(1, -1)", both: "scale(-1, -1)" };

function num(v: unknown, neutral: number): number | null {
  return typeof v === "number" && v !== neutral ? v : null;
}

export function editAsCss(e: Edit, size?: { w: number; h: number }): EditCss {
  const filter: string[] = [];
  const b = num(e.brightness, 0);
  if (b !== null) filter.push(`brightness(${+(1 + b).toFixed(4)})`);
  const s = num(e.saturation, 1);
  if (s !== null) filter.push(`saturate(${s})`);
  const c = num(e.contrast, 1);
  if (c !== null) filter.push(`contrast(${c})`);
  const o = num(e.opacity, 1);
  let viewBox = "";
  if (Array.isArray(e.crop) && e.crop.length === 4 && size) {
    const [x, y, w, h] = e.crop;
    viewBox = `inset(${y}px ${size.w - x - w}px ${size.h - y - h}px ${x}px)`;
  }
  return { filter: filter.join(" "), transform: FLIPS[e.flip ?? ""] ?? "", opacity: o === null ? "" : String(o),
           viewBox, tint: e.tint ?? "" };
}
