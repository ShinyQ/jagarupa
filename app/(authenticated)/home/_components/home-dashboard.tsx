"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import NextLink from "next/link";

import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  DollarSign,
  Gauge,
  KeyRound,
  MessageSquarePlus,
  RefreshCw,
  RotateCw,
  ScrollText,
} from "lucide-react";

import { ChartArea } from "@/components/charts/lazy";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Link } from "@/components/ui/link";
import { MessageBar } from "@/components/ui/message-bar";
import { StatCard } from "@/components/ui/stat-card";
import { Toolbar, ToolbarButton } from "@/components/ui/toolbar";
import {
  type AnalyticsOverview,
  getAnalyticsOverviewResultAction,
  getModelUsageResultAction,
  type ModelUsage,
} from "@/lib/actions/analytics/analytics.actions";
import {
  type ConversationLog,
  searchLogsResultAction,
} from "@/lib/actions/logs/logs.actions";
import { fetchAgents } from "@/lib/agents/types";
import { useDashboard } from "@/lib/dashboard-context";

import type { CardListItem } from "./card-list";
import {
  buildDailySeries,
  compactNumber,
  friendlyName,
  greeting,
  weekOverWeek,
} from "./home-utils";
import { ModelLeaderboard } from "./model-leaderboard";
import { QuickActions } from "./quick-actions";
import { RecentActivity } from "./recent-activity";
import { Recommendations } from "./recommendations";
import { WelcomeCard } from "./welcome-card";

// 100 is the logs endpoint's max pageSize; requesting more 422s and leaves the
// trend chart empty. The 100 most recent turns cover the 14-day window.
const LOGS_PAGE_SIZE = 100;
const ERROR_RATE_THRESHOLD = 0.02;

type Failures = { overview: boolean; usage: boolean; logs: boolean };

function ViewAll({ href, label }: { href: string; label: string }) {
  return (
    <Link asChild aria-label={label}>
      <NextLink href={href}>View all</NextLink>
    </Link>
  );
}

