import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Activity, Plus, BarChart2, CheckCircle2, ShieldAlert } from "lucide-react";
import { useState, useRef, useEffect } from "react";

import { listRepositoriesRequest } from "@/api/repositories";
import { streamRepositoryQuestion } from "@/api/chat-stream";
import { AppShell } from "@/components/layout/app-shell";
import { ImportRepositoryModal } from "@/components/repository/import-modal";
import { Button } from "@/components/ui/button";
import { MarkdownMessage } from "@/components/chat/markdown-message";

export default function AnalyzerPage() {
  const [importOpen, setImportOpen] = useState(false);
  const [selectedRepoId, setSelectedRepoId] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisContent, setAnalysisContent] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  const { data } = useQuery({
    queryKey: ["repositories"],
    queryFn: listRepositoriesRequest,
    refetchInterval: 3000,
  });

  const repositories = data?.repositories || [];
  const readyRepos = repositories.filter((r) => r.status === "ready");
  
  
  useEffect(() => {
    if (!selectedRepoId && readyRepos.length > 0) {
      setSelectedRepoId(readyRepos[0].id);
    }
  }, [readyRepos, selectedRepoId]);

  const selectedRepo = repositories.find((r) => r.id === selectedRepoId);

  const startAnalysis = async () => {
    if (!selectedRepoId) return;
    
    if (abortRef.current) {
      abortRef.current.abort();
    }
    const controller = new AbortController();
    abortRef.current = controller;

    setIsAnalyzing(true);
    setAnalysisContent("");

    const prompt = `Act as a strict, senior Principal Engineer performing an architectural review of this codebase.
Be extremely concise. Use brief bullet points. Do not exceed 800 words total.
Output a Markdown report with exactly the following sections in this exact order:

## System Architecture Diagram
(You MUST include a detailed Mermaid.js flowchart inside a \`\`\`mermaid block. Use graph TD. Do not use complex mermaid syntax that might break, keep nodes simple).

## 1. Core Advantages & Strengths
## 2. Architectural Disadvantages & Vulnerabilities
## 3. Potential Optimizations
## 4. Overall Verdict`;

    try {
      await streamRepositoryQuestion(
        selectedRepoId,
        prompt,
        "hybrid",
        {
          onToken: (delta) => {
            setAnalysisContent((prev) => prev + delta);
          },
          onDone: () => {
            setIsAnalyzing(false);
          },
        },
        controller.signal,
      );
    } catch (err: any) {
      if (err.name !== "AbortError") {
        console.error(err);
        setAnalysisContent((prev) => prev + "\n\n**Error performing analysis.**");
      }
      setIsAnalyzing(false);
    }
  };

  useEffect(() => {
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, []);

  const mermaidRegex = /```mermaid\s+([\s\S]*?)(?:```|$)/i;
  const mermaidMatch = analysisContent.match(mermaidRegex);
  
  const diagramContent = mermaidMatch ? `\`\`\`mermaid\n${mermaidMatch[1].trim()}\n\`\`\`` : "";
  const textContent = analysisContent
    .replace(/```mermaid[\s\S]*?(?:```|$)/i, "")
    .replace(/#*\s*System\s*Architecture\s*Diagram/i, "")
    .trim();

  return (
    <AppShell>
      <div className="mx-auto max-w-[1600px] w-full px-8 py-10">
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="mb-8 flex items-center justify-between"
        >
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
              <Activity className="h-6 w-6 text-primary" />
              Architecture Insights
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Run a strict architectural review on any indexed repository.
            </p>
          </div>
          <Button className="gap-2" onClick={() => setImportOpen(true)}>
            <Plus className="h-4 w-4" />
            Upload & Analyze
          </Button>
        </motion.div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {}
          <div className="lg:col-span-3 xl:col-span-2 space-y-4">
            <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
              <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2 block">
                Target Repository
              </label>
              <select 
                className="w-full bg-background border border-border rounded-lg p-2 text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
                value={selectedRepoId || ""}
                onChange={(e) => setSelectedRepoId(e.target.value)}
              >
                <option value="" disabled>Select a repository...</option>
                {readyRepos.map(repo => (
                  <option key={repo.id} value={repo.id}>{repo.name}</option>
                ))}
              </select>

              {selectedRepo && (
                <div className="mt-6 space-y-3">
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <BarChart2 className="h-4 w-4" />
                    <span>{selectedRepo.repo_metadata?.primary_language || "Unknown Language"}</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <CheckCircle2 className="h-4 w-4" />
                    <span>Indexed & Ready</span>
                  </div>
                </div>
              )}

              <Button 
                onClick={startAnalysis}
                disabled={!selectedRepoId || isAnalyzing}
                className="w-full mt-6 gap-2 bg-primary text-primary-foreground hover:bg-primary/90"
              >
                {isAnalyzing ? (
                  <>
                    <div className="h-4 w-4 rounded-full border-2 border-primary-foreground/30 border-t-primary-foreground animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <ShieldAlert className="h-4 w-4" />
                    Run Deep Analysis
                  </>
                )}
              </Button>
            </div>
          </div>

          {}
          <div className="lg:col-span-5 xl:col-span-5">
            <div className="rounded-xl border border-border bg-card shadow-sm h-[800px] overflow-hidden flex flex-col">
              <div className="border-b border-border bg-muted/20 px-4 py-3 flex items-center gap-2">
                <div className="flex gap-1.5">
                  <div className="w-3 h-3 rounded-full bg-red-500/80" />
                  <div className="w-3 h-3 rounded-full bg-yellow-500/80" />
                  <div className="w-3 h-3 rounded-full bg-green-500/80" />
                </div>
                <span className="ml-2 text-xs font-medium text-muted-foreground">Strict Reviewer Output</span>
              </div>
              
              <div className="p-6 flex-1 overflow-y-auto ca-scroll-thin">
                {!analysisContent && !isAnalyzing ? (
                  <div className="h-full flex flex-col items-center justify-center text-center opacity-50">
                    <Activity className="h-12 w-12 mb-3 text-muted-foreground" />
                    <p className="text-sm font-medium text-foreground">Waiting to start analysis.</p>
                    <p className="text-xs text-muted-foreground mt-1 max-w-xs">
                      Select a repository and click Run Deep Analysis to generate a structural review and Mermaid flowcharts.
                    </p>
                  </div>
                ) : (
                  <MarkdownMessage 
                    content={textContent} 
                    streaming={isAnalyzing} 
                  />
                )}
              </div>
            </div>
          </div>

          {}
          <div className="lg:col-span-4 xl:col-span-5">
            <div className="rounded-xl border border-border bg-card shadow-sm h-[800px] overflow-hidden flex flex-col">
              <div className="border-b border-border bg-muted/20 px-4 py-3 flex items-center gap-2">
                <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">Architecture Diagram</span>
              </div>
              
              <div className="p-6 flex-1 overflow-y-auto ca-scroll-thin bg-background/50">
                {!diagramContent && !isAnalyzing ? (
                  <div className="h-full flex flex-col items-center justify-center text-center opacity-50">
                    <BarChart2 className="h-12 w-12 mb-3 text-muted-foreground/50" />
                    <p className="text-sm font-medium text-foreground">No diagram generated yet.</p>
                  </div>
                ) : diagramContent ? (
                  <MarkdownMessage 
                    content={diagramContent} 
                    streaming={isAnalyzing} 
                  />
                ) : (
                  <div className="h-full flex flex-col items-center justify-center text-center animate-pulse opacity-70">
                    <Activity className="h-8 w-8 mb-3 text-primary" />
                    <p className="text-sm font-medium text-foreground">Awaiting Diagram...</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      <ImportRepositoryModal open={importOpen} onOpenChange={setImportOpen} />
    </AppShell>
  );
}
