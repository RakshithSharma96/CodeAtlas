import { motion } from "framer-motion";
import { Compass } from "lucide-react";
import type { ReactNode } from "react";

interface AuthCardProps {
  title: string;
  description: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function AuthCard({ title, description, children, footer }: AuthCardProps) {
  return (
    <div className="flex min-h-screen w-full bg-background">
      {}
      <div className="relative hidden w-1/2 flex-col justify-center overflow-hidden border-r border-border bg-zinc-950 p-12 lg:flex xl:p-24">
        {}
        <div className="pointer-events-none absolute -left-40 -top-40 h-[600px] w-[600px] rounded-full bg-primary/5 blur-[100px]" />
        
        {}
        <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(to_right,#8080800a_1px,transparent_1px),linear-gradient(to_bottom,#8080800a_1px,transparent_1px)] bg-[size:24px_24px] [mask-image:radial-gradient(ellipse_60%_60%_at_50%_50%,#000_70%,transparent_100%)]" />

        {}
        <div className="absolute left-12 top-12 z-10 flex items-center gap-5 xl:left-24 xl:top-24">
          <div className="flex h-20 w-20 overflow-hidden items-center justify-center rounded-2xl bg-black shadow-lg shadow-primary/20">
            <img src="/logo.png" alt="CodeAtlas Logo" className="h-full w-full object-cover" />
          </div>
          <span className="text-5xl font-extrabold tracking-tighter text-zinc-50">CodeAtlas</span>
        </div>

        {}
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.2 }}
          className="relative z-10 mb-12 w-full max-w-lg rounded-xl border border-white/10 bg-black/40 p-6 shadow-2xl backdrop-blur-xl"
        >
          <div className="mb-5 flex items-center gap-2">
            <div className="h-3 w-3 rounded-full bg-red-500/80" />
            <div className="h-3 w-3 rounded-full bg-yellow-500/80" />
            <div className="h-3 w-3 rounded-full bg-green-500/80" />
          </div>
          <div className="space-y-2 font-mono text-sm leading-relaxed text-zinc-300">
            <p><span className="text-blue-400">import</span> {"{ CodeAtlas }"} <span className="text-blue-400">from</span> <span className="text-green-400">"@rag/core"</span>;</p>
            <br />
            <p><span className="text-purple-400">const</span> atlas = <span className="text-blue-400">await</span> CodeAtlas.index(<span className="text-green-400">"./src"</span>);</p>
            <p><span className="text-purple-400">const</span> insight = <span className="text-blue-400">await</span> atlas.ask(</p>
            <p className="ml-4 text-green-400">"How does the authentication flow scale?"</p>
            <p>);</p>
          </div>
        </motion.div>

        {}
        <div className="relative z-10 max-w-lg">
          <h1 className="mb-6 text-4xl font-semibold tracking-tight text-zinc-50 lg:text-5xl">
            Navigate your architecture with zero friction.
          </h1>
          <p className="text-lg text-zinc-400">
            The RAG-powered AI codebase assistant. Import repositories, index them instantly, and ask complex architectural questions.
          </p>
        </div>
      </div>

      {}
      <div className="flex flex-1 items-center justify-center bg-card p-4 sm:p-8 lg:p-12">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: "easeOut" }}
          className="w-full max-w-md"
        >
          {}
          <div className="mb-8 flex flex-col items-center justify-center space-y-4 lg:hidden">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-md">
              <Compass className="h-7 w-7" strokeWidth={2.5} />
            </div>
            <span className="text-4xl font-extrabold tracking-tighter text-card-foreground">CodeAtlas</span>
          </div>

          <div className="mb-8 space-y-1 text-center lg:text-left">
            <h2 className="text-3xl font-semibold tracking-tight text-card-foreground">{title}</h2>
            <p className="text-base text-muted-foreground">{description}</p>
          </div>
          
          <div className="rounded-2xl border border-border bg-zinc-950 p-8 shadow-sm">
            <div className="mb-6 flex flex-col gap-3">
              <button 
                onClick={() => {
                  window.location.href = "http://localhost:8000/api/v1/oauth/github/login";
                }}
                className="flex w-full items-center justify-center gap-3 rounded-lg border border-border bg-card px-4 py-2.5 text-sm font-medium text-card-foreground transition-colors hover:bg-zinc-900">
                <svg className="h-5 w-5" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M12 2C6.477 2 2 6.477 2 12c0 4.42 2.865 8.166 6.839 9.489.5.092.682-.217.682-.482 0-.237-.008-.866-.013-1.7-2.782.603-3.369-1.34-3.369-1.34-.454-1.156-1.11-1.462-1.11-1.462-.908-.62.069-.608.069-.608 1.003.07 1.531 1.03 1.531 1.03.892 1.529 2.341 1.087 2.91.831.092-.646.35-1.086.636-1.336-2.22-.253-4.555-1.11-4.555-4.943 0-1.091.39-1.984 1.029-2.683-.103-.253-.446-1.27.098-2.647 0 0 .84-.269 2.75 1.025A9.578 9.578 0 0112 6.836c.85.004 1.705.114 2.504.336 1.909-1.294 2.747-1.025 2.747-1.025.546 1.379.203 2.394.1 2.647.64.699 1.028 1.592 1.028 2.683 0 3.842-2.339 4.687-4.566 4.935.359.309.678.919.678 1.852 0 1.336-.012 2.415-.012 2.743 0 .267.18.578.688.48C19.138 20.161 22 16.418 22 12c0-5.523-4.477-10-10-10z" />
                </svg>
                Continue with GitHub
              </button>
            </div>
            
            <div className="relative mb-6">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t border-border" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-zinc-950 px-3 text-muted-foreground">Or continue with email</span>
              </div>
            </div>

            {children}
          </div>
          
          {footer && <div className="mt-8 text-center text-sm text-muted-foreground">{footer}</div>}
        </motion.div>
      </div>
    </div>
  );
}
