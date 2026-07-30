import Editor, { type OnMount } from "@monaco-editor/react";
import { useEffect, useRef } from "react";

import { monacoLanguage } from "@/lib/file-meta";
import type { FileContent, LineRange } from "@/types/workspace";



type MonacoEditor = Parameters<OnMount>[0];
type Monaco = Parameters<OnMount>[1];

export function MonacoViewer({
  file,
  highlight,
  openNonce,
}: {
  file: FileContent;
  highlight: LineRange | null;
  openNonce: number;
}) {
  const editorRef = useRef<MonacoEditor | null>(null);
  const monacoRef = useRef<Monaco | null>(null);
  const decorationsRef = useRef<string[]>([]);

  const firstLine = file.ranges[0]?.start ?? 1;
  const totalLines = file.content.split("\n").length;

  const handleMount: OnMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;

    monaco.editor.defineTheme("codeatlas", {
      base: "vs-dark",
      inherit: true,
      rules: [],
      colors: {
        "editor.background": "#0a0a0c",
        "editorGutter.background": "#0a0a0c",
        "editor.lineHighlightBackground": "#ffffff08",
        "editorLineNumber.foreground": "#3f3f46",
        "editorLineNumber.activeForeground": "#a1a1aa",
        "editor.selectionBackground": "#2563eb44",
        "editorIndentGuide.background1": "#ffffff08",
      },
    });
    monaco.editor.setTheme("codeatlas");

    applyDecorations();
    revealHighlight();
  };

  function applyDecorations() {
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    if (!editor || !monaco) return;

    
    
    const decorations: any[] = [];

    
    for (let i = 0; i < file.ranges.length - 1; i++) {
      const gapStart = file.ranges[i].end + 1;
      const gapEnd = file.ranges[i + 1].start - 1;
      if (gapEnd < gapStart) continue;
      const from = gapStart - firstLine + 1;
      const to = gapEnd - firstLine + 1;
      decorations.push({
        range: new monaco.Range(from, 1, to, 1),
        options: {
          isWholeLine: true,
          className: "ca-gap-line",
          linesDecorationsClassName: "ca-gap-glyph",
        },
      });
    }

    
    if (highlight) {
      const from = Math.max(1, highlight.start - firstLine + 1);
      const to = Math.min(totalLines, highlight.end - firstLine + 1);
      if (to >= from) {
        decorations.push({
          range: new monaco.Range(from, 1, to, 1),
          options: {
            isWholeLine: true,
            className: "ca-hl-line",
            linesDecorationsClassName: "ca-hl-glyph",
          },
        });
      }
    }

    decorationsRef.current = editor.deltaDecorations(
      decorationsRef.current,
      decorations,
    );
  }

  function revealHighlight() {
    const editor = editorRef.current;
    if (!editor) return;
    if (highlight) {
      const line = Math.max(1, highlight.start - firstLine + 1);
      editor.revealLineInCenter(line);
      editor.setPosition({ lineNumber: line, column: 1 });
    } else {
      editor.revealLine(1);
    }
  }

  
  
  useEffect(() => {
    applyDecorations();
    revealHighlight();
    
  }, [file.path, highlight?.start, highlight?.end, openNonce]);

  return (
    <Editor
      key={file.path}
      height="100%"
      theme="codeatlas"
      language={monacoLanguage(file.path, file.language)}
      value={file.content}
      onMount={handleMount}
      loading={
        <div className="flex h-full items-center justify-center text-xs text-zinc-600">
          Loading editor…
        </div>
      }
      options={{
        readOnly: true,
        domReadOnly: true,
        minimap: { enabled: false },
        fontSize: 13.5,
        lineHeight: 21,
        fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
        fontLigatures: true,
        scrollBeyondLastLine: false,
        smoothScrolling: true,
        cursorBlinking: "smooth",
        renderLineHighlight: "line",
        lineNumbers: (n: number) => String(n + firstLine - 1),
        lineDecorationsWidth: 14,
        padding: { top: 14, bottom: 20 },
        scrollbar: { verticalScrollbarSize: 10, horizontalScrollbarSize: 10 },
        overviewRulerLanes: 0,
        renderWhitespace: "none",
        contextmenu: false,
        wordWrap: "off",
      }}
    />
  );
}
