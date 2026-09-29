"use client";

import Link from "next/link";

import { AlertTriangle, Home, RotateCcw } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { Button } from "@/components/ui/button";

export default function AuthenticatedError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <PageContainer size="md" className="py-6">
      <div
        role="alert"
        className="flex min-h-[60vh] flex-col items-center justify-center px-4 text-center"
      >
        <AlertTriangle
          className="size-12 text-status-danger-fg"
          strokeWidth={1.25}
          aria-hidden
        />
        <h1 className="mt-4 text-title2 font-semibold text-neutral-fg1">
          This page encountered an error
        </h1>
        <p className="mt-2 max-w-md text-body break-words text-neutral-fg2">
          {process.env.NODE_ENV === "development"
            ? error.message
            : "Something unexpected happened. You can try again or return to the dashboard."}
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
            <Link href="/home">
              <Home aria-hidden />
              Go to Dashboard
            </Link>
          </Button>
        </div>
      </div>
    </PageContainer>
  );
}
