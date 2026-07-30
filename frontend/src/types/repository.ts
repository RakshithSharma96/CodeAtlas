
export type RepositoryStatus =
  | "pending"
  | "extracting"
  | "parsing"
  | "embedding"
  | "ready"
  | "failed";

export type RepositorySourceType = "zip_upload" | "github_url";

export interface RepositoryMetadata {
  primary_language: string | null;
  summary: string | null;
  description: string | null;
  stars: number | null;
  frameworks: string | null;
}

export interface Repository {
  id: string;
  name: string;
  source_type: RepositorySourceType;
  original_filename: string | null;
  source_url: string | null;
  status: RepositoryStatus;
  status_message: string | null;
  qdrant_collection_name: string;
  repo_metadata: RepositoryMetadata | null;
  created_at: string;
  updated_at: string;
}

export interface RepositoryListResponse {
  repositories: Repository[];
  total: number;
}

export interface RepositoryImportPayload {
  url: string;
}

export const IN_PROGRESS_STATUSES: RepositoryStatus[] = [
  "pending",
  "extracting",
  "parsing",
  "embedding",
];
