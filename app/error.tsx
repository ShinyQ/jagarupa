"use client";

import Image from "next/image";

import { AlertTriangle, Home, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { APP_CONFIG } from "@/lib/config/constants";

export default function RootError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-canvas px-4 py-10 text-neutral-fg1">
      <div
        role="alert"
        className="relative flex w-full max-w-[440px] flex-col items-center overflow-hidden rounded-lg border border-neutral-stroke2 bg-neutral-bg1 px-6 py-11 text-center motion-safe:animate-fade-in sm:px-11"
      >
        <span aria-hidden className="absolute inset-x-0 top-0 h-1 bg-primary" />
        <AlertTriangle
          className="size-12 text-status-danger-fg"
          strokeWidth={1.25}
          aria-hidden
        />
        <h1 className="mt-4 text-title2 font-semibold">
          An unexpected error occurred
        </h1>
        <p className="mt-2 max-w-sm text-body break-words text-neutral-fg2">
          {process.env.NODE_ENV === "development"
            ? error.message
            : "We encountered an issue processing your request. Please try again."}
        </p>
        {error.digest ? (
          <p className="mt-2 font-mono text-caption break-all text-neutral-fg3">
            Reference: {error.digest}
          </p>
        ) : null}
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          <Button variant="primary" onClick={reset}>
            <RotateCcw aria-hidden />
            Try Again
          </Button>
          <Button asChild variant="outline">
            <a href="/home">
              <Home aria-hidden />
              Go to Dashboard
            </a>
          </Button>
        </div>
      </div>
      <BrandFooter />
    </main>
  );
}

function BrandFooter() {
  return (
    <div className="mt-8 flex items-center gap-2 text-caption text-neutral-fg3">
      <span className="flex size-5 items-center justify-center rounded-sm bg-white p-0.5 ring-1 ring-neutral-stroke2">
        <Image
          src="/images/mii.png"
          alt=""
          width={20}
          height={20}
          className="size-full object-contain"
        />
      </span>
      {APP_CONFIG.name}
    </div>
  );
}
