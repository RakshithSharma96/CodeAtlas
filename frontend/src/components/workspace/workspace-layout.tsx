import { AnimatePresence, motion } from "framer-motion";
import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen } from "lucide-react";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";

import { cn } from "@/lib/utils";

const LS_KEY = "ca_workspace_panels_v1";

interface PanelSizes {
  left: number;
  right: number;
  leftCollapsed: boolean;
  rightCollapsed: boolean;
}

const DEFAULTS: PanelSizes = {
  left: 300,
  right: 380,
  leftCollapsed: false,
  rightCollapsed: false,
};

const LIMITS = {
  left: { min: 240, max: 460 },
  right: { min: 300, max: 560 },
};

function loadSizes(): PanelSizes {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (raw) return { ...DEFAULTS, ...JSON.parse(raw) };
  } catch {
      }
  return DEFAULTS;
}

export function WorkspaceLayout({
  left,
  center,
  right,
}: {
  left: ReactNode;
  center: ReactNode;
  right: ReactNode;
}) {
  const [sizes, setSizes] = useState<PanelSizes>(loadSizes);
  const dragging = useRef<null | "left" | "right">(null);

  useEffect(() => {
    try {
      localStorage.setItem(LS_KEY, JSON.stringify(sizes));
    } catch {
          }
  }, [sizes]);

  const onPointerMove = useCallback((e: PointerEvent) => {
    if (!dragging.current) return;
    setSizes((prev) => {
      if (dragging.current === "left") {
        const next = clamp(e.clientX, LIMITS.left.min, LIMITS.left.max);
        return { ...prev, left: next };
      }
      
      const fromRight = window.innerWidth - e.clientX;
      const next = clamp(fromRight, LIMITS.right.min, LIMITS.right.max);
      return { ...prev, right: next };
    });
  }, []);

  const endDrag = useCallback(() => {
    dragging.current = null;
    document.body.style.userSelect = "";
    document.body.style.cursor = "";
    window.removeEventListener("pointermove", onPointerMove);
    window.removeEventListener("pointerup", endDrag);
  }, [onPointerMove]);

  const startDrag = useCallback(
    (side: "left" | "right") => (e: ReactPointerEvent) => {
      e.preventDefault();
      dragging.current = side;
      document.body.style.userSelect = "none";
      document.body.style.cursor = "col-resize";
      window.addEventListener("pointermove", onPointerMove);
      window.addEventListener("pointerup", endDrag);
    },
    [onPointerMove, endDrag],
  );

  return (
    <div className="relative flex h-screen w-full overflow-hidden bg-background">
      {}
      <div className="pointer-events-none absolute inset-0 z-0">
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#80808012_1px,transparent_1px),linear-gradient(to_bottom,#80808012_1px,transparent_1px)] bg-[size:24px_24px]" />
        <div className="absolute left-0 right-0 top-0 -z-10 m-auto h-[310px] w-[310px] rounded-full bg-primary/20 opacity-50 blur-[100px]" />
      </div>

      {}
      <AnimatePresence initial={false}>
        {!sizes.leftCollapsed && (
          <motion.div
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: sizes.left, opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ type: "spring", stiffness: 320, damping: 34 }}
            style={{ width: sizes.left }}
            className="relative shrink-0 overflow-hidden border-r border-border bg-card/30 backdrop-blur-sm z-10"
          >
            <div style={{ width: sizes.left }} className="h-full">
              {left}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {!sizes.leftCollapsed && <DragHandle onPointerDown={startDrag("left")} />}

      {}
      <div className="relative z-10 flex min-w-0 flex-1 flex-col bg-transparent">
        <PanelToggle
          side="left"
          collapsed={sizes.leftCollapsed}
          onClick={() =>
            setSizes((p) => ({ ...p, leftCollapsed: !p.leftCollapsed }))
          }
        />
        <PanelToggle
          side="right"
          collapsed={sizes.rightCollapsed}
          onClick={() =>
            setSizes((p) => ({ ...p, rightCollapsed: !p.rightCollapsed }))
          }
        />
        {center}
      </div>

      {!sizes.rightCollapsed && <DragHandle onPointerDown={startDrag("right")} />}

      {}
      <AnimatePresence initial={false}>
        {!sizes.rightCollapsed && (
          <motion.div
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: sizes.right, opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ type: "spring", stiffness: 320, damping: 34 }}
            style={{ width: sizes.right }}
            className="relative shrink-0 overflow-hidden border-l border-border bg-card/30 backdrop-blur-sm z-10"
          >
            <div style={{ width: sizes.right }} className="h-full">
              {right}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function DragHandle({
  onPointerDown,
}: {
  onPointerDown: (e: ReactPointerEvent) => void;
}) {
  return (
    <div
      onPointerDown={onPointerDown}
      className="group relative z-10 flex w-1 shrink-0 cursor-col-resize items-stretch"
    >
      <div className="mx-auto w-px bg-border transition-colors group-hover:bg-primary/50" />
      <div className="absolute inset-y-0 -left-1 -right-1" />
    </div>
  );
}

function PanelToggle({
  side,
  collapsed,
  onClick,
}: {
  side: "left" | "right";
  collapsed: boolean;
  onClick: () => void;
}) {
  const Icon = side === "left"
    ? collapsed ? PanelLeftOpen : PanelLeftClose
    : collapsed ? PanelRightOpen : PanelRightClose;
  return (
    <button
      onClick={onClick}
      title={`${collapsed ? "Show" : "Hide"} ${side} panel`}
      className={cn(
        "absolute top-3 z-20 flex h-7 w-7 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground",
        side === "left" ? "left-3" : "right-3",
      )}
    >
      <Icon className="h-4 w-4" />
    </button>
  );
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}
