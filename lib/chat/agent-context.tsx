"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import type { AgentSummary } from "./agents";

type AgentContextValue = {
  agents: AgentSummary[];
  selectedAgent: string | null;
  selectAgent: (name: string | null) => void;
  isLoading: boolean;
  error: string | null;
};

const AgentContext = createContext<AgentContextValue | null>(null);

export function AgentProvider({ children }: { children: ReactNode }) {
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/v1/agents", { cache: "no-store" });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = (await res.json()) as AgentSummary[];
        if (cancelled) return;
        setAgents(data);
        if (data.length > 0) {
          // Honor a `?agent=<name>` deep-link (e.g. from the command palette),
          // otherwise fall back to the default agent.
          const requested =
            typeof window !== "undefined"
              ? new URLSearchParams(window.location.search).get("agent")
              : null;
          const match = requested
            ? data.find((a) => a.name === requested)
            : undefined;
          const preferred =
            match ?? data.find((a) => a.name === "default") ?? data[0];
          setSelectedAgent(preferred.name);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load agents",
          );
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const selectAgent = useCallback((name: string | null) => {
    setSelectedAgent(name);
  }, []);

  const value = useMemo<AgentContextValue>(
    () => ({ agents, selectedAgent, selectAgent, isLoading, error }),
    [agents, selectedAgent, selectAgent, isLoading, error],
  );

  return (
    <AgentContext.Provider value={value}>{children}</AgentContext.Provider>
  );
}

export function useAgents(): AgentContextValue {
  const ctx = useContext(AgentContext);
  if (!ctx) {
    throw new Error("useAgents must be used inside <AgentProvider>");
  }
  return ctx;
}
