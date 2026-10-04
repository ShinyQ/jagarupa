"use client";

import { useEffect, useRef, useState } from "react";

export type UseCountUpOptions = {
  /** Animation length in ms. Defaults to 600. */
  duration?: number;
  /** Start value of the first run. Defaults to 0. */
  from?: number;
  /** Decimal places kept while counting. Defaults to 0. */
  decimals?: number;
};

function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/**
 * Counts a number up to `target` with requestAnimationFrame (ease-out cubic).
 *
 * SSR safe: the server render and the first client render return `target`,
 * so the markup never shows a wrong number without JS; the count runs after
 * mount. Reduced motion returns `target` immediately. When `target` changes
 * later, it counts from the value currently shown.
 *
 *   const shown = useCountUp(credits);
 *   <dd className="metric">{format(shown)}</dd>
 */
export function useCountUp(
  target: number,
  { duration = 600, from = 0, decimals = 0 }: UseCountUpOptions = {},
): number {
  const [value, setValue] = useState(target);
  const shownRef = useRef<number | null>(null);

  useEffect(() => {
    const start = shownRef.current ?? from;
    if (
      !Number.isFinite(target) ||
      prefersReducedMotion() ||
      duration <= 0 ||
      start === target
    ) {
      shownRef.current = target;
      setValue(target);
      return;
    }
    const factor = 10 ** decimals;
    let frame = 0;
    let startedAt: number | null = null;
    const tick = (now: number) => {
      if (startedAt === null) startedAt = now;
      const t = Math.min(1, (now - startedAt) / duration);
      const eased = 1 - (1 - t) ** 3;
      const next =
        t >= 1
          ? target
          : Math.round((start + (target - start) * eased) * factor) / factor;
      shownRef.current = next;
      setValue(next);
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target, duration, from, decimals]);

  return value;
}
