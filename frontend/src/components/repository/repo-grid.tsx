import { AnimatePresence } from "framer-motion";

import { EmptyRepositoriesState } from "@/components/repository/empty-state";
import { RepoCard } from "@/components/repository/repo-card";
import { RepoCardSkeleton } from "@/components/repository/repo-card-skeleton";
import { useRepositories } from "@/hooks/use-repositories";

export function RepoGrid({ onImport }: { onImport: () => void }) {
  const { data, isLoading, isError } = useRepositories();

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <RepoCardSkeleton key={i} />
        ))}
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-6 text-sm text-red-400">
        Couldn&apos;t load your repositories. Please refresh the page.
      </div>
    );
  }

  const repositories = data?.repositories ?? [];

  if (repositories.length === 0) {
    return <EmptyRepositoriesState onImport={onImport} />;
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <AnimatePresence mode="popLayout">
        {repositories.map((repo) => (
          <RepoCard key={repo.id} repository={repo} />
        ))}
      </AnimatePresence>
    </div>
  );
}
