"use client";

import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

import { SEVERITY_ICON, SEVERITY_STYLE, useGuardianText } from "./finding-note";
import type { DisplayFinding } from "./guardian-model";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

type Box = { left: number; top: number; width: number; height: number };

function clamp(value: number): number {
  return Math.min(1, Math.max(0, value));
}

/** Rendered image content box inside an `object-contain` image (letterbox aware). */
function contentBox(img: HTMLImageElement): Box | null {
  const width = img.clientWidth;
  const height = img.clientHeight;
  const naturalW = img.naturalWidth;
  const naturalH = img.naturalHeight;
  if (!width || !height || !naturalW || !naturalH) return null;
  const scale = Math.min(width / naturalW, height / naturalH);
  const w = naturalW * scale;
  const h = naturalH * scale;
  return {
    left: img.offsetLeft + (width - w) / 2,
    top: img.offsetTop + (height - h) / 2,
    width: w,
    height: h,
  };
}

/** Tracks the rendered image box of the sibling `<img>` across resizes and orientation changes. */
function useImageBox() {
  const ref = useRef<HTMLDivElement | null>(null);
  const [box, setBox] = useState<Box | null>(null);
  useEffect(() => {
    const host = ref.current?.parentElement;
    const img = host?.querySelector("img");
    if (!host || !img) return;
    const update = () => setBox(contentBox(img));
    update();
    img.addEventListener("load", update);
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    observer?.observe(img);
    window.addEventListener("resize", update);
    return () => {
      img.removeEventListener("load", update);
      observer?.disconnect();
      window.removeEventListener("resize", update);
    };
  }, []);
  return { ref, box };
}

/**
 * Red-pen marks (FR-053, US5 scenario 1): one numbered 1px outline per
 * finding region (normalized `[x, y, w, h]`), positioned on the rendered image
 * content (not the letterbox) so it stays aligned at any viewport size. Each
 * mark is a button named with its number, severity and note; tapping it
 * highlights the matching note. Severity reads from the icon and the name,
 * not the color alone. Solid lines only (pure flat): no glow, no fill.
 */
export function RedPenOverlay({
  items,
  active,
  onSelect,
  hidden,
  label,
}: {
  items: DisplayFinding[];
  active: number | null;
  onSelect: (n: number) => void;
  /** Hide dismissible marks; BLOCKER marks always stay (FR-057). */
  hidden?: boolean;
  label: string;
}) {
  const { t, note, severity } = useGuardianText();
  const { ref, box } = useImageBox();
  const marks = items.filter(
    (item) => item.region !== null && (!hidden || item.finding.severity === "BLOCKER"),
  );

  return (
    <div ref={ref} className="pointer-events-none absolute inset-0">
      {box && marks.length > 0 ? (
        <ul
          aria-label={label}
          className="absolute"
          style={{ left: box.left, top: box.top, width: box.width, height: box.height }}
        >
          {marks.map((item) => {
            const [x, y, w, h] = item.region!;
            const left = clamp(x);
            const top = clamp(y);
            const on = active === item.n;
            const style = SEVERITY_STYLE[item.finding.severity];
            const Icon = SEVERITY_ICON[item.finding.severity];
            return (
              <li
                key={item.n}
                className="absolute"
                style={{
                  left: `${left * 100}%`,
                  top: `${top * 100}%`,
                  width: `${Math.min(clamp(w), 1 - left) * 100}%`,
                  height: `${Math.min(clamp(h), 1 - top) * 100}%`,
                  zIndex: on ? 2 : 1,
                }}
              >
                <button
                  type="button"
                  aria-pressed={on}
                  aria-label={t("guardian.report.overlayLabel", {
                    n: item.n,
                    severity: severity(item.finding.severity),
                    note: note(item.finding),
                  })}
                  onClick={() => onSelect(item.n)}
                  className={cn(
                    "pointer-events-auto absolute inset-0 cursor-pointer rounded-sm outline-hidden focus-ring",
                    on ? "border-2" : "border",
                    style.border,
                  )}
                >
                  <span aria-hidden className="absolute inset-0 rounded-sm border border-white/70" />
                  <span
                    aria-hidden
                    className={cn(
                      "absolute -top-px -left-px flex h-5 min-w-5 items-center justify-center gap-0.5 rounded-sm px-1 font-mono text-caption font-semibold",
                      on ? "bg-espresso text-white" : style.tag,
                    )}
                  >
                    <Icon strokeWidth={ICON_STROKE_BOLD} className="size-3" />
                    {item.n}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}
