import type { Metadata } from "next";
import { Geist_Mono } from "next/font/google";
import { cookies } from "next/headers";

import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { APP_CONFIG } from "@/lib/config/constants";

import "./globals.css";

// UI text uses the Fluent system stack (Segoe UI Variable first), so only the
// mono fallback is loaded. Not --font-mono: that name is a Tailwind theme
// token, and having next/font define it too makes the @theme entry in
// globals.css self-referential.
const geistMono = Geist_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: APP_CONFIG.name,
  description: APP_CONFIG.description,
  icons: {
    icon: [{ url: "/images/mii.png", sizes: "any", type: "image/png" }],
    apple: [{ url: "/images/mii.png", sizes: "any", type: "image/png" }],
    other: [{ rel: "manifest", url: "/site.webmanifest" }],
  },
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // Resolve the theme on the server from the `theme` cookie so the correct
  // class is present in the initial HTML, with no flash, and no inline script.
  // Defaults to light unless the user has explicitly chosen dark.
  const theme = (await cookies()).get("theme")?.value;

  return (
    <html
      lang="en"
      data-brand="company"
      className={theme === "dark" ? "dark" : undefined}
      suppressHydrationWarning
    >
      <body
        className={`${geistMono.variable} min-h-screen font-sans antialiased`}
        suppressHydrationWarning
      >
        <TooltipProvider delayDuration={0}>{children}</TooltipProvider>
        <Toaster />
      </body>
    </html>
  );
}
