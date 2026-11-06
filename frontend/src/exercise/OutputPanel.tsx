import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import type { RunState } from "./runState";

export function OutputPanel({ run }: { run: RunState }) {
  const end = useRef<HTMLDivElement>(null);
  // Braces matter: Chrome's scrollIntoView returns a Promise, and an effect must return
  // nothing or a cleanup function (returning the Promise crashed the second run).
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "end" });
  }, [run.output]);

  if (run.phase === "idle")
    return (
      <p className="p-4 text-sm text-muted-foreground">Press Run to execute your code. Output appears here live.</p>
    );
  return (
    <pre className="h-full overflow-auto p-4 font-mono text-[13px] leading-5" aria-live="polite">
      {run.warnings.map((w, i) => (
        <span key={`w${i}`} className="block text-warning">
          ⚠ {w}
        </span>
      ))}
      {run.output.map((chunk, i) => (
        <span key={i} className={cn(chunk.stream === "stderr" && "text-danger")}>
          {chunk.text}
        </span>
      ))}
      {run.phase !== "done" && <span className="animate-pulse text-muted-foreground">▍</span>}
      <div ref={end} />
    </pre>
  );
}
