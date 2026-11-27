import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Schemas } from "@/api/client";
import { AppLayout } from "@/layout/AppLayout";

const profile: Schemas["Profile"] = {
  displayName: "Learner",
  role: "learner",
  onboardingCompleted: true,
  model: "claude-haiku-5-5",
  monthlyBudgetUsd: null,
  monthSpendUsd: 0,
  keys: [],
};
const ok = (data: unknown) => ({ data, response: new Response(null, { status: 200 }) });

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: {
      GET: vi.fn(async (path: string) => {
        if (path === "/api/profile") return ok(profile);
        if (path === "/api/modules") return ok([]);
        throw new Error(`unexpected GET ${path}`);
      }),
    },
  };
});

function renderAt(path: string) {
  const router = createMemoryRouter(
    [
      {
        element: <AppLayout />,
        children: [
          { path: "/lessons/:id", element: <p>lesson</p> },
          { path: "/exercises/:id", element: <p>exercise</p> },
        ],
      },
    ],
    { initialEntries: [path] },
  );
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

const outline = () => screen.queryByRole("navigation", { name: "Course outline" });

beforeEach(() => localStorage.clear());

describe("course outline", () => {
  it("is shown on lessons and hidden on exercises by default", async () => {
    const router = renderAt("/lessons/a");
    await screen.findByText("lesson");
    expect(outline()).toBeInTheDocument();

    await router.navigate("/exercises/x");
    await screen.findByText("exercise");
    expect(outline()).not.toBeInTheDocument();
  });

  it("remembers the choice on exercises separately from lessons", async () => {
    const user = userEvent.setup();
    const router = renderAt("/exercises/x");
    await screen.findByText("exercise");
    await user.click(screen.getByRole("button", { name: "Show course outline" }));
    expect(outline()).toBeInTheDocument();

    await router.navigate("/lessons/a");
    await screen.findByText("lesson");
    await user.click(screen.getByRole("button", { name: "Hide course outline" }));
    expect(outline()).not.toBeInTheDocument();

    await router.navigate("/exercises/y");
    await screen.findByText("exercise");
    expect(outline()).toBeInTheDocument();
  });
});
