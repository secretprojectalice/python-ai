import { GraduationCap, Loader2, PanelLeftClose, PanelLeftOpen, UserRound } from "lucide-react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router";
import { useModules, useProfile } from "@/api/hooks";
import { StatusIcon } from "@/components/StatusIcon";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { isBoolean, useStoredState } from "@/lib/useStoredState";

export function AppLayout() {
  const profile = useProfile();
  const location = useLocation();
  // Exercise pages remember their own choice and start with the outline hidden: the editor
  // and instructions get the width. Lessons and other pages keep theirs.
  const [pageOutline, setPageOutline] = useStoredState("academy.outlineOpen", true, isBoolean);
  const [exerciseOutline, setExerciseOutline] = useStoredState("academy.outlineOpenExercise", false, isBoolean);
  const onExercise = location.pathname.startsWith("/exercises/");
  const outlineOpen = onExercise ? exerciseOutline : pageOutline;
  const setOutlineOpen = onExercise ? setExerciseOutline : setPageOutline;

  if (profile.isPending) return <FullPage><Loader2 className="h-5 w-5 animate-spin" /></FullPage>;
  if (profile.isError)
    return (
      <FullPage>
        <p className="max-w-md text-center text-sm text-muted-foreground">
          Can't reach the backend ({profile.error.message}). Start it with{" "}
          <code className="rounded bg-code px-1">uv run uvicorn app.main:app --reload</code> in{" "}
          <code className="rounded bg-code px-1">backend/</code>.
        </p>
      </FullPage>
    );
  if (!profile.data.onboardingCompleted && location.pathname !== "/welcome")
    return <Navigate to="/welcome" replace />;

  return (
    <div className="flex h-screen flex-col">
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-border px-3">
        <Button
          variant="ghost"
          size="icon"
          aria-label={outlineOpen ? "Hide course outline" : "Show course outline"}
          aria-expanded={outlineOpen}
          aria-controls="course-outline"
          title={outlineOpen ? "Hide course outline" : "Show course outline"}
          onClick={() => setOutlineOpen(!outlineOpen)}
        >
          {outlineOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
        </Button>
        <Link to="/" className="flex items-center gap-2 font-semibold">
          <GraduationCap className="h-5 w-5 text-primary" /> Agents Academy
        </Link>
        <div className="ml-auto flex items-center gap-3">
          <span className="text-xs text-muted-foreground" title="Estimated LLM spend this month">
            ${profile.data.monthSpendUsd.toFixed(4)} this month
          </span>
          <ThemeToggle />
          <Link
            to="/profile"
            className="flex items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-muted"
          >
            <UserRound className="h-4 w-4" /> {profile.data.displayName}
          </Link>
        </div>
      </header>
      <div className="flex min-h-0 flex-1">
        {outlineOpen && <Sidebar />}
        <main className="relative min-w-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function Sidebar() {
  const modules = useModules();
  return (
    <nav id="course-outline" aria-label="Course outline" className="w-72 shrink-0 overflow-y-auto border-r border-border p-4">
      {modules.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">No course content yet.</p>
      )}
      {modules.data?.map((m) => (
        <div key={m.id} className="mb-5">
          <div className="mb-1.5 flex items-center gap-2 px-2">
            <StatusIcon status={m.status} />
            <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Module {m.order}
            </span>
            {m.optional && <Badge>optional</Badge>}
          </div>
          <p className="mb-1 px-2 text-sm font-medium">{m.title}</p>
          <ul>
            {m.lessons.map((l) => (
              <li key={l.id}>
                <NavLink
                  to={`/lessons/${l.id}`}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-muted",
                      isActive && "bg-muted font-medium",
                    )
                  }
                >
                  <StatusIcon status={l.status} />
                  <span className="flex-1 truncate">{l.title}</span>
                  <span className="text-xs text-muted-foreground">{l.minutes}m</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

export function FullPage({ children }: { children: React.ReactNode }) {
  return <div className="flex h-screen items-center justify-center p-6">{children}</div>;
}
