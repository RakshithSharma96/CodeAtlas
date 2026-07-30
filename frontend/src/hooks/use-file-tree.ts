import { useQuery } from "@tanstack/react-query";

import { getTreeRequest } from "@/api/workspace";

export function useFileTree(repositoryId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: ["tree", repositoryId],
    queryFn: () => getTreeRequest(repositoryId as string),
    enabled: Boolean(repositoryId) && enabled,
    staleTime: 60_000,
  });
}
