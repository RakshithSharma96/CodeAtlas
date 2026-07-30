import { Loader2 } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { CenterWorkspace } from "@/components/workspace/center-workspace";
import { RepositoryExplorer } from "@/components/workspace/explorer/repository-explorer";
import { RightPanel } from "@/components/workspace/right-panel";
import { WorkspaceLayout } from "@/components/workspace/workspace-layout";
import { WorkspaceProvider } from "@/components/workspace/workspace-provider";
import type { CitedFile } from "@/components/workspace/context/context-widgets";
import { useChat } from "@/hooks/use-chat";
import { useOverview } from "@/hooks/use-overview";
import { useFileTree } from "@/hooks/use-file-tree";
import { useRepository } from "@/hooks/use-repository";
import type { AgentType } from "@/types/chat";

export default function WorkspacePage() {
  const { repositoryId } = useParams<{ repositoryId: string }>();
  const navigate = useNavigate();
  const { data: repository, isLoading, isError } = useRepository(repositoryId);

  const { messages, sendMessage, isSending, stopStreaming, clearChat } = useChat(
    repositoryId ?? "",
  );
  const [agent, setAgent] = useState<AgentType>("repository");
  const handleSend = useCallback(
    (question: string) => sendMessage(question, agent),
    [sendMessage, agent],
  );

  const isReady = repository?.status === "ready";
  const { data: overview } = useOverview(repositoryId, isReady);
  const { data: tree } = useFileTree(repositoryId, isReady);

  
  
  const citedFiles = useMemo<CitedFile[]>(() => {
    const map = new Map<string, CitedFile>();
    for (const message of messages) {
      if (!message.sources) continue;
      for (const source of message.sources) {
        const existing = map.get(source.file_path);
        if (!existing) {
          map.set(source.file_path, {
            path: source.file_path,
            language: source.language,
            bestScore: source.score,
            highlight: { start: source.start_line, end: source.end_line },
            count: 1,
          });
        } else {
          existing.count += 1;
          if (source.score > existing.bestScore) {
            existing.bestScore = source.score;
            existing.highlight = {
              start: source.start_line,
              end: source.end_line,
            };
          }
        }
      }
    }
    return [...map.values()].sort((a, b) => b.bestScore - a.bestScore);
  }, [messages]);

  const lastQuestion = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === "user") return messages[i].content;
    }
    return null;
  }, [messages]);

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center bg-zinc-950 text-zinc-500">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
    );
  }

  if (isError || !repository || !repositoryId) {
    return (
      <div className="flex h-screen flex-col items-center justify-center gap-3 bg-zinc-950 text-center">
        <p className="text-sm text-zinc-400">Repository not found.</p>
        <button
          onClick={() => navigate("/dashboard")}
          className="text-sm text-blue-400 hover:underline"
        >
          Back to repositories
        </button>
      </div>
    );
  }

  return (
    <WorkspaceProvider repositoryId={repositoryId}>
      <WorkspaceLayout
        left={<RepositoryExplorer repository={repository} />}
        center={
          <CenterWorkspace
            repository={repository}
            messages={messages}
            onSend={handleSend}
            onStop={stopStreaming}
            isSending={isSending}
            onClear={clearChat}
            agent={agent}
            onAgentChange={setAgent}
          />
        }
        right={
          <RightPanel
            overview={overview}
            files={tree?.files ?? []}
            citedFiles={citedFiles}
            messageCount={messages.length}
            lastQuestion={lastQuestion}
          />
        }
      />
    </WorkspaceProvider>
  );
}
