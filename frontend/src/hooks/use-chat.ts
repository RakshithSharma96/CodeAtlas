import { useCallback, useEffect, useRef, useState } from "react";

import { askRepositoryQuestion } from "@/api/chat";
import { streamRepositoryQuestion } from "@/api/chat-stream";
import { ApiError } from "@/api/client";
import {
  clearConversation,
  loadConversation,
  saveConversation,
} from "@/lib/conversation-store";
import type { AgentType, ChatMessage } from "@/types/chat";

function generateId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

export function useChat(repositoryId: string) {
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    loadConversation(repositoryId),
  );
  const [isSending, setIsSending] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  
  useEffect(() => {
    setMessages(loadConversation(repositoryId));
  }, [repositoryId]);

  
  
  useEffect(() => {
    if (messages.some((m) => m.isStreaming || m.isPending)) return;
    saveConversation(repositoryId, messages);
  }, [repositoryId, messages]);

  const patchMessage = useCallback((id: string, patch: Partial<ChatMessage>) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...patch } : m)));
  }, []);

  const sendMessage = useCallback(
    async (question: string, agent?: AgentType) => {
      const trimmed = question.trim();
      if (!trimmed || isSending) return;

      const userMessage: ChatMessage = {
        id: generateId(),
        role: "user",
        content: trimmed,
        createdAt: Date.now(),
      };
      const pendingId = generateId();
      const pendingMessage: ChatMessage = {
        id: pendingId,
        role: "assistant",
        content: "",
        createdAt: Date.now(),
        agent,
        isPending: true,
      };

      setMessages((prev) => [...prev, userMessage, pendingMessage]);
      setIsSending(true);

      const controller = new AbortController();
      abortRef.current = controller;

      // --- Drip buffer ---
      // Tokens arrive from Groq at full API speed; we reveal them to the UI
      // at CHARS_PER_TICK chars every TICK_MS ms (~500 chars/sec) so generation
      // feels like natural fast typing instead of an instant dump.
      const CHARS_PER_TICK = 8;   // chars revealed per tick  (~500 chars/sec)
      const TICK_MS        = 16;  // ~60 fps

      let received     = "";  // full text received from API
      let displayedLen = 0;   // how many chars the UI currently shows
      let sawFirstToken = false;
      let drainTimer: ReturnType<typeof setInterval> | null = null;
      let isStreamClosed = false;

      function startDrain() {
        if (drainTimer) return;
        drainTimer = setInterval(() => {
          if (displayedLen >= received.length) {
            // If the buffer is fully drained and the server is done, finish up.
            if (isStreamClosed) {
              stopDrain(false);
              patchMessage(pendingId, {
                content: received,
                isPending: false,
                isStreaming: false,
              });
            }
            return;
          }
          displayedLen = Math.min(displayedLen + CHARS_PER_TICK, received.length);
          patchMessage(pendingId, { content: received.slice(0, displayedLen) });
        }, TICK_MS);
      }

      function stopDrain(flush = false) {
        if (drainTimer) { clearInterval(drainTimer); drainTimer = null; }
        if (flush) displayedLen = received.length;
      }
      // --- end drip buffer ---

      try {
        // Preferred path: real token streaming.
        await streamRepositoryQuestion(
          repositoryId,
          trimmed,
          agent,
          {
            onSources: (sources) => patchMessage(pendingId, { sources }),
            onToken: (delta) => {
              received += delta;
              if (!sawFirstToken) {
                sawFirstToken = true;
                patchMessage(pendingId, {
                  isPending: false,
                  isStreaming: true,
                  content: "",
                });
                startDrain();
              }
              // drip timer handles all subsequent content updates
            },
            onDone: () => {
              // Instead of flushing instantly, let the timer drain the rest naturally
              isStreamClosed = true;
            },
          },
          controller.signal,
        );
      } catch (streamErr) {
        if (controller.signal.aborted) {
          // Deliberate cancel — flush drip and keep whatever was displayed.
          stopDrain(true);
          patchMessage(pendingId, {
            content: received.slice(0, displayedLen) || "_(stopped)_",
            isPending: false,
            isStreaming: false,
          });
          setIsSending(false);
          abortRef.current = null;
          return;
        }

        stopDrain(true);

        
        
        if (!sawFirstToken) {
          try {
            const response = await askRepositoryQuestion(repositoryId, trimmed, agent);
            patchMessage(pendingId, {
              content: response.answer,
              sources: response.sources,
              isPending: false,
              isStreaming: false,
            });
          } catch (err) {
            const message =
              err instanceof ApiError
                ? err.message
                : "Something went wrong. Please try again.";
            patchMessage(pendingId, {
              content: message,
              isError: true,
              isPending: false,
              isStreaming: false,
            });
          }
        } else {
          
          const message =
            streamErr instanceof ApiError
              ? streamErr.message
              : "The response was interrupted. Please try again.";
          patchMessage(pendingId, {
            content: `${received}\n\n_${message}_`,
            isError: true,
            isPending: false,
            isStreaming: false,
          });
        }
      } finally {
        setIsSending(false);
        abortRef.current = null;
      }
    },
    [repositoryId, isSending, patchMessage],
  );
  
  

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const clearChat = useCallback(() => {
    clearConversation(repositoryId);
    setMessages([]);
  }, [repositoryId]);

  return { messages, sendMessage, isSending, stopStreaming, clearChat };
}
