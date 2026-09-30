/**
 * Browser voice recorder (015 FR-002 to FR-006): mono capture with noise
 * suppression, `MediaRecorder` at about 32 kbps in 1 s chunks kept only in
 * page memory, auto stop at the limit, stop on background or track end, and
 * cancel. Browser-only module; the clip never leaves memory except for the
 * upload to the BFF.
 */
import { pickMimeType, RECORDING_BITRATE } from "./format";
import { startLevelMeter } from "./level";

export type StopReason = "released" | "limit" | "interrupted" | "cancelled";

export type Recording = { blob: Blob; mime: string; durationMs: number };

export type RecorderCallbacks = {
  maxSeconds: number;
  onLevel: (level: number) => void;
  onTick: (elapsedMs: number) => void;
  onStop: (recording: Recording | null, reason: StopReason) => void;
};

export type RecorderHandle = { stop: () => void; cancel: () => void };

export class RecorderError extends Error {
  constructor(readonly kind: "denied" | "unsupported" | "no_device") {
    super(kind);
    this.name = "RecorderError";
  }
}

export async function startRecording(callbacks: RecorderCallbacks): Promise<RecorderHandle> {
  const mime = pickMimeType();
  if (!mime) throw new RecorderError("unsupported");
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, noiseSuppression: true, echoCancellation: true, autoGainControl: true },
    });
  } catch (error) {
    const name = (error as DOMException)?.name;
    if (name === "NotAllowedError" || name === "SecurityError") throw new RecorderError("denied");
    if (name === "NotFoundError" || name === "OverconstrainedError") throw new RecorderError("no_device");
    throw new RecorderError("unsupported");
  }

  const recorder = new MediaRecorder(stream, { mimeType: mime, audioBitsPerSecond: RECORDING_BITRATE });
  const chunks: Blob[] = [];
  const started = performance.now();
  let reason: StopReason = "released";
  let finished = false;
  const meter = startLevelMeter(stream, callbacks.onLevel);

  const ticker = window.setInterval(() => {
    const elapsed = performance.now() - started;
    callbacks.onTick(elapsed);
    if (elapsed >= callbacks.maxSeconds * 1000) stop("limit");
  }, 200);

  function cleanup() {
    window.clearInterval(ticker);
    meter.stop();
    for (const track of stream.getTracks()) track.stop();
    document.removeEventListener("visibilitychange", onVisibility);
  }

  function stop(why: StopReason) {
    if (finished) return;
    reason = why;
    if (recorder.state !== "inactive") recorder.stop();
  }

  function onVisibility() {
    if (document.visibilityState === "hidden") stop("interrupted");
  }

  recorder.ondataavailable = (event) => {
    if (event.data.size > 0) chunks.push(event.data);
  };
  recorder.onstop = () => {
    if (finished) return;
    finished = true;
    cleanup();
    const durationMs = Math.round(performance.now() - started);
    if (reason === "cancelled" || chunks.length === 0) {
      chunks.length = 0;
      callbacks.onStop(null, reason);
      return;
    }
    const blob = new Blob(chunks, { type: recorder.mimeType || mime });
    chunks.length = 0;
    callbacks.onStop({ blob, mime: blob.type || mime, durationMs }, reason);
  };
  for (const track of stream.getAudioTracks()) {
    track.addEventListener("ended", () => stop("interrupted"));
  }
  document.addEventListener("visibilitychange", onVisibility);
  recorder.start(1000);

  return { stop: () => stop("released"), cancel: () => stop("cancelled") };
}
