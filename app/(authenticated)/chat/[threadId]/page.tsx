"use client";

import { ChatShell } from "@/components/chat/chat-shell";

// Deep-linkable thread route. The active thread id is resolved from the URL by
// ChatThreadsProvider, so this renders the same shell as /chat.
export default function ChatThreadPage() {
  return (
    <div className="h-[calc(100dvh-3rem)] min-h-0">
      <ChatShell />
    </div>
  );
}
