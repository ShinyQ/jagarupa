"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useDataStreamRuntime } from "@assistant-ui/react-data-stream";

import { Thread } from "@/components/assistant-ui/thread";
import { useAgents } from "@/lib/chat/agent-context";
import { ChatAttachmentAdapter } from "@/lib/chat/attachment-adapter";
import {
  useFileSearchCapabilities,
  useMultimodal,
} from "@/lib/chat/capabilities-context";
import { useChatThreads } from "@/lib/chat/chat-threads-context";
import { getThreadFileItems } from "@/lib/chat/thread-files";
import { createLocalThreadHistoryAdapter } from "@/lib/chat/thread-history-adapter";
import { loadMessages } from "@/lib/chat/thread-store";

function hasCachedThreadMessages(threadId: string): boolean {
  try {
    return loadMessages(threadId).messages.length > 0;
  } catch {
    return false;
  }
}

export function ChatRuntimeProvider() {
  const { activeThreadId, isDraftThread, commitDraftThread } = useChatThreads();
  const { selectedAgent } = useAgents();
  const [isHistoryLoading, setIsHistoryLoading] = useState(false);

  useEffect(() => {
    if (!activeThreadId || isDraftThread) {
      setIsHistoryLoading(false);
      return;
    }
    // Only show the skeleton when there is no local cache to render instantly.
    setIsHistoryLoading(!hasCachedThreadMessages(activeThreadId));
  }, [activeThreadId, isDraftThread]);

  const handleLoadComplete = useCallback(() => {
    setIsHistoryLoading(false);
  }, []);

  if (!activeThreadId) {
    // Threads context hydrates on mount — avoid spinning up a runtime
    // with an empty id.
    return null;
  }

  // Remount the runtime whenever the active thread changes so the adapter
  // re-loads messages and the viewport resets cleanly.
  return (
    <ThreadRuntime
      key={activeThreadId}
      threadId={activeThreadId}
      isDraft={isDraftThread}
      agent={selectedAgent}
      onFirstAppend={commitDraftThread}
      onLoadComplete={handleLoadComplete}
      isHistoryLoading={isHistoryLoading}
    />
  );
}

function ThreadRuntime({
  threadId,
  isDraft,
  agent,
  onFirstAppend,
  onLoadComplete,
  isHistoryLoading,
}: {
  threadId: string;
  isDraft: boolean;
  agent: string | null;
  onFirstAppend: () => void;
  onLoadComplete: () => void;
  isHistoryLoading: boolean;
}) {
  const multimodal = useMultimodal();
  const fileSearch = useFileSearchCapabilities();
  const history = useMemo(
    () =>
      createLocalThreadHistoryAdapter(threadId, {
        isDraft,
        onFirstAppend,
        onLoadComplete,
      }),
    [threadId, isDraft, onFirstAppend, onLoadComplete],
  );
  const attachments = useMemo(() => {
    if (!multimodal.enabled) return undefined;
    return new ChatAttachmentAdapter({
      allowedMimeTypes: multimodal.allowedMimeTypes,
      maxSizeMb: multimodal.maxSizeMb,
      threadId,
      fileSearchEnabled: fileSearch.enabled,
      fileSearchAllowedMimeTypes: fileSearch.allowedMimeTypes,
      getCurrentThreadFileCount: () => getThreadFileItems(threadId).length,
      maxThreadFiles: fileSearch.maxFilesPerThread,
    });
  }, [
    fileSearch.allowedMimeTypes,
    fileSearch.enabled,
    fileSearch.maxFilesPerThread,
    multimodal.allowedMimeTypes,
    multimodal.enabled,
    multimodal.maxSizeMb,
    threadId,
  ]);

  const body = useMemo(() => {
    const b: Record<string, unknown> = { threadId };
    if (agent) b.agent = agent;
    return b;
  }, [threadId, agent]);

  const runtime = useDataStreamRuntime({
    api: "/api/v1/chat",
    body,
    adapters: { history, attachments },
    sendExtraMessageFields: true,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread isHistoryLoading={isHistoryLoading} />
    </AssistantRuntimeProvider>
  );
}
