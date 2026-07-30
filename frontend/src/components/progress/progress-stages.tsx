import { AnimatePresence, motion } from "framer-motion";
import { Check, Loader2 } from "lucide-react";

import type { RepositoryStatus } from "@/types/repository";
import { PIPELINE_STAGES, stageIndex } from "@/utils/status";


export function ProgressStages({
  status,
  statusMessage,
}: {
  status: RepositoryStatus;
  statusMessage?: string | null;
}) {
  const currentIndex = stageIndex(status);
  const total = PIPELINE_STAGES.length - 1; 
  const percent = status === "failed" ? 100 : Math.min(100, (currentIndex / total) * 100);

  return (
    <div className="space-y-3">
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
        <motion.div
          className={`h-full rounded-full ${status === "failed" ? "bg-red-500" : "bg-gradient-to-r from-blue-500 to-indigo-400"}`}
          initial={{ width: 0 }}
          animate={{ width: `${percent}%` }}
          transition={{ duration: 0.6, ease: "easeOut" }}
        />
      </div>

      <ul className="space-y-1.5">
        {PIPELINE_STAGES.map((stage, i) => {
          const done = status !== "failed" && i < currentIndex;
          const active = status !== "failed" && i === currentIndex && status !== "ready";
          const isReadyRow = stage.key === "ready" && status === "ready";

          return (
            <li key={stage.key} className="flex items-center gap-2 text-xs">
              <span className="flex h-4 w-4 items-center justify-center">
                <AnimatePresence mode="wait" initial={false}>
                  {done || isReadyRow ? (
                    <motion.span
                      key="done"
                      initial={{ scale: 0.5, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      className="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400"
                    >
                      <Check className="h-3 w-3" />
                    </motion.span>
                  ) : active ? (
                    <motion.span key="active" className="text-blue-400">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    </motion.span>
                  ) : (
                    <motion.span
                      key="pending"
                      className="h-2 w-2 rounded-sm border border-zinc-700"
                    />
                  )}
                </AnimatePresence>
              </span>
              <span
                className={
                  done || isReadyRow
                    ? "text-zinc-300"
                    : active
                      ? "font-medium text-blue-300"
                      : "text-zinc-600"
                }
              >
                {stage.label}
              </span>
            </li>
          );
        })}
      </ul>

      {status === "failed" && (
        <p className="text-xs text-red-400">{statusMessage ?? "Indexing failed."}</p>
      )}
    </div>
  );
}
