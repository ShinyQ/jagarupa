/**
 * Client-only share helper for the listing pack (FR-051, research R18).
 *
 * Files are fetched through short-lived read links (002 CORS allows GET from
 * the web origin) into `File` objects and handed to the device share sheet.
 * Without file sharing the files are downloaded and a `wa.me` link with the
 * caption text is opened. No WhatsApp Business API is used.
 */

export type ShareSource = { url: string; fileName: string };

export type ShareOutcome =
  | { kind: "shared" }
  /** The seller closed the share sheet: nothing is recorded and nothing is retried. */
  | { kind: "cancelled" }
  /** Files were downloaded; `waUrl` is returned so the UI can offer it when the popup was blocked. */
  | { kind: "fallback"; waUrl: string; opened: boolean }
  /** The share sheet needs a fresh tap (activation expired while fetching). */
  | { kind: "needs_gesture" };

const MIME_BY_EXT: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  zip: "application/zip",
};

function mimeFor(fileName: string, fallback: string): string {
  const ext = fileName.split(".").pop()?.toLowerCase() ?? "";
  return MIME_BY_EXT[ext] ?? (fallback || "application/octet-stream");
}

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** True when the browser can put files (not only text) into the share sheet. */
export function canShareFiles(): boolean {
  if (typeof navigator === "undefined" || typeof navigator.share !== "function") return false;
  if (typeof navigator.canShare !== "function" || typeof File === "undefined") return false;
  try {
    const probe = new File([new Uint8Array(1)], "probe.jpg", { type: "image/jpeg" });
    return navigator.canShare({ files: [probe] });
  } catch {
    return false;
  }
}

/** Fetch every read link into a `File`; throws when any file cannot be read. */
export async function fetchFiles(sources: ShareSource[], signal?: AbortSignal): Promise<File[]> {
  return Promise.all(
    sources.map(async ({ url, fileName }) => {
      const res = await fetch(url, { signal, credentials: "omit", referrerPolicy: "no-referrer" });
      if (!res.ok) throw new Error(`read link failed: ${res.status}`);
      const blob = await res.blob();
      return new File([blob], fileName, { type: mimeFor(fileName, blob.type) });
    }),
  );
}

/** Save a file on the device with its channel file name. */
export function saveFile(file: Blob, fileName: string): void {
  const href = URL.createObjectURL(file);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = fileName;
  anchor.rel = "noopener";
  anchor.style.display = "none";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(href), 30_000);
}

/** Fetch one read link and save it; returns false when the file could not be read. */
export async function downloadFromLink(source: ShareSource): Promise<boolean> {
  try {
    const [file] = await fetchFiles([source]);
    saveFile(file, source.fileName);
    return true;
  } catch {
    return false;
  }
}

export function whatsAppUrl(text: string): string {
  return `https://wa.me/?text=${encodeURIComponent(text)}`;
}

/** Save the files, then open a `wa.me` link with the caption text only. */
export function fallbackToWhatsApp(files: File[], text: string): ShareOutcome {
  for (const file of files) saveFile(file, file.name);
  const waUrl = whatsAppUrl(text);
  // "noopener" makes window.open return null, so detach the opener by hand.
  const popup = window.open(waUrl, "_blank");
  if (popup) popup.opener = null;
  return { kind: "fallback", waUrl, opened: popup !== null };
}

/**
 * Share already fetched files and the caption through the device share sheet
 * (the seller picks WhatsApp). Falls back to downloads plus a `wa.me` text
 * link when file sharing is not supported. When the tap's user activation
 * expired while the files were fetched, `needs_gesture` asks the UI for one
 * more tap unless `lastTry` is set.
 */
export async function shareToWhatsApp({
  files,
  text,
  lastTry = false,
}: {
  files: File[];
  text: string;
  lastTry?: boolean;
}): Promise<ShareOutcome> {
  if (files.length > 0 && canShareFiles() && navigator.canShare({ files })) {
    try {
      await navigator.share({ files, text });
      return { kind: "shared" };
    } catch (error) {
      if (isAbort(error)) return { kind: "cancelled" };
      const notAllowed = error instanceof DOMException && error.name === "NotAllowedError";
      if (notAllowed && !lastTry) return { kind: "needs_gesture" };
    }
  }
  return fallbackToWhatsApp(files, text);
}
