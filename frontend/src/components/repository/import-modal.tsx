import { AnimatePresence, motion } from "framer-motion";
import { FileArchive, Github, Loader2, UploadCloud, X } from "lucide-react";
import { useRef, useState, type DragEvent, type FormEvent } from "react";

import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useImportRepository, useUploadRepository, useGithubRepos } from "@/hooks/use-repositories";
import { Lock, Unlock } from "lucide-react";


const MAX_ZIP_MB = 50;

export function ImportRepositoryModal({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const importRepo = useImportRepository();
  const uploadRepo = useUploadRepository();
  const busy = importRepo.isPending || uploadRepo.isPending;

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!busy) onOpenChange(next);
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Import repository</DialogTitle>
          <DialogDescription>
            Import from a public GitHub URL or upload a ZIP archive. CodeAtlas indexes it in the
            background.
          </DialogDescription>
        </DialogHeader>

        <Tabs defaultValue="github">
          <TabsList className="w-full">
            <TabsTrigger value="github">
              <Github className="h-4 w-4" />
              GitHub
            </TabsTrigger>
            <TabsTrigger value="zip">
              <FileArchive className="h-4 w-4" />
              ZIP Upload
            </TabsTrigger>
          </TabsList>

          <TabsContent value="github">
            <GithubForm busy={busy} onDone={() => onOpenChange(false)} />
          </TabsContent>

          <TabsContent value="zip">
            <ZipForm busy={busy} onDone={() => onOpenChange(false)} />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}





