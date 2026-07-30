import { apiClient } from "@/api/client";
import type { AgentType, ChatResponse } from "@/types/chat";

export async function askRepositoryQuestion(
  repositoryId: string,
  question: string,
  agent?: AgentType,
): Promise<ChatResponse> {
  const { data } = await apiClient.post<ChatResponse>(`/repositories/${repositoryId}/chat`, {
    question,
    ...(agent ? { agent } : {}),
  });
  return data;
}
