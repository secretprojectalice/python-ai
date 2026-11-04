import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Schemas } from "@/api/client";
import { Quiz } from "./Quiz";

const quiz: Schemas["Quiz"] = {
  id: "q",
  questions: [
    {
      id: "q1",
      type: "single",
      prompt: "What is 2 + 2?",
      options: [
        { id: "a", text: "3" },
        { id: "b", text: "4" },
      ],
    },
    {
      id: "q2",
      type: "multi",
      prompt: "Which are keywords?",
      options: [
        { id: "a", text: "async" },
        { id: "b", text: "await" },
        { id: "c", text: "spawn" },
      ],
    },
  ],
};

describe("Quiz", () => {
  it("sends the selection and shows feedback with the explanation", async () => {
    const onAnswer = vi.fn().mockResolvedValue({
      correct: false,
      explanation: "Basic arithmetic.",
      correctOptionIds: ["b"],
    });
    render(<Quiz quiz={quiz} onAnswer={onAnswer} />);
    const user = userEvent.setup();

    const [check] = screen.getAllByRole("button", { name: "Check answer" });
    expect(check).toBeDisabled(); // nothing selected yet
    await user.click(screen.getByLabelText("3"));
    await user.click(check);

    expect(onAnswer).toHaveBeenCalledWith("q1", ["a"]);
    expect(await screen.findByText("Not quite")).toBeInTheDocument();
    expect(screen.getByText("Basic arithmetic.")).toBeInTheDocument();
    expect(screen.getByText("0 of 2 correct")).toBeInTheDocument();
  });

  it("allows several options on multi questions and counts correct answers", async () => {
    const onAnswer = vi
      .fn()
      .mockResolvedValue({ correct: true, explanation: "Yes.", correctOptionIds: ["a", "b"] });
    render(<Quiz quiz={quiz} onAnswer={onAnswer} />);
    const user = userEvent.setup();

    await user.click(screen.getByLabelText("async"));
    await user.click(screen.getByLabelText("await"));
    await user.click(screen.getAllByRole("button", { name: "Check answer" })[1]);

    expect(onAnswer).toHaveBeenCalledWith("q2", ["a", "b"]);
    expect(await screen.findByText("Correct")).toBeInTheDocument();
    expect(screen.getByText("1 of 2 correct")).toBeInTheDocument();
    // A correct answer is final: no retry offered.
    expect(screen.queryByRole("button", { name: /Try again/ })).not.toBeInTheDocument();
  });

  it("lets the learner retry", async () => {
    const onAnswer = vi
      .fn()
      .mockResolvedValue({ correct: false, explanation: "No.", correctOptionIds: ["b"] });
    render(<Quiz quiz={quiz} onAnswer={onAnswer} />);
    const user = userEvent.setup();

    await user.click(screen.getByLabelText("3"));
    await user.click(screen.getAllByRole("button", { name: "Check answer" })[0]);
    await user.click(await screen.findByRole("button", { name: /Try again/ }));

    expect(screen.queryByText("Not quite")).not.toBeInTheDocument();
    expect(screen.getByLabelText("3")).not.toBeChecked();
  });

  it("restores previous answers: correct ones are final, wrong ones can be retried", () => {
    const answered: Schemas["Quiz"] = {
      ...quiz,
      questions: [
        {
          ...quiz.questions[0],
          lastAnswer: { selected: ["b"], correct: true, explanation: "Basic arithmetic.", correctOptionIds: ["b"] },
        },
        {
          ...quiz.questions[1],
          lastAnswer: { selected: ["c"], correct: false, explanation: "No.", correctOptionIds: ["a", "b"] },
        },
      ],
    };
    render(<Quiz quiz={answered} onAnswer={vi.fn()} />);

    expect(screen.getByText("1 of 2 correct")).toBeInTheDocument();
    expect(screen.getByLabelText("4")).toBeChecked();
    expect(screen.getByLabelText("spawn")).toBeChecked();
    expect(screen.getByText("Correct")).toBeInTheDocument();
    expect(screen.getByText("Not quite")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Check answer" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /Try again/ })).toHaveLength(1); // only the wrong one
  });
});
