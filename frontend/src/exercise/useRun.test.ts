import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/api/hooks", () => ({
  startRun: vi.fn(async () => ({ runId: "r1" })),
  useRefreshProgress: () => () => undefined,
}));

/** Minimal EventSource double: the test pushes server events by hand. */
class FakeEventSource {
  static last: FakeEventSource;
  onopen: (() => void) | null = null;
  onmessage: ((m: { data: string }) => void) | null = null;
  closed = false;
  constructor(readonly url: string) {
    FakeEventSource.last = this;
  }
  close() {
    this.closed = true;
  }
  emit(event: object) {
    this.onmessage?.({ data: JSON.stringify(event) });
  }
}

const { useRun } = await import("./useRun");

beforeEach(() => vi.stubGlobal("EventSource", FakeEventSource));
afterEach(() => vi.unstubAllGlobals());

describe("useRun", () => {
  it("saves first, follows events and closes the stream when done", async () => {
    const save = vi.fn(async () => undefined);
    const { result } = renderHook(() => useRun("m0-hello", save));

    await act(() => result.current.start("check"));
    const source = FakeEventSource.last;
    expect(save).toHaveBeenCalledOnce();
    expect(source.url).toBe("/api/runs/r1/events");

    act(() => {
      source.onopen?.();
      source.emit({ type: "test", result: { name: "t", passed: true } });
      source.emit({ type: "done", status: "succeeded", exitCode: 0 });
    });

    expect(result.current.state.tests).toHaveLength(1);
    expect(result.current.state.status).toBe("succeeded");
    expect(source.closed).toBe(true); // no reconnect + replay
  });
});
