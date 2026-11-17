import "@/editor/monaco";
import Editor from "@monaco-editor/react";
import { ArrowLeft, Eye, FilePlus2, FlaskConical, Lightbulb, Loader2, Play, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import type { Schemas } from "@/api/client";
import {
  saveFiles,
  useExercise,
  useFiles,
  useProfile,
  useResetWorkspace,
  useRevealSolution,
  useUnlockHint,
} from "@/api/hooks";
import { Markdown } from "@/components/Markdown";
import { StatusIcon } from "@/components/StatusIcon";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { OutputPanel } from "@/exercise/OutputPanel";
import { TestsPanel } from "@/exercise/TestsPanel";
import { TracePanel } from "@/exercise/TracePanel";
import { useRun } from "@/exercise/useRun";
import { cn } from "@/lib/utils";
import { isNumber, useStoredState } from "@/lib/useStoredState";

const AUTOSAVE_MS = 800;
const SOLUTION = "solution:"; // prefix for read-only solution tabs
type Panel = "output" | "tests" | "trace";
type SaveState = "saved" | "unsaved" | "saving" | "error";
const INSTRUCTIONS_WIDTH = { default: 360, min: 280, editorMin: 320, step: 24 }; // px

export function ExercisePage() {
  const { exerciseId = "" } = useParams();
  const exercise = useExercise(exerciseId);
  const filesQuery = useFiles(exerciseId);
  const resetWorkspace = useResetWorkspace(exerciseId);
  const [version, setVersion] = useState(0);

  async function reset() {
    await resetWorkspace.mutateAsync();
    await filesQuery.refetch();
    setVersion((v) => v + 1); // start the editor over from the fresh files
  }

  if (exercise.isError) return <p className="p-8 text-muted-foreground">Exercise not found.</p>;
  // Wait for this visit's fetch: cached files from an earlier visit may be out of date.
  if (!exercise.data || !filesQuery.data || !filesQuery.isFetchedAfterMount)
    return (
      <Centered>
        <Loader2 className="h-5 w-5 animate-spin" />
      </Centered>
    );
  return (
    <Workspace
      key={`${exerciseId}:${version}`}
      exercise={exercise.data}
      initialFiles={filesQuery.data}
      onReset={reset}
    />
  );
}

function Workspace(props: {
  exercise: Schemas["Exercise"];
  initialFiles: Schemas["WorkspaceFile"][];
  onReset: () => Promise<void>;
}) {
  const { exercise: ex, initialFiles } = props;
  const exerciseId = ex.id;
  const [resetting, setResetting] = useState(false);
  // Monaco keeps one text model per path. A per-visit prefix gives each visit fresh models
  // (loaded from the server), and lets us dispose this visit's models when leaving.
  const [visit] = useState(() => Math.random().toString(36).slice(2));
  const [instructionsWidth, setInstructionsWidth] = useStoredState(
    "academy.instructionsWidth",
    INSTRUCTIONS_WIDTH.default,
    isNumber,
  );
  const instructions = useRef<HTMLElement>(null);
  const monacoRef = useRef<typeof import("monaco-editor") | null>(null);
  useEffect(
    () => () => {
      const monaco = monacoRef.current;
      // After the editor itself is torn down: then the models are no longer in use.
      setTimeout(() => monaco?.editor.getModels().forEach((m) => m.uri.path.includes(visit) && m.dispose()));
    },
    [visit],
  );

  // The editor owns the files once loaded; changes are pushed with a debounced save.
  const [files, setFiles] = useState<Record<string, string>>(() =>
    Object.fromEntries(initialFiles.map((f) => [f.path, f.content])),
  );
  const [active, setActive] = useState<string | null>(() =>
    initialFiles.some((f) => f.path === ex.entrypoint) ? ex.entrypoint : (initialFiles[0]?.path ?? null),
  );
  const [saveState, setSaveState] = useState<SaveState>("saved");
  const [solution, setSolution] = useState<Schemas["WorkspaceFile"][] | null>(null);
  const [panel, setPanel] = useState<Panel>("output");
  const filesRef = useRef(files);
  const dirty = useRef(new Set<string>());
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const flush = useCallback(async () => {
    if (timer.current) clearTimeout(timer.current);
    if (!dirty.current.size) return;
    const paths = [...dirty.current];
    dirty.current.clear();
    setSaveState("saving");
    try {
      await saveFiles(exerciseId, paths.map((path) => ({ path, content: filesRef.current[path] ?? "" })));
      setSaveState(dirty.current.size ? "unsaved" : "saved");
    } catch (e) {
      paths.forEach((p) => dirty.current.add(p));
      setSaveState("error");
      throw e;
    }
  }, [exerciseId]);

  useEffect(
    () => () => {
      void flush().catch(() => undefined); // save on leaving the page
    },
    [flush],
  );

  function edit(path: string, content: string) {
    filesRef.current = { ...filesRef.current, [path]: content };
    setFiles(filesRef.current);
    dirty.current.add(path);
    setSaveState("unsaved");
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void flush().catch(() => undefined), AUTOSAVE_MS);
  }

  function newFile() {
    const name = window.prompt("New file name (e.g. tools.py)")?.trim();
    if (!name) return;
    if (!/^[\w-]+(\/[\w-]+)*\.\w+$/.test(name)) {
      window.alert("Use a relative path like tools.py or pkg/util.py.");
      return;
    }
    if (!(name in filesRef.current)) edit(name, "");
    setActive(name);
  }

  const { state: run, start } = useRun(exerciseId, flush);
  const dark = useIsDark();
  function launch(mode: Schemas["RunMode"]) {
    setPanel(mode === "check" ? "tests" : "output");
    void start(mode);
  }

  async function onReset() {
    if (!window.confirm("Reset your code to the starting point? Your changes to this exercise are lost.")) return;
    if (timer.current) clearTimeout(timer.current);
    dirty.current.clear();
    setResetting(true);
    try {
      await props.onReset(); // remounts this workspace with the starter files
    } finally {
      setResetting(false);
    }
  }

  const running = run.phase === "starting" || run.phase === "running";
  const isSolutionTab = active?.startsWith(SOLUTION) ?? false;
  const activeContent = isSolutionTab
    ? (solution?.find((f) => `${SOLUTION}${f.path}` === active)?.content ?? "")
    : active
      ? (files[active] ?? "")
      : "";

  return (
    <div className="flex h-full">
      <aside
        ref={instructions}
        style={{ width: instructionsWidth }}
        className="max-w-[calc(100%-320px)] shrink-0 space-y-5 overflow-y-auto p-5"
      >
        <Link
          to={`/lessons/${ex.lessonId}`}
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" /> Back to lesson
        </Link>
        <div className="flex items-center gap-2">
          <StatusIcon status={ex.status} />
          <h1 className="text-lg font-semibold">{ex.title}</h1>
        </div>
        {ex.kind === "project_step" && <Badge>Research Assistant step</Badge>}
        <Markdown className="text-sm">{ex.markdown}</Markdown>
        {ex.usesSearch && <SearchSourceNote />}
        <Hints exercise={ex} />
        {!ex.hasTests && (
          <p className="text-xs text-muted-foreground">Nothing to check here: run it and explore the output.</p>
        )}
        <SolutionBox
          exercise={ex}
          onShow={(solutionFiles) => {
            setSolution(solutionFiles);
            setActive(`${SOLUTION}${solutionFiles[0]?.path ?? ""}`);
          }}
        />
        <p className="text-xs text-muted-foreground">
          {ex.attempts} check{ex.attempts === 1 ? "" : "s"} so far
          {ex.failedChecks ? ` · ${ex.failedChecks} failed` : ""}
        </p>
      </aside>
      <ResizeHandle target={instructions} width={instructionsWidth} onResize={setInstructionsWidth} />

      <section className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-11 shrink-0 items-center gap-1 border-b border-border px-2">
          <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto" role="tablist" aria-label="Files">
            {Object.keys(files).map((path) => (
              <FileTab key={path} label={path} active={active === path} onClick={() => setActive(path)} />
            ))}
            {solution?.map((f) => (
              <FileTab
                key={f.path}
                label={`solution/${f.path}`}
                active={active === `${SOLUTION}${f.path}`}
                readOnly
                onClick={() => setActive(`${SOLUTION}${f.path}`)}
              />
            ))}
            <Button variant="ghost" size="icon" aria-label="New file" title="New file" onClick={newFile}>
              <FilePlus2 className="h-4 w-4" />
            </Button>
          </div>
          <SaveIndicator state={saveState} />
          <Button variant="ghost" size="sm" onClick={() => void onReset()} disabled={running || resetting}>
            <RotateCcw className="h-3.5 w-3.5" /> Reset
          </Button>
          {ex.hasTests && (
            <Button variant="outline" size="sm" onClick={() => launch("check")} disabled={running}>
              <FlaskConical className="h-3.5 w-3.5" /> Check
            </Button>
          )}
          <Button size="sm" onClick={() => launch("run")} disabled={running}>
            {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />} Run
          </Button>
        </div>

        <div className="min-h-0 flex-1">
          {/* Uncontrolled: Monaco owns the text (defaultValue seeds each file's model once).
              Feeding `value` back on every keystroke made the cursor jump to the end. */}
          <Editor
            path={active ? `${visit}/${active}` : undefined}
            language={languageOf(active)}
            defaultValue={activeContent}
            theme={dark ? "vs-dark" : "light"}
            onMount={(_editor, monaco) => {
              monacoRef.current = monaco;
            }}
            onChange={(value) => active && !isSolutionTab && edit(active, value ?? "")}
            options={{
              readOnly: isSolutionTab,
              minimap: { enabled: false },
              fontSize: 13,
              scrollBeyondLastLine: false,
              tabSize: 4,
              automaticLayout: true,
            }}
          />
        </div>

        <div className="flex h-[38%] shrink-0 flex-col border-t border-border">
          <div className="flex h-9 shrink-0 items-center gap-1 border-b border-border px-2" role="tablist">
            <PanelTab id="output" current={panel} onSelect={setPanel} label="Output" />
            {ex.hasTests && (
              <PanelTab id="tests" current={panel} onSelect={setPanel} label="Tests" count={run.tests.length} />
            )}
            <PanelTab id="trace" current={panel} onSelect={setPanel} label="Trace" count={run.spans.length} />
            <RunStatusBadge run={run} />
          </div>
          <div className="min-h-0 flex-1">
            {panel === "output" && <OutputPanel run={run} />}
            {panel === "tests" && <TestsPanel run={run} />}
            {panel === "trace" && <TracePanel spans={run.spans} warnings={run.warnings} />}
          </div>
        </div>
      </section>
    </div>
  );
}