export function HomeDashboard({
  entraConfigured,
}: {
  entraConfigured: boolean;
}) {
  const { user } = useDashboard();
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [usage, setUsage] = useState<ModelUsage[]>([]);
  const [logs, setLogs] = useState<ConversationLog[]>([]);
  const [agentCount, setAgentCount] = useState<number | null>(null);
  const [failed, setFailed] = useState<Failures>({
    overview: false,
    usage: false,
    logs: false,
  });
  const [reloadKey, setReloadKey] = useState(0);
  const [hour, setHour] = useState<number | null>(null);

  useEffect(() => {
    setHour(new Date().getHours());
    const id = setInterval(() => setHour(new Date().getHours()), 60_000);
    return () => clearInterval(id);
  }, []);

  const reload = useCallback(() => {
    setLoading(true);
    setReloadKey((k) => k + 1);
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      const [ov, mu, lg, agents] = await Promise.all([
        getAnalyticsOverviewResultAction("30d"),
        getModelUsageResultAction("30d"),
        searchLogsResultAction({ pageSize: LOGS_PAGE_SIZE }),
        fetchAgents().catch(() => []),
      ]);
      if (!active) return;
      setOverview(ov.ok ? ov.data : null);
      setUsage(mu.ok ? mu.data : []);
      setLogs(lg.ok ? lg.data.logs : []);
      setAgentCount(agents.length);
      setFailed({ overview: !ov.ok, usage: !mu.ok, logs: !lg.ok });
      setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [reloadKey]);

  const series = useMemo(() => buildDailySeries(logs), [logs]);
  const recent = logs.slice(0, 6);
  const sampleComplete = logs.length < LOGS_PAGE_SIZE;
  const conversationsDelta = weekOverWeek(series, sampleComplete);
  const allFailed = failed.overview && failed.usage && failed.logs;
  const degraded = failed.overview || failed.usage || failed.logs;
  const trendTotal = series.reduce((acc, p) => acc + p.conversations, 0);
  const recentErrors = series.reduce((acc, p) => acc + p.errors, 0);

  const recommendations = useMemo(() => {
    const items: CardListItem[] = [];
    if (overview && overview.errorRate > ERROR_RATE_THRESHOLD) {
      items.push({
        id: "errors",
        href: "/logs",
        icon: AlertTriangle,
        tone: "red",
        title: "Review failed conversations",
        description: `Error rate is ${(overview.errorRate * 100).toFixed(2)}% over the last 30 days`,
      });
    } else if (recentErrors > 0) {
      items.push({
        id: "errors",
        href: "/logs",
        icon: AlertTriangle,
        tone: "orange",
        title: `Review ${recentErrors} failed ${recentErrors === 1 ? "conversation" : "conversations"}`,
        description: "Errors or timeouts in the last 14 days",
      });
    }
    if (agentCount === 0) {
      items.push({
        id: "agent",
        href: "/agents/new",
        icon: Bot,
        tone: "purple",
        title: "Create your first agent",
        description: "Give it instructions, a model and tools",
      });
    }
    if (overview && overview.totalCalls === 0) {
      items.push({
        id: "chat",
        href: "/chat",
        icon: MessageSquarePlus,
        title: "Start your first conversation",
        description: "Usage and cost insights appear once you chat",
      });
    }
    if (!entraConfigured) {
      items.push({
        id: "entra",
        href: "/settings",
        icon: KeyRound,
        tone: "teal",
        title: "Set up Microsoft Entra ID sign-in",
        description:
          "Set the ENTRA_* environment variables to enable single sign-on",
      });
    }
    return items;
  }, [overview, agentCount, recentErrors, entraConfigured]);

  const name = friendlyName(user?.name ?? user?.email);

  return (
    <PageContainer>
      <PageHeader
        title="Home"
        description="Overview of conversations, agents, cost and reliability"
        commandBar={
          <Toolbar aria-label="Home commands" iconOnlyBelow="sm">
            <ToolbarButton asChild appearance="primary">
              <NextLink href="/chat">
                <MessageSquarePlus aria-hidden />
                <span>New chat</span>
              </NextLink>
            </ToolbarButton>
            <ToolbarButton
              icon={<RefreshCw aria-hidden />}
              onClick={reload}
              disabled={loading}
            >
              Refresh
            </ToolbarButton>
            <ToolbarButton asChild>
              <NextLink href="/logs">
                <ScrollText aria-hidden />
                <span>View logs</span>
              </NextLink>
            </ToolbarButton>
          </Toolbar>
        }
      />

      <div className="mt-5 flex flex-col gap-4 pb-10">
        <WelcomeCard
          heading={
            hour === null ? `Welcome, ${name}` : `${greeting(hour)}, ${name}`
          }
        />

        {!loading && degraded && !allFailed ? (
          <MessageBar
            intent="warning"
            title="Partial data"
            actions={
              <Button size="sm" variant="outline" onClick={reload}>
                Retry
              </Button>
            }
          >
            Some dashboard data couldn&apos;t be loaded.
          </MessageBar>
        ) : null}

        {!loading && allFailed ? (
          <Card>
            <ErrorState
              title="Dashboard data is unavailable"
              description="We couldn't reach the analytics service. Check that the backend is running, then try again."
              retry={
                <Button size="sm" variant="outline" onClick={reload}>
                  <RotateCw className="h-4 w-4" strokeWidth={1.5} />
                  Retry
                </Button>
              }
            />
          </Card>
        ) : null}

        <section
          aria-label="Key metrics"
          className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        >
          <StatCard
            label="Conversations"
            value={overview ? compactNumber(overview.totalCalls) : "\u2013"}
            icon={Activity}
            tone="brand"
            delta={conversationsDelta}
            hint={conversationsDelta ? "vs prior week" : "Last 30 days"}
            loading={loading}
          />
          <StatCard
            label="Active agents"
            value={agentCount === null ? "\u2013" : String(agentCount)}
            icon={Bot}
            tone="purple"
            hint="Custom agents"
            loading={loading}
          />
          <StatCard
            label="Est. cost"
            value={overview ? `$${overview.totalCost.toFixed(2)}` : "\u2013"}
            icon={DollarSign}
            tone="orange"
            hint="Last 30 days"
            loading={loading}
          />
          <StatCard
            label="Error rate"
            value={
              overview ? `${(overview.errorRate * 100).toFixed(2)}%` : "\u2013"
            }
            icon={Gauge}
            tone={
              overview && overview.errorRate > ERROR_RATE_THRESHOLD
                ? "red"
                : "green"
            }
            hint={
              overview
                ? `Avg latency ${Math.round(overview.avgLatency).toLocaleString()}ms`
                : "Last 30 days"
            }
            loading={loading}
          />
        </section>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="min-w-0 lg:col-span-2 lg:col-start-1 lg:row-start-1">
            <CardHeader
              action={<ViewAll href="/analytics" label="View all analytics" />}
            >
              <CardTitle>Usage</CardTitle>
              <CardDescription>
                {!loading && !failed.logs && trendTotal > 0
                  ? `${trendTotal.toLocaleString()} conversations in the last 14 days`
                  : "Daily conversations, last 14 days"}
              </CardDescription>
            </CardHeader>
            <div className="px-5 pb-5">
              {loading ? (
                <div className="h-[260px] w-full skeleton-shimmer rounded-md" />
              ) : failed.logs ? (
                <ErrorState
                  size="sm"
                  title="Usage unavailable"
                  description="Recent activity couldn't be loaded."
                />
              ) : trendTotal === 0 ? (
                <EmptyState
                  size="sm"
                  icon={BarChart3}
                  title="No conversations in the last 14 days"
                  description="Start a chat to see daily volume here."
                />
              ) : (
                <ChartArea
                  data={series}
                  xKey="label"
                  series={[{ key: "conversations", name: "Conversations" }]}
                  valueFormat={(n) => n.toLocaleString()}
                  caption="Conversations per day over the last 14 days"
                />
              )}
            </div>
          </Card>

          <Card className="min-w-0 lg:col-start-3 lg:row-start-1">
            <CardHeader>
              <CardTitle>Recommended</CardTitle>
              <CardDescription>Suggested next steps</CardDescription>
            </CardHeader>
            <div className="pb-2">
              <Recommendations items={recommendations} loading={loading} />
            </div>
          </Card>

          <Card className="min-w-0 lg:col-span-2 lg:col-start-1 lg:row-span-2 lg:row-start-2">
            <CardHeader action={<ViewAll href="/logs" label="View all logs" />}>
              <CardTitle>Recent activity</CardTitle>
              <CardDescription>
                Latest conversations across the platform
              </CardDescription>
            </CardHeader>
            <div className="pb-2">
              <RecentActivity
                logs={recent}
                loading={loading}
                failed={failed.logs}
              />
            </div>
          </Card>

          <Card className="min-w-0 lg:col-start-3 lg:row-start-2">
            <CardHeader>
              <CardTitle>Quick actions</CardTitle>
              <CardDescription>Common workflows</CardDescription>
            </CardHeader>
            <div className="pb-2">
              <QuickActions />
            </div>
          </Card>

          <Card className="min-w-0 lg:col-start-3 lg:row-start-3">
            <CardHeader
              action={<ViewAll href="/models" label="View all models" />}
            >
              <CardTitle>Top models</CardTitle>
              <CardDescription>API calls, last 30 days</CardDescription>
            </CardHeader>
            <ModelLeaderboard
              usage={usage}
              loading={loading}
              failed={failed.usage}
            />
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
