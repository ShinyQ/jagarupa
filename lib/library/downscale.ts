import type { LibraryMime } from "@/lib/actions/library/library.types";

/** Long edge after downscale (FR-002). */
export const MAX_LONG_EDGE = 2048;
/** Files above this size are refused before any work (FR-002). */
export const MAX_SOURCE_BYTES = 25 * 1024 * 1024;
/** Largest file the api accepts as sent (FR-003). */
export const MAX_SEND_BYTES = 10 * 1024 * 1024;
const JPEG_QUALITY = 0.88;
const ALPHA_PROBE_EDGE = 96;

export type PrepareErrorCode = "LIBRARY_FILE_TOO_LARGE" | "LIBRARY_UNSUPPORTED_TYPE";

export class PrepareError extends Error {
  readonly code: PrepareErrorCode;

  constructor(code: PrepareErrorCode) {
    super(code);
    this.name = "PrepareError";
    this.code = code;
  }
}

export type PreparedImage = {
  blob: Blob;
  mime: LibraryMime;
  fileName: string;
  /** False when the browser could not decode the file and it is sent as received. */
  downscaled: boolean;
};

const EXTENSION_MIME: Record<string, LibraryMime> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
  heic: "image/heic",
  heif: "image/heif",
};

/** Accepted mime of a picked file; some phones leave `type` empty for HEIC. */
export function detectMime(file: File): LibraryMime | null {
  const type = file.type.toLowerCase();
  if (type === "image/jpg") return "image/jpeg";
  if (Object.values(EXTENSION_MIME).includes(type as LibraryMime)) {
    return type as LibraryMime;
  }
  if (type && type !== "application/octet-stream") return null;
  const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
  return EXTENSION_MIME[ext] ?? null;
}

function renamed(fileName: string, ext: "jpg" | "png"): string {
  const base = fileName.replace(/\.[^./\\]+$/, "") || "image";
  return `${base}.${ext}`;
}

type Surface = {
  context: OffscreenCanvasRenderingContext2D | CanvasRenderingContext2D;
  toBlob: (type: string, quality?: number) => Promise<Blob | null>;
};

function createSurface(width: number, height: number): Surface | null {
  if (typeof OffscreenCanvas !== "undefined") {
    const canvas = new OffscreenCanvas(width, height);
    const context = canvas.getContext("2d");
    if (context) {
      return {
        context,
        toBlob: (type, quality) =>
          canvas.convertToBlob({ type, quality }).catch(() => null),
      };
    }
  }
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) return null;
  return {
    context,
    toBlob: (type, quality) =>
      new Promise((resolve) => canvas.toBlob(resolve, type, quality)),
  };
}

/** True when a small probe of the image has any pixel that is not fully opaque. */
function hasAlpha(bitmap: ImageBitmap): boolean {
  const scale = Math.min(1, ALPHA_PROBE_EDGE / Math.max(bitmap.width, bitmap.height));
  const width = Math.max(1, Math.round(bitmap.width * scale));
  const height = Math.max(1, Math.round(bitmap.height * scale));
  const surface = createSurface(width, height);
  if (!surface) return false;
  surface.context.drawImage(bitmap, 0, 0, width, height);
  const { data } = surface.context.getImageData(0, 0, width, height);
  for (let i = 3; i < data.length; i += 4) {
    if (data[i] < 255) return true;
  }
  return false;
}

function passthrough(file: File, mime: LibraryMime): PreparedImage {
  if (file.size > MAX_SEND_BYTES) throw new PrepareError("LIBRARY_FILE_TOO_LARGE");
  return { blob: file, mime, fileName: file.name, downscaled: false };
}

/**
 * Downscale to at most 2048 px on the long edge and re-encode (JPEG 0.88, PNG
 * when the source has transparency). Re-encoding drops EXIF, including GPS.
 * Files the browser cannot decode (typically HEIC outside Safari) are sent as
 * received when they are at most 10 MB.
 */
export async function prepareImage(file: File): Promise<PreparedImage> {
  const mime = detectMime(file);
  if (!mime) throw new PrepareError("LIBRARY_UNSUPPORTED_TYPE");
  if (file.size > MAX_SOURCE_BYTES) throw new PrepareError("LIBRARY_FILE_TOO_LARGE");
  if (file.size === 0) throw new PrepareError("LIBRARY_UNSUPPORTED_TYPE");

  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    return passthrough(file, mime);
  }

  try {
    const scale = Math.min(1, MAX_LONG_EDGE / Math.max(bitmap.width, bitmap.height));
    const width = Math.max(1, Math.round(bitmap.width * scale));
    const height = Math.max(1, Math.round(bitmap.height * scale));
    const keepAlpha =
      (mime === "image/png" || mime === "image/webp") && hasAlpha(bitmap);
    const surface = createSurface(width, height);
    if (!surface) return passthrough(file, mime);
    if (!keepAlpha) {
      surface.context.fillStyle = "#FFFFFF";
      surface.context.fillRect(0, 0, width, height);
    }
    surface.context.imageSmoothingQuality = "high";
    surface.context.drawImage(bitmap, 0, 0, width, height);
    const outMime: LibraryMime = keepAlpha ? "image/png" : "image/jpeg";
    const blob = await surface.toBlob(outMime, keepAlpha ? undefined : JPEG_QUALITY);
    if (!blob || blob.size === 0) return passthrough(file, mime);
    if (blob.size > MAX_SEND_BYTES) throw new PrepareError("LIBRARY_FILE_TOO_LARGE");
    return {
      blob,
      mime: outMime,
      fileName: renamed(file.name, keepAlpha ? "png" : "jpg"),
      downscaled: true,
    };
  } finally {
    bitmap.close();
  }
}
