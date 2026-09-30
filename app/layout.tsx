import type { Metadata, Viewport } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { Geist_Mono } from "next/font/google";
import { cookies } from "next/headers";

import { APP_CONFIG } from "@/lib/config/constants";

import "./globals.css";

// UI text uses the Fluent system stack (Segoe UI Variable first), so only the
// mono fallback is loaded.
const geistMono = Geist_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
  display: "swap",
});

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("common");
  return {
    title: { default: APP_CONFIG.name, template: `%s | ${APP_CONFIG.name}` },
    description: t("appDescription"),
    applicationName: APP_CONFIG.name,
    icons: {
      icon: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
      apple: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    },
  };
}

export const viewport: Viewport = {
  themeColor: APP_CONFIG.themeColor,
  width: "device-width",
  initialScale: 1,
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // Theme comes from the `theme` cookie so the first HTML has the right class.
  const theme = (await cookies()).get("theme")?.value;
  const locale = await getLocale();

  return (
    <html
      lang={locale}
      data-brand="company"
      className={theme === "dark" ? "dark" : undefined}
      suppressHydrationWarning
    >
      <body
        className={`${geistMono.variable} min-h-screen font-sans antialiased`}
        suppressHydrationWarning
      >
        {/* No global Toaster or TooltipProvider: the seller surface does not use
            them and they would cost first-load JS (FR-032). */}
        <NextIntlClientProvider>{children}</NextIntlClientProvider>
      </body>
    </html>
  );
}
