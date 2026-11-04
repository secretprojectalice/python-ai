import { AlertTriangle, ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import type { Schemas } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { totals } from "./runState";

type Span = Schemas["TraceSpan"];

export function TracePanel({ spans, warnings }: { spans: Span[]; warnings: string[] }) {
  const [open, setOpen] = useState<number | null>(null);
  if (!spans.length && !warnings.length)
    return (
      <p className="p-4 text-sm text-muted-foreground">
        Every Claude call your code makes shows up here: model, tokens, cost, and the exact request and response.
      </p>
    );
  const t = totals(spans);
  const end = Math.max(1, ...spans.map((s) => s.startMs + s.durationMs));

  return (
    <div className="h-full overflow-auto p-4">
      {warnings.map((w, i) => (
        <p key={i} role="alert" className="mb-3 flex items-center gap-2 rounded-md bg-warning/15 px-3 py-2 text-sm">
          <AlertTriangle className="h-4 w-4 text-warning" /> {w}
        </p>
      ))}
      <p className="mb-3 text-sm text-muted-foreground">
        {t.calls} call{t.calls === 1 ? "" : "s"} · {t.inputTokens.toLocaleString()} in ·{" "}
        {t.outputTokens.toLocaleString()} out · ${t.costUsd.toFixed(5)}
      </p>
      <ol className="space-y-1.5">
        {spans.map((s, i) => (
          <li key={s.id}>
            <button
              type="button"
              className="flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted"
              aria-expanded={open === s.id}
              onClick={() => setOpen(open === s.id ? null : s.id)}
            >
              {open === s.id ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
              <span className="w-6 text-muted-foreground">#{i + 1}</span>
              <span className="w-40 truncate font-mono text-xs">{s.model ?? s.endpoint}</span>
              <span className="relative h-2.5 flex-1 rounded bg-muted" aria-hidden>
                <span
                  className={cn("absolute h-full rounded", s.statusCode === 200 ? "bg-primary" : "bg-danger")}
                  style={{
                    left: `${(s.startMs / end) * 100}%`,
                    width: `${Math.max(1, (s.durationMs / end) * 100)}%`,
                  }}
                />
              </span>
              <span className="w-16 text-right text-xs text-muted-foreground">
                {(s.durationMs / 1000).toFixed(2)}s
              </span>
              <span className="w-28 text-right text-xs">
                {s.inputTokens + s.cacheReadTokens + s.cacheWriteTokens} → {s.outputTokens}
              </span>
              <span className="w-20 text-right text-xs">{s.costUsd == null ? "?" : `$${s.costUsd.toFixed(5)}`}</span>
            </button>
            {open === s.id && <SpanDetails span={s} />}
          </li>
        ))}
      </ol>
    </div>
  );
}

function SpanDetails({ span }: { span: Span }) {
  return (
    <div className="mt-1 mb-3 ml-9 space-y-2 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <Badge className={span.statusCode === 200 ? "" : "border-danger text-danger"}>HTTP {span.statusCode}</Badge>
        {span.stopReason && <Badge>stop: {span.stopReason}</Badge>}
        {span.cacheReadTokens > 0 && <Badge>cache read {span.cacheReadTokens}</Badge>}
        {span.cacheWriteTokens > 0 && <Badge>cache write {span.cacheWriteTokens}</Badge>}
        {span.toolUses.map((name, i) => (
          <Badge key={i} className="border-primary text-primary">
            tool: {name}
          </Badge>
        ))}
      </div>
      <Json label="Request" value={span.request} />
      <Json label="Response" value={span.response} />
    </div>
  );
}

function Json({ label, value }: { label: string; value: unknown }) {
  return (
    <details open={label === "Response"}>
      <summary className="cursor-pointer font-medium">{label}</summary>
      <pre className="mt-1 max-h-80 overflow-auto rounded-md border border-border bg-code p-3 font-mono">
        {JSON.stringify(value, null, 2)}
      </pre>
    </details>
  );
}
