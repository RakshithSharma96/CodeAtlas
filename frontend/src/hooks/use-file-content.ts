import { useQuery } from "@tanstack/react-query";

import { getFileRequest } from "@/api/workspace";

export function useFileContent(
  repositoryId: string | undefined,
  path: string | null,
) {
  return useQuery({
    queryKey: ["file", repositoryId, path],
    queryFn: () => getFileRequest(repositoryId as string, path as string),
    enabled: Boolean(repositoryId) && Boolean(path),
    staleTime: 5 * 60_000,
    retry: false,
  });
}
