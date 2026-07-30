import { motion } from "framer-motion";
import { ExternalLink, FileArchive, Github, MessageSquare, Trash2, Star } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { ProgressStages } from "@/components/progress/progress-stages";
import { StatusBadge } from "@/components/repository/status-badge";
import { Button } from "@/components/ui/button";
import { useDeleteRepository } from "@/hooks/use-repositories";
import type { Repository } from "@/types/repository";
import { formatDate, repositoryDisplayName } from "@/utils/status";

export function RepoCard({ repository }: { repository: Repository }) {
  const navigate = useNavigate();
  const deleteRepo = useDeleteRepository();
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  const isReady = repository.status === "ready";
  const isFailed = repository.status === "failed";
  const isIndexing = !isReady && !isFailed;
  const isZip = repository.source_type === "zip_upload";
  const SourceIcon = isZip ? FileArchive : Github;

  const metadata = repository.repo_metadata;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.98, y: 8 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.98 }}
      whileHover={{ y: -2 }}
      transition={{ duration: 0.2 }}
      className="group relative flex flex-col rounded-xl border border-border bg-card p-5 shadow-sm transition-shadow hover:shadow-md"
    >
      <div className="mb-3 flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-secondary text-secondary-foreground">
            <SourceIcon className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <h3 className="truncate text-sm font-semibold text-card-foreground">
              {repositoryDisplayName(repository.name)}
            </h3>
            <p className="truncate text-xs text-muted-foreground">{formatDate(repository.created_at)}</p>
          </div>
        </div>
        <StatusBadge status={repository.status} />
      </div>

      <div className="mb-4">
        {metadata?.description ? (
          <p className="line-clamp-2 text-sm text-muted-foreground">{metadata.description}</p>
        ) : (
          <p className="italic text-sm text-muted-foreground opacity-60">Not provided</p>
        )}
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-2 text-xs text-muted-foreground">
        {metadata?.primary_language && (
          <div className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-primary" />
            <span className="font-medium text-foreground">{metadata.primary_language}</span>
          </div>
        )}
        {metadata?.stars !== null && metadata?.stars !== undefined && (
          <div className="flex items-center gap-1">
            <Star className="h-3.5 w-3.5" />
            <span>{metadata.stars.toLocaleString()}</span>
          </div>
        )}
        {repository.source_url && (
          <a
            href={repository.source_url}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1 hover:text-foreground"
          >
            <ExternalLink className="h-3 w-3" />
            <span className="truncate max-w-[120px]">{repository.source_url.replace("https://", "").replace("github.com/", "")}</span>
          </a>
        )}
      </div>
      {isZip && repository.original_filename && (
        <div className="mb-3 flex items-center gap-1 text-xs text-muted-foreground">
          <FileArchive className="h-3 w-3 shrink-0" />
          <span className="truncate" title={repository.original_filename}>
            {repository.original_filename}
          </span>
        </div>
      )}

      {isIndexing && (
        <div className="mb-3 rounded-lg border border-border bg-muted/50 p-3">
          <ProgressStages status={repository.status} statusMessage={repository.status_message} />
        </div>
      )}

      {isFailed && (
        <p className="mb-3 rounded-lg border border-red-500/20 bg-red-500/5 p-2.5 text-xs text-red-400">
          {repository.status_message ?? "Indexing failed. Try importing again."}
        </p>
      )}

      <div className="mt-auto flex items-center gap-2 pt-2">
        <Button 
          className="mt-6 w-full gap-2 shadow-sm transition-transform hover:-translate-y-0.5" 
          disabled={!isReady}
          onClick={() => navigate(`/chat/${repository.id}`)}
        >
          <MessageSquare className="h-3.5 w-3.5" />
          Open Workspace
        </Button>

        {confirmingDelete ? (
          <div className="flex items-center gap-1">
            <Button
              size="sm"
              variant="destructive"
              disabled={deleteRepo.isPending}
              onClick={() => deleteRepo.mutate(repository.id)}
            >
              {deleteRepo.isPending ? "Deleting…" : "Confirm"}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setConfirmingDelete(false)}>
              Cancel
            </Button>
          </div>
        ) : (
          <Button
            size="icon"
            variant="ghost"
            className="h-9 w-9 shrink-0 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
            onClick={() => setConfirmingDelete(true)}
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        )}
      </div>
    </motion.div>
  );
}
