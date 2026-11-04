import { useModels } from "@/api/hooks";
import { Input, Label, Select } from "@/components/ui/input";

export type Settings = { displayName: string; model: string; monthlyBudgetUsd: string };

/** Name, default model and monthly budget: used by onboarding and the profile page. */
export function SettingsFields({ value, onChange }: { value: Settings; onChange: (s: Settings) => void }) {
  const models = useModels();
  return (
    <div className="space-y-4">
      <div>
        <Label htmlFor="displayName">Your name</Label>
        <Input
          id="displayName"
          required
          aria-invalid={!isNameValid(value)}
          aria-describedby="displayName-hint"
          value={value.displayName}
          onChange={(e) => onChange({ ...value, displayName: e.target.value })}
        />
        <p id="displayName-hint" className="mt-1.5 text-xs text-muted-foreground">
          Required
        </p>
      </div>
      <div>
        <Label htmlFor="model">Default model for exercises</Label>
        <Select id="model" value={value.model} onChange={(e) => onChange({ ...value, model: e.target.value })}>
          {models.data?.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}: {m.note}
            </option>
          ))}
        </Select>
      </div>
      <div>
        <Label htmlFor="budget">Monthly budget warning (USD, optional)</Label>
        <Input
          id="budget"
          type="number"
          min="0"
          step="0.5"
          placeholder="No limit"
          value={value.monthlyBudgetUsd}
          onChange={(e) => onChange({ ...value, monthlyBudgetUsd: e.target.value })}
        />
        <p className="mt-1.5 text-xs text-muted-foreground">
          You get a warning when this month's estimated spend crosses it. Calls are never blocked.
        </p>
      </div>
    </div>
  );
}

export function isNameValid(s: Settings): boolean {
  return s.displayName.trim().length > 0;
}

export function toUpdate(s: Settings) {
  const budget = s.monthlyBudgetUsd.trim();
  return {
    displayName: s.displayName.trim(),
    model: s.model,
    monthlyBudgetUsd: budget === "" ? null : Number(budget),
  };
}
