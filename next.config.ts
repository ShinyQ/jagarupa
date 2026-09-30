import type { NextConfig } from "next";

import createNextIntlPlugin from "next-intl/plugin";

// next-intl without i18n routing: locale comes from the `jr_locale` cookie.
const withNextIntl = createNextIntlPlugin("./lib/i18n/request.ts");

const nextConfig: NextConfig = {
  // Emit a self-contained server bundle (.next/standalone) for the container
  // image (Dockerfile.web) that runs on Azure Container Apps as `node server.js`.
  output: "standalone",
  // Loaded at runtime from node_modules (instrumentation.ts), not bundled.
  serverExternalPackages: ["@azure/monitor-opentelemetry"],
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          { key: "X-DNS-Prefetch-Control", value: "on" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains; preload",
          },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
          // Starter CSP; tighten per deployment requirements. Library images load
          // through short-lived per-blob read links (003 FR-038).
          {
            key: "Content-Security-Policy",
            value:
              "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://*.blob.core.windows.net; font-src 'self' data: https://fonts.gstatic.com; connect-src 'self' https://login.microsoftonline.com; worker-src 'self'; manifest-src 'self';",
          },
        ],
      },
    ];
  },
};

export default withNextIntl(nextConfig);
