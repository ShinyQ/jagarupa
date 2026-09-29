"use client";

import { AgentForm } from "@/components/agents/agent-form";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { MessageBar } from "@/components/ui/message-bar";
import { useDashboard } from "@/lib/dashboard-context";

export default function NewAgentPage() {
  const { user } = useDashboard();
  const isDemo = user?.demo === true;

  return (
    <PageContainer size="lg">
      <PageHeader
        title="Create an agent"
        description="Define a new assistant. It becomes selectable in chat as soon as it is saved."
      />
      {isDemo ? (
        <MessageBar intent="info" title="Demo session" className="mt-4">
          Demo sessions are read-only. New agents cannot be created.
        </MessageBar>
      ) : null}
      <AgentForm />
    </PageContainer>
  );
}
