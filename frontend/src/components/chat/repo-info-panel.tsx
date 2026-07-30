import { motion } from "framer-motion";
import { ArrowLeft, ExternalLink, FileArchive, Github } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { StatusBadge } from "@/components/repository/status-badge";
import type { Repository } from "@/types/repository";
import { formatDate, repositoryDisplayName } from "@/utils/status";

export function RepoInfoPanel({ repository }: { repository: Repository }) {
  const navigate = useNavigate();
  const SourceIcon = repository.source_type === "zip_upload" ? FileArchive : Github;

  return (
    <motion.div
      initial={{ opacity: 0, x: -12 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.3 }}
      className="flex h-full w-80 shrink-0 flex-col border-r border-white/5 bg-zinc-950/40 p-5"
    >
      <button
        onClick={() => navigate("/dashboard")}
        className="mb-6 flex items-center gap-1.5 text-xs text-zinc-500 transition-colors hover:text-zinc-200"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to repositories
      </button>

      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-white/5">
        <SourceIcon className="h-5 w-5 text-zinc-300" />
      </div>

      <h2 className="mb-1 text-base font-semibold text-zinc-100">
        {repositoryDisplayName(repository.name)}
      </h2>
      <div className="mb-4">
        <StatusBadge status={repository.status} />
      </div>

      {repository.source_url && (
        <a
          href={repository.source_url}
          target="_blank"
          rel="noreferrer"
          className="mb-4 flex items-center gap-1.5 text-xs text-zinc-500 hover:text-blue-400"
        >
          <ExternalLink className="h-3 w-3" />
          <span className="truncate">{repository.source_url.replace("https://", "")}</span>
        </a>
      )}

      <dl className="space-y-2.5 border-t border-white/5 pt-4 text-xs">
        <div className="flex justify-between">
          <dt className="text-zinc-500">Imported</dt>
          <dd className="text-zinc-300">{formatDate(repository.created_at)}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-zinc-500">Source</dt>
          <dd className="text-zinc-300">
            {repository.source_type === "github_url" ? "GitHub" : "ZIP upload"}
          </dd>
        </div>
      </dl>
    </motion.div>
  );
}
