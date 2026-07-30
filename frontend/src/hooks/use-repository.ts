import { useQuery } from "@tanstack/react-query";

import { getRepositoryRequest } from "@/api/repositories";
import { IN_PROGRESS_STATUSES } from "@/types/repository";

export function useRepository(id: string | undefined) {
  return useQuery({
    queryKey: ["repository", id],
    queryFn: () => getRepositoryRequest(id as string),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && IN_PROGRESS_STATUSES.includes(status) ? 2500 : false;
    },
  });
}
