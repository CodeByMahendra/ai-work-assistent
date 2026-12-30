import { Suspense } from "react";
import { ChatWorkspace } from "@/features/chat/chat-workspace";
import { ResultSkeleton } from "@/components/shared/state-views";

export default function ChatPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-3xl p-6"><ResultSkeleton lines={6} /></div>}>
      <ChatWorkspace />
    </Suspense>
  );
}
