import { FolderTree, Loader2 } from "lucide-react";

import { FileTree } from "@/components/workspace/explorer/file-tree";
import { RepoOverview } from "@/components/workspace/explorer/repo-overview";
import { StructureGroups } from "@/components/workspace/explorer/structure-groups";
import { useFileTree } from "@/hooks/use-file-tree";
import { useOverview } from "@/hooks/use-overview";
import type { Repository } from "@/types/repository";

export function RepositoryExplorer({ repository }: { repository: Repository }) {
  const isReady = repository.status === "ready";
  const { data: overview } = useOverview(repository.id, isReady);
  const { data: tree, isLoading } = useFileTree(repository.id, isReady);

  const files = tree?.files ?? [];

  return (
    <div className="flex h-full flex-col">
      {overview && <RepoOverview overview={overview} files={files} />}

      {!isReady ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-2 px-6 text-center">
          <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
          <p className="text-xs text-muted-foreground">
            The explorer appears once indexing finishes.
          </p>
        </div>
      ) : isLoading ? (
        <div className="flex flex-1 items-center justify-center">
          <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
        </div>
      ) : files.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-2 px-6 text-center">
          <FolderTree className="h-5 w-5 text-muted-foreground" />
          <p className="text-xs text-muted-foreground">No indexed files found.</p>
        </div>
      ) : (
        <>
          <StructureGroups files={files} />
          <div className="flex min-h-0 flex-1 flex-col pt-3">
            <p className="px-4 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              Files
            </p>
            <FileTree files={files} />
          </div>
        </>
      )}
    </div>
  );
}
