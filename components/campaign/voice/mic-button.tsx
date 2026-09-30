"use client";

import { useRef } from "react";

import { useTranslations } from "next-intl";

import { Mic, Square } from "lucide-react";

import { cn } from "@/lib/utils";

const HOLD_MS = 400;

/**
 * 64 px hold-to-talk button (015 FR-002, FR-050). Press and hold records and
 * release sends; a short tap toggles instead (tap to start, tap to stop), so
 * keyboard and screen reader users get the same control.
 */
export function MicButton({
  recording,
  busy,
  disabled,
  onStart,
  onStop,
}: {
  recording: boolean;
  busy: boolean;
  disabled?: boolean;
  onStart: () => void;
  onStop: () => void;
}) {
  const t = useTranslations("voice.mic");
  const pressedAt = useRef<number | null>(null);
  const startedByPress = useRef(false);

  function onPointerDown(event: React.PointerEvent<HTMLButtonElement>) {
    if (disabled || busy || event.button !== 0) return;
    pressedAt.current = event.timeStamp;
    if (!recording) {
      startedByPress.current = true;
      onStart();
    } else {
      startedByPress.current = false;
      onStop();
    }
  }

  function onPointerUp(event: React.PointerEvent<HTMLButtonElement>) {
    const at = pressedAt.current;
    pressedAt.current = null;
    if (at === null || !startedByPress.current) return;
    startedByPress.current = false;
    if (event.timeStamp - at >= HOLD_MS) onStop();
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLButtonElement>) {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    if (disabled || busy) return;
    if (recording) onStop();
    else onStart();
  }

  return (
    <button
      type="button"
      aria-pressed={recording}
      aria-label={recording ? t("stopLabel") : t("startLabel")}
      disabled={disabled || busy}
      onPointerDown={onPointerDown}
      onPointerUp={onPointerUp}
      onPointerCancel={() => (pressedAt.current = null)}
      onContextMenu={(e) => e.preventDefault()}
      onKeyDown={onKeyDown}
      className={cn(
        "inline-flex size-16 shrink-0 touch-none select-none items-center justify-center rounded-full border focus-ring transition-colors duration-100",
        recording
          ? "border-status-danger-border bg-status-danger-bg text-status-danger-fg"
          : "border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed",
        (disabled || busy) && "cursor-not-allowed border-neutral-stroke2 bg-neutral-bg3 text-neutral-fg3",
      )}
    >
      {recording ? <Square className="size-6" aria-hidden /> : <Mic className="size-7" aria-hidden />}
    </button>
  );
}
