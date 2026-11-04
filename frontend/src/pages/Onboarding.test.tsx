import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Schemas } from "@/api/client";

// In-memory backend: just enough of the API for onboarding and the home page.
let profile: Schemas["Profile"];
const ok = (data: unknown) => ({ data, response: new Response(null, { status: 200 }) });
// Real requests take a few ms; an instant fake would hide stale-cache bugs.
const later = <T,>(value: T) => new Promise<T>((resolve) => setTimeout(() => resolve(value), 30));

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: {
      GET: vi.fn(async (path: string) => {
        if (path === "/api/profile") return later(ok(structuredClone(profile)));
        if (path === "/api/models") return ok([{ id: "claude-haiku-5-5", name: "Claude Haiku 5.5", note: "" }]);
        if (path === "/api/modules") return ok([]);
        throw new Error(`unexpected GET ${path}`);
      }),
      PATCH: vi.fn(async (_path: string, { body }: { body: Partial<Schemas["Profile"]> }) => {
        profile = { ...profile, ...body };
        return ok(structuredClone(profile));
      }),
    },
  };
});

const { routes } = await import("@/App");

function renderApp() {
  const router = createMemoryRouter(routes, { initialEntries: ["/welcome"] });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

beforeEach(() => {
  profile = {
    displayName: "Learner",
    role: "learner",
    onboardingCompleted: false,
    model: "claude-haiku-5-5",
    monthlyBudgetUsd: null,
    monthSpendUsd: 0,
    keys: [
      { provider: "anthropic", configured: true, masked: "…a1b2" },
      { provider: "tavily", configured: false },
    ],
  };
});

describe("Onboarding", () => {
  it("requires a name before continuing", async () => {
    renderApp();
    const user = userEvent.setup();
    const next = await screen.findByRole("button", { name: "Continue" });
    expect(next).toBeDisabled();

    await user.type(screen.getByLabelText("Your name"), "   ");
    expect(next).toBeDisabled(); // whitespace doesn't count

    await user.type(screen.getByLabelText("Your name"), "Dmytro");
    expect(next).toBeEnabled();
  });

  it("finishes in a single pass and lands on the course home", async () => {
    const router = renderApp();
    const user = userEvent.setup();

    await user.type(await screen.findByLabelText("Your name"), "Dmytro");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("button", { name: "Start learning" }));

    expect(await screen.findByText("Welcome back, Dmytro")).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/");
    expect(screen.queryByText(/Step 1 of 2/)).not.toBeInTheDocument();
    expect(profile.onboardingCompleted).toBe(true);
  });

  it("has no Tavily step", async () => {
    renderApp();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Your name"), "Dmytro");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText(/Step 2 of 2/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/Tavily/)).not.toBeInTheDocument();
  });
});
