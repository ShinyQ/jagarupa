"use client";

import { useEffect, useState } from "react";

import { APP_CONFIG } from "@/lib/config/constants";

type Copy = {
  title: string;
  body: string;
  bodyEn: string;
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
          title: id.common.error.title,
          body: id.common.error.body,
          bodyEn: en.common.error.body,
          reference: id.common.error.reference,
          retry: id.common.retry,
          home: id.common.error.home,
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
 * own html/body and cannot rely on providers, fonts or the global stylesheet.
 * Styling is inlined and follows the OS color scheme. Copy is shown in
 * Bahasa Indonesia and English because the locale is unknown here.
 */
const css = `
  :root { color-scheme: light dark; }
  .ge-body {
    margin: 0; min-height: 100dvh; display: flex; flex-direction: column;
    align-items: center; justify-content: center; padding: 24px; box-sizing: border-box;
    font-family: "Segoe UI Variable", "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", sans-serif;
    background: #f0f0f0; color: #242424;
  }
  .ge-card {
    width: 100%; max-width: 440px; box-sizing: border-box; text-align: center;
    padding: 44px; border-radius: 4px; background: #ffffff;
    border: 1px solid #d1d1d1;
  }
  .ge-icon { width: 48px; height: 48px; margin: 0 auto; color: #c50f1f; }
  .ge-title { margin: 16px 0 0; font-size: 24px; line-height: 32px; font-weight: 600; }
  .ge-desc { margin: 8px auto 0; max-width: 340px; font-size: 14px; line-height: 20px; color: #424242; overflow-wrap: anywhere; }
  .ge-ref { margin: 8px 0 0; font: 12px/16px "Cascadia Code", Consolas, ui-monospace, monospace; color: #616161; word-break: break-all; }
  .ge-actions { margin-top: 24px; display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
  .ge-btn {
    display: inline-flex; align-items: center; justify-content: center; box-sizing: border-box;
    height: 44px; min-width: 96px; padding: 0 12px; border-radius: 4px; font: inherit;
    font-size: 14px; font-weight: 600; cursor: pointer; text-decoration: none;
    transition: background-color 100ms cubic-bezier(0.33, 0, 0.67, 1), border-color 100ms cubic-bezier(0.33, 0, 0.67, 1);
  }
  .ge-btn:focus-visible { outline: 2px solid #000000; outline-offset: 1px; }
  .ge-primary { border: 1px solid transparent; color: #ffffff; background: #037ec5; }
  .ge-primary:hover { background: #0570ae; }
  .ge-primary:active { background: #05629a; }
  .ge-outline { border: 1px solid #d1d1d1; color: #242424; background: #ffffff; }
  .ge-outline:hover { background: #f5f5f5; border-color: #c7c7c7; }
  .ge-brand { margin-top: 32px; font-size: 12px; line-height: 16px; color: #616161; }
  @media (max-width: 480px) {
    .ge-body { background: #ffffff; }
    .ge-card { border: 0; padding: 32px 8px; }
  }
  @media (prefers-color-scheme: dark) {
    .ge-body { background: #1f1f1f; color: #ffffff; }
    .ge-card { background: #292929; border-color: #4a4f57; }
    .ge-icon { color: #dc626d; }
    .ge-desc { color: #d6d6d6; }
    .ge-ref, .ge-brand { color: #adadad; }
    .ge-btn:focus-visible { outline-color: #ffffff; }
    .ge-primary { background: #3399d6; color: #000000; }
    .ge-primary:hover { background: #4da6db; }
    .ge-primary:active { background: #2b8cc7; }
    .ge-outline { background: #292929; color: #ffffff; border-color: #666666; }
    .ge-outline:hover { background: #3d3d3d; border-color: #757575; }
  }
  @media (max-width: 480px) and (prefers-color-scheme: dark) {
    .ge-body { background: #292929; }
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
    <html lang="id">
      <head>
        <title>{copy?.title ?? APP_CONFIG.name}</title>
        <style dangerouslySetInnerHTML={{ __html: css }} />
      </head>
      <body className="ge-body">
        <main className="ge-card" role="alert">
          <div className="ge-icon" aria-hidden>
            <svg
              width="48"
              height="48"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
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
          <p className="ge-desc" lang="en">
            {copy?.bodyEn}
          </p>
          {error.digest && copy ? (
            <p className="ge-ref">{copy.reference.replace("{id}", error.digest)}</p>
          ) : null}
          <div className="ge-actions">
            <button type="button" onClick={reset} className="ge-btn ge-primary">
              {copy?.retry}
            </button>
            {/* Plain anchor: the router may be unavailable at this level. */}
            <a href="/app" className="ge-btn ge-outline">
              {copy?.home ?? APP_CONFIG.name}
            </a>
          </div>
        </main>
        <div className="ge-brand">{APP_CONFIG.name}</div>
      </body>
    </html>
  );
}
