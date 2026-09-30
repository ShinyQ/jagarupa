"use client";

import { useFormStatus } from "react-dom";

import { LoaderCircle, PlayCircle } from "lucide-react";

import { Button } from "@/components/ui/button";

function MicrosoftLogo() {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="18"
      height="18"
      viewBox="0 0 21 21"
      aria-hidden
    >
      <rect x="1" y="1" width="9" height="9" fill="#f25022" />
      <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
      <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
      <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
    </svg>
  );
}

/** Full navigation to the Entra ID start route (it redirects to Microsoft). */
export function MicrosoftSignInLink({ label }: { label: string }) {
  return (
    <Button asChild variant="outline" size="lg" className="min-h-11 w-full">
      <a href="/api/v1/auth/entra/start">
        <MicrosoftLogo />
        {label}
      </a>
    </Button>
  );
}

function DemoSubmit({
  label,
  pendingLabel,
}: {
  label: string;
  pendingLabel: string;
}) {
  const { pending } = useFormStatus();
  return (
    <Button
      type="submit"
      variant="primary"
      size="lg"
      disabled={pending}
      className="min-h-11 w-full"
    >
      {pending ? (
        <LoaderCircle aria-hidden className="motion-safe:animate-spin" />
      ) : (
        <PlayCircle aria-hidden />
      )}
      {pending ? pendingLabel : label}
    </Button>
  );
}

/** Plain form POST so demo sign-in works before hydration; the route answers 303. */
export function DemoSignInButton({
  label,
  pendingLabel,
}: {
  label: string;
  pendingLabel: string;
}) {
  return (
    <form method="post" action="/api/v1/auth/demo">
      <DemoSubmit label={label} pendingLabel={pendingLabel} />
    </form>
  );
}
