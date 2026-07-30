import { motion } from "framer-motion";
import { FolderGit2, Plus } from "lucide-react";

import { Button } from "@/components/ui/button";

export function EmptyRepositoriesState({ onImport }: { onImport: () => void }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="flex flex-col items-center justify-center rounded-xl border border-border bg-card/30 px-6 py-32 text-center shadow-sm"
    >
      <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-secondary shadow-inner">
        <FolderGit2 className="h-7 w-7 text-secondary-foreground" />
      </div>
      <h3 className="text-xl font-semibold tracking-tight text-foreground">No repositories yet</h3>
      <p className="mt-2 max-w-sm text-sm text-muted-foreground">
        Import your first repository to begin exploring and chatting with your codebase.
      </p>
      <Button className="mt-8 gap-2" onClick={onImport}>
        <Plus className="h-4 w-4" />
        Import Repository
      </Button>
    </motion.div>
  );
}
