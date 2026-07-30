import { motion } from "framer-motion";
import { Activity, FolderGit2, LogOut } from "lucide-react";
import { NavLink } from "react-router-dom";

import { useAuth } from "@/hooks/use-auth";
import { cn } from "@/lib/utils";

const navItems = [
  { to: "/dashboard", label: "Repositories", icon: FolderGit2 },
  { to: "/analyzer", label: "Architecture Insights", icon: Activity },
];

export function Sidebar() {
  const { user, logout } = useAuth();

  return (
    <motion.aside
      initial={{ x: -24, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
      className="flex h-screen w-64 shrink-0 flex-col border-r border-border bg-background/60 backdrop-blur-xl"
    >
      <div className="flex items-center gap-3 px-6 py-6">
        <div className="flex h-10 w-10 overflow-hidden shrink-0 items-center justify-center rounded-xl bg-black shadow-sm border border-white/5">
          <img src="/logo.png" alt="CodeAtlas Logo" className="h-full w-full object-cover scale-[2.2]" />
        </div>
        <span className="text-base font-bold tracking-tight text-foreground">CodeAtlas</span>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-accent text-accent-foreground"
                  : "text-muted-foreground hover:bg-muted/50 hover:text-foreground",
              )
            }
          >
            <item.icon className="h-4 w-4" />
            {item.label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-border px-4 py-4">
        <div className="mb-3 flex items-center gap-3 rounded-md px-2 py-1.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-secondary text-xs font-semibold text-secondary-foreground">
            {user?.full_name?.slice(0, 1).toUpperCase() ?? "?"}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-foreground">{user?.full_name}</p>
            <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
          </div>
        </div>
        <button
          onClick={logout}
          className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
        >
          <LogOut className="h-4 w-4" />
          Log out
        </button>
      </div>
    </motion.aside>
  );
}
