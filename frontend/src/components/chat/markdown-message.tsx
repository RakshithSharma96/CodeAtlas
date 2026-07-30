import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { CodeBlock } from "@/components/chat/code-block";
import { cn } from "@/lib/utils";

import { MermaidDiagram } from "@/components/chat/mermaid-diagram";

const CITATION_RE =
  /^[\w./-]+\.\w{1,6}(?::L?\d+(?:[-–]L?\d+)?)?$|^[\w./-]+:L\d+(?:[-–]L?\d+)?$/;

function isCitation(text: string): boolean {
  const t = text.trim();
  if (t.length > 120 || /\s/.test(t)) return false;
  return CITATION_RE.test(t);
}

function formatCitation(text: string): string {
  const t = text.trim();
  const [pathPart, ...rest] = t.split(":");
  const base = pathPart.split("/").pop() || pathPart;
  return rest.length ? `${base}:${rest.join(":")}` : base;
}

export function MarkdownMessage({
  content,
  streaming = false,
  className,
}: {
  content: string;
  streaming?: boolean;
  className?: string;
}) {
  
  
  
  if (streaming) {
    return (
      <div className={cn("text-[14.5px] leading-relaxed text-foreground", className)}>
        <p className="whitespace-pre-wrap break-words">{content}</p>
        <span className="ca-caret" aria-hidden />
      </div>
    );
  }

  return (
    <div
      className={cn(
        "prose prose-invert max-w-none text-[14.5px] leading-relaxed",
        "prose-p:my-2.5 prose-p:text-muted-foreground",
        "prose-headings:font-semibold prose-headings:text-foreground prose-h1:text-lg prose-h2:text-base prose-h3:text-[15px] prose-h1:mt-4 prose-h2:mt-4 prose-h3:mt-3",
        "prose-strong:text-foreground prose-a:text-primary prose-a:no-underline hover:prose-a:underline",
        "prose-ul:my-2.5 prose-ol:my-2.5 prose-li:my-1 prose-li:marker:text-primary/70",
        "prose-code:before:content-none prose-code:after:content-none prose-code:bg-secondary/60 prose-code:text-secondary-foreground prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded-md prose-code:font-medium",
        "prose-hr:my-4 prose-hr:border-white/10",
        className,
      )}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          code({ className: cls, children, ...props }) {
            const match = /language-(\w+)/.exec(cls ?? "");
            const text = String(children).replace(/\n$/, "");
            if (!match && !text.includes("\n")) {
              if (isCitation(text)) {
                return (
                  <code
                    className="whitespace-nowrap font-mono text-[12.5px] text-primary"
                    title={text}
                    {...props}
                  >
                    {formatCitation(text)}
                  </code>
                );
              }
              return (
                <code
                  className="rounded bg-white/[0.04] px-1 py-0.5 font-mono text-[12.5px] text-zinc-200"
                  {...props}
                >
                  {children}
                </code>
              );
            }
            if (match?.[1]?.toLowerCase() === "mermaid") {
              return <MermaidDiagram chart={text} />;
            }
            return <CodeBlock code={text} language={match?.[1] ?? "text"} />;
          },
          pre({ children }) {
            return <>{children}</>;
          },
          table({ children }) {
            return (
              <div className="ca-scroll-thin my-3 overflow-x-auto rounded-xl border border-white/10">
                <table className="w-full border-collapse text-sm">{children}</table>
              </div>
            );
          },
          thead({ children }) {
            return <thead className="bg-white/[0.04]">{children}</thead>;
          },
          th({ children }) {
            return (
              <th className="border-b border-white/10 px-3 py-2 text-left font-semibold text-zinc-200">
                {children}
              </th>
            );
          },
          td({ children }) {
            return (
              <td className="border-b border-white/5 px-3 py-2 align-top text-zinc-300">
                {children}
              </td>
            );
          },
          blockquote({ children }) {
            return (
              <blockquote className="my-3 border-l-2 border-blue-500/50 bg-blue-500/[0.06] py-0.5 pl-4 pr-3 text-zinc-300 [&>p]:my-1.5">
                {children}
              </blockquote>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
