import { AnimatePresence, motion } from "framer-motion";
import { ChevronRight, Folder, FolderOpen } from "lucide-react";
import { memo } from "react";

import { fileIcon } from "@/lib/file-meta";
import type { TreeEntry } from "@/lib/build-tree";
import { cn } from "@/lib/utils";

interface TreeNodeProps {
  entry: TreeEntry;
  depth: number;
  expanded: Set<string>;
  selectedPath: string | null;
  onToggle: (path: string) => void;
  onSelect: (path: string) => void;
}

function TreeNodeImpl({
  entry,
  depth,
  expanded,
  selectedPath,
  onToggle,
  onSelect,
}: TreeNodeProps) {
  const indent = 8 + depth * 12;

  if (entry.type === "dir") {
    const isOpen = expanded.has(entry.path);
    return (
      <div>
        <button
          onClick={() => onToggle(entry.path)}
          style={{ paddingLeft: indent }}
          className="group flex w-full items-center gap-1.5 rounded-md py-[3px] pr-2 text-left text-[13px] text-zinc-300 transition-colors hover:bg-white/[0.04]"
        >
          <motion.span
            animate={{ rotate: isOpen ? 90 : 0 }}
            transition={{ duration: 0.15 }}
            className="text-zinc-500"
          >
            <ChevronRight className="h-3.5 w-3.5" />
          </motion.span>
          {isOpen ? (
            <FolderOpen className="h-4 w-4 shrink-0 text-blue-400/80" />
          ) : (
            <Folder className="h-4 w-4 shrink-0 text-blue-400/60" />
          )}
          <span className="truncate font-medium">{entry.name}</span>
          <span className="ml-auto shrink-0 pl-1 text-[10px] tabular-nums text-zinc-600 opacity-0 transition-opacity group-hover:opacity-100">
            {entry.fileCount}
          </span>
        </button>

        <AnimatePresence initial={false}>
          {isOpen && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.18, ease: "easeOut" }}
              className="overflow-hidden"
            >
              {entry.children.map((child) => (
                <TreeNode
                  key={child.path}
                  entry={child}
                  depth={depth + 1}
                  expanded={expanded}
                  selectedPath={selectedPath}
                  onToggle={onToggle}
                  onSelect={onSelect}
                />
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }

  const { icon: Icon, color } = fileIcon(entry.path);
  const active = selectedPath === entry.path;
  return (
    <button
      onClick={() => onSelect(entry.path)}
      style={{ paddingLeft: indent + 18 }}
      className={cn(
        "flex w-full items-center gap-1.5 rounded-md py-[3px] pr-2 text-left text-[13px] transition-colors",
        active
          ? "bg-blue-500/15 text-blue-100"
          : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200",
      )}
    >
      <Icon className={cn("h-4 w-4 shrink-0", active ? "text-blue-300" : color)} />
      <span className="truncate">{entry.name}</span>
    </button>
  );
}

export const TreeNode = memo(TreeNodeImpl);
