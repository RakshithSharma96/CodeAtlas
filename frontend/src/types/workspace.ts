
export type FileCategory =
  | "readme"
  | "docs"
  | "entrypoint"
  | "project_descriptor"
  | "config"
  | "auth"
  | "database"
  | "api"
  | "service"
  | "model"
  | "test"
  | "ci"
  | "lockfile"
  | "generated"
  | "source";

export interface RepositoryOverview {
  id: string;
  name: string;
  status: string;
  source_type: string;
  source_url: string | null;
  last_indexed: string | null;
  total_files: number;
  total_chunks: number;
  total_size_bytes: number;
  primary_language: string | null;
  languages: Record<string, number>;
  summary: string | null;
  embedding_backend: string;
  embedding_model: string;
}

export interface FileNode {
  path: string;
  language: string | null;
  category: FileCategory;
  chunk_count: number;
  indexed_lines: number;
}

export interface RepositoryTree {
  files: FileNode[];
  total: number;
}

export interface LineRange {
  start: number;
  end: number;
}

export interface FileContent {
  path: string;
  language: string | null;
  category: FileCategory;
  content: string;
  ranges: LineRange[];
  chunk_count: number;
  complete: boolean;
}

export interface OpenFileTarget {
  path: string;
    highlight?: LineRange;
}
