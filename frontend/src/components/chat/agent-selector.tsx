import { motion, AnimatePresence } from "framer-motion";
import {
  BookOpen,
  Check,
  ChevronDown,
  Code2,
  FolderGit2,
  GraduationCap,
  Layers,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";
import type { AgentType } from "@/types/chat";

interface AgentMeta {
  id: AgentType;
  label: string;
  icon: LucideIcon;
  tagline: string;
}

export const AGENTS: AgentMeta[] = [
  {
    id: "repository",
    label: "Repository",
    icon: FolderGit2,
    tagline: "Grounded answers about this repo's code",
  },
  {
    id: "knowledge",
    label: "Knowledge",
    icon: BookOpen,
    tagline: "General programming — no repo retrieval",
  },
  {
    id: "hybrid",
    label: "Hybrid",
    icon: Layers,
    tagline: "This repo + industry knowledge",
  },
  {
    id: "tutor",
    label: "Code Tutor",
    icon: GraduationCap,
    tagline: "Teaches step-by-step with examples",
  },
  {
    id: "generate",
    label: "Code Gen",
    icon: Code2,
    tagline: "Generates code on request",
  },
];

const AGENT_BY_ID = Object.fromEntries(AGENTS.map((a) => [a.id, a])) as Record<
  AgentType,
  AgentMeta
>;

export function AgentSelector({
  value,
  onChange,
  disabled = false,
}: {
  value: AgentType;
  onChange: (agent: AgentType) => void;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const active = AGENT_BY_ID[value] ?? AGENTS[0];
  const ActiveIcon = active.icon;

  useEffect(() => {
    if (!open) return;
    const onPointer = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={rootRef} className="relative shrink-0">
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen((v) => !v)}
        title="Choose an AI agent"
        className={cn(
          "flex h-9 items-center gap-1.5 rounded-xl border border-white/10 bg-zinc-900/80 px-2.5 text-xs font-medium text-zinc-300 transition-colors",
          "hover:border-blue-500/40 hover:text-zinc-100 disabled:cursor-not-allowed disabled:opacity-50",
        )}
      >
        <ActiveIcon className="h-3.5 w-3.5 text-blue-400" />
        <span className="hidden sm:inline">{active.label}</span>
        <ChevronDown
          className={cn("h-3.5 w-3.5 transition-transform", open && "rotate-180")}
        />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.98 }}
            transition={{ duration: 0.14, ease: "easeOut" }}
            className="absolute bottom-11 left-0 z-20 w-64 overflow-hidden rounded-xl border border-white/10 bg-zinc-900/95 p-1 shadow-2xl backdrop-blur-xl"
          >
            {AGENTS.map((agent) => {
              const Icon = agent.icon;
              const selected = agent.id === value;
              return (
                <button
                  key={agent.id}
                  type="button"
                  onClick={() => {
                    onChange(agent.id);
                    setOpen(false);
                  }}
                  className={cn(
                    "flex w-full items-start gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors",
                    selected ? "bg-blue-500/10" : "hover:bg-white/5",
                  )}
                >
                  <span
                    className={cn(
                      "mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md",
                      selected
                        ? "bg-blue-500/20 text-blue-300"
                        : "bg-white/5 text-zinc-400",
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5">
                      <span className="text-[13px] font-medium text-zinc-100">
                        {agent.label}
                      </span>
                      {selected && <Check className="h-3 w-3 text-blue-400" />}
                    </span>
                    <span className="block text-[11px] leading-snug text-zinc-500">
                      {agent.tagline}
                    </span>
                  </span>
                </button>
              );
            })}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
