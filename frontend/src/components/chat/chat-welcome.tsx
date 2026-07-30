import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";

import type { AgentType } from "@/types/chat";
import { AGENTS } from "./agent-selector";

const AGENT_CONTENT: Record<
  AgentType,
  { title: string; desc: string; suggestions: string[] }
> = {
  repository: {
    title: "Ask me anything about this repo",
    desc: "I'll search the indexed code and answer with citations to the exact files and lines.",
    suggestions: [
      "What does this repository do?",
      "Where is the authentication logic?",
      "Explain the main data models.",
      "How is the API structured?",
    ],
  },
  knowledge: {
    title: "Broad Programming Knowledge",
    desc: "I'll answer general coding, architecture, and technology questions using world knowledge.",
    suggestions: [
      "Explain the event loop in Node.js.",
      "What are the SOLID principles?",
      "How does OAuth 2.0 work?",
      "Compare React context vs Redux.",
    ],
  },
  hybrid: {
    title: "Codebase + World Knowledge",
    desc: "I'll combine deep context from this repository with general programming concepts.",
    suggestions: [
      "How can we improve the performance here?",
      "Are there security vulnerabilities in this code?",
      "Explain this repo's architecture patterns.",
      "How does this compare to standard practices?",
    ],
  },
  tutor: {
    title: "Learn this Codebase",
    desc: "I'll explain concepts interactively and guide you through the repository step-by-step.",
    suggestions: [
      "Explain the routing logic like I'm 5.",
      "Walk me through a typical user flow.",
      "Quiz me on the core data models.",
      "What's a good first issue to tackle?",
    ],
  },
  generate: {
    title: "Generate New Code",
    desc: "I'll write new features, tests, or refactor existing code based on the repository context.",
    suggestions: [
      "Write a unit test for the main service.",
      "Add a new API endpoint for users.",
      "Refactor the authentication middleware.",
      "Generate a Dockerfile for this project.",
    ],
  },
};

export function ChatWelcome({
  agent,
  onSuggestion,
}: {
  agent: AgentType;
  onSuggestion: (text: string) => void;
}) {
  const content = AGENT_CONTENT[agent] || AGENT_CONTENT.repository;
  const agentMeta = AGENTS.find((a) => a.id === agent);
  const Icon = agentMeta?.icon || Sparkles;

  return (
    <motion.div
      key={agent} 
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="flex h-full flex-col items-center justify-center px-6 text-center"
    >
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary shadow-sm">
        <Icon className="h-6 w-6 text-primary-foreground" />
      </div>
      <h2 className="text-lg font-semibold text-foreground tracking-tight">
        {content.title}
      </h2>
      <p className="mt-1.5 max-w-sm text-sm text-muted-foreground">
        {content.desc}
      </p>

      <div className="mt-6 grid w-full max-w-md grid-cols-1 gap-2 sm:grid-cols-2">
        {content.suggestions.map((s) => (
          <button
            key={s}
            onClick={() => onSuggestion(s)}
            className="rounded-lg border border-border bg-card px-3.5 py-2.5 text-left text-xs text-muted-foreground transition-colors hover:border-border hover:bg-accent hover:text-foreground shadow-sm"
          >
            {s}
          </button>
        ))}
      </div>
    </motion.div>
  );
}
