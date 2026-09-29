"use client";

import { use, useEffect, useState } from "react";

import Link from "next/link";

import { Bot } from "lucide-react";

import { AgentForm } from "@/components/agents/agent-form";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { type AgentDefinition, fetchAgent } from "@/lib/agents/types";
import { useDashboard } from "@/lib/dashboard-context";

function formatDate(value: string | null) {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime())
    ? null
    : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function FormSkeleton() {
  return (
    <div role="status" aria-label="Loading agent" className="mt-4 space-y-4">
      {[180, 150, 320, 150].map((h, i) => (
        <div
          key={i}
          className="skeleton-shimmer rounded-lg"
          style={{ height: h }}
        />
      ))}
      <span className="sr-only">Loading...</span>
    </div>
  );
}

export default function EditAgentPage({
  params,
}: {
  params: Promise<{ name: string }>;
}) {
  const { name } = use(params);
  const { user } = useDashboard();
  const isDemo = user?.demo === true;
  const [agent, setAgent] = useState<AgentDefinition | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchAgent(name)
      .then(setAgent)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load agent"),
      )
      .finally(() => setLoading(false));
  }, [name]);

  const updated = formatDate(agent?.updatedAt ?? null);

  return (
    <PageContainer size="lg">
      <PageHeader
        title={
          agent ? (
            <span className="block truncate">
              {agent.displayName || agent.name}
            </span>
          ) : (
            "Edit agent"
          )
        }
        description="Update this assistant. Changes apply to new chats immediately."
        meta={
          <>
            <Badge appearance="tint" color="neutral" className="font-mono">
              {name}
            </Badge>
            {updated ? (
              <span className="text-caption text-neutral-fg3 tabular-nums">
                Updated {updated}
              </span>
            ) : null}
          </>
        }
      />
      {isDemo ? (
        <MessageBar intent="info" title="Demo session" className="mt-4">
          Demo sessions are read-only. Changes to this agent cannot be saved.
        </MessageBar>
      ) : null}
      {loading ? (
        <FormSkeleton />
      ) : error || !agent ? (
        <ErrorState
          icon={Bot}
          className="mt-4"
          title="Agent unavailable"
          description={error ?? "Agent not found."}
          retry={
            <Button variant="outline" size="sm" asChild>
              <Link href="/agents">Back to agents</Link>
            </Button>
          }
        />
      ) : (
        <AgentForm initial={agent} />
      )}
    </PageContainer>
  );
}
