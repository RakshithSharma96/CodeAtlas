import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import type { LineRange, OpenFileTarget } from "@/types/workspace";

interface WorkspaceState {
  repositoryId: string;
    selectedPath: string | null;
    highlight: LineRange | null;
    openNonce: number;
    contextTab: ContextTab | null;

  openFile: (target: OpenFileTarget) => void;
  selectFile: (path: string) => void;
  clearSelection: () => void;
  setContextTab: (tab: ContextTab | null) => void;
}

export type ContextTab = "summary" | "file" | "references" | "conversation";

const WorkspaceContext = createContext<WorkspaceState | null>(null);

export function WorkspaceProvider({
  repositoryId,
  children,
}: {
  repositoryId: string;
  children: ReactNode;
}) {
  const [selectedPath, setSelectedPath] = useState<string | null>(null);
  const [highlight, setHighlight] = useState<LineRange | null>(null);
  const [openNonce, setOpenNonce] = useState(0);
  const [contextTab, setContextTab] = useState<ContextTab | null>(null);

  const openFile = useCallback((target: OpenFileTarget) => {
    setSelectedPath(target.path);
    setHighlight(target.highlight ?? null);
    setOpenNonce((n) => n + 1);
  }, []);

  const selectFile = useCallback((path: string) => {
    setSelectedPath(path);
    setHighlight(null);
    setOpenNonce((n) => n + 1);
  }, []);

  const clearSelection = useCallback(() => {
    setSelectedPath(null);
    setHighlight(null);
  }, []);

  const value = useMemo<WorkspaceState>(
    () => ({
      repositoryId,
      selectedPath,
      highlight,
      openNonce,
      contextTab,
      openFile,
      selectFile,
      clearSelection,
      setContextTab,
    }),
    [
      repositoryId,
      selectedPath,
      highlight,
      openNonce,
      contextTab,
      openFile,
      selectFile,
      clearSelection,
    ],
  );

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace(): WorkspaceState {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used within a WorkspaceProvider");
  }
  return ctx;
}
