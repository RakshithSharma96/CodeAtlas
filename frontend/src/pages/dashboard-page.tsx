import { motion } from "framer-motion";
import { Plus } from "lucide-react";
import { useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { ImportRepositoryModal } from "@/components/repository/import-modal";
import { RepoGrid } from "@/components/repository/repo-grid";
import { Button } from "@/components/ui/button";

export default function DashboardPage() {
  const [importOpen, setImportOpen] = useState(false);

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl px-8 py-10">
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="mb-8 flex items-center justify-between"
        >
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">Repositories</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Import a codebase and start asking questions about it.
            </p>
          </div>
          <Button className="gap-2" onClick={() => setImportOpen(true)}>
            <Plus className="h-4 w-4" />
            Import Repository
          </Button>
        </motion.div>

        <RepoGrid onImport={() => setImportOpen(true)} />
      </div>

      <ImportRepositoryModal open={importOpen} onOpenChange={setImportOpen} />
    </AppShell>
  );
}
