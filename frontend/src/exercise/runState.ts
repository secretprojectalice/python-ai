import type { Schemas } from "@/api/client";

type RunEvent = Schemas["RunEvent"];
export type OutputChunk = { stream: "stdout" | "stderr"; text: string };

export type RunState = {
  mode: Schemas["RunMode"] | null;
  phase: "idle" | "starting" | "running" | "done";
  output: OutputChunk[];
  tests: Schemas["TestResult"][];
  spans: Schemas["TraceSpan"][];
  warnings: string[];
  status: Schemas["RunStatus"] | null;
  exitCode: number | null;
};

export const idleRun: RunState = {
  mode: null,
  phase: "idle",
  output: [],
  tests: [],
  spans: [],
  warnings: [],
  status: null,
  exitCode: null,
};

export type RunAction =
  | { type: "start"; mode: Schemas["RunMode"] }
  | { type: "replay" } // stream (re)connected: the server replays every event from the start
  | { type: "event"; event: RunEvent }
  | { type: "error"; message: string };

export function runReducer(state: RunState, action: RunAction): RunState {
  switch (action.type) {
    case "start":
      return { ...idleRun, mode: action.mode, phase: "starting" };
    case "replay":
      return { ...idleRun, mode: state.mode, phase: "running" };
    case "error":
      return {
        ...state,
        phase: "done",
        status: "failed",
        output: [...state.output, { stream: "stderr", text: `${action.message}\n` }],
      };
    case "event":
      return applyEvent(state, action.event);
  }
}

function applyEvent(state: RunState, event: RunEvent): RunState {
  switch (event.type) {
    case "stdout":
    case "stderr":
      return { ...state, phase: "running", output: appendOutput(state.output, event.type, event.text ?? "") };
    case "test":
      return event.result ? { ...state, tests: [...state.tests, event.result] } : state;
    case "trace":
      return event.span ? { ...state, spans: [...state.spans, event.span] } : state;
    case "warning":
      return { ...state, warnings: [...state.warnings, event.text ?? ""] };
    case "done":
      return { ...state, phase: "done", status: event.status ?? null, exitCode: event.exitCode ?? null };
    default:
      return state;
  }
}

/** Merge consecutive chunks of the same stream so the console renders few nodes. */
function appendOutput(output: OutputChunk[], stream: OutputChunk["stream"], text: string): OutputChunk[] {
  const last = output.at(-1);
  if (last?.stream === stream) return [...output.slice(0, -1), { stream, text: last.text + text }];
  return [...output, { stream, text }];
}

export function totals(spans: Schemas["TraceSpan"][]) {
  return spans.reduce(
    (t, s) => ({
      calls: t.calls + 1,
      inputTokens: t.inputTokens + s.inputTokens + s.cacheReadTokens + s.cacheWriteTokens,
      outputTokens: t.outputTokens + s.outputTokens,
      costUsd: t.costUsd + (s.costUsd ?? 0),
    }),
    { calls: 0, inputTokens: 0, outputTokens: 0, costUsd: 0 },
  );
}
