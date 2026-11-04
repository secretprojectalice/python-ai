import { CheckCircle2, Loader2 } from "lucide-react";
import { useState } from "react";
import type { Schemas } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";

type Props = {
  provider: Schemas["Provider"];
  label: string;
  hint: string;
  status: Schemas["ApiKeyStatus"] | undefined;
  onSave: (key: string) => Promise<unknown>;
  onRemove?: () => Promise<unknown>;
};

/** Save or replace one provider key. The backend validates it before storing it encrypted. */
export function ApiKeyField({ provider, label, hint, status, onSave, onRemove }: Props) {
  const [key, setKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const id = `key-${provider}`;

  async function save() {
    setSaving(true);
    setError(null);
    try {
      await onSave(key.trim());
      setKey("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save the key.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <Label htmlFor={id}>{label}</Label>
      {status?.configured && (
        <p className="mb-2 flex items-center gap-2 text-sm text-success">
          <CheckCircle2 className="h-4 w-4" /> Saved ({status.masked})
          {onRemove && (
            <button type="button" className="text-muted-foreground underline" onClick={() => void onRemove()}>
              remove
            </button>
          )}
        </p>
      )}
      <div className="flex gap-2">
        <Input
          id={id}
          type="password"
          autoComplete="off"
          placeholder={status?.configured ? "Paste a new key to replace it" : "Paste your key"}
          value={key}
          onChange={(e) => setKey(e.target.value)}
        />
        <Button type="button" onClick={() => void save()} disabled={!key.trim() || saving}>
          {saving && <Loader2 className="h-4 w-4 animate-spin" />}
          {saving ? "Checking" : "Save"}
        </Button>
      </div>
      {error ? (
        <p role="alert" className="mt-1.5 text-sm text-danger">
          {error}
        </p>
      ) : (
        <p className="mt-1.5 text-xs text-muted-foreground">{hint}</p>
      )}
    </div>
  );
}
