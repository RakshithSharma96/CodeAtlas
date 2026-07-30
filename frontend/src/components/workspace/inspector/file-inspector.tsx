import { motion } from "framer-motion";
import {
  AlertTriangle,
  Check,
  Copy,
  FileSearch,
  Info,
  Loader2,
  Maximize2,
  Minimize2,
  X,
} from "lucide-react";
import { useState } from "react";

import { Breadcrumb } from "@/components/workspace/inspector/breadcrumb";
import { MonacoViewer } from "@/components/workspace/inspector/monaco-viewer";
import { useWorkspace } from "@/components/workspace/workspace-provider";
import { useFileContent } from "@/hooks/use-file-content";
import { baseName, prettyLanguage } from "@/lib/file-meta";
import { cn } from "@/lib/utils";

export function FileInspector({ fullscreen = false }: { fullscreen?: boolean }) {
  const { repositoryId, selectedPath, highlight, openNonce, clearSelection } =
    useWorkspace();
  const { data: file, isLoading, isError } = useFileContent(
    repositoryId,
    selectedPath,
  );
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);

  if (!selectedPath) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
        <FileSearch className="h-6 w-6 text-zinc-700" />
        <p className="text-sm text-zinc-500">No file open</p>
        <p className="max-w-[220px] text-xs text-zinc-600">
          Pick a file in the explorer, or click a citation in an answer to jump
          straight to the referenced lines.
        </p>
      </div>
    );
  }

  async function copyAll() {
    if (!file) return;
    try {
      await navigator.clipboard.writeText(file.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
          }
  }

  const gapCount = file ? Math.max(0, file.ranges.length - 1) : 0;

  const body = (
    <div className="flex h-full min-h-0 flex-col bg-[#0a0a0c]">
      {}
      <div className="shrink-0 border-b border-white/5 px-3 py-2">
        <div className="flex items-center gap-2">
          <span className="min-w-0 flex-1 truncate text-[13px] font-medium text-zinc-100">
            {baseName(selectedPath)}
          </span>
          {file?.language && (
            <span className="shrink-0 rounded bg-white/5 px-1.5 py-0.5 text-[10px] font-medium text-zinc-400">
              {prettyLanguage(file.language)}
            </span>
          )}
          <button
            onClick={copyAll}
            disabled={!file}
            title="Copy file"
            className="flex h-6 w-6 items-center justify-center rounded text-zinc-500 transition-colors hover:bg-white/5 hover:text-zinc-200 disabled:opacity-40"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-emerald-400" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
          </button>
          <button
            onClick={() => setExpanded((e) => !e)}
            title={expanded ? "Exit fullscreen" : "Expand"}
            className="flex h-6 w-6 items-center justify-center rounded text-zinc-500 transition-colors hover:bg-white/5 hover:text-zinc-200"
          >
            {expanded ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
          {!fullscreen && (
            <button
              onClick={clearSelection}
              title="Close"
              className="flex h-6 w-6 items-center justify-center rounded text-zinc-500 transition-colors hover:bg-white/5 hover:text-zinc-200"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
        <div className="mt-1.5">
          <Breadcrumb path={selectedPath} />
        </div>
      </div>

      {}
      {file && !file.complete && (
        <div className="flex shrink-0 items-center gap-1.5 border-b border-blue-500/20 bg-blue-500/10 px-3 py-1.5 text-[11px] text-blue-300/90">
          <Info className="h-3 w-3 shrink-0" />
          Non-structural code was omitted to optimize search relevance. Reconstructed from {file.chunk_count} indexed chunk
          {file.chunk_count > 1 ? "s" : ""}
          {gapCount > 0 && ` · ${gapCount} gap${gapCount > 1 ? "s" : ""}`}
        </div>
      )}

      {/* Body */}
      <div className="min-h-0 flex-1">
        {isLoading ? (
          <div className="flex h-full items-center justify-center">
            <Loader2 className="h-4 w-4 animate-spin text-zinc-600" />
          </div>
        ) : isError || !file ? (
          <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
            <AlertTriangle className="h-5 w-5 text-zinc-700" />
            <p className="text-sm text-zinc-500">This file isn’t in the index</p>
            <p className="max-w-[220px] text-xs text-zinc-600">
              Only files that produced embedded chunks can be inspected.
            </p>
          </div>
        ) : (
          <MonacoViewer file={file} highlight={highlight} openNonce={openNonce} />
        )}
      </div>
    </div>
  );

  if (expanded) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className={cn(
          "fixed inset-0 z-50 bg-zinc-950/95 backdrop-blur-sm",
          "flex flex-col p-4 sm:p-8",
        )}
      >
        <div className="mx-auto flex h-full w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-white/10 shadow-2xl">
          {body}
        </div>
      </motion.div>
    );
  }

  return body;
}
