import { CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import { useState } from "react";
import type { Schemas } from "@/api/client";
import { Markdown } from "@/components/Markdown";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

type Question = Schemas["QuizQuestion"];
type Feedback = Schemas["QuizFeedback"];
type AnswerFn = (questionId: string, selected: string[]) => Promise<Feedback>;

const TYPE_LABEL: Record<string, string> = {
  single: "Choose one",
  multi: "Choose all that apply",
  predict_output: "Predict the output",
};

export function Quiz({ quiz, onAnswer }: { quiz: Schemas["Quiz"]; onAnswer: AnswerFn }) {
  // Previously answered questions come back from the server with the learner's answer.
  const [correct, setCorrect] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(
      quiz.questions.filter((q) => q.lastAnswer).map((q) => [q.id, q.lastAnswer!.correct]),
    ),
  );
  const total = quiz.questions.length;
  const score = Object.values(correct).filter(Boolean).length;

  return (
    <section aria-labelledby="quiz-title" className="space-y-4">
      <div className="flex items-baseline justify-between">
        <h2 id="quiz-title" className="text-xl font-semibold">
          Check your understanding
        </h2>
        <span className="text-sm text-muted-foreground">
          {score} of {total} correct
        </span>
      </div>
      {quiz.questions.map((q, i) => (
        <QuestionCard
          key={q.id}
          number={i + 1}
          question={q}
          onAnswer={onAnswer}
          onResult={(ok) => setCorrect((prev) => ({ ...prev, [q.id]: ok }))}
        />
      ))}
    </section>
  );
}

function QuestionCard(props: {
  number: number;
  question: Question;
  onAnswer: AnswerFn;
  onResult: (correct: boolean) => void;
}) {
  const { number, question, onAnswer, onResult } = props;
  const multi = question.type === "multi";
  const [selected, setSelected] = useState<string[]>(question.lastAnswer?.selected ?? []);
  const [feedback, setFeedback] = useState<Feedback | null>(question.lastAnswer ?? null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function toggle(optionId: string) {
    if (feedback) return;
    setSelected((prev) =>
      multi ? (prev.includes(optionId) ? prev.filter((x) => x !== optionId) : [...prev, optionId]) : [optionId],
    );
  }

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const result = await onAnswer(question.id, selected);
      setFeedback(result);
      onResult(result.correct);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not check the answer.");
    } finally {
      setBusy(false);
    }
  }

  function retry() {
    setSelected([]);
    setFeedback(null);
  }

  return (
    <Card className="p-5">
      <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        Question {number} · {TYPE_LABEL[question.type] ?? question.type}
      </p>
      <Markdown>{question.prompt}</Markdown>
      <fieldset className="mt-3 space-y-2" disabled={!!feedback}>
        <legend className="sr-only">Options for question {number}</legend>
        {question.options.map((option) => {
          const isSelected = selected.includes(option.id);
          const isCorrect = feedback?.correctOptionIds.includes(option.id);
          return (
            <label
              key={option.id}
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-md border border-border px-3 py-2 text-sm",
                isSelected && !feedback && "border-primary bg-muted",
                feedback && isCorrect && "border-success bg-success/10",
                feedback && isSelected && !isCorrect && "border-danger bg-danger/10",
              )}
            >
              <input
                type={multi ? "checkbox" : "radio"}
                name={`q-${question.id}`}
                className="mt-0.5 accent-[var(--primary)]"
                checked={isSelected}
                onChange={() => toggle(option.id)}
              />
              <span className="font-mono text-[0.9em] whitespace-pre-wrap">{option.text}</span>
            </label>
          );
        })}
      </fieldset>

      {feedback ? (
        <div className="mt-4 space-y-3" role="status">
          <p className={cn("flex items-center gap-2 font-medium", feedback.correct ? "text-success" : "text-danger")}>
            {feedback.correct ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
            {feedback.correct ? "Correct" : "Not quite"}
          </p>
          <Markdown className="text-sm text-muted-foreground">{feedback.explanation}</Markdown>
          {!feedback.correct && (
            <Button variant="outline" size="sm" onClick={retry}>
              <RotateCcw className="h-3.5 w-3.5" /> Try again
            </Button>
          )}
        </div>
      ) : (
        <div className="mt-4 flex items-center gap-3">
          <Button size="sm" onClick={() => void submit()} disabled={!selected.length || busy}>
            Check answer
          </Button>
          {error && (
            <span role="alert" className="text-sm text-danger">
              {error}
            </span>
          )}
        </div>
      )}
    </Card>
  );
}
