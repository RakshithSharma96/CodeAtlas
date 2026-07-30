import {
  Boxes,
  Cog,
  Database,
  FileCode2,
  FileJson,
  FileText,
  FlaskConical,
  Globe,
  Hash,
  Image,
  KeyRound,
  Palette,
  Route,
  Server,
  Terminal,
  Wrench,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import type { FileCategory } from "@/types/workspace";

export function baseName(path: string): string {
  const segs = path.split("/");
  return segs[segs.length - 1] || path;
}

export function dirName(path: string): string {
  const segs = path.split("/");
  segs.pop();
  return segs.join("/");
}

export function fileExtension(path: string): string {
  const name = baseName(path).toLowerCase();
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot + 1) : "";
}

interface IconMeta {
  icon: LucideIcon;
  /** Tailwind text color class for the icon. */
  color: string;
}

const EXT_ICONS: Record<string, IconMeta> = {
  ts: { icon: FileCode2, color: "text-blue-400" },
  tsx: { icon: FileCode2, color: "text-blue-400" },
  js: { icon: FileCode2, color: "text-amber-400" },
  jsx: { icon: FileCode2, color: "text-amber-400" },
  mjs: { icon: FileCode2, color: "text-amber-400" },
  cjs: { icon: FileCode2, color: "text-amber-400" },
  py: { icon: FileCode2, color: "text-emerald-400" },
  rb: { icon: FileCode2, color: "text-rose-400" },
  go: { icon: FileCode2, color: "text-cyan-400" },
  rs: { icon: FileCode2, color: "text-orange-400" },
  java: { icon: FileCode2, color: "text-red-400" },
  kt: { icon: FileCode2, color: "text-violet-400" },
  php: { icon: FileCode2, color: "text-indigo-400" },
  c: { icon: FileCode2, color: "text-sky-400" },
  h: { icon: FileCode2, color: "text-sky-400" },
  cpp: { icon: FileCode2, color: "text-sky-400" },
  cs: { icon: FileCode2, color: "text-green-400" },
  swift: { icon: FileCode2, color: "text-orange-400" },
  json: { icon: FileJson, color: "text-amber-300" },
  jsonc: { icon: FileJson, color: "text-amber-300" },
  yaml: { icon: Cog, color: "text-pink-400" },
  yml: { icon: Cog, color: "text-pink-400" },
  toml: { icon: Cog, color: "text-pink-400" },
  ini: { icon: Cog, color: "text-pink-400" },
  env: { icon: Cog, color: "text-pink-400" },
  md: { icon: FileText, color: "text-zinc-300" },
  mdx: { icon: FileText, color: "text-zinc-300" },
  txt: { icon: FileText, color: "text-zinc-400" },
  css: { icon: Palette, color: "text-sky-400" },
  scss: { icon: Palette, color: "text-pink-400" },
  less: { icon: Palette, color: "text-blue-400" },
  html: { icon: Globe, color: "text-orange-400" },
  svg: { icon: Image, color: "text-purple-400" },
  png: { icon: Image, color: "text-purple-400" },
  jpg: { icon: Image, color: "text-purple-400" },
  sql: { icon: Database, color: "text-teal-400" },
  sh: { icon: Terminal, color: "text-lime-400" },
  bash: { icon: Terminal, color: "text-lime-400" },
  dockerfile: { icon: Boxes, color: "text-blue-300" },
};

export function fileIcon(path: string): IconMeta {
  const name = baseName(path).toLowerCase();
  if (name === "dockerfile") return EXT_ICONS.dockerfile;
  if (name.startsWith(".env")) return EXT_ICONS.env;
  const ext = fileExtension(path);
  return EXT_ICONS[ext] ?? { icon: Hash, color: "text-zinc-500" };
}

export interface StructureGroup {
  key: string;
  label: string;
  icon: LucideIcon;
  color: string;
    categories: FileCategory[];
}

export const STRUCTURE_GROUPS: StructureGroup[] = [
  { key: "auth", label: "Authentication", icon: KeyRound, color: "text-amber-400", categories: ["auth"] },
  { key: "api", label: "API", icon: Route, color: "text-blue-400", categories: ["api"] },
  { key: "service", label: "Services", icon: Server, color: "text-violet-400", categories: ["service"] },
  { key: "database", label: "Database", icon: Database, color: "text-teal-400", categories: ["database"] },
  { key: "model", label: "Models", icon: Boxes, color: "text-emerald-400", categories: ["model"] },
  { key: "config", label: "Configuration", icon: Cog, color: "text-pink-400", categories: ["config", "project_descriptor", "ci"] },
  { key: "docs", label: "Documentation", icon: FileText, color: "text-zinc-300", categories: ["readme", "docs"] },
  { key: "test", label: "Tests", icon: FlaskConical, color: "text-lime-400", categories: ["test"] },
];

export function extraGroupForPath(path: string): string | null {
  const p = path.toLowerCase();
  if (/(^|\/)(util|utils|helpers?|lib|common)(\/|\.)/.test(p)) return "utilities";
  if (/(^|\/)(route|router|routing|urls)(s)?(\/|\.)/.test(p)) return "routing";
  return null;
}

export const EXTRA_GROUPS: { key: string; label: string; icon: LucideIcon; color: string }[] = [
  { key: "utilities", label: "Utilities", icon: Wrench, color: "text-orange-400" },
  { key: "routing", label: "Routing", icon: Route, color: "text-cyan-400" },
];

export function prettyLanguage(lang: string | null | undefined): string {
  if (!lang) return "Unknown";
  const map: Record<string, string> = {
    ts: "TypeScript",
    tsx: "TypeScript",
    typescript: "TypeScript",
    js: "JavaScript",
    javascript: "JavaScript",
    py: "Python",
    python: "Python",
    go: "Go",
    rust: "Rust",
    java: "Java",
  };
  return map[lang.toLowerCase()] ?? lang.charAt(0).toUpperCase() + lang.slice(1);
}

export function monacoLanguage(path: string, language?: string | null): string {
  const ext = fileExtension(path);
  const byExt: Record<string, string> = {
    ts: "typescript",
    tsx: "typescript",
    js: "javascript",
    jsx: "javascript",
    mjs: "javascript",
    cjs: "javascript",
    py: "python",
    rb: "ruby",
    go: "go",
    rs: "rust",
    java: "java",
    kt: "kotlin",
    php: "php",
    c: "c",
    h: "c",
    cpp: "cpp",
    cs: "csharp",
    swift: "swift",
    json: "json",
    jsonc: "json",
    yaml: "yaml",
    yml: "yaml",
    toml: "ini",
    ini: "ini",
    md: "markdown",
    mdx: "markdown",
    css: "css",
    scss: "scss",
    less: "less",
    html: "html",
    sql: "sql",
    sh: "shell",
    bash: "shell",
  };
  if (byExt[ext]) return byExt[ext];
  if (language) return language.toLowerCase();
  return "plaintext";
}

export function formatBytes(bytes: number): string {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  const value = bytes / Math.pow(1024, i);
  return `${value.toFixed(value < 10 && i > 0 ? 1 : 0)} ${units[i]}`;
}