/** The border between the instructions and the editor: drag it, or use the arrow keys. */
function ResizeHandle(props: {
  target: React.RefObject<HTMLElement | null>;
  width: number;
  onResize: (width: number) => void;
}) {
  const { min, editorMin, step } = INSTRUCTIONS_WIDTH;
  const maxWidth = () => (props.target.current?.parentElement?.clientWidth ?? window.innerWidth) - editorMin;
  const clamp = (w: number) => Math.round(Math.max(min, Math.min(w, maxWidth())));

  function onPointerDown(e: React.PointerEvent<HTMLDivElement>) {
    const left = props.target.current?.getBoundingClientRect().left;
    if (left === undefined) return;
    e.preventDefault();
    const handle = e.currentTarget;
    handle.setPointerCapture(e.pointerId);
    const move = (ev: PointerEvent) => props.onResize(clamp(ev.clientX - left));
    const stop = () => {
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", stop);
      handle.removeEventListener("pointercancel", stop);
    };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", stop);
    handle.addEventListener("pointercancel", stop);
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (e.key === "ArrowLeft") props.onResize(clamp(props.width - step));
    else if (e.key === "ArrowRight") props.onResize(clamp(props.width + step));
    else return;
    e.preventDefault();
  }

  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="Resize instructions"
      aria-valuenow={props.width}
      aria-valuemin={min}
      tabIndex={0}
      title="Drag to resize; double-click to reset"
      onPointerDown={onPointerDown}
      onKeyDown={onKeyDown}
      onDoubleClick={() => props.onResize(INSTRUCTIONS_WIDTH.default)}
      className="w-1.5 shrink-0 cursor-col-resize touch-none border-l border-border hover:bg-primary/30 focus-visible:bg-primary/30 focus-visible:outline-none"
    />
  );
}

