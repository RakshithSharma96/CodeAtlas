import { ChevronRight } from "lucide-react";

import { fileIcon } from "@/lib/file-meta";
import { cn } from "@/lib/utils";

export function Breadcrumb({ path }: { path: string }) {
  const segments = path.split("/").filter(Boolean);
  const { icon: Icon, color } = fileIcon(path);

  return (
    <div className="flex items-center gap-0.5 overflow-x-auto text-[11.5px] text-zinc-500">
      {segments.map((seg, i) => {
        const isLast = i === segments.length - 1;
        return (
          <span key={i} className="flex shrink-0 items-center gap-0.5">
            {i > 0 && <ChevronRight className="h-3 w-3 text-zinc-700" />}
            {isLast && <Icon className={cn("mr-1 h-3.5 w-3.5", color)} />}
            <span
              className={cn(
                "whitespace-nowrap",
                isLast ? "font-medium text-zinc-200" : "text-zinc-500",
              )}
            >
              {seg}
            </span>
          </span>
        );
      })}
    </div>
  );
}
