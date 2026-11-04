import { CheckCircle2, XCircle } from "lucide-react";
import type { RunState } from "./runState";

export function TestsPanel({ run }: { run: RunState }) {
  if (run.mode !== "check")
    return <p className="p-4 text-sm text-muted-foreground">Press Check to run the hidden tests against your code.</p>;
  if (run.phase !== "done") return <p className="p-4 text-sm text-muted-foreground">Running tests…</p>;
  if (!run.tests.length)
    return (
      <p className="p-4 text-sm text-danger">
        No test results. Your code may have crashed on import: see the Output tab.
      </p>
    );
  const passed = run.tests.filter((t) => t.passed).length;
  return (
    <div className="h-full overflow-auto p-4">
      <p className="mb-3 text-sm font-medium">
        {passed} of {run.tests.length} tests passed
      </p>
      <ul className="space-y-2">
        {run.tests.map((t) => (
          <li key={t.name} className="flex items-start gap-2 text-sm">
            {t.passed ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" aria-label="passed" />
            ) : (
              <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-label="failed" />
            )}
            <div className="min-w-0">
              <span className="font-mono">{t.name}</span>
              {t.message && <pre className="mt-1 whitespace-pre-wrap text-xs text-muted-foreground">{t.message}</pre>}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
