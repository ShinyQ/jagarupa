"use client";

import { ChatShell } from "@/components/chat/chat-shell";

// Fills the viewport below the 3rem app bar.
export default function ChatPage() {
  return (
    <div className="h-[calc(100dvh-3rem)] min-h-0">
      <ChatShell />
    </div>
  );
}
