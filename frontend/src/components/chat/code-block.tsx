import { Check, ChevronDown, ChevronUp, Copy } from "lucide-react";
import { useState } from "react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";

import { cn } from "@/lib/utils";

export function CodeBlock({
  code,
  language,
  startLine,
  className,
  collapsedMaxHeight = 320,
}: {
  code: string;
  language?: string | null;
    startLine?: number;
  className?: string;
  collapsedMaxHeight?: number;
}) {
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);

  const lang = (language ?? "text").toLowerCase();
  const lineCount = code.split("\n").length;
  const isLong = lineCount > 16;

  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
          }
  }

  return (
    <div
      className={cn(
        "group/code my-3 overflow-hidden rounded-xl border border-white/10 bg-[#282c34] shadow-sm",
        className,
      )}
    >
      <div className="flex items-center justify-between border-b border-white/10 bg-white/[0.03] px-3 py-1.5">
        <span className="font-mono text-[11px] uppercase tracking-wide text-zinc-400">
          {lang === "text" ? "code" : lang}
        </span>
        <div className="flex items-center gap-1">
          {isLong && (
            <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              className="flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-zinc-400 transition-colors hover:bg-white/10 hover:text-zinc-100"
            >
              {expanded ? (
                <>
                  <ChevronUp className="h-3 w-3" /> Collapse
                </>
              ) : (
                <>
                  <ChevronDown className="h-3 w-3" /> Expand
                </>
              )}
            </button>
          )}
          <button
            type="button"
            onClick={copy}
            className="flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-zinc-400 transition-colors hover:bg-white/10 hover:text-zinc-100"
          >
            {copied ? (
              <>
                <Check className="h-3 w-3 text-emerald-400" /> Copied
              </>
            ) : (
              <>
                <Copy className="h-3 w-3" /> Copy
              </>
            )}
          </button>
        </div>
      </div>

      <div
        className="ca-scroll-thin overflow-auto"
        style={{ maxHeight: expanded ? undefined : collapsedMaxHeight }}
      >
        <SyntaxHighlighter
          language={lang}
          style={oneDark}
          showLineNumbers={startLine !== undefined}
          startingLineNumber={startLine ?? 1}
          customStyle={{
            margin: 0,
            background: "transparent",
            padding: "0.85rem 1rem",
            fontSize: 13,
            lineHeight: 1.6,
          }}
          codeTagProps={{ style: { fontFamily: "ui-monospace, SFMono-Regular, monospace" } }}
        >
          {code}
        </SyntaxHighlighter>
      </div>
    </div>
  );
}
