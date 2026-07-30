import { apiClient } from "@/api/client";
import type { Repository, RepositoryListResponse } from "@/types/repository";

export async function listRepositoriesRequest(): Promise<RepositoryListResponse> {
  const { data } = await apiClient.get<RepositoryListResponse>("/repositories");
  return data;
}

export async function getRepositoryRequest(id: string): Promise<Repository> {
  const { data } = await apiClient.get<Repository>(`/repositories/${id}`);
  return data;
}

export async function importRepositoryRequest(url: string): Promise<Repository> {
  const { data } = await apiClient.post<Repository>("/repositories/import", { url });
  return data;
}

export async function uploadRepositoryRequest(
  file: File,
  onProgress?: (percent: number) => void,
): Promise<Repository> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post<Repository>("/repositories/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (event) => {
      if (!onProgress) return;
      
      const total = event.total ?? file.size;
      if (total > 0) {
        onProgress(Math.min(100, Math.round((event.loaded / total) * 100)));
      }
    },
  });
  return data;
}

export async function deleteRepositoryRequest(id: string): Promise<void> {
  await apiClient.delete(`/repositories/${id}`);
}

export async function fetchGithubReposRequest(): Promise<any[]> {
  const { data } = await apiClient.get<any[]>("/oauth/github/repos");
  return data;
}
