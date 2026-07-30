import { apiClient } from "@/api/client";
import type {
  FileContent,
  RepositoryOverview,
  RepositoryTree,
} from "@/types/workspace";

export async function getOverviewRequest(
  repositoryId: string,
): Promise<RepositoryOverview> {
  const { data } = await apiClient.get<RepositoryOverview>(
    `/repositories/${repositoryId}/overview`,
  );
  return data;
}

export async function getTreeRequest(
  repositoryId: string,
): Promise<RepositoryTree> {
  const { data } = await apiClient.get<RepositoryTree>(
    `/repositories/${repositoryId}/tree`,
  );
  return data;
}

export async function getFileRequest(
  repositoryId: string,
  path: string,
): Promise<FileContent> {
  const { data } = await apiClient.get<FileContent>(
    `/repositories/${repositoryId}/file`,
    { params: { path } },
  );
  return data;
}
