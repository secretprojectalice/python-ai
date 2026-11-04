import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Schemas } from "@/api/client";
import { TracePanel } from "./TracePanel";

const span: Schemas["TraceSpan"] = {
  id: 7,
  kind: "llm_call",
  endpoint: "messages",
  model: "claude-haiku-5-5",
  startMs: 120,
  durationMs: 840,
  statusCode: 200,
  inputTokens: 100,
  outputTokens: 20,
  cacheReadTokens: 0,
  cacheWriteTokens: 0,
  costUsd: 0.00002,
  stopReason: "tool_use",
  toolUses: ["search"],
  request: { messages: [{ role: "user", content: "hi" }] },
  response: { content: [{ type: "text", text: "Hello from Claude" }] },
};

describe("TracePanel", () => {
  it("explains itself when there are no calls", () => {
    render(<TracePanel spans={[]} warnings={[]} />);
    expect(screen.getByText(/Every Claude call your code makes/)).toBeInTheDocument();
  });

  it("shows totals and expands a call into its request and response", async () => {
    render(<TracePanel spans={[span]} warnings={["Monthly LLM budget of $1.00 reached"]} />);
    expect(screen.getByRole("alert")).toHaveTextContent("budget");
    expect(screen.getByText(/1 call · 100 in · 20 out · \$0.00002/)).toBeInTheDocument();
    expect(screen.queryByText("tool: search")).not.toBeInTheDocument();

    await userEvent.setup().click(screen.getByRole("button", { name: /claude-haiku-5-5/ }));
    expect(screen.getByText("tool: search")).toBeInTheDocument();
    expect(screen.getByText("stop: tool_use")).toBeInTheDocument();
    expect(screen.getByText(/Hello from Claude/)).toBeInTheDocument();
  });
});
