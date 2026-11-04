import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Schemas } from "./client";

const ok = (data: unknown) => ({ data, response: new Response(null, { status: 200 }) });
const calls: string[] = [];
let releasePut: () => void = () => undefined;

vi.mock("./client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./client")>();
  return {
    ...actual,
    api: {
      GET: vi.fn(async (path: string) => {
        calls.push(`GET ${path}`);
        return ok([{ path: "main.py", content: "saved" }]);
      }),
      PUT: vi.fn(async (path: string) => {
        calls.push(`PUT ${path} start`);
        await new Promise<void>((resolve) => (releasePut = resolve));
        calls.push(`PUT ${path} done`);
        return ok(null);
      }),
      POST: vi.fn(async () => ok({ correct: true, explanation: "Yes.", correctOptionIds: ["b"] })),
    },
  };
});

const { saveFiles, useAnswerQuiz, useFiles, useResetProgress, withAnswer } = await import("./hooks");

function wrapper(client: QueryClient) {
  return ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const quiz: Schemas["Quiz"] = {
  id: "m0-pydantic",
  questions: [
    { id: "q1", type: "single", prompt: "?", options: [{ id: "a", text: "A" }, { id: "b", text: "B" }], lastAnswer: null },
  ],
};

beforeEach(() => {
  calls.length = 0;
});

describe("files", () => {
  it("loading waits for an in-flight save (leave the editor and come straight back)", async () => {
    const save = saveFiles("ex", [{ path: "main.py", content: "saved" }]);
    const client = new QueryClient();
    const { result } = renderHook(() => useFiles("ex"), { wrapper: wrapper(client) });

    await waitFor(() => expect(calls).toContain("PUT /api/exercises/{exercise_id}/files start"));
    expect(calls.some((c) => c.startsWith("GET"))).toBe(false); // not before the save lands

    act(() => releasePut());
    await save;
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(calls).toEqual([
      "PUT /api/exercises/{exercise_id}/files start",
      "PUT /api/exercises/{exercise_id}/files done",
      "GET /api/exercises/{exercise_id}/files",
    ]);
  });
});

describe("quiz answers", () => {
  it("update the cached quiz, so going back to the lesson shows them at once", async () => {
    const client = new QueryClient();
    client.setQueryData(["quiz", quiz.id], quiz);
    const { result } = renderHook(() => useAnswerQuiz(quiz.id), { wrapper: wrapper(client) });

    await act(() => result.current.mutateAsync({ questionId: "q1", selected: ["b"] }));

    const cached = client.getQueryData<Schemas["Quiz"]>(["quiz", quiz.id]);
    expect(cached?.questions[0].lastAnswer).toEqual({
      correct: true,
      explanation: "Yes.",
      correctOptionIds: ["b"],
      selected: ["b"],
    });
  });

  it("keep a correct answer even if a later one is wrong (same rule as the server)", () => {
    const correct = { correct: true, explanation: "", correctOptionIds: ["b"] };
    const once = withAnswer(quiz, { questionId: "q1", selected: ["b"] }, correct);
    const twice = withAnswer(once, { questionId: "q1", selected: ["a"] }, { ...correct, correct: false });
    expect(twice.questions[0].lastAnswer?.selected).toEqual(["b"]);
  });
});

describe("debug: reset progress", () => {
  it("drops cached quizzes and files, so the next visit can't show old answers", async () => {
    const client = new QueryClient();
    client.setQueryData(["quiz", quiz.id], quiz);
    client.setQueryData(["files", "ex"], [{ path: "main.py", content: "old" }]);
    const { result } = renderHook(() => useResetProgress(), { wrapper: wrapper(client) });

    await act(() => result.current.mutateAsync({ scope: "all" }));

    expect(client.getQueryData(["quiz", quiz.id])).toBeUndefined();
    expect(client.getQueryData(["files", "ex"])).toBeUndefined();
  });
});
