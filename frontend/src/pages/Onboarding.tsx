import { GraduationCap } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { useDeleteKey, useProfile, useSaveKey, useUpdateProfile } from "@/api/hooks";
import { ApiKeyField } from "@/components/ApiKeyField";
import { isNameValid, type Settings, SettingsFields, toUpdate } from "@/components/SettingsFields";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { FullPage } from "@/layout/AppLayout";

const STEPS = ["Welcome", "Anthropic key"] as const;

export function Onboarding() {
  const profile = useProfile();
  const saveKey = useSaveKey();
  const deleteKey = useDeleteKey();
  const update = useUpdateProfile();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [settings, setSettings] = useState<Settings | null>(null);

  if (!profile.data) return null;
  const s: Settings = settings ?? {
    displayName: profile.data.displayName === "Learner" ? "" : profile.data.displayName,
    model: profile.data.model,
    monthlyBudgetUsd: profile.data.monthlyBudgetUsd?.toString() ?? "",
  };
  const anthropicKey = profile.data.keys.find((k) => k.provider === "anthropic");
  const hasAnthropicKey = !!anthropicKey?.configured;

  async function finish() {
    await update.mutateAsync({ ...toUpdate(s), onboardingCompleted: true });
    navigate("/");
  }

  return (
    <FullPage>
      <Card className="w-full max-w-lg">
        <div className="mb-6 flex items-center gap-2 text-sm text-muted-foreground">
          <GraduationCap className="h-5 w-5 text-primary" />
          <span className="font-semibold text-foreground">Agents Academy</span>
          <span className="ml-auto">
            Step {step + 1} of {STEPS.length}: {STEPS[step]}
          </span>
        </div>

        {step === 0 && (
          <>
            <CardTitle>Learn to build AI agents in Python</CardTitle>
            <CardDescription>
              Short readings, quizzes and hands-on code that runs in a sandbox. You'll build a research
              assistant step by step.
            </CardDescription>
            <div className="mt-6">
              <SettingsFields value={s} onChange={setSettings} />
            </div>
          </>
        )}

        {step === 1 && (
          <>
            <CardTitle>Connect your Anthropic API key</CardTitle>
            <CardDescription>
              Your code calls Claude with your own key. It's checked with a free API call, stored encrypted,
              and never enters the sandbox where your code runs. Optional extras, like a Tavily key for real
              web search, live in your profile.
            </CardDescription>
            <div className="mt-6">
              <ApiKeyField
                provider="anthropic"
                label="Anthropic API key"
                hint="Create one at console.anthropic.com → API keys."
                status={anthropicKey}
                onSave={(k) => saveKey.mutateAsync({ provider: "anthropic", key: k })}
                onRemove={() => deleteKey.mutateAsync("anthropic")}
              />
            </div>
          </>
        )}

        <div className="mt-8 flex items-center justify-between">
          <Button variant="ghost" onClick={() => setStep(step - 1)} disabled={step === 0}>
            Back
          </Button>
          <div className="flex gap-2">
            {step < STEPS.length - 1 ? (
              <Button onClick={() => setStep(step + 1)} disabled={step === 0 && !isNameValid(s)}>
                Continue
              </Button>
            ) : (
              <>
                {!hasAnthropicKey && (
                  <Button variant="outline" onClick={() => void finish()} disabled={update.isPending}>
                    Skip for now
                  </Button>
                )}
                <Button onClick={() => void finish()} disabled={!hasAnthropicKey || update.isPending}>
                  Start learning
                </Button>
              </>
            )}
          </div>
        </div>
      </Card>
    </FullPage>
  );
}
