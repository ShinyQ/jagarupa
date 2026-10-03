"use client";

import { useEffect, useState } from "react";

import { BrandMark } from "@/components/seller/brand-mark";
import { APP_CONFIG } from "@/lib/config/constants";

type Copy = {
  title: string;
  body: string;
  bodyId: string;
  reference: string;
  retry: string;
  home: string;
};

/**
 * The message files are loaded on demand: importing them statically put both
 * full catalogs in every seller route's first-load JS (FR-032 budget).
 */
function useGlobalErrorCopy(): Copy | null {
  const [copy, setCopy] = useState<Copy | null>(null);
  useEffect(() => {
    let alive = true;
    Promise.all([import("@/messages/id.json"), import("@/messages/en.json")])
      .then(([idModule, enModule]) => {
        if (!alive) return;
        const id = idModule.default;
        const en = enModule.default;
        setCopy({
          title: en.common.error.title,
          body: en.common.error.body,
          bodyId: id.common.error.body,
          reference: en.common.error.reference,
          retry: en.common.retry,
          home: en.common.error.home,
        });
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);
  return copy;
}

/**
 * Last-resort boundary that replaces the root layout, so it must render its
 * own html/body and cannot rely on providers, next/font variables or the
 * global stylesheet. Styling is inlined (JagaRupa Terakota v2 values, system
 * font stack) and follows the OS color scheme. Copy is shown in Bahasa
 * Indonesia and English because the locale is unknown here.
 */
const css = `
  :root { color-scheme: light dark; }
  .ge-body {
    margin: 0; min-height: 100dvh; display: flex; flex-direction: column; box-sizing: border-box;
    font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
    font-size: 15px; line-height: 22px; background: #f7f3ef; color: #1f1a17;
    -webkit-font-smoothing: antialiased;
  }
  .ge-top { display: flex; align-items: center; min-height: 56px; padding: 8px 24px; box-sizing: border-box; }
  .ge-lockup { display: inline-flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 800; letter-spacing: -0.01em; }
  .ge-lockup svg { width: 32px; height: 32px; flex-shrink: 0; }
  .ge-main {
    flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 24px 16px 64px; box-sizing: border-box; text-align: center;
  }
  .ge-panel { width: 100%; max-width: 448px; display: flex; flex-direction: column; align-items: center; }
  .ge-tile {
    width: 56px; height: 56px; border-radius: 16px; display: flex; align-items: center; justify-content: center;
    background: #fcebed; color: #9c1c27;
  }
  .ge-title { margin: 20px 0 0; font-size: 24px; line-height: 28px; font-weight: 700; letter-spacing: -0.015em; text-wrap: balance; }
  .ge-desc { margin: 8px auto 0; max-width: 360px; color: #3d3430; overflow-wrap: anywhere; }
  .ge-ref { margin: 8px 0 0; font: 12px/16px ui-monospace, "Cascadia Code", Consolas, monospace; color: #6e625a; word-break: break-all; }
  .ge-actions { margin-top: 32px; display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; width: 100%; }
  .ge-btn {
    display: inline-flex; align-items: center; justify-content: center; box-sizing: border-box;
    height: 48px; min-width: 120px; padding: 0 20px; border-radius: 12px; border: 1px solid transparent;
    font: inherit; font-size: 16px; font-weight: 600; cursor: pointer; text-decoration: none;
    transition: background-color 150ms cubic-bezier(0.2, 0, 0, 1);
  }
  .ge-btn:focus-visible { outline: 2px solid #c8502d; outline-offset: 2px; }
  .ge-primary { color: #ffffff; background: #c8502d; }
  .ge-primary:hover { background: #b5451f; }
  .ge-primary:active { background: #9a3a1a; }
  .ge-outline { color: #1f1a17; background: #f4eee8; }
  .ge-outline:hover { background: #efe7df; }
  .ge-outline:active { background: #e9dfd6; }
  @media (max-width: 480px) {
    .ge-top { padding: 8px 16px; }
    .ge-btn { width: 100%; }
  }
  @media (prefers-reduced-motion: reduce) {
    .ge-btn { transition: none; }
  }
  @media (prefers-color-scheme: dark) {
    .ge-body { background: #171311; color: #f3ebe4; }
    .ge-tile { background: #3a1216; color: #f07a84; }
    .ge-desc { color: #d9cec6; }
    .ge-ref { color: #a89a90; }
    .ge-btn:focus-visible { outline-color: #e57a55; }
    .ge-primary { background: #e57a55; color: #1f1a17; }
    .ge-primary:hover { background: #ec9373; }
    .ge-primary:active { background: #efb9a3; }
    .ge-outline { background: #2b2420; color: #f3ebe4; }
    .ge-outline:hover { background: #3a322d; }
    .ge-outline:active { background: #463d37; }
  }
`;

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const copy = useGlobalErrorCopy();
  return (
    <html lang="en">
      <head>
        <title>{copy?.title ?? APP_CONFIG.name}</title>
        <style dangerouslySetInnerHTML={{ __html: css }} />
      </head>
      <body className="ge-body">
        <header className="ge-top">
          <span className="ge-lockup">
            <BrandMark />
            {APP_CONFIG.name}
          </span>
        </header>
        <main className="ge-main">
          <div className="ge-panel" role="alert">
            <div className="ge-tile" aria-hidden>
              <svg
                width="28"
                height="28"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.75"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3" />
                <path d="M12 9v4" />
                <path d="M12 17h.01" />
              </svg>
            </div>
            <h1 className="ge-title">{copy?.title}</h1>
            <p className="ge-desc">{copy?.body}</p>
            <p className="ge-desc" lang="id">
              {copy?.bodyId}
            </p>
            {error.digest && copy ? (
              <p className="ge-ref">
                {copy.reference.replace("{id}", error.digest)}
              </p>
            ) : null}
            <div className="ge-actions">
              <button
                type="button"
                onClick={reset}
                className="ge-btn ge-primary"
              >
                {copy?.retry}
              </button>
              {/* Plain anchor: the router may be unavailable at this level. */}
              <a href="/app" className="ge-btn ge-outline">
                {copy?.home ?? APP_CONFIG.name}
              </a>
            </div>
          </div>
        </main>
      </body>
    </html>
  );
}
