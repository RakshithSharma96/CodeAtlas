import type * as React from "react";

import { cn } from "@/lib/utils";

function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("animate-pulse rounded-md bg-gradient-to-r from-zinc-800/60 via-zinc-700/40 to-zinc-800/60 bg-[length:200%_100%]", className)}
      {...props}
    />
  );
}

export { Skeleton };
