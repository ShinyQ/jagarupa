"use client";

import { useEffect, useState } from "react";

import { MessagesSquare, SquarePen } from "lucide-react";

import { AgentPicker } from "@/components/chat/agent-picker";
import { SyncStatusIndicator } from "@/components/chat/sync-status-indicator";
import { ThreadsSidebar } from "@/components/chat/threads-sidebar";
import { Button } from "@/components/ui/button";
import { AgentProvider } from "@/lib/chat/agent-context";
import { CapabilitiesProvider } from "@/lib/chat/capabilities-context";
import { ChatRuntimeProvider } from "@/lib/chat/chat-runtime-provider";
import {
  ChatThreadsProvider,
  useChatThreads,
} from "@/lib/chat/chat-threads-context";
import { cn } from "@/lib/utils";

export function ChatShell() {
  return (
    <CapabilitiesProvider>
      <AgentProvider>
        <ChatThreadsProvider>
          <ChatShellInner />
        </ChatThreadsProvider>
      </AgentProvider>
    </CapabilitiesProvider>
  );
}

function ChatShellInner() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!mobileOpen) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
    };
  }, [mobileOpen]);

  return (
    <div className="flex h-full min-h-0 w-full">
      {/* Desktop threads sidebar */}
      <aside
        aria-label="Chats"
        className="hidden h-full shrink-0 overflow-hidden border-r border-neutral-stroke2 bg-card lg:flex"
      >
        <ThreadsSidebar
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((c) => !c)}
        />
      </aside>

      {/* Mobile drawer backdrop */}
      <button
        type="button"
        tabIndex={mobileOpen ? 0 : -1}
        aria-hidden={!mobileOpen}
        className={cn(
          "fixed inset-0 z-40 bg-scrim transition-opacity duration-200 ease-fluent lg:hidden",
          mobileOpen ? "opacity-100" : "pointer-events-none opacity-0",
        )}
        aria-label="Close chats panel"
        onClick={() => setMobileOpen(false)}
      />

      {/* Mobile drawer */}
      <aside
        aria-label="Chats"
        inert={!mobileOpen}
        className={cn(
          "fixed inset-y-0 left-0 z-50 h-full w-[min(20rem,85vw)] border-r border-neutral-stroke2 bg-card transition-transform duration-300 ease-fluent-decelerate lg:hidden",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <ThreadsSidebar
          collapsed={false}
          onToggleCollapse={() => setMobileOpen(false)}
          isMobile
          onClose={() => setMobileOpen(false)}
        />
      </aside>

      {/* Main chat area */}
      <div className="relative flex min-h-0 min-w-0 flex-1 flex-col bg-background">
        <ChatHeader onOpenMobile={() => setMobileOpen(true)} />
        <div className="min-h-0 flex-1">
          <ChatRuntimeProvider />
        </div>
      </div>
    </div>
  );
}

function ChatHeader({ onOpenMobile }: { onOpenMobile: () => void }) {
  const { newThread } = useChatThreads();

  return (
    <header className="relative z-10 flex h-12 shrink-0 items-center gap-2 border-b border-neutral-stroke2 bg-card px-3 lg:px-4">
      <Button
        variant="subtle"
        size="sm"
        className="shrink-0 gap-1.5 lg:hidden"
        onClick={onOpenMobile}
        aria-label="Open chats panel"
      >
        <MessagesSquare className="size-4" strokeWidth={1.5} />
        <span>Chats</span>
      </Button>

      <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
        <AgentPicker />
        <SyncStatusIndicator className="min-w-0" />
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <Button
          variant="outline"
          className="shrink-0 gap-1.5"
          onClick={newThread}
          aria-label="New chat"
          title="New chat (Shift+Cmd+O)"
        >
          <SquarePen className="size-4" strokeWidth={1.5} />
          <span className="hidden sm:inline">New chat</span>
        </Button>
      </div>
    </header>
  );
}
