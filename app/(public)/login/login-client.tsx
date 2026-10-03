"use client";

import type * as React from "react";
import { useFormStatus } from "react-dom";

import { LoaderCircle, LogIn, PlayCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PasswordInput } from "@/components/ui/password-input";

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
    <Button asChild variant="outline" size="lg" className="w-full">
      <a href="/api/v1/auth/entra/start">
        <MicrosoftLogo />
        {label}
      </a>
    </Button>
  );
}

type SubmitVariant = "primary" | "outline" | "subtle";

function SubmitButton({
  label,
  pendingLabel,
  icon,
  variant,
}: {
  label: string;
  pendingLabel: string;
  icon: React.ReactNode;
  variant: SubmitVariant;
}) {
  const { pending } = useFormStatus();
  return (
    <Button
      type="submit"
      variant={variant}
      size="lg"
      disabled={pending}
      className="w-full"
    >
      {pending ? (
        <LoaderCircle aria-hidden className="motion-safe:animate-spin" />
      ) : (
        icon
      )}
      {pending ? pendingLabel : label}
    </Button>
  );
}

export type PasswordSignInLabels = {
  title: string;
  email: string;
  password: string;
  submit: string;
  pending: string;
  hint: string;
};

/**
 * Seeded email + password sign-in (001 FR-005a). Plain form POST so it works
 * before hydration; the route answers 303 to `/app` or `/login?error=...`.
 */
export function PasswordSignInForm({
  labels,
}: {
  labels: PasswordSignInLabels;
}) {
  return (
    <form
      method="post"
      action="/api/v1/auth/password"
      className="flex flex-col gap-4"
      aria-label={labels.title}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="login-email">{labels.email}</Label>
        <Input
          id="login-email"
          name="email"
          type="email"
          autoComplete="username"
          inputMode="email"
          required
          maxLength={320}
          className="h-11"
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="login-password">{labels.password}</Label>
        <PasswordInput
          id="login-password"
          name="password"
          autoComplete="current-password"
          required
          maxLength={256}
          className="h-11"
        />
      </div>
      <SubmitButton
        label={labels.submit}
        pendingLabel={labels.pending}
        icon={<LogIn aria-hidden />}
        variant="primary"
      />
      <p className="text-caption text-neutral-fg2">{labels.hint}</p>
    </form>
  );
}

/** Plain form POST so demo sign-in works before hydration; the route answers 303. */
export function DemoSignInButton({
  label,
  pendingLabel,
  variant = "primary",
}: {
  label: string;
  pendingLabel: string;
  /** Subtle when another sign-in option already carries the primary action. */
  variant?: SubmitVariant;
}) {
  return (
    <form method="post" action="/api/v1/auth/demo">
      <SubmitButton
        label={label}
        pendingLabel={pendingLabel}
        icon={<PlayCircle aria-hidden />}
        variant={variant}
      />
    </form>
  );
}
