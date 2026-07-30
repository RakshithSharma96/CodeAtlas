import { useQuery } from "@tanstack/react-query";

import { getOverviewRequest } from "@/api/workspace";

export function useOverview(repositoryId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: ["overview", repositoryId],
    queryFn: () => getOverviewRequest(repositoryId as string),
    enabled: Boolean(repositoryId) && enabled,
    staleTime: 60_000,
  });
}
