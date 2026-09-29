"use client";

import { type ReactNode, useEffect, useState } from "react";

import {
  Building2,
  Check,
  Copy,
  Info,
  Laptop,
  type LucideIcon,
  Moon,
  Palette,
  RefreshCw,
  RotateCcw,
  Save,
  Sun,
  User,
} from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { persistTheme } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import { Persona } from "@/components/ui/persona";
import { Switch } from "@/components/ui/switch";
import { Tabs } from "@/components/ui/tabs";
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
} from "@/components/ui/toolbar";
import { APP_CONFIG } from "@/lib/config/constants";
import { useDashboard } from "@/lib/dashboard-context";
import { toast } from "@/lib/hooks/use-toast";
import { cn } from "@/lib/utils";

type SectionId = "profile" | "appearance" | "workspace" | "about";

const SECTIONS: {
  value: SectionId;
  label: string;
  description: string;
  icon: LucideIcon;
}[] = [
  {
    value: "profile",
    label: "Profile",
    description: "Your identity across the workspace.",
    icon: User,
  },
  {
    value: "appearance",
    label: "Appearance",
    description:
      "Choose how the dashboard looks. Your choice is saved to this browser.",
    icon: Palette,
  },
  {
    value: "workspace",
    label: "Workspace",
    description: "API access and notification preferences.",
    icon: Building2,
  },
  {
    value: "about",
    label: "About",
    description: "Version and build information.",
    icon: Info,
  },
];

/* Sections whose edits are staged and committed with Save. */
const EDITABLE: ReadonlySet<SectionId> = new Set(["profile", "workspace"]);

/* ------------------------------------------------------------------ */
/* Layout building blocks                                              */
/* ------------------------------------------------------------------ */

function SettingsGroup({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-3">
      <div className="min-w-0">
        <h2 className="text-subtitle text-neutral-fg1">{title}</h2>
        {description ? (
          <p className="text-caption text-neutral-fg3">{description}</p>
        ) : null}
      </div>
      <Card className="divide-y divide-neutral-stroke2">{children}</Card>
    </section>
  );
}

