"use client";

import { useEffect, useState } from "react";

import { BrandMark } from "@/components/seller/brand-mark";
import { APP_CONFIG } from "@/lib/config/constants";

type Copy = {
  panel: string;
  tag: string;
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
          panel: en.common.error.panel,
          tag: en.common.exampleTag,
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
 * font stack, the login split grammar) and follows the OS color scheme. Copy is shown in Bahasa
 * Indonesia and English because the locale is unknown here.
 */
const css = `
  :root { color-scheme: light dark; }
  .ge-body {
    margin: 0; min-height: 100dvh; display: flex; flex-direction: column; box-sizing: border-box;
    font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
    font-size: 15px; line-height: 22px; background: #ffffff; color: #1f1a17;
  }
  .ge-panel {
    display: flex; flex-direction: column; gap: 20px; box-sizing: border-box;
    padding: 20px 20px 24px; background: #c8502d; color: #ffffff;
  }
  .ge-lockup { display: inline-flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 800; letter-spacing: -0.01em; }
  .ge-lockup svg { width: 32px; height: 32px; flex-shrink: 0; border-radius: 9px; outline: 1px solid rgba(255, 255, 255, 0.24); }
  .ge-row { display: flex; align-items: center; gap: 20px; }
  .ge-msg { flex: 1; min-width: 0; margin: 0; font-size: 24px; line-height: 28px; font-weight: 800; letter-spacing: -0.015em; overflow-wrap: anywhere; }
  .ge-tile { position: relative; flex-shrink: 0; width: 96px; aspect-ratio: 4 / 5; border-radius: 8px; overflow: hidden; background: #9a3a1a; }
  .ge-tile img { display: block; width: 100%; height: 100%; object-fit: cover; }
  .ge-tag {
    position: absolute; top: 6px; left: 6px; padding: 2px 8px; border-radius: 999px;
    background: #1f1a17; color: #ffffff; font-size: 12px; line-height: 16px; font-weight: 600;
  }
  .ge-main { flex: 1; display: flex; justify-content: center; padding: 32px 20px 40px; box-sizing: border-box; }
  .ge-content { width: 100%; max-width: 384px; }
  .ge-title { margin: 0; font-size: 24px; line-height: 28px; font-weight: 700; letter-spacing: -0.015em; text-wrap: balance; }
  .ge-desc { margin: 8px 0 0; color: #3d3430; overflow-wrap: anywhere; }
  .ge-ref { margin: 8px 0 0; font: 12px/16px ui-monospace, "Cascadia Code", Consolas, monospace; color: #6e625a; word-break: break-all; }
  .ge-actions { margin-top: 32px; display: flex; flex-direction: column; gap: 8px; }
  .ge-btn {
    display: inline-flex; align-items: center; justify-content: center; box-sizing: border-box;
    height: 48px; width: 100%; padding: 0 20px; border-radius: 12px; border: 1px solid transparent;
    font: inherit; font-size: 16px; font-weight: 600; cursor: pointer; text-decoration: none;
  }
  .ge-btn:focus-visible { outline: 2px solid #c8502d; outline-offset: 2px; }
  .ge-primary { color: #ffffff; background: #c8502d; }
  .ge-primary:hover { background: #b5451f; }
  .ge-outline { color: #1f1a17; background: #f4eee8; }
  .ge-outline:hover { background: #efe7df; }
  @media (min-width: 768px) {
    .ge-body { flex-direction: row; }
    .ge-panel { width: 55%; flex-shrink: 0; gap: 40px; padding: 40px 48px; }
    .ge-row { flex: 1; flex-direction: column; align-items: flex-start; justify-content: center; gap: 32px; }
    .ge-msg { flex: none; font-size: 32px; line-height: 36px; }
    .ge-tile { width: 240px; }
    .ge-tag { top: 10px; left: 10px; }
    .ge-main { align-items: center; padding: 56px 32px; }
  }
  @media (prefers-color-scheme: dark) {
    .ge-body { background: #211b18; color: #f3ebe4; }
    .ge-desc { color: #d9cec6; }
    .ge-ref { color: #a89a90; }
    .ge-btn:focus-visible { outline-color: #e57a55; }
    .ge-primary { background: #e57a55; color: #1f1a17; }
    .ge-primary:hover { background: #ec9373; }
    .ge-outline { background: #2b2420; color: #f3ebe4; }
    .ge-outline:hover { background: #3a322d; }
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
        <section className="ge-panel">
          <span className="ge-lockup">
            <BrandMark />
            {APP_CONFIG.name}
          </span>
          <div className="ge-row">
            <p className="ge-msg">{copy?.panel}</p>
            <div className="ge-tile">
              {/* Plain img: next/image and the app CSS are unavailable here. */}
              <img src="/login/demo-1.webp" alt="" width={480} height={600} />
              {copy ? <span className="ge-tag">{copy.tag}</span> : null}
            </div>
          </div>
        </section>
        <main className="ge-main">
          <div className="ge-content" role="alert">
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
