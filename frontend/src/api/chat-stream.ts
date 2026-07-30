
import { ApiError, getStoredToken } from "@/api/client";
import type { AgentType, SourceChunk } from "@/types/chat";

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export interface StreamCallbacks {
  onSources?: (sources: SourceChunk[]) => void;
  onToken?: (delta: string) => void;
  onDone?: () => void;
}

interface SourcesEvent {
  type: "sources";
  sources: SourceChunk[];
}
interface TokenEvent {
  type: "token";
  value: string;
}
interface DoneEvent {
  type: "done";
}
interface ErrorEvent {
  type: "error";
  detail: string;
}
type StreamEvent = SourcesEvent | TokenEvent | DoneEvent | ErrorEvent;

export async function streamRepositoryQuestion(
  repositoryId: string,
  question: string,
  agent: AgentType | undefined,
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/repositories/${repositoryId}/chat/stream`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ question, ...(agent ? { agent } : {}) }),
      signal,
    },
  );

  if (!response.ok || !response.body) {
    
    let detail = `Request failed with status ${response.status}`;
    try {
      const data = (await response.json()) as { detail?: any };
      if (data?.detail) {
        if (Array.isArray(data.detail)) {
          detail = data.detail.map((d) => d?.msg || JSON.stringify(d)).join(", ");
        } else if (typeof data.detail === "object" && data.detail !== null) {
          detail = JSON.stringify(data.detail);
        } else {
          detail = String(data.detail);
        }
      }
    } catch {
          }
    throw new ApiError(response.status, detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const handleEvent = (evt: StreamEvent) => {
    switch (evt.type) {
      case "sources":
        callbacks.onSources?.(evt.sources);
        break;
      case "token":
        callbacks.onToken?.(evt.value);
        break;
      case "done":
        callbacks.onDone?.();
        break;
      case "error":
        throw new ApiError(503, evt.detail);
    }
  };

  const processBuffer = () => {
    
    let sepIndex: number;
    while ((sepIndex = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, sepIndex);
      buffer = buffer.slice(sepIndex + 2);
      for (const line of frame.split("\n")) {
        const trimmed = line.trimStart();
        if (!trimmed.startsWith("data:")) continue;
        const jsonStr = trimmed.slice(5).trim();
        if (!jsonStr) continue;
        try {
          handleEvent(JSON.parse(jsonStr) as StreamEvent);
        } catch (err) {
          if (err instanceof ApiError) throw err;
                  }
      }
    }
  };

  
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    processBuffer();
  }
  
  buffer += "\n\n";
  processBuffer();
}
