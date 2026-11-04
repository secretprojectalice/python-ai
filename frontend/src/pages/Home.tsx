import { ArrowRight } from "lucide-react";
import { Link } from "react-router";
import { useModules, useProfile } from "@/api/hooks";
import { StatusIcon } from "@/components/StatusIcon";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { buttonClass } from "@/pages/shared";

export function Home() {
  const profile = useProfile();
  const modules = useModules();
  if (!modules.data) return null;

  const lessons = modules.data.flatMap((m) => m.lessons);
  const done = lessons.filter((l) => l.status === "completed").length;
  const next = lessons.find((l) => l.status !== "completed");

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-8">
      <div>
        <h1 className="text-2xl font-semibold">Welcome back, {profile.data?.displayName}</h1>
        <p className="mt-1 text-muted-foreground">
          {lessons.length ? `${done} of ${lessons.length} lessons completed.` : "No course content yet."}
        </p>
      </div>

      {lessons.length === 0 && (
        <Card>
          <CardTitle>The course is still being written</CardTitle>
          <CardDescription>
            To try the platform now, restart the backend with the demo course:{" "}
            <code className="rounded bg-code px-1">CONTENT_DIR=tests/fixtures/content</code>.
          </CardDescription>
        </Card>
      )}

      {next && (
        <Link to={`/lessons/${next.id}`} className={buttonClass}>
          {done === 0 ? "Start" : "Continue"}: {next.title} <ArrowRight className="h-4 w-4" />
        </Link>
      )}

      <div className="space-y-3">
        {modules.data.map((m) => {
          const completed = m.lessons.filter((l) => l.status === "completed").length;
          const pct = m.lessons.length ? Math.round((completed / m.lessons.length) * 100) : 0;
          return (
            <Card key={m.id} className="p-5">
              <div className="flex items-center gap-2">
                <StatusIcon status={m.status} />
                <CardTitle className="text-base">
                  Module {m.order}: {m.title}
                </CardTitle>
                {m.optional && <Badge>optional</Badge>}
                <span className="ml-auto text-sm text-muted-foreground">
                  {completed}/{m.lessons.length}
                </span>
              </div>
              <CardDescription>{m.summary}</CardDescription>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden>
                <div className="h-full bg-primary" style={{ width: `${pct}%` }} />
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
