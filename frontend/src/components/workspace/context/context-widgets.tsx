import { FileCode2, Layers, MessagesSquare, Sparkles } from "lucide-react";

import { useWorkspace } from "@/components/workspace/workspace-provider";
import { STRUCTURE_GROUPS, baseName, dirName, fileIcon, prettyLanguage } from "@/lib/file-meta";
import { cn } from "@/lib/utils";
import type { FileNode, RepositoryOverview } from "@/types/workspace";
import type { LineRange } from "@/types/workspace";

export interface CitedFile {
  path: string;
  language: string | null;
  bestScore: number;
  highlight: LineRange;
  count: number;
}

function Section({
  icon: Icon,
  title,
  children,
}: {
  icon: typeof Layers;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="border-b border-white/5 px-4 py-4">
      <div className="mb-2.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-600">
        <Icon className="h-3 w-3" />
        {title}
      </div>
      {children}
    </div>
  );
}

export function SummaryWidget({
  overview,
  files,
}: {
  overview: RepositoryOverview;
  files: FileNode[];
}) {
  const langs = Object.entries(overview.languages).sort((a, b) => b[1] - a[1]);
  const totalLangFiles = langs.reduce((sum, [, n]) => sum + n, 0) || 1;

  const groupCounts = STRUCTURE_GROUPS.map((g) => ({
    label: g.label,
    color: g.color,
    icon: g.icon,
    count: files.filter((f) => g.categories.includes(f.category)).length,
  })).filter((g) => g.count > 0);

  return (
    <Section icon={Layers} title="Repository summary">
      {langs.length > 0 && (
        <>
          <div className="mb-1 flex h-1.5 overflow-hidden rounded-full bg-white/5">
            {langs.slice(0, 6).map(([lang, n], i) => (
              <div
                key={lang}
                className={LANG_BAR_COLORS[i % LANG_BAR_COLORS.length]}
                style={{ width: `${(n / totalLangFiles) * 100}%` }}
                title={`${prettyLanguage(lang)} · ${n}`}
              />
            ))}
          </div>
          <div className="mb-3 flex flex-wrap gap-x-3 gap-y-1">
            {langs.slice(0, 5).map(([lang, n], i) => (
              <span key={lang} className="flex items-center gap-1.5 text-[11px] text-zinc-400">
                <span
                  className={cn(
                    "h-2 w-2 rounded-sm",
                    LANG_BAR_COLORS[i % LANG_BAR_COLORS.length],
                  )}
                />
                {prettyLanguage(lang)}
                <span className="text-zinc-600">{n}</span>
              </span>
            ))}
          </div>
        </>
      )}

      <div className="grid grid-cols-2 gap-2">
        {groupCounts.map((g) => (
          <div
            key={g.label}
            className="flex items-center gap-2 rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-1.5"
          >
            <g.icon className={cn("h-3.5 w-3.5 shrink-0", g.color)} />
            <span className="min-w-0 flex-1 truncate text-[11.5px] text-zinc-300">
              {g.label}
            </span>
            <span className="text-[11px] tabular-nums text-zinc-500">{g.count}</span>
          </div>
        ))}
      </div>
    </Section>
  );
}

const LANG_BAR_COLORS = [
  "bg-blue-500",
  "bg-emerald-500",
  "bg-amber-500",
  "bg-violet-500",
  "bg-rose-500",
  "bg-cyan-500",
];

export function ReferencedFilesWidget({ files }: { files: CitedFile[] }) {
  const { openFile, selectedPath } = useWorkspace();

  return (
    <Section icon={FileCode2} title={`Referenced files · ${files.length}`}>
      {files.length === 0 ? (
        <p className="text-[11.5px] leading-relaxed text-zinc-600">
          Files the AI cites in its answers show up here — click one to open it
          at the exact referenced lines.
        </p>
      ) : (
        <div className="space-y-0.5">
          {files.map((f) => {
            const { icon: Icon, color } = fileIcon(f.path);
            const active = selectedPath === f.path;
            const dir = dirName(f.path);
            return (
              <button
                key={f.path}
                onClick={() => openFile({ path: f.path, highlight: f.highlight })}
                title={f.path}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors",
                  active ? "bg-blue-500/15" : "hover:bg-white/[0.04]",
                )}
              >
                <Icon className={cn("h-4 w-4 shrink-0", active ? "text-blue-300" : color)} />
                <span className="min-w-0 flex-1">
                  <span
                    className={cn(
                      "block truncate text-[12.5px]",
                      active ? "text-blue-100" : "text-zinc-200",
                    )}
                  >
                    {baseName(f.path)}
                  </span>
                  {dir && (
                    <span className="block truncate text-[10.5px] text-zinc-600">{dir}</span>
                  )}
                </span>
                {f.count > 1 && (
                  <span className="shrink-0 rounded bg-white/5 px-1.5 py-0.5 text-[10px] text-zinc-500">
                    ×{f.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </Section>
  );
}

export function ConversationWidget({
  messageCount,
  lastQuestion,
}: {
  messageCount: number;
  lastQuestion: string | null;
}) {
  return (
    <Section icon={MessagesSquare} title="Conversation">
      {messageCount === 0 ? (
        <p className="text-[11.5px] leading-relaxed text-zinc-600">
          No questions yet. Ask about the architecture, a specific file, or how a
          feature works.
        </p>
      ) : (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-[11.5px] text-zinc-400">
            <Sparkles className="h-3.5 w-3.5 text-blue-400" />
            {messageCount} message{messageCount === 1 ? "" : "s"} this session
          </div>
          {lastQuestion && (
            <div className="rounded-lg border border-white/5 bg-white/[0.02] px-2.5 py-2">
              <p className="mb-0.5 text-[10px] uppercase tracking-wide text-zinc-600">
                Last question
              </p>
              <p className="line-clamp-2 text-[11.5px] text-zinc-300">{lastQuestion}</p>
            </div>
          )}
        </div>
      )}
    </Section>
  );
}