function GithubForm({ busy, onDone }: { busy: boolean; onDone: () => void }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const importRepo = useImportRepository();
  const { data: repos, isLoading: isLoadingRepos } = useGithubRepos();

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    handleImport(url);
  }
  
  async function handleImport(targetUrl: string) {
    setError(null);
    try {
      await importRepo.mutateAsync(targetUrl.trim());
      setUrl("");
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to import repository.");
    }
  }

  // If the user has GitHub repos loaded (even if empty), show the picker UI.
  if (repos) {
    return (
      <div className="space-y-4">
        {error && <p className="text-sm text-destructive">{error}</p>}
        
        {repos.length > 0 ? (
          <div className="max-h-[300px] overflow-y-auto rounded-md border border-border">
            <ul className="divide-y divide-border">
              {repos.map((repo) => (
                <li key={repo.id} className="flex items-center justify-between p-3 hover:bg-zinc-900/50">
                  <div className="flex items-center gap-3 overflow-hidden">
                    {repo.private ? <Lock className="h-4 w-4 text-zinc-500 flex-shrink-0" /> : <Unlock className="h-4 w-4 text-zinc-500 flex-shrink-0" />}
                    <div className="flex flex-col truncate">
                      <span className="text-sm font-medium text-zinc-200 truncate">{repo.full_name}</span>
                      <span className="text-xs text-zinc-500">{repo.language || "Unknown language"}</span>
                    </div>
                  </div>
                  <Button 
                    size="sm" 
                    variant="secondary"
                    disabled={busy}
                    onClick={() => handleImport(repo.html_url)}
                  >
                    Index
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-border py-8 text-center">
            <Github className="mb-2 h-8 w-8 text-zinc-600" />
            <p className="text-sm font-medium text-zinc-300">No repositories found</p>
            <p className="text-xs text-zinc-500">You don't have any GitHub repositories yet.</p>
          </div>
        )}
        
        <div className="relative my-4">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-border" />
          </div>
          <div className="relative flex justify-center text-xs uppercase">
            <span className="bg-card px-2 text-muted-foreground">Or paste a URL</span>
          </div>
        </div>
        
        <form onSubmit={handleSubmit} className="flex gap-2">
          <Input
            placeholder="https://github.com/owner/repository"
            required
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <Button type="submit" disabled={busy}>
            {importRepo.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : "Import"}
          </Button>
        </form>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="github-url">GitHub URL</Label>
        <div className="relative">
          <Github className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-500" />
          <Input
            id="github-url"
            placeholder="https://github.com/owner/repository"
            className="pl-9"
            required
            autoFocus
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </div>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      {isLoadingRepos ? (
        <div className="flex items-center justify-center py-4">
          <Loader2 className="h-5 w-5 animate-spin text-zinc-500" />
        </div>
      ) : (
        <Button type="submit" className="w-full gap-2" disabled={busy}>
          {importRepo.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
          {importRepo.isPending ? "Importing…" : "Import"}
        </Button>
      )}
    </form>
  );
}





function ZipForm({ busy, onDone }: { busy: boolean; onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const uploadRepo = useUploadRepository();

  function validateAndSet(candidate: File | undefined) {
    setError(null);
    if (!candidate) return;
    if (!candidate.name.toLowerCase().endsWith(".zip")) {
      setError("Only .zip archives are supported.");
      return;
    }
    if (candidate.size > MAX_ZIP_MB * 1024 * 1024) {
      setError(`File is too large (max ${MAX_ZIP_MB} MB).`);
      return;
    }
    if (candidate.size === 0) {
      setError("That file is empty.");
      return;
    }
    setFile(candidate);
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    if (busy) return;
    validateAndSet(event.dataTransfer.files?.[0]);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setError(null);
    setProgress(0);
    try {
      await uploadRepo.mutateAsync({ file, onProgress: setProgress });
      setFile(null);
      setProgress(0);
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to upload repository.");
      setProgress(0);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div
        role="button"
        tabIndex={0}
        onClick={() => !busy && inputRef.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          if (!busy) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
          dragging
            ? "border-blue-500/60 bg-blue-500/5"
            : "border-white/10 bg-white/[0.02] hover:border-white/20 hover:bg-white/5"
        }`}
      >
        <motion.div animate={{ y: dragging ? -3 : 0 }} transition={{ duration: 0.2 }}>
          <UploadCloud className={`h-8 w-8 ${dragging ? "text-blue-400" : "text-zinc-500"}`} />
        </motion.div>
        <p className="text-sm text-zinc-300">
          <span className="font-medium text-blue-400">Click to browse</span> or drag & drop
        </p>
        <p className="text-xs text-zinc-600">ZIP archive, up to {MAX_ZIP_MB} MB</p>
        <input
          ref={inputRef}
          type="file"
          accept=".zip,application/zip"
          className="hidden"
          onChange={(e) => validateAndSet(e.target.files?.[0])}
        />
      </div>

      <AnimatePresence>
        {file && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="flex items-center gap-3 rounded-lg border border-white/5 bg-zinc-900/70 px-3 py-2.5"
          >
            <FileArchive className="h-5 w-5 shrink-0 text-blue-400" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm text-zinc-200" title={file.name}>
                {file.name}
              </p>
              <p className="text-xs text-zinc-500">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
            </div>
            {!uploadRepo.isPending && (
              <button
                type="button"
                onClick={() => {
                  setFile(null);
                  setError(null);
                }}
                className="shrink-0 rounded p-1 text-zinc-500 hover:bg-white/5 hover:text-zinc-200"
                aria-label="Remove file"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {uploadRepo.isPending && (
        <div className="space-y-1.5">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
            <motion.div
              className="h-full rounded-full bg-gradient-to-r from-blue-500 to-indigo-400"
              initial={{ width: 0 }}
              animate={{ width: `${progress}%` }}
              transition={{ duration: 0.3, ease: "easeOut" }}
            />
          </div>
          <p className="text-right text-[11px] text-zinc-500">
            {progress < 100 ? `Uploading… ${progress}%` : "Processing…"}
          </p>
        </div>
      )}

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Button type="submit" className="w-full gap-2" disabled={busy || !file}>
        {uploadRepo.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
        {uploadRepo.isPending ? "Uploading…" : "Upload & index"}
      </Button>
    </form>
  );
}