function Hints({ exercise }: { exercise: Schemas["Exercise"] }) {
  const unlock = useUnlockHint(exercise.id);
  if (!exercise.hintsTotal) return null;
  const left = exercise.hintsTotal - exercise.hintsUnlocked.length;
  return (
    <div className="space-y-2">
      {exercise.hintsUnlocked.map((h) => (
        <div key={h.index} className="rounded-md border border-border bg-muted/50 p-3 text-sm">
          <p className="mb-1 flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
            <Lightbulb className="h-3.5 w-3.5 text-warning" /> Hint {h.index + 1}
          </p>
          <Markdown>{h.markdown}</Markdown>
        </div>
      ))}
      {left > 0 && (
        <Button variant="outline" size="sm" onClick={() => unlock.mutate()} disabled={unlock.isPending}>
          <Lightbulb className="h-3.5 w-3.5" /> Show a hint ({left} left)
        </Button>
      )}
    </div>
  );
}

function SolutionBox(props: { exercise: Schemas["Exercise"]; onShow: (files: Schemas["WorkspaceFile"][]) => void }) {
  const { exercise, onShow } = props;
  const reveal = useRevealSolution(exercise.id);
  async function show(giveUp: boolean) {
    if (giveUp && !window.confirm("Give up and see the solution? This is recorded in your progress.")) return;
    onShow(await reveal.mutateAsync(giveUp));
  }
  if (exercise.solutionUnlocked)
    return (
      <Button variant="outline" size="sm" onClick={() => void show(false)} disabled={reveal.isPending}>
        <Eye className="h-3.5 w-3.5" /> Show the reference solution
      </Button>
    );
  return (
    <p className="text-xs text-muted-foreground">
      The reference solution unlocks after you pass, or after 3 failed checks.{" "}
      <button type="button" className="underline" onClick={() => void show(true)}>
        Give up and show it
      </button>
    </p>
  );
}

