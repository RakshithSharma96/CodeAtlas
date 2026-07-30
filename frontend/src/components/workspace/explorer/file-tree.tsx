import { Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { TreeNode } from "@/components/workspace/explorer/tree-node";
import { useWorkspace } from "@/components/workspace/workspace-provider";
import { ancestorDirs, buildTree } from "@/lib/build-tree";
import { baseName, dirName, fileIcon } from "@/lib/file-meta";
import { cn } from "@/lib/utils";
import type { FileNode } from "@/types/workspace";

export function FileTree({ files }: { files: FileNode[] }) {
  const { selectedPath, selectFile } = useWorkspace();
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  const tree = useMemo(() => buildTree(files), [files]);

  // Reveal the selected file by expanding its ancestor directories. Runs when
  // selection changes from outside (citations), not just from tree clicks.
  useEffect(() => {
    if (!selectedPath) return;
    setExpanded((prev) => {
      const next = new Set(prev);
      for (const dir of ancestorDirs(selectedPath)) next.add(dir);
      return next;
    });
  }, [selectedPath]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return null;
    return files
      .filter((f) => f.path.toLowerCase().includes(q))
      .slice(0, 200);
  }, [files, query]);

  function toggle(path: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {}
      <div className="px-3 pb-2">
        <div className="flex items-center gap-2 rounded-lg border border-white/5 bg-white/[0.03] px-2.5 py-1.5 focus-within:border-blue-500/40">
          <Search className="h-3.5 w-3.5 shrink-0 text-zinc-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search files…"
            className="min-w-0 flex-1 bg-transparent text-[13px] text-zinc-200 placeholder:text-zinc-600 focus:outline-none"
          />
          {query && (
            <button
              onClick={() => setQuery("")}
              className="text-zinc-500 hover:text-zinc-300"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {}
      <div className="ca-scroll-thin min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        {results ? (
          results.length === 0 ? (
            <p className="px-3 py-6 text-center text-xs text-zinc-600">
              No files match “{query}”.
            </p>
          ) : (
            <div className="space-y-px">
              {results.map((f) => (
                <SearchResultRow
                  key={f.path}
                  file={f}
                  active={selectedPath === f.path}
                  onSelect={() => selectFile(f.path)}
                />
              ))}
            </div>
          )
        ) : tree.length === 0 ? (
          <p className="px-3 py-6 text-center text-xs text-zinc-600">
            No indexed files yet.
          </p>
        ) : (
          tree.map((entry) => (
            <TreeNode
              key={entry.path}
              entry={entry}
              depth={0}
              expanded={expanded}
              selectedPath={selectedPath}
              onToggle={toggle}
              onSelect={selectFile}
            />
          ))
        )}
      </div>
    </div>
  );
}

function SearchResultRow({
  file,
  active,
  onSelect,
}: {
  file: FileNode;
  active: boolean;
  onSelect: () => void;
}) {
  const { icon: Icon, color } = fileIcon(file.path);
  const dir = dirName(file.path);
  return (
    <button
      onClick={onSelect}
      className={cn(
        "flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left transition-colors",
        active ? "bg-blue-500/15" : "hover:bg-white/[0.04]",
      )}
    >
      <Icon className={cn("h-4 w-4 shrink-0", active ? "text-blue-300" : color)} />
      <span className="min-w-0">
        <span
          className={cn(
            "block truncate text-[13px]",
            active ? "text-blue-100" : "text-zinc-200",
          )}
        >
          {baseName(file.path)}
        </span>
        {dir && (
          <span className="block truncate text-[11px] text-zinc-600">{dir}</span>
        )}
      </span>
    </button>
  );
}
