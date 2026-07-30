import { ArrowUpRight, FileCode2 } from "lucide-react";

import { useWorkspace } from "@/components/workspace/workspace-provider";
import { cn } from "@/lib/utils";
import type { SourceChunk } from "@/types/chat";

function confidenceStyle(score: number): { label: string; cls: string } {
  const pct = Math.round(score * 100);
  if (score >= 0.6) return { label: `${pct}%`, cls: "text-emerald-500" };
  if (score >= 0.4) return { label: `${pct}%`, cls: "text-primary" };
  return { label: `${pct}%`, cls: "text-muted-foreground" };
}

function fileName(path: string): string {
  const segs = path.split("/");
  return segs[segs.length - 1] || path;
}

export function SourceReferences({ sources }: { sources: SourceChunk[] }) {
  const { openFile, selectedPath } = useWorkspace();

  if (!sources.length) return null;

  return (
    <div className="mt-1 w-full">
      <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
        <FileCode2 className="h-3 w-3" />
        {sources.length} source{sources.length > 1 ? "s" : ""}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {sources.map((source, i) => {
          const conf = confidenceStyle(source.score);
          const active = selectedPath === source.file_path;
          return (
            <div key={`${source.file_path}-${i}`} className="group/chip relative">
              <button
                type="button"
                onClick={() =>
                  openFile({
                    path: source.file_path,
                    highlight: {
                      start: source.start_line,
                      end: source.end_line,
                    },
                  })
                }
                className={cn(
                  "flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs transition-colors",
                  active
                    ? "border-border bg-accent text-accent-foreground shadow-sm"
                    : "border-border/50 bg-secondary/20 text-muted-foreground hover:bg-secondary/50 hover:text-foreground",
                )}
              >
                <FileCode2 className="h-3.5 w-3.5 shrink-0 text-primary" />
                <span className="max-w-[180px] truncate font-medium">
                  {fileName(source.file_path)}
                </span>
                <span className={cn("shrink-0 tabular-nums", conf.cls)}>{conf.label}</span>
                <ArrowUpRight className="h-3 w-3 shrink-0 text-muted-foreground transition-colors group-hover/chip:text-foreground" />
              </button>

              {}
              <div className="pointer-events-none absolute bottom-full left-0 z-20 mb-1.5 hidden whitespace-nowrap rounded-md border border-border bg-popover px-2 py-1 text-[11px] text-popover-foreground shadow-xl group-hover/chip:block">
                {source.file_path}
                <span className="ml-1.5 text-muted-foreground">
                  L{source.start_line}–{source.end_line}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
