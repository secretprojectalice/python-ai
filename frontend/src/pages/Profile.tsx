import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { useDeleteKey, useProfile, useSaveKey, useUpdateProfile } from "@/api/hooks";
import { ApiKeyField } from "@/components/ApiKeyField";
import { DevTools } from "@/components/DevTools";
import { isNameValid, type Settings, SettingsFields, toUpdate } from "@/components/SettingsFields";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";

export function Profile() {
  const profile = useProfile();
  const update = useUpdateProfile();
  const saveKey = useSaveKey();
  const deleteKey = useDeleteKey();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [saved, setSaved] = useState(false);

  if (!profile.data) return null;
  const p = profile.data;
  const s: Settings = settings ?? {
    displayName: p.displayName,
    model: p.model,
    monthlyBudgetUsd: p.monthlyBudgetUsd?.toString() ?? "",
  };
  const key = (provider: "anthropic" | "tavily") => p.keys.find((k) => k.provider === provider);

  async function save() {
    await update.mutateAsync(toUpdate(s));
    setSettings(null);
    setSaved(true);
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 p-8">
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to course
      </Link>
      <h1 className="text-2xl font-semibold">Profile</h1>

      <Card>
        <CardTitle>Spend this month</CardTitle>
        <p className="mt-2 text-3xl font-semibold">${p.monthSpendUsd.toFixed(4)}</p>
        <CardDescription>
          Estimated from token usage of your runs
          {p.monthlyBudgetUsd != null && ` · budget warning at $${p.monthlyBudgetUsd.toFixed(2)}`}. Your
          Anthropic Console shows the exact amount.
        </CardDescription>
      </Card>

      <Card>
        <CardTitle>Preferences</CardTitle>
        <div className="mt-4">
          <SettingsFields
            value={s}
            onChange={(next) => {
              setSettings(next);
              setSaved(false);
            }}
          />
        </div>
        <div className="mt-6 flex items-center gap-3">
          <Button onClick={() => void save()} disabled={!settings || !isNameValid(s) || update.isPending}>
            Save
          </Button>
          {saved && <span className="text-sm text-success">Saved</span>}
        </div>
      </Card>

      <Card className="space-y-6">
        <CardTitle>API keys</CardTitle>
        <ApiKeyField
          provider="anthropic"
          label="Anthropic API key"
          hint="Used for every Claude call your exercises make."
          status={key("anthropic")}
          onSave={(k) => saveKey.mutateAsync({ provider: "anthropic", key: k })}
          onRemove={() => deleteKey.mutateAsync("anthropic")}
        />
        <ApiKeyField
          provider="tavily"
          label="Tavily API key (optional)"
          hint="Lets your agent search the real web instead of the bundled documents."
          status={key("tavily")}
          onSave={(k) => saveKey.mutateAsync({ provider: "tavily", key: k })}
          onRemove={() => deleteKey.mutateAsync("tavily")}
        />
      </Card>

      {import.meta.env.DEV && <DevTools />}
    </div>
  );
}