function SettingsRow({
  label,
  description,
  htmlFor,
  children,
  stacked = false,
}: {
  label: ReactNode;
  description?: ReactNode;
  htmlFor?: string;
  children: ReactNode;
  /** Put the control under the label on all widths (wide controls). */
  stacked?: boolean;
}) {
  const LabelTag = htmlFor ? "label" : "div";
  return (
    <div
      className={cn(
        "flex min-h-14 flex-col gap-3 px-5 py-3",
        !stacked && "sm:flex-row sm:items-center sm:justify-between sm:gap-6",
      )}
    >
      <div className="min-w-0 sm:max-w-md">
        <LabelTag
          {...(htmlFor ? { htmlFor } : {})}
          className="block text-body font-semibold text-neutral-fg1"
        >
          {label}
        </LabelTag>
        {description ? (
          <p className="text-caption text-pretty text-neutral-fg3">
            {description}
          </p>
        ) : null}
      </div>
      <div
        className={cn(
          "min-w-0",
          stacked ? "w-full" : "w-full sm:w-auto sm:shrink-0",
        )}
      >
        {children}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Section navigation: Fluent vertical TabList                         */
/* ------------------------------------------------------------------ */

function VerticalTabList({
  value,
  onValueChange,
}: {
  value: SectionId;
  onValueChange: (v: SectionId) => void;
}) {
  function onKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    const idx = SECTIONS.findIndex((s) => s.value === value);
    const last = SECTIONS.length - 1;
    const next =
      e.key === "Home"
        ? 0
        : e.key === "End"
          ? last
          : e.key === "ArrowDown"
            ? (idx + 1) % SECTIONS.length
            : (idx - 1 + SECTIONS.length) % SECTIONS.length;
    const target = SECTIONS[next];
    onValueChange(target.value);
    document.getElementById(`settings-tab-${target.value}`)?.focus();
  }

  return (
    <div
      role="tablist"
      aria-label="Settings sections"
      aria-orientation="vertical"
      onKeyDown={onKeyDown}
      className="sticky top-4 flex flex-col gap-0.5"
    >
      {SECTIONS.map((s) => {
        const Icon = s.icon;
        const active = value === s.value;
        return (
          <button
            key={s.value}
            id={`settings-tab-${s.value}`}
            type="button"
            role="tab"
            aria-selected={active}
            aria-controls="settings-panel"
            tabIndex={active ? 0 : -1}
            onClick={() => onValueChange(s.value)}
            className={cn(
              "relative flex h-9 w-full items-center gap-2.5 rounded-sm px-3 text-left text-body focus-ring transition-colors duration-100 ease-fluent",
              active
                ? "bg-subtle-selected font-semibold text-neutral-fg1"
                : "text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
            )}
          >
            <span
              aria-hidden
              className={cn(
                "absolute top-1/2 left-0 h-4 w-1 -translate-y-1/2 rounded-full bg-primary transition-opacity duration-150 ease-fluent",
                active ? "opacity-100" : "opacity-0",
              )}
            />
            <Icon
              strokeWidth={1.5}
              className={cn(
                "size-4 shrink-0",
                active ? "text-brand-foreground" : "text-neutral-fg3",
              )}
            />
            <span className="truncate">{s.label}</span>
          </button>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Appearance                                                          */
/* ------------------------------------------------------------------ */

type ThemePreference = "light" | "dark" | "system";
const PREFERENCE_KEY = "theme-preference";

function systemTheme(): "light" | "dark" {
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function applyResolvedTheme(resolved: "light" | "dark") {
  document.documentElement.classList.toggle("dark", resolved === "dark");
  persistTheme(resolved);
}

/* Fixed Fluent neutral colors so each preview shows its own theme. */
const PREVIEW = {
  light: {
    canvas: "bg-[#F5F5F5]",
    bar: "bg-[#FFFFFF] border-[#E0E0E0]",
    surface: "bg-[#FFFFFF] border-[#E0E0E0]",
    line: "bg-[#D1D1D1]",
  },
  dark: {
    canvas: "bg-[#141414]",
    bar: "bg-[#1F1F1F] border-[#3D3D3D]",
    surface: "bg-[#292929] border-[#3D3D3D]",
    line: "bg-[#525252]",
  },
} as const;

function ThemePreview({ variant }: { variant: "light" | "dark" | "split" }) {
  const pane = (mode: "light" | "dark") => {
    const c = PREVIEW[mode];
    return (
      <div className={cn("flex h-full flex-1 flex-col", c.canvas)}>
        <div
          className={cn("flex h-3 items-center gap-1 border-b px-1.5", c.bar)}
        >
          <span className="size-1.5 rounded-[1px] bg-primary" />
          <span className={cn("h-1 w-6 rounded-full", c.line)} />
        </div>
        <div className="flex flex-1 gap-1.5 p-1.5">
          <div className="flex w-1/4 flex-col gap-1 pt-0.5">
            <span className="flex items-center gap-0.5">
              <span className="h-1.5 w-0.5 rounded-full bg-primary" />
              <span className={cn("h-1 flex-1 rounded-full", c.line)} />
            </span>
            <span className={cn("ml-1 h-1 w-3/4 rounded-full", c.line)} />
            <span className={cn("ml-1 h-1 w-2/3 rounded-full", c.line)} />
          </div>
          <div
            className={cn(
              "flex flex-1 flex-col gap-1 rounded-sm border p-1.5",
              c.surface,
            )}
          >
            <span className={cn("h-1 w-1/2 rounded-full", c.line)} />
            <span className={cn("h-1 w-3/4 rounded-full", c.line)} />
            <span className="mt-auto h-2 w-6 rounded-[2px] bg-primary" />
          </div>
        </div>
      </div>
    );
  };
  return (
    <div
      aria-hidden
      className="flex h-20 overflow-hidden rounded-sm border border-neutral-stroke2"
    >
      {variant === "split" ? (
        <>
          {pane("light")}
          {pane("dark")}
        </>
      ) : (
        pane(variant)
      )}
    </div>
  );
}

function ThemeSelector() {
  const [pref, setPref] = useState<ThemePreference | null>(null);

  // Read after mount: the `.dark` class is resolved server-side pre-paint.
  useEffect(() => {
    let stored: string | null = null;
    try {
      stored = localStorage.getItem(PREFERENCE_KEY);
    } catch {
      /* ignore storage failures */
    }
    setPref(
      stored === "system"
        ? "system"
        : document.documentElement.classList.contains("dark")
          ? "dark"
          : "light",
    );
  }, []);

  // While "system" is selected, follow OS changes live.
  useEffect(() => {
    if (pref !== "system") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyResolvedTheme(systemTheme());
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [pref]);

  function select(next: ThemePreference) {
    setPref(next);
    try {
      localStorage.setItem(PREFERENCE_KEY, next);
    } catch {
      /* ignore storage failures */
    }
    applyResolvedTheme(next === "system" ? systemTheme() : next);
  }

  const options: {
    value: ThemePreference;
    label: string;
    description: string;
    icon: LucideIcon;
    preview: "light" | "dark" | "split";
  }[] = [
    {
      value: "light",
      label: "Light",
      description: "Bright neutral surfaces",
      icon: Sun,
      preview: "light",
    },
    {
      value: "dark",
      label: "Dark",
      description: "Low-light neutral surfaces",
      icon: Moon,
      preview: "dark",
    },
    {
      value: "system",
      label: "System",
      description: "Match your OS setting",
      icon: Laptop,
      preview: "split",
    },
  ];

  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className="grid grid-cols-1 gap-3 sm:grid-cols-3"
    >
      {options.map((o) => {
        const Icon = o.icon;
        const active = pref === o.value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => select(o.value)}
            className={cn(
              "flex flex-col gap-2.5 rounded-md border bg-card p-2 text-left focus-ring transition-[border-color,background-color] duration-100 ease-fluent",
              active
                ? "border-primary ring-1 ring-primary"
                : "border-neutral-stroke1 hover:bg-subtle-hover",
            )}
          >
            <ThemePreview variant={o.preview} />
            <span className="flex items-start gap-2 px-0.5 pb-0.5">
              <span
                aria-hidden
                className={cn(
                  "mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full border transition-colors duration-100",
                  active ? "border-primary" : "border-neutral-fg3",
                )}
              >
                {active ? (
                  <span className="size-2.5 rounded-full bg-primary" />
                ) : null}
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1.5 text-body font-semibold text-neutral-fg1">
                  <Icon
                    strokeWidth={1.5}
                    className={cn(
                      "size-4",
                      active ? "text-brand-foreground" : "text-neutral-fg3",
                    )}
                  />
                  {o.label}
                </span>
                <span className="block truncate text-caption text-neutral-fg3">
                  {o.description}
                </span>
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Workspace                                                           */
/* ------------------------------------------------------------------ */

function ApiKeyControl() {
  const [copied, setCopied] = useState(false);
  const demoKey = "sk-aime-************************3f9a";

  function copy() {
    navigator.clipboard.writeText(demoKey);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
      <code className="flex h-8 min-w-0 flex-1 items-center truncate rounded-sm border border-neutral-stroke1 bg-neutral-bg3 px-2.5 font-mono text-caption text-neutral-fg1">
        {demoKey}
      </code>
      <div className="flex gap-2">
        <Button variant="outline" onClick={copy}>
          {copied ? <Check className="text-status-success-fg" /> : <Copy />}
          {copied ? "Copied" : "Copy"}
        </Button>
        <Button variant="outline">
          <RefreshCw />
          Regenerate
        </Button>
      </div>
    </div>
  );
}

const NOTIFICATIONS = [
  {
    id: "notif-errors",
    label: "Error-rate alerts",
    description: "Get notified when agent error rates spike.",
    defaultChecked: true,
  },
  {
    id: "notif-cost",
    label: "Weekly cost summary",
    description: "A digest of token usage and spend every Monday.",
    defaultChecked: true,
  },
  {
    id: "notif-product",
    label: "Product updates",
    description: "New features and release notes for the dashboard.",
    defaultChecked: false,
  },
];

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

function AboutValue({ children }: { children: ReactNode }) {
  return (
    <span className="block truncate font-mono text-caption text-neutral-fg1 tabular-nums sm:text-right">
      {children}
    </span>
  );
}

export default function SettingsPage() {
  const { user } = useDashboard();
  const isDemo = user?.demo === true;
  const [section, setSection] = useState<SectionId>("profile");
  const [dirty, setDirty] = useState(false);
  // Bumping the revision remounts the uncontrolled form controls (Discard).
  const [revision, setRevision] = useState(0);
  const [demoBarVisible, setDemoBarVisible] = useState(true);
  const displayName = user?.name || user?.email || "User";
  const active = SECTIONS.find((s) => s.value === section) ?? SECTIONS[0];
  const editable = EDITABLE.has(section);

  function changeSection(next: SectionId) {
    if (next === section) return;
    setSection(next);
    setDirty(false);
    setRevision((r) => r + 1);
  }

  function discard() {
    setDirty(false);
    setRevision((r) => r + 1);
  }

  function save() {
    setDirty(false);
    toast(
      isDemo
        ? {
            title: "Changes not saved",
            description: "Demo sessions are read-only.",
          }
        : {
            title: "Settings saved",
            description: `${active.label} preferences were updated.`,
          },
    );
  }

  return (
    <PageContainer size="lg">
      <PageHeader
        title="Settings"
        description="Manage your profile, appearance, and workspace preferences."
        commandBar={
          <Toolbar aria-label="Settings commands" iconOnlyBelow="sm">
            <ToolbarButton
              appearance="primary"
              icon={<Save />}
              onClick={save}
              disabled={!editable || !dirty}
            >
              Save
            </ToolbarButton>
            <ToolbarButton
              icon={<RotateCcw />}
              onClick={discard}
              disabled={!editable || !dirty}
            >
              Discard
            </ToolbarButton>
            <ToolbarDivider />
            <ToolbarButton
              icon={<RefreshCw />}
              onClick={() => window.location.reload()}
            >
              Refresh
            </ToolbarButton>
          </Toolbar>
        }
      />

      {isDemo && demoBarVisible ? (
        <MessageBar
          intent="warning"
          title="Demo session"
          className="mt-4"
          onDismiss={() => setDemoBarVisible(false)}
        >
          You can explore every setting, but changes are not saved.
        </MessageBar>
      ) : null}

      <div className="grid gap-6 pt-6 md:grid-cols-[13rem_minmax(0,1fr)] md:gap-8">
        {/* Mobile: horizontal tabs. Desktop: vertical TabList. */}
        <div className="md:hidden">
          <Tabs
            items={SECTIONS.map((s) => ({ value: s.value, label: s.label }))}
            value={section}
            onValueChange={(v) => changeSection(v as SectionId)}
          />
        </div>
        <div className="hidden md:block">
          <VerticalTabList value={section} onValueChange={changeSection} />
        </div>

        <div
          id="settings-panel"
          role="tabpanel"
          aria-labelledby={`settings-tab-${section}`}
          className="min-w-0 animate-fade-in space-y-6"
          onChange={() => {
            if (editable) setDirty(true);
          }}
        >
          <div className="min-w-0">
            <h2 className="text-title3 text-neutral-fg1">{active.label}</h2>
            <p className="text-body text-neutral-fg3">{active.description}</p>
          </div>

          {section === "profile" ? (
            <SettingsGroup title="Identity" key={`profile-${revision}`}>
              <div className="px-5 py-4">
                <Persona
                  size="lg"
                  name={displayName}
                  fallback={displayName}
                  src={user?.image}
                  secondaryText={user?.email ?? undefined}
                  tertiaryText={
                    <span className="font-mono">{user?.id ?? "unknown"}</span>
                  }
                  avatarColor="colorful"
                />
              </div>
              <SettingsRow
                label="Display name"
                description="Shown in the navigation, threads and activity logs."
                htmlFor="settings-name"
              >
                <Input
                  id="settings-name"
                  defaultValue={user?.name ?? ""}
                  className="sm:w-72"
                />
              </SettingsRow>
              <SettingsRow
                label="Email"
                description="Email is managed by your identity provider."
                htmlFor="settings-email"
              >
                <Input
                  id="settings-email"
                  type="email"
                  defaultValue={user?.email ?? ""}
                  disabled
                  className="sm:w-72"
                />
              </SettingsRow>
            </SettingsGroup>
          ) : null}

          {section === "appearance" ? (
            <SettingsGroup
              title="Theme"
              description="Applied immediately. No need to save."
            >
              <SettingsRow
                label="Color mode"
                description="System follows your operating system preference."
                stacked
              >
                <ThemeSelector />
              </SettingsRow>
            </SettingsGroup>
          ) : null}

          {section === "workspace" ? (
            <div key={`workspace-${revision}`} className="space-y-6">
              <SettingsGroup
                title="API access"
                description="Authenticate programmatic requests. Keep this key secret."
              >
                <SettingsRow
                  label="Workspace API key"
                  description="Rotate the key if you suspect it has leaked."
                  stacked
                >
                  <ApiKeyControl />
                </SettingsRow>
              </SettingsGroup>
              <SettingsGroup
                title="Notifications"
                description="Control which alerts you receive."
              >
                {NOTIFICATIONS.map((n) => (
                  <SettingsRow
                    key={n.id}
                    label={n.label}
                    description={n.description}
                    htmlFor={n.id}
                  >
                    <Switch
                      id={n.id}
                      aria-label={n.label}
                      defaultChecked={n.defaultChecked}
                    />
                  </SettingsRow>
                ))}
              </SettingsGroup>
            </div>
          ) : null}

          {section === "about" ? (
            <SettingsGroup
              title="Application"
              description={APP_CONFIG.description}
            >
              <SettingsRow label="Name">
                <span className="block truncate text-body text-neutral-fg1 sm:text-right">
                  {APP_CONFIG.name}
                </span>
              </SettingsRow>
              <SettingsRow label="Version">
                <div className="flex items-center gap-2 sm:justify-end">
                  <Badge appearance="tint" color="brand" size="sm">
                    Latest
                  </Badge>
                  <AboutValue>v{APP_CONFIG.version}</AboutValue>
                </div>
              </SettingsRow>
              <SettingsRow label="Signed in as">
                <AboutValue>{user?.email ?? user?.id ?? "unknown"}</AboutValue>
              </SettingsRow>
              <SettingsRow label="Session type">
                <Badge
                  appearance="tint"
                  color={isDemo ? "warning" : "success"}
                  dot
                >
                  {isDemo ? "Demo (read-only)" : "Authenticated"}
                </Badge>
              </SettingsRow>
            </SettingsGroup>
          ) : null}
        </div>
      </div>
    </PageContainer>
  );
}
