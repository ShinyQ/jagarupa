import Link from "next/link";

import { Compass, Home, MessageSquare } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { Button } from "@/components/ui/button";

export default function AuthenticatedNotFound() {
  return (
    <PageContainer size="md" className="py-6">
      <div className="flex min-h-[60vh] flex-col items-center justify-center px-4 text-center">
        <Compass
          className="size-12 text-brand-foreground"
          strokeWidth={1.25}
          aria-hidden
        />
        <p className="mt-4 font-mono text-caption text-neutral-fg3 tabular-nums">
          Error 404
        </p>
        <h1 className="mt-1 text-title2 font-semibold text-neutral-fg1">
          This page doesn&apos;t exist
        </h1>
        <p className="mt-2 max-w-md text-body text-neutral-fg2">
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
            <Link href="/chat">
              <MessageSquare aria-hidden />
              Open Chat
            </Link>
          </Button>
        </div>
      </div>
    </PageContainer>
  );
}
