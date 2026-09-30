"use client";

import { RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";

export function OfflineRetry({ label }: { label: string }) {
  return (
    <Button
      type="button"
      variant="primary"
      size="lg"
      className="mt-6 min-h-11 w-full"
      onClick={() => window.location.reload()}
    >
      <RotateCcw aria-hidden />
      {label}
    </Button>
  );
}
