import { mediaUrl } from "../screens/Review";
import type { Img } from "./metrics";
import type { InspectRef } from "./helpers";

export type Loaded = { ref: InspectRef; bitmap: ImageBitmap; img: Img };

/** Fetch an image to a blob, decode it and read its native pixels from an offscreen canvas. */
export async function loadInspectImage(ref: InspectRef, worktree: string, signal?: AbortSignal): Promise<Loaded> {
  const response = await fetch(mediaUrl(ref.root, ref.path, worktree || undefined), { signal });
  if (!response.ok) throw new Error(`could not load ${ref.root}:${ref.path} (${response.status})`);
  const blob = await response.blob();
  const bitmap = await createImageBitmap(blob);
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("canvas is not available in this browser");
  ctx.drawImage(bitmap, 0, 0);
  const data = ctx.getImageData(0, 0, bitmap.width, bitmap.height);
  return { ref, bitmap, img: { width: bitmap.width, height: bitmap.height, data: data.data } };
}

export function imgToCanvas(img: Img): HTMLCanvasElement | null {
  const canvas = document.createElement("canvas");
  canvas.width = img.width;
  canvas.height = img.height;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const data = new ImageData(new Uint8ClampedArray(img.data), img.width, img.height);
  ctx.putImageData(data, 0, 0);
  return canvas;
}
