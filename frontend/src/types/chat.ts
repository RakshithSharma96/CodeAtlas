
export type AgentType =
  | "repository"
  | "knowledge"
  | "hybrid"
  | "tutor"
  | "generate";

export interface ChatRequest {
  question: string;
    agent?: AgentType;
}

export interface SourceChunk {
  file_path: string;
  language: string | null;
  chunk_type: string;
  start_line: number;
  end_line: number;
  score: number;
  text_preview: string;
}

export interface ChatResponse {
  answer: string;
  sources: SourceChunk[];
  model: string;
  repository_id: string;
    agent?: AgentType;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
    createdAt: number;
  sources?: SourceChunk[];
    agent?: AgentType;
  isError?: boolean;
    isPending?: boolean;
    isStreaming?: boolean;
}
