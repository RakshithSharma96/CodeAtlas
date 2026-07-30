import { ArrowLeft, CircleDot, Github, Layers } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { StatusBadge } from "@/components/repository/status-badge";
import { formatBytes, prettyLanguage } from "@/lib/file-meta";
import { cn } from "@/lib/utils";
import type { RepositoryStatus } from "@/types/repository";
import type { FileNode, RepositoryOverview } from "@/types/workspace";

function inferFramework(files: FileNode[]): string | null {
  const paths = files.map((f) => f.path.toLowerCase());
  const has = (needle: string) => paths.some((p) => p.includes(needle));
  if (has("next.config")) return "Next.js";
  if (has("vite.config")) return "Vite + React";
  if (has("nuxt.config")) return "Nuxt";
  if (has("angular.json")) return "Angular";
  if (has("svelte.config")) return "Svelte";
  if (has("fastapi") || (has("app/main.py") && has("requirements.txt")))
    return "FastAPI";
  if (has("manage.py")) return "Django";
  if (has("app/controllers") && has("gemfile")) return "Rails";
  if (has("pom.xml") || has("build.gradle")) return "Spring / JVM";
  if (has("go.mod")) return "Go module";
  if (has("cargo.toml")) return "Rust / Cargo";
  if (has("package.json")) return "Node.js";
  return null;
}

function shortDate(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "—";
  }
}

export function RepoOverview({
  overview,
  files,
}: {
  overview: RepositoryOverview;
  files: FileNode[];
}) {
  const navigate = useNavigate();
  const framework = inferFramework(files);
  const repoName = overview.name.replace(/\.(zip|git)$/i, "");

  return (
    <div className="border-b border-border px-4 pb-4 pt-4">
      <button
        onClick={() => navigate("/dashboard")}
        className="mb-3 flex items-center gap-1.5 text-[11px] text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3 w-3" />
        Repositories
      </button>

      <div className="flex items-start gap-2.5">
        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-secondary ring-1 ring-border shadow-inner">
          <Layers className="h-4 w-4 text-secondary-foreground" />
        </div>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-[15px] font-semibold text-foreground tracking-tight" title={repoName}>
            {repoName}
          </h1>
          <div className="mt-1 flex items-center gap-2">
            <StatusBadge status={overview.status as RepositoryStatus} />
          </div>
        </div>
      </div>

      {overview.source_url && (
        <a
          href={overview.source_url}
          target="_blank"
          rel="noreferrer"
          className="mt-3 flex items-center gap-1.5 truncate text-[11px] text-muted-foreground transition-colors hover:text-foreground"
        >
          <Github className="h-3 w-3 shrink-0" />
          <span className="truncate">
            {overview.source_url.replace(/^https?:\/\//, "")}
          </span>
        </a>
      )}

      {/* Stat grid */}
      <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-[11px]">
        <Stat label="Language" value={prettyLanguage(overview.primary_language)} />
        <Stat label="Framework" value={framework ?? "—"} />
        <Stat label="Indexed files" value={overview.total_files.toLocaleString()} />
        <Stat label="Chunks" value={overview.total_chunks.toLocaleString()} />
        <Stat label="Size" value={formatBytes(overview.total_size_bytes)} />
        <Stat
          label="Backend"
          value={overview.embedding_backend || "—"}
          title={overview.embedding_model}
        />
      </dl>

      <div className="mt-3 flex items-center gap-1.5 text-[10.5px] text-muted-foreground">
        <CircleDot className="h-3 w-3" />
        Last indexed {shortDate(overview.last_indexed)}
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  title,
}: {
  label: string;
  value: string;
  title?: string;
}) {
  return (
    <div className="min-w-0" title={title}>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className={cn("mt-0.5 truncate font-medium text-foreground")}>{value}</dd>
    </div>
  );
}
