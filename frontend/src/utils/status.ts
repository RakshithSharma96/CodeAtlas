import type { RepositoryStatus } from "@/types/repository";

export const STATUS_LABEL: Record<RepositoryStatus, string> = {
  pending: "Pending",
  extracting: "Cloning",
  parsing: "Parsing",
  embedding: "Embedding",
  ready: "Ready",
  failed: "Failed",
};

export const STATUS_BADGE_CLASSES: Record<RepositoryStatus, string> = {
  pending: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  extracting: "bg-blue-500/15 text-blue-400 border-blue-500/30",
  parsing: "bg-blue-500/15 text-blue-400 border-blue-500/30",
  embedding: "bg-blue-500/15 text-blue-400 border-blue-500/30",
  ready: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  failed: "bg-red-500/15 text-red-400 border-red-500/30",
};

export const STATUS_DOT_CLASSES: Record<RepositoryStatus, string> = {
  pending: "bg-amber-400",
  extracting: "bg-blue-400",
  parsing: "bg-blue-400",
  embedding: "bg-blue-400",
  ready: "bg-emerald-400",
  failed: "bg-red-400",
};

export const PIPELINE_STAGES: { key: RepositoryStatus; label: string }[] = [
  { key: "pending", label: "Queued" },
  { key: "extracting", label: "Clone repository" },
  { key: "parsing", label: "Parse & chunk files" },
  { key: "embedding", label: "Generate embeddings" },
  { key: "ready", label: "Ready" },
];

export function stageIndex(status: RepositoryStatus): number {
  if (status === "failed") return -1;
  return PIPELINE_STAGES.findIndex((s) => s.key === status);
}

export function formatDate(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function repositoryDisplayName(name: string): string {
  return name.replace(/\.git$/, "");
}
