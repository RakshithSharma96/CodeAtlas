
import type { ChatMessage } from "@/types/chat";

const STORAGE_PREFIX = "codeatlas.chat.";
const SCROLL_PREFIX = "codeatlas.chat.scroll.";
const SCHEMA_VERSION = 1;

interface StoredConversation {
  v: number;
  messages: ChatMessage[];
}

function keyFor(repositoryId: string): string {
  return `${STORAGE_PREFIX}${repositoryId}`;
}

function scrollKeyFor(repositoryId: string): string {
  return `${SCROLL_PREFIX}${repositoryId}`;
}

export function loadConversation(repositoryId: string): ChatMessage[] {
  if (!repositoryId) return [];
  try {
    const raw = localStorage.getItem(keyFor(repositoryId));
    if (!raw) return [];
    const parsed = JSON.parse(raw) as StoredConversation;
    if (!parsed || parsed.v !== SCHEMA_VERSION || !Array.isArray(parsed.messages)) {
      return [];
    }
    
    
    return parsed.messages
      .filter((m) => m && typeof m.content === "string")
      .map((m) => ({ ...m, isPending: false, isStreaming: false }));
  } catch {
    return [];
  }
}

export function saveConversation(repositoryId: string, messages: ChatMessage[]): void {
  if (!repositoryId) return;
  try {
    
    const clean = messages
      .filter((m) => !m.isPending)
      .map(({ isPending: _p, isStreaming: _s, ...rest }) => rest);
    const payload: StoredConversation = { v: SCHEMA_VERSION, messages: clean };
    localStorage.setItem(keyFor(repositoryId), JSON.stringify(payload));
  } catch {
      }
}

export function clearConversation(repositoryId: string): void {
  if (!repositoryId) return;
  try {
    localStorage.removeItem(keyFor(repositoryId));
    localStorage.removeItem(scrollKeyFor(repositoryId));
  } catch {
      }
}

export function saveScrollPosition(repositoryId: string, scrollTop: number): void {
  if (!repositoryId) return;
  try {
    localStorage.setItem(scrollKeyFor(repositoryId), String(Math.round(scrollTop)));
  } catch {
      }
}

export function loadScrollPosition(repositoryId: string): number | null {
  if (!repositoryId) return null;
  try {
    const raw = localStorage.getItem(scrollKeyFor(repositoryId));
    if (raw === null) return null;
    const n = Number(raw);
    return Number.isFinite(n) ? n : null;
  } catch {
    return null;
  }
}
