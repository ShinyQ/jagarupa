/**
 * Recording format selection (015 FR-004): mono Opus in WebM or Ogg where the
 * browser supports it, AAC in MP4 on Safari. Browser-only module.
 */
export const RECORDING_MIME_ORDER = [
  "audio/webm;codecs=opus",
  "audio/ogg;codecs=opus",
  "audio/mp4",
] as const;

export const RECORDING_BITRATE = 32_000;

/** True when this browser can capture audio with `getUserMedia` and `MediaRecorder`. */
export function voiceSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.MediaRecorder !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia
  );
}

/** First supported recording type, or null when none of ours is supported. */
export function pickMimeType(): string | null {
  if (!voiceSupported()) return null;
  for (const mime of RECORDING_MIME_ORDER) {
    if (window.MediaRecorder.isTypeSupported(mime)) return mime;
  }
  return null;
}

/** Content type sent to the BFF (base type plus codecs, never longer than 80 chars). */
export function uploadType(blobType: string, fallback: string | null): string {
  const type = (blobType || fallback || "audio/webm").slice(0, 80);
  return type;
}
