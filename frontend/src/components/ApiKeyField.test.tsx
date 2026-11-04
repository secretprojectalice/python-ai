import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiKeyField } from "./ApiKeyField";

const base = { provider: "anthropic" as const, label: "Anthropic API key", hint: "Create one." };

describe("ApiKeyField", () => {
  it("shows the backend's validation error", async () => {
    const onSave = vi.fn().mockRejectedValue(new Error("Anthropic rejected this API key."));
    render(<ApiKeyField {...base} status={{ provider: "anthropic", configured: false }} onSave={onSave} />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Anthropic API key"), "  sk-ant-bad  ");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(onSave).toHaveBeenCalledWith("sk-ant-bad"); // trimmed
    expect(await screen.findByRole("alert")).toHaveTextContent("Anthropic rejected this API key.");
  });

  it("shows the masked key when one is saved", () => {
    render(
      <ApiKeyField
        {...base}
        status={{ provider: "anthropic", configured: true, masked: "…a1b2" }}
        onSave={vi.fn()}
      />,
    );
    expect(screen.getByText(/Saved \(…a1b2\)/)).toBeInTheDocument();
  });
});
