import { CheckCircle2, Circle, CircleDot } from "lucide-react";
import type { Schemas } from "@/api/client";
import { cn } from "@/lib/utils";

type Status = Schemas["ItemStatus"] | Schemas["ExerciseStatus"];

const LABELS: Record<Status, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  completed: "Completed",
  passed: "Passed",
};

export function StatusIcon({ status, className }: { status: Status; className?: string }) {
  const props = { className: cn("h-4 w-4 shrink-0", className), "aria-label": LABELS[status] };
  if (status === "completed" || status === "passed")
    return <CheckCircle2 {...props} className={cn(props.className, "text-success")} />;
  if (status === "in_progress")
    return <CircleDot {...props} className={cn(props.className, "text-warning")} />;
  return <Circle {...props} className={cn(props.className, "text-muted-foreground")} />;
}
