"use client";

import { useEffect } from "react";

/** Registers `public/sw.js` (offline page only, no data caching; research R14). */
export function ServiceWorkerRegister() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    if (process.env.NODE_ENV !== "production") return;
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      // Installability is progressive enhancement; ignore failures.
    });
  }, []);
  return null;
}
