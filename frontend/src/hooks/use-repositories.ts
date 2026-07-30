import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  deleteRepositoryRequest,
  importRepositoryRequest,
  listRepositoriesRequest,
  uploadRepositoryRequest,
  fetchGithubReposRequest,
} from "@/api/repositories";
import { IN_PROGRESS_STATUSES, type RepositoryListResponse } from "@/types/repository";

export const REPOSITORIES_QUERY_KEY = ["repositories"] as const;


export function useRepositories() {
  return useQuery<RepositoryListResponse>({
    queryKey: REPOSITORIES_QUERY_KEY,
    queryFn: listRepositoriesRequest,
    refetchInterval: (query) => {
      const data = query.state.data;
      const stillIndexing = data?.repositories.some((repo) =>
        IN_PROGRESS_STATUSES.includes(repo.status),
      );
      return stillIndexing ? 2500 : false;
    },
  });
}

export function useImportRepository() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (url: string) => importRepositoryRequest(url),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: REPOSITORIES_QUERY_KEY });
    },
  });
}

export function useUploadRepository() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (vars: { file: File; onProgress?: (percent: number) => void }) =>
      uploadRepositoryRequest(vars.file, vars.onProgress),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: REPOSITORIES_QUERY_KEY });
    },
  });
}

export function useDeleteRepository() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteRepositoryRequest(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: REPOSITORIES_QUERY_KEY });
    },
  });
}

export function useGithubRepos() {
  return useQuery({
    queryKey: ["github_repos"],
    queryFn: fetchGithubReposRequest,
    staleTime: 60 * 1000 * 5, 
    retry: false, 
  });
}