function FileTab(props: { label: string; active: boolean; readOnly?: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={props.active}
      onClick={props.onClick}
      className={cn(
        "shrink-0 rounded-md px-2.5 py-1 font-mono text-xs hover:bg-muted",
        props.active && "bg-muted font-medium",
        props.readOnly && "italic text-muted-foreground",
      )}
    >
      {props.label}
      {props.readOnly && " (read-only)"}
    </button>
  );
}

function PanelTab(props: { id: Panel; current: Panel; label: string; count?: number; onSelect: (p: Panel) => void }) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={props.current === props.id}
      onClick={() => props.onSelect(props.id)}
      className={cn(
        "rounded-md px-3 py-1 text-sm hover:bg-muted",
        props.current === props.id && "bg-muted font-medium",
      )}
    >
      {props.label}
      {!!props.count && <span className="ml-1.5 text-xs text-muted-foreground">{props.count}</span>}
    </button>
  );
}

function RunStatusBadge({ run }: { run: ReturnType<typeof useRun>["state"] }) {
  if (run.phase === "idle") return null;
  if (run.phase !== "done")
    return <span className="ml-auto pr-2 text-xs text-muted-foreground">{run.mode === "check" ? "Checking…" : "Running…"}</span>;
  const ok = run.status === "succeeded";
  const text =
    run.status === "timed_out"
      ? "Timed out"
      : run.mode === "check"
        ? ok
          ? "All tests passed"
          : "Tests failed"
        : `Exited with code ${run.exitCode ?? "?"}`;
  return <span className={cn("ml-auto pr-2 text-xs font-medium", ok ? "text-success" : "text-danger")}>{text}</span>;
}

function SaveIndicator({ state }: { state: SaveState }) {
  const text = { saved: "Saved", unsaved: "Unsaved changes", saving: "Saving…", error: "Save failed" }[state];
  return (
    <span className={cn("px-2 text-xs text-muted-foreground", state === "error" && "text-danger")}>{text}</span>
  );
}

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="flex h-full items-center justify-center">{children}</div>;
}

function languageOf(path: string | null): string {
  const ext = path?.split(".").pop();
  return { py: "python", json: "json", md: "markdown", yaml: "yaml", yml: "yaml", toml: "ini" }[ext ?? ""] ?? "plaintext";
}

/** Follows the app's light/dark toggle (the `dark` class on <html>). */
function useIsDark(): boolean {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    const observer = new MutationObserver(() => setDark(document.documentElement.classList.contains("dark")));
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => observer.disconnect();
  }, []);
  return dark;
}

/** Search exercises fall back to the bundled corpus without a Tavily key: say so up front. */
function SearchSourceNote() {
  const profile = useProfile();
  if (!profile.data) return null;
  const tavily = profile.data.keys.some((k) => k.provider === "tavily" && k.configured);
  if (tavily)
    return <p className="text-xs text-muted-foreground">Search uses Tavily with your key (1 credit per basic search).</p>;
  return (
    <p className="rounded-md border border-warning/50 p-3 text-xs">
      No Tavily key on your profile: Run will search the bundled corpus instead of the web.{" "}
      <Link to="/profile" className="underline">
        Add a key
      </Link>
      .
    </p>
  );
}
