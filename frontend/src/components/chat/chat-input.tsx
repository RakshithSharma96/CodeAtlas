import { SendHorizontal, Square } from "lucide-react";
import { useRef, useState, type KeyboardEvent } from "react";

import { AgentSelector } from "@/components/chat/agent-selector";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { AgentType } from "@/types/chat";

export function ChatInput({
  onSend,
  onStop,
  isStreaming = false,
  agent = "repository",
  onAgentChange,
  disabled,
}: {
  onSend: (question: string) => void;
  onStop?: () => void;
  isStreaming?: boolean;
  agent?: AgentType;
  onAgentChange?: (agent: AgentType) => void;
  disabled?: boolean;
}) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  function submit() {
    if (!value.trim() || disabled || isStreaming) return;
    onSend(value);
    setValue("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <div className="border-t border-border bg-background/80 p-4 backdrop-blur-xl">
      <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-border bg-card/80 p-2 shadow-lg transition-colors focus-within:border-primary/50">
        {onAgentChange && (
          <AgentSelector value={agent} onChange={onAgentChange} disabled={disabled || isStreaming} />
        )}
        <Textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            e.target.style.height = "auto";
            e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
          }}
          onKeyDown={handleKeyDown}
          placeholder="Ask about this repository…"
          rows={1}
          disabled={disabled || isStreaming}
          className="max-h-40 min-h-[2.5rem] flex-1 resize-none border-none bg-transparent px-2 py-1.5 shadow-none focus-visible:ring-0"
        />
        {isStreaming && onStop ? (
          <Button
            size="icon"
            variant="secondary"
            className="h-9 w-9 shrink-0 rounded-xl"
            onClick={onStop}
          >
            <Square className="h-4 w-4 fill-current" />
          </Button>
        ) : (
          <Button
            size="icon"
            className="h-9 w-9 shrink-0 rounded-xl"
            disabled={disabled || !value.trim()}
            onClick={submit}
          >
            <SendHorizontal className="h-4 w-4" />
          </Button>
        )}
      </div>
      <p className="mx-auto mt-2 max-w-3xl text-center text-[11px] text-muted-foreground">
        CodeAtlas answers are grounded in retrieved code — it may say it can&apos;t determine
        something rather than guess.
      </p>
    </div>
  );
}
