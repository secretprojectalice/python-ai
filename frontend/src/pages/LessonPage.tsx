import { ArrowLeft, ArrowRight, Check, Clock, Code2 } from "lucide-react";
import { Link, useParams } from "react-router";
import { useAnswerQuiz, useCompleteLesson, useExercise, useLesson, useQuiz } from "@/api/hooks";
import { Markdown } from "@/components/Markdown";
import { Quiz } from "@/components/Quiz";
import { StatusIcon } from "@/components/StatusIcon";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { buttonClass, outlineButtonClass } from "@/pages/shared";

export function LessonPage() {
  const { lessonId = "" } = useParams();
  const lesson = useLesson(lessonId);
  const quiz = useQuiz(lesson.data?.quizId);
  const answer = useAnswerQuiz(lesson.data?.quizId ?? "");
  const complete = useCompleteLesson();

  if (lesson.isError) return <p className="p-8 text-muted-foreground">Lesson not found.</p>;
  if (!lesson.data) return null;
  const l = lesson.data;

  return (
    <article className="mx-auto max-w-3xl space-y-10 p-8">
      <header className="flex items-center gap-3 text-sm text-muted-foreground">
        <StatusIcon status={l.status} />
        <span className="flex items-center gap-1">
          <Clock className="h-3.5 w-3.5" /> {l.minutes} min
        </span>
      </header>

      <Markdown>{l.markdown}</Markdown>

      {quiz.data && (
        <Quiz
          key={quiz.data.id}
          quiz={quiz.data}
          onAnswer={(questionId, selected) => answer.mutateAsync({ questionId, selected })}
        />
      )}

      {l.exerciseIds.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-xl font-semibold">Hands-on</h2>
          {l.exerciseIds.map((id) => (
            <ExerciseCard key={id} exerciseId={id} />
          ))}
        </section>
      )}

      <footer className="flex items-center gap-3 border-t border-border pt-6">
        {l.prevLessonId && (
          <Link to={`/lessons/${l.prevLessonId}`} className={outlineButtonClass}>
            <ArrowLeft className="h-4 w-4" /> Previous
          </Link>
        )}
        <div className="ml-auto flex gap-3">
          {l.status === "completed" ? (
            <span className="flex items-center gap-1.5 text-sm text-success">
              <Check className="h-4 w-4" /> Completed
            </span>
          ) : (
            <Button variant="outline" onClick={() => complete.mutate(l.id)} disabled={complete.isPending}>
              <Check className="h-4 w-4" /> Mark complete
            </Button>
          )}
          {l.nextLessonId && (
            <Link to={`/lessons/${l.nextLessonId}`} className={outlineButtonClass}>
              Next <ArrowRight className="h-4 w-4" />
            </Link>
          )}
        </div>
      </footer>
    </article>
  );
}

function ExerciseCard({ exerciseId }: { exerciseId: string }) {
  const exercise = useExercise(exerciseId);
  if (!exercise.data) return null;
  const e = exercise.data;
  return (
    <Card className="flex items-center gap-4 p-4">
      <Code2 className="h-5 w-5 shrink-0 text-primary" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="font-medium">{e.title}</span>
          {e.kind === "project_step" && <Badge>Research Assistant</Badge>}
        </div>
        <p className="text-xs text-muted-foreground">
          {e.status === "passed" ? "Passed" : e.attempts ? `${e.attempts} checks so far` : "Not started"}
        </p>
      </div>
      <StatusIcon status={e.status} />
      <Link to={`/exercises/${e.id}`} className={buttonClass + " h-8 px-3 text-xs"}>
        Open in editor
      </Link>
    </Card>
  );
}
