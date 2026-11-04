import { describe, expect, it } from "vitest";
import type { Schemas } from "@/api/client";
import { idleRun, type RunAction, runReducer, totals } from "./runState";

const span = (overrides: Partial<Schemas["TraceSpan"]> = {}): Schemas["TraceSpan"] => ({
  id: 1,
  kind: "llm_call",
  endpoint: "messages",
  model: "claude-haiku-5-5",
  startMs: 0,
  durationMs: 500,
  statusCode: 200,
  inputTokens: 100,
  outputTokens: 20,
  cacheReadTokens: 0,
  cacheWriteTokens: 0,
  costUsd: 0.00002,
  stopReason: "end_turn",
  toolUses: [],
  request: null,
  response: null,
  ...overrides,
});

const play = (...actions: RunAction[]) => actions.reduce(runReducer, idleRun);
const ev = (event: Schemas["RunEvent"]): RunAction => ({ type: "event", event });

describe("runReducer", () => {
  it("merges consecutive output of the same stream", () => {
    const state = play(
      { type: "start", mode: "run" },
      ev({ type: "stdout", text: "a" }),
      ev({ type: "stdout", text: "b\n" }),
      ev({ type: "stderr", text: "oops\n" }),
      ev({ type: "stdout", text: "c" }),
    );
    expect(state.output).toEqual([
      { stream: "stdout", text: "ab\n" },
      { stream: "stderr", text: "oops\n" },
      { stream: "stdout", text: "c" },
    ]);
    expect(state.phase).toBe("running");
  });

  it("collects tests, trace spans and warnings, then finishes", () => {
    const state = play(
      { type: "start", mode: "check" },
      ev({ type: "trace", span: span() }),
      ev({ type: "warning", text: "Budget reached" }),
      ev({ type: "test", result: { name: "test_ok", passed: true } }),
      ev({ type: "done", status: "succeeded", exitCode: 0 }),
    );
    expect(state.spans).toHaveLength(1);
    expect(state.warnings).toEqual(["Budget reached"]);
    expect(state.tests).toEqual([{ name: "test_ok", passed: true }]);
    expect([state.phase, state.status, state.exitCode, state.mode]).toEqual(["done", "succeeded", 0, "check"]);
  });

  it("starts over when the stream reconnects (the server replays everything)", () => {
    const state = play({ type: "start", mode: "run" }, ev({ type: "stdout", text: "first" }), { type: "replay" });
    expect(state.output).toEqual([]);
    expect(state.mode).toBe("run");
  });

  it("reports start errors as stderr and a failed run", () => {
    const state = play({ type: "start", mode: "run" }, { type: "error", message: "Exercise not found." });
    expect(state.status).toBe("failed");
    expect(state.output).toEqual([{ stream: "stderr", text: "Exercise not found.\n" }]);
  });
});

describe("totals", () => {
  it("sums calls, tokens (including cache) and cost", () => {
    const t = totals([span(), span({ id: 2, cacheReadTokens: 50, costUsd: null })]);
    expect(t).toEqual({ calls: 2, inputTokens: 250, outputTokens: 40, costUsd: 0.00002 });
  });
});
