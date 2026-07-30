import { Code2, PanelRight } from "lucide-react";
import { useEffect, useState } from "react";

import {
  ConversationWidget,
  ReferencedFilesWidget,
  SummaryWidget,
  type CitedFile,
} from "@/components/workspace/context/context-widgets";
import { FileInspector } from "@/components/workspace/inspector/file-inspector";
import { useWorkspace } from "@/components/workspace/workspace-provider";
import { cn } from "@/lib/utils";
import type { FileNode, RepositoryOverview } from "@/types/workspace";

type Mode = "inspector" | "context";

export function RightPanel({
  overview,
  files,
  citedFiles,
  messageCount,
  lastQuestion,
}: {
  overview: RepositoryOverview | undefined;
  files: FileNode[];
  citedFiles: CitedFile[];
  messageCount: number;
  lastQuestion: string | null;
}) {
  const { selectedPath, openNonce } = useWorkspace();
  const [mode, setMode] = useState<Mode>("context");

  
  useEffect(() => {
    if (selectedPath) setMode("inspector");
  }, [openNonce, selectedPath]);

  return (
    <div className="flex h-full flex-col">
      {}
      <div className="flex shrink-0 items-center gap-1 border-b border-border px-3 py-2">
        <SegButton
          active={mode === "inspector"}
          onClick={() => setMode("inspector")}
          icon={Code2}
          label="Inspector"
        />
        <SegButton
          active={mode === "context"}
          onClick={() => setMode("context")}
          icon={PanelRight}
          label="Context"
        />
      </div>

      <div className="min-h-0 flex-1 overflow-hidden">
        {mode === "inspector" ? (
          <FileInspector />
        ) : (
          <div className="ca-scroll-thin h-full overflow-y-auto">
            {overview && <SummaryWidget overview={overview} files={files} />}
            <ReferencedFilesWidget files={citedFiles} />
            <ConversationWidget
              messageCount={messageCount}
              lastQuestion={lastQuestion}
            />
          </div>
        )}
      </div>
    </div>
  );
}

function SegButton({
  active,
  onClick,
  icon: Icon,
  label,
}: {
  active: boolean;
  onClick: () => void;
  icon: typeof Code2;
  label: string;
}) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-[12px] font-medium transition-colors",
        active
          ? "bg-accent text-accent-foreground shadow-sm"
          : "text-muted-foreground hover:bg-accent/50 hover:text-accent-foreground",
      )}
    >
      <Icon className="h-3.5 w-3.5" />
      {label}
    </button>
  );
}
