"use client";

import { Suspense, useEffect, useState } from "react";

import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";

import {
  BarChart3,
  Eye,
  EyeOff,
  Loader2,
  type LucideIcon,
  MessagesSquare,
  PlayCircle,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";

import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { APP_CONFIG } from "@/lib/config/constants";
import { cn } from "@/lib/utils";

/*
  Microsoft sign-in look: an underline-only Fluent input (no box, 1px bottom
  stroke that becomes a 2px brand stroke on focus).
*/
const underlineInputClassName =
  "h-9 rounded-none border-0 border-b border-b-neutral-fg3 bg-transparent px-0 text-body shadow-none hover:border-b-neutral-fg2 focus:border-b-primary focus:border-b-2 disabled:bg-transparent";

function MicrosoftLogo() {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="16"
      height="16"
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

function LogoTile({ size = "md" }: { size?: "sm" | "md" }) {
  return (
    <span
      className={cn(
        "flex shrink-0 items-center justify-center rounded-md bg-white p-1",
        size === "md" ? "size-10" : "size-8",
      )}
    >
      <Image
        src="/images/mii.png"
        alt="Mitra Integrasi Informatika"
        width={32}
        height={32}
        className="size-full object-contain"
        priority
      />
    </span>
  );
}

const FEATURES: { icon: LucideIcon; label: string }[] = [
  {
    icon: MessagesSquare,
    label: "Multi-agent streaming chat with tool calling",
  },
  { icon: BarChart3, label: "Analytics, usage and cost insights" },
  { icon: ShieldCheck, label: "Secure Microsoft Entra ID access" },
];

/** Faint concentric rings (line art only, no gradients). */
function PanelPattern() {
  return (
    <svg
      aria-hidden
      className="pointer-events-none absolute -right-40 -bottom-40 size-[640px] text-login-panel-stroke"
      viewBox="0 0 640 640"
      fill="none"
    >
      {[80, 150, 220, 290].map((r) => (
        <circle
          key={r}
          cx="320"
          cy="320"
          r={r}
          stroke="currentColor"
          strokeWidth="1.5"
        />
      ))}
    </svg>
  );
}

/** Static KPI tile mock so the panel feels alive. Decorative only. */
function PreviewCard() {
  const bars = [38, 52, 44, 66, 58, 74, 88];
  return (
    <div
      aria-hidden
      className="w-64 rounded-lg border border-border bg-neutral-bg1 p-4 text-neutral-fg1"
    >
      <div className="flex items-center gap-2">
        <span className="flex size-7 items-center justify-center rounded-md bg-tone-brand-bg text-tone-brand-fg">
          <MessagesSquare className="size-4" strokeWidth={1.75} />
        </span>
        <span className="text-caption text-neutral-fg2">Conversations</span>
      </div>
      <div className="mt-3 flex items-end justify-between gap-3">
        <div>
          <div className="metric text-title3 font-semibold">1,284</div>
          <div className="mt-0.5 inline-flex items-center gap-1 text-caption text-status-success-fg">
            <TrendingUp className="size-3.5" strokeWidth={2} />
            +12.4%
          </div>
        </div>
        <div className="flex h-10 items-end gap-1">
          {bars.map((h, i) => (
            <span
              key={i}
              className="w-2 rounded-sm bg-tone-brand-accent"
              style={{ height: `${h}%`, opacity: 0.45 + i * 0.08 }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}

function BrandPanel() {
  return (
    <aside className="relative hidden overflow-hidden bg-login-panel-bg text-login-panel-fg lg:flex lg:flex-col lg:justify-between lg:p-12 xl:p-16">
      <PanelPattern />
      <div className="relative flex items-center gap-3">
        <LogoTile />
        <span className="text-subtitle font-semibold">{APP_CONFIG.name}</span>
      </div>

      <div className="relative max-w-xl">
        <h2 className="text-large-title font-semibold tracking-tight">
          Build and run enterprise AI agents
        </h2>
        <p className="mt-3 text-subtitle font-normal text-login-panel-muted">
          One secure workspace to chat with agents, test prompts and track
          usage, cost and reliability.
        </p>
        <ul className="mt-8 space-y-4">
          {FEATURES.map(({ icon: Icon, label }, i) => (
            <li
              key={label}
              className="flex items-center gap-3 motion-safe:animate-login-enter"
              style={{ animationDelay: `${120 + i * 80}ms` }}
            >
              <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-login-panel-badge">
                <Icon className="size-5" strokeWidth={1.75} aria-hidden />
              </span>
              <span className="text-body">{label}</span>
            </li>
          ))}
        </ul>
        <div className="mt-10 hidden xl:block">
          <PreviewCard />
        </div>
      </div>

      <div className="relative flex items-center justify-between text-caption text-login-panel-muted">
        <span>Powered by Microsoft Azure AI Foundry</span>
        <span className="metric">v{APP_CONFIG.version}</span>
      </div>
    </aside>
  );
}

function Divider({ label }: { label: string }) {
  return (
    <div className="my-5 flex items-center gap-3 text-caption text-neutral-fg3">
      <span className="h-px flex-1 bg-neutral-stroke2" />
      {label}
      <span className="h-px flex-1 bg-neutral-stroke2" />
    </div>
  );
}

type LoginClientProps = { demoEnabled: boolean; entraEnabled: boolean };

function LoginForm({ demoEnabled, entraEnabled }: LoginClientProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [demoPending, setDemoPending] = useState(false);

  const entraError = searchParams.get("error");

  useEffect(() => {
    if (!entraError) return;
    const messages: Record<string, string> = {
      invalid_state: "Login session expired. Please try again.",
      missing_code: "Microsoft login was cancelled.",
      token_exchange_failed: "Failed to complete Microsoft login.",
    };
    setError(messages[entraError] ?? "Microsoft login failed.");
  }, [entraError]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setPending(true);
    try {
      const res = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email || undefined }),
        credentials: "include",
      });
      if (!res.ok) throw new Error("Login failed");
      router.push("/home");
      router.refresh();
    } catch {
      setError("Could not sign in. Check your credentials.");
    } finally {
      setPending(false);
    }
  }

  async function onDemoLogin() {
    setError(null);
    setDemoPending(true);
    try {
      const res = await fetch("/api/v1/auth/demo", {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) throw new Error("Demo login failed");
      router.push("/home");
      router.refresh();
    } catch {
      setError("Could not start the demo session.");
    } finally {
      setDemoPending(false);
    }
  }

  const busy = pending || demoPending;
  const year = new Date().getFullYear();

  return (
    <div className="grid min-h-dvh bg-canvas font-sans text-neutral-fg1 lg:grid-cols-[55fr_45fr]">
      <BrandPanel />

      <div className="flex min-h-dvh flex-col">
        {/* Compact brand strip below lg. */}
        <header className="flex items-center gap-3 bg-login-panel-bg px-5 py-3 text-login-panel-fg lg:hidden">
          <LogoTile size="sm" />
          <span className="truncate text-subtitle font-semibold">
            {APP_CONFIG.name}
          </span>
        </header>

        <main className="flex flex-1 items-center justify-center px-5 py-10 sm:px-8">
          <section
            aria-labelledby="login-title"
            className="w-full max-w-[400px] motion-safe:animate-login-enter"
          >
            <h1
              id="login-title"
              className="text-title2 font-semibold text-neutral-fg1"
            >
              Sign in
            </h1>
            <p className="mt-1 text-body text-neutral-fg2">
              Use your organization account to continue
            </p>

            {error ? (
              <MessageBar intent="error" layout="multiline" className="mt-5">
                {error}
              </MessageBar>
            ) : null}

            {entraEnabled ? (
              <>
                <Button
                  asChild
                  variant="primary"
                  size="lg"
                  className="mt-6 w-full gap-3"
                >
                  <a href="/api/v1/auth/entra/start">
                    <span className="flex size-5 items-center justify-center rounded-xs bg-white p-0.5">
                      <MicrosoftLogo />
                    </span>
                    Sign in with Microsoft
                  </a>
                </Button>
                <Divider label="or sign in with email" />
              </>
            ) : null}

            <form
              onSubmit={onSubmit}
              className={cn("space-y-4", entraEnabled ? "" : "mt-6")}
            >
              <div className="space-y-1">
                <Label htmlFor="email" className="sr-only">
                  Email
                </Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="username"
                  placeholder="Email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={pending}
                  className={underlineInputClassName}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="password" className="sr-only">
                  Password
                </Label>
                <div className="relative">
                  <Input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    placeholder="Password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    disabled={pending}
                    className={cn(underlineInputClassName, "pr-9")}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    disabled={pending}
                    aria-label={
                      showPassword ? "Hide password" : "Show password"
                    }
                    className="absolute top-1/2 right-0 flex size-8 -translate-y-1/2 items-center justify-center rounded-sm text-neutral-fg3 focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover hover:text-neutral-fg1"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" strokeWidth={1.5} />
                    ) : (
                      <Eye className="h-4 w-4" strokeWidth={1.5} />
                    )}
                  </button>
                </div>
              </div>
              <Button
                type="submit"
                variant={entraEnabled ? "outline" : "primary"}
                size="lg"
                className="w-full"
                disabled={busy}
              >
                {pending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                    Signing in...
                  </>
                ) : (
                  "Sign in"
                )}
              </Button>
            </form>

            {demoEnabled ? (
              <>
                <Divider label="or" />
                <Button
                  type="button"
                  variant="outline"
                  size="lg"
                  onClick={onDemoLogin}
                  disabled={busy}
                  className="w-full gap-2"
                >
                  {demoPending ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                      Starting demo...
                    </>
                  ) : (
                    <>
                      <PlayCircle
                        className="text-brand-foreground"
                        strokeWidth={1.5}
                        aria-hidden
                      />
                      Continue with demo
                      <Badge appearance="tint" color="informative">
                        read-only
                      </Badge>
                    </>
                  )}
                </Button>
              </>
            ) : null}
          </section>
        </main>

        <footer className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 text-caption text-neutral-fg3 sm:px-8">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span>Privacy</span>
            <span>Terms</span>
            <span>Help</span>
            <span>&copy; {year} Mitra Integrasi Informatika</span>
          </div>
          <ThemeToggle appearance="subtle" />
        </footer>
      </div>
    </div>
  );
}

export default function LoginClient(props: LoginClientProps) {
  return (
    <Suspense fallback={null}>
      <LoginForm {...props} />
    </Suspense>
  );
}
