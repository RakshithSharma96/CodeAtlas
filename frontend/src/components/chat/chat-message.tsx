import { motion } from "framer-motion";
import { User } from "lucide-react";

import { AGENTS } from "@/components/chat/agent-selector";
import { MarkdownMessage } from "@/components/chat/markdown-message";
import { SourceReferences } from "@/components/chat/source-references";
import { ThinkingIndicator } from "@/components/chat/thinking-indicator";
import { cn } from "@/lib/utils";
import type { ChatMessage as ChatMessageType } from "@/types/chat";

function formatTime(ts: number): string {
  try {
    return new Date(ts).toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

/**
 * ChatMessageBubble — a single message row (Milestone 8, Part 4).
 *
 * User messages sit in a compact blue bubble on the right; assistant messages
 * render full-width markdown on the left with an avatar, timestamp, thinking
 * state, streaming caret, and citation chips. Designed to read like Claude /
 * ChatGPT rather than a plain chat widget.
 */
export function ChatMessageBubble({ message }: { message: ChatMessageType }) {
  const isUser = message.role === "user";
  const agentMeta =
    !isUser && message.agent ? AGENTS.find((a) => a.id === message.agent) : undefined;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
      className={cn("flex gap-3", isUser && "flex-row-reverse")}
    >
      <div
        className={cn(
          "flex h-8 w-8 shrink-0 overflow-hidden items-center justify-center rounded-full",
          isUser
            ? "bg-accent text-accent-foreground"
            : "bg-black shadow-sm border border-white/5",
        )}
      >
        {isUser ? <User className="h-4 w-4" /> : <img src="/logo.png" alt="AI" className="h-full w-full object-cover scale-[2.2]" />}
      </div>

      <div className={cn("flex min-w-0 max-w-[85%] flex-col gap-2", isUser && "items-end")}>
        <div className="flex items-center gap-2 px-0.5">
          <span className="text-xs font-medium text-muted-foreground">
            {isUser ? "You" : "CodeAtlas"}
          </span>
          {agentMeta && (
            <span className="flex items-center gap-1 rounded-full bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-secondary-foreground">
              <agentMeta.icon className="h-2.5 w-2.5" />
              {agentMeta.label}
            </span>
          )}
          <span className="text-[10px] text-zinc-600">{formatTime(message.createdAt)}</span>
        </div>

        {isUser ? (
          <div className="rounded-2xl rounded-tr-sm bg-primary px-4 py-2.5 text-sm leading-relaxed text-primary-foreground shadow-sm">
            <p className="whitespace-pre-wrap">{message.content}</p>
          </div>
        ) : message.isPending ? (
          <div className="rounded-2xl rounded-tl-sm border border-white/5 bg-zinc-900/60 px-4 py-3">
            <ThinkingIndicator />
          </div>
        ) : (
          <div
            className={cn(
              "w-full",
              message.isError && "rounded-xl border border-red-500/20 bg-red-500/5 px-4 py-3",
            )}
          >
            <MarkdownMessage
              content={message.content}
              streaming={message.isStreaming}
              className={message.isError ? "prose-p:text-red-300" : undefined}
            />
          </div>
        )}

        {message.sources && message.sources.length > 0 && (
          <SourceReferences sources={message.sources} />
        )}
      </div>
    </motion.div>
  );
}
