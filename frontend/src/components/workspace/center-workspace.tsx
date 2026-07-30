import { AnimatePresence } from "framer-motion";
import { Sparkles, Trash2 } from "lucide-react";
import { useCallback, useEffect, useLayoutEffect, useRef } from "react";

import { ChatInput } from "@/components/chat/chat-input";
import { ChatMessageBubble } from "@/components/chat/chat-message";
import { ChatWelcome } from "@/components/chat/chat-welcome";
import { ProgressStages } from "@/components/progress/progress-stages";
import { loadScrollPosition, saveScrollPosition } from "@/lib/conversation-store";
import type { AgentType, ChatMessage } from "@/types/chat";
import type { Repository } from "@/types/repository";

const NEAR_BOTTOM_PX = 120;

export function CenterWorkspace({
  repository,
  messages,
  onSend,
  onStop,
  isSending,
  onClear,
  agent,
  onAgentChange,
}: {
  repository: Repository;
  messages: ChatMessage[];
  onSend: (question: string) => void;
  onStop: () => void;
  isSending: boolean;
  onClear: () => void;
  agent: AgentType;
  onAgentChange: (agent: AgentType) => void;
}) {
  const isReady = repository.status === "ready";
  const hasMessages = messages.length > 0;

  const scrollRef = useRef<HTMLDivElement>(null);
  const pinnedRef = useRef(true);
  const lastRepoRef = useRef(repository.id);

  
  useLayoutEffect(() => {
    if (lastRepoRef.current !== repository.id) {
      lastRepoRef.current = repository.id;
      pinnedRef.current = true;
    }
    const saved = loadScrollPosition(repository.id);
    const el = scrollRef.current;
    if (!el) return;
    if (saved !== null) {
      el.scrollTop = saved;
      pinnedRef.current =
        el.scrollHeight - saved - el.clientHeight < NEAR_BOTTOM_PX;
    } else {
      el.scrollTop = el.scrollHeight;
      pinnedRef.current = true;
    }
  }, [repository.id]);

  const handleScroll = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    pinnedRef.current = distanceFromBottom < NEAR_BOTTOM_PX;
    saveScrollPosition(repository.id, el.scrollTop);
  }, [repository.id]);

  
  
  
  useEffect(() => {
    const el = scrollRef.current;
    if (!el || !pinnedRef.current) return;
    const streaming = messages.some((m: ChatMessage) => m.isStreaming || m.isPending);
    if (streaming) {
      el.scrollTop = el.scrollHeight;  
    } else {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    }
  }, [messages]);

  if (!isReady) {
    return (
      <div className="flex flex-1 items-center justify-center px-6">
        <div className="w-full max-w-sm rounded-xl border border-white/5 bg-zinc-900/60 p-6">
          <h3 className="mb-4 text-sm font-medium text-zinc-200">
            {repository.status === "failed"
              ? "Indexing failed"
              : "This repository is still indexing…"}
          </h3>
          <ProgressStages
            status={repository.status}
            statusMessage={repository.status_message}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {}
      <div className="flex shrink-0 items-center justify-between px-14 py-2.5">
        <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-400">
          <Sparkles className="h-3.5 w-3.5 text-blue-400" />
          AI Workspace
        </div>
        {hasMessages && (
          <button
            onClick={onClear}
            className="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-zinc-500 transition-colors hover:bg-white/5 hover:text-zinc-300"
            title="Clear this conversation"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear
          </button>
        )}
      </div>

      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="ca-scroll-thin min-h-0 flex-1 overflow-y-auto px-6 py-4"
      >
        {!hasMessages ? (
          <ChatWelcome agent={agent} onSuggestion={onSend} />
        ) : (
          <div className="mx-auto flex max-w-3xl flex-col gap-7 pb-2">
            <AnimatePresence initial={false}>
              {messages.map((message) => (
                <ChatMessageBubble key={message.id} message={message} />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <ChatInput
        onSend={onSend}
        onStop={onStop}
        isStreaming={isSending}
        agent={agent}
        onAgentChange={onAgentChange}
      />
    </div>
  );
}
