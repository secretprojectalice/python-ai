import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OutputPanel } from "./OutputPanel";
import { idleRun, type RunState } from "./runState";

const running = (text: string): RunState => ({
  ...idleRun,
  mode: "run",
  phase: "done",
  output: [{ stream: "stdout", text }],
});

describe("OutputPanel", () => {
  afterEach(() => {
    delete (Element.prototype as Partial<Element>).scrollIntoView;
  });

  it("survives repeated runs when scrollIntoView returns a Promise (current Chrome)", () => {
    Element.prototype.scrollIntoView = vi.fn(() => Promise.resolve()) as unknown as Element["scrollIntoView"];
    const { rerender } = render(<OutputPanel run={running("Hiiii\n")} />);
    // Second run: new output -> React runs the previous effect's cleanup.
    expect(() => rerender(<OutputPanel run={{ ...idleRun, mode: "run", phase: "starting" }} />)).not.toThrow();
    expect(() => rerender(<OutputPanel run={running("Hiiii again\n")} />)).not.toThrow();
    expect(screen.getByText("Hiiii again")).toBeInTheDocument();
  });

  it("shows stderr chunks", () => {
    render(<OutputPanel run={{ ...idleRun, phase: "done", output: [{ stream: "stderr", text: "Traceback" }] }} />);
    expect(screen.getByText("Traceback")).toHaveClass("text-danger");
  });

  it("shows platform warnings before the output", () => {
    render(<OutputPanel run={{ ...running("results\n"), warnings: ["No Tavily key on your profile"] }} />);
    const warning = screen.getByText(/No Tavily key/);
    expect(warning).toHaveClass("text-warning");
    expect(warning.compareDocumentPosition(screen.getByText("results"))).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  });
});
