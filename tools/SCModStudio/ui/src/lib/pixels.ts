// A picture's pixels in the window (RGBA, as a 2D canvas gives them back), from a URL or from bytes read through the
// core.
import type { Pixels } from "./cutview";

export async function pixelsOf(src: string): Promise<Pixels> {
  const img = new Image();
  img.src = src;
  await img.decode();
  const c = new OffscreenCanvas(img.naturalWidth, img.naturalHeight);
  const g = c.getContext("2d")!;
  g.drawImage(img, 0, 0);
  return g.getImageData(0, 0, c.width, c.height);
}

/** A PNG's pixels from its bytes, or null when they aren't a picture. */
export async function pixelsOfBytes(bytes: Uint8Array): Promise<Pixels | null> {
  const u = URL.createObjectURL(new Blob([bytes as BlobPart], { type: "image/png" }));
  try {
    return await pixelsOf(u);
  } catch {
    return null;
  } finally {
    URL.revokeObjectURL(u);
  }
}
