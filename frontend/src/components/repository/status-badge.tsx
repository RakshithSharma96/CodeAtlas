import { motion } from "framer-motion";

import { Badge } from "@/components/ui/badge";
import type { RepositoryStatus } from "@/types/repository";
import { IN_PROGRESS_STATUSES } from "@/types/repository";
import { STATUS_BADGE_CLASSES, STATUS_DOT_CLASSES, STATUS_LABEL } from "@/utils/status";

export function StatusBadge({ status }: { status: RepositoryStatus }) {
  const isActive = IN_PROGRESS_STATUSES.includes(status);
  return (
    <Badge variant="outline" className={STATUS_BADGE_CLASSES[status]}>
      <motion.span
        className={`h-1.5 w-1.5 rounded-full ${STATUS_DOT_CLASSES[status]}`}
        animate={isActive ? { opacity: [1, 0.3, 1] } : { opacity: 1 }}
        transition={isActive ? { duration: 1.4, repeat: Infinity, ease: "easeInOut" } : undefined}
      />
      {STATUS_LABEL[status]}
    </Badge>
  );
}
