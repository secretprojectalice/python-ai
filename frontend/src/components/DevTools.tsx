import { RotateCcw, Wrench } from "lucide-react";
import { useState } from "react";
import { useModules, useResetProfile, useResetProgress } from "@/api/hooks";
import type { Schemas } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";

/** Development-only helpers (rendered only in `pnpm dev`; backend gate: DEBUG_TOOLS). */
export function DevTools() {
  const modules = useModules();
  const resetProfile = useResetProfile();
  const resetProgress = useResetProgress();
  const [removeKeys, setRemoveKeys] = useState(false);
  const [target, setTarget] = useState("all");
  const [message, setMessage] = useState<string | null>(null);

  async function onResetProfile() {
    const what = removeKeys ? "your profile and API keys" : "your profile (API keys are kept)";
    if (!window.confirm(`Reset ${what}? Onboarding starts again.`)) return;
    await resetProfile.mutateAsync(removeKeys);
    window.location.assign("/welcome");
  }

  async function onResetProgress() {
    const body = toScope(target);
    const label = target === "all" ? "all course progress" : `progress of ${labelFor(target, modules.data)}`;
    if (!window.confirm(`Reset ${label}? Lesson completion, quiz answers, runs, hints and your code are deleted.`))
      return;
    const result = await resetProgress.mutateAsync(body);
    setMessage(`Cleared ${result.lessons} lesson(s) and ${result.exercises} exercise(s).`);
  }

  return (
    <Card className="border-dashed border-warning">
      <CardTitle className="flex items-center gap-2">
        <Wrench className="h-4 w-4 text-warning" /> Developer tools
      </CardTitle>
      <CardDescription>Only shown while developing. Changes can't be undone.</CardDescription>

      <div className="mt-5 space-y-2">
        <p className="text-sm font-medium">Reset profile</p>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={removeKeys} onChange={(e) => setRemoveKeys(e.target.checked)} />
          Also remove API keys
        </label>
        <Button variant="outline" size="sm" onClick={() => void onResetProfile()} disabled={resetProfile.isPending}>
          <RotateCcw className="h-3.5 w-3.5" /> Reset profile and restart onboarding
        </Button>
      </div>

      <div className="mt-6 space-y-2">
        <Label htmlFor="reset-target">Reset course progress</Label>
        <div className="flex gap-2">
          <Select id="reset-target" value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="all">Whole course</option>
            {modules.data?.map((m) => (
              <optgroup key={m.id} label={`Module ${m.order}: ${m.title}`}>
                <option value={`module:${m.id}`}>Entire module {m.order}</option>
                {m.lessons.map((l) => (
                  <option key={l.id} value={`lesson:${l.id}`}>
                    Lesson: {l.title}
                  </option>
                ))}
              </optgroup>
            ))}
          </Select>
          <Button variant="danger" size="sm" className="shrink-0" onClick={() => void onResetProgress()}>
            Reset
          </Button>
        </div>
        {message && <p className="text-sm text-success">{message}</p>}
      </div>
    </Card>
  );
}

function toScope(target: string): Schemas["ResetProgress"] {
  if (target === "all") return { scope: "all" };
  const [scope, id] = target.split(":") as ["module" | "lesson", string];
  return { scope, id };
}

function labelFor(target: string, modules: Schemas["ModuleSummary"][] | undefined): string {
  const [scope, id] = target.split(":");
  if (scope === "module") return `module "${modules?.find((m) => m.id === id)?.title ?? id}"`;
  const lesson = modules?.flatMap((m) => m.lessons).find((l) => l.id === id);
  return `lesson "${lesson?.title ?? id}"`;
}
