import { AnimatePresence, motion } from "framer-motion";
import { ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";

import { useWorkspace } from "@/components/workspace/workspace-provider";
import {
  EXTRA_GROUPS,
  STRUCTURE_GROUPS,
  baseName,
  extraGroupForPath,
  fileIcon,
} from "@/lib/file-meta";
import { cn } from "@/lib/utils";
import type { FileNode } from "@/types/workspace";

interface Group {
  key: string;
  label: string;
  icon: (typeof STRUCTURE_GROUPS)[number]["icon"];
  color: string;
  files: FileNode[];
}

export function StructureGroups({ files }: { files: FileNode[] }) {
  const groups = useMemo(() => buildGroups(files), [files]);

  if (groups.length === 0) return null;

  return (
    <div className="border-b border-white/5 px-2 py-3">
      <p className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-600">
        Repository structure
      </p>
      <div className="space-y-0.5">
        {groups.map((group) => (
          <GroupRow key={group.key} group={group} />
        ))}
      </div>
    </div>
  );
}

function GroupRow({ group }: { group: Group }) {
  const [open, setOpen] = useState(false);
  const { selectedPath, selectFile } = useWorkspace();
  const Icon = group.icon;

  return (
    <div>
      <button
        onClick={() => setOpen((o) => !o)}
        className="group flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-white/[0.04]"
      >
        <motion.span
          animate={{ rotate: open ? 90 : 0 }}
          transition={{ duration: 0.15 }}
          className="text-zinc-600"
        >
          <ChevronRight className="h-3.5 w-3.5" />
        </motion.span>
        <Icon className={cn("h-4 w-4 shrink-0", group.color)} />
        <span className="text-[13px] font-medium text-zinc-300">{group.label}</span>
        <span className="ml-auto text-[10px] tabular-nums text-zinc-600">
          {group.files.length}
        </span>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="overflow-hidden"
          >
            {group.files.slice(0, 40).map((file) => {
              const { icon: FIcon, color } = fileIcon(file.path);
              const active = selectedPath === file.path;
              return (
                <button
                  key={file.path}
                  onClick={() => selectFile(file.path)}
                  title={file.path}
                  className={cn(
                    "flex w-full items-center gap-1.5 rounded-md py-[3px] pl-9 pr-2 text-left text-[12.5px] transition-colors",
                    active
                      ? "bg-blue-500/15 text-blue-100"
                      : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200",
                  )}
                >
                  <FIcon className={cn("h-3.5 w-3.5 shrink-0", active ? "text-blue-300" : color)} />
                  <span className="truncate">{baseName(file.path)}</span>
                </button>
              );
            })}
            {group.files.length > 40 && (
              <p className="py-1 pl-9 text-[11px] text-zinc-600">
                +{group.files.length - 40} more
              </p>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function buildGroups(files: FileNode[]): Group[] {
  const groups: Group[] = [];

  for (const def of STRUCTURE_GROUPS) {
    const matched = files.filter((f) => def.categories.includes(f.category));
    if (matched.length) {
      groups.push({
        key: def.key,
        label: def.label,
        icon: def.icon,
        color: def.color,
        files: matched,
      });
    }
  }

  
  
  const claimed = new Set(groups.flatMap((g) => g.files.map((f) => f.path)));
  for (const def of EXTRA_GROUPS) {
    const matched = files.filter(
      (f) => !claimed.has(f.path) && extraGroupForPath(f.path) === def.key,
    );
    if (matched.length) {
      groups.push({
        key: def.key,
        label: def.label,
        icon: def.icon,
        color: def.color,
        files: matched,
      });
    }
  }

  return groups;
}
