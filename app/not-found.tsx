import Image from "next/image";
import Link from "next/link";

import { Compass, Home, LogIn } from "lucide-react";

import { Button } from "@/components/ui/button";
import { APP_CONFIG } from "@/lib/config/constants";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-canvas px-4 py-10 text-neutral-fg1">
      <div className="relative flex w-full max-w-[440px] flex-col items-center overflow-hidden rounded-lg border border-neutral-stroke2 bg-neutral-bg1 px-6 py-11 text-center motion-safe:animate-fade-in sm:px-11">
        <span aria-hidden className="absolute inset-x-0 top-0 h-1 bg-primary" />
        <Compass
          className="size-12 text-brand-foreground"
          strokeWidth={1.25}
          aria-hidden
        />
        <p className="mt-4 font-mono text-caption text-neutral-fg3 tabular-nums">
          Error 404
        </p>
        <h1 className="mt-1 text-title2 font-semibold">
          This page doesn&apos;t exist
        </h1>
        <p className="mt-2 max-w-sm text-body text-neutral-fg2">
          The page you&apos;re looking for might have been moved, deleted, or
          never existed in the first place.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          <Button asChild variant="primary">
            <Link href="/home">
              <Home aria-hidden />
              Go to Dashboard
            </Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/login">
              <LogIn aria-hidden />
              Sign In
            </Link>
          </Button>
        </div>
      </div>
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
    </main>
  );
}
