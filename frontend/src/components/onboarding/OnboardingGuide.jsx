import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Button, Card, Modal } from "../ui";
import {
  mergeAutoCompletedSteps,
  ONBOARDING_STEPS,
  readOnboardingState,
  writeOnboardingState,
} from "../../lib/onboarding";

export default function OnboardingGuide({
  userId,
  hasProjects = false,
  hasTasks = false,
  isLoading = false,
}) {
  const navigate = useNavigate();
  const [rawState, setRawState] = useState(() => readOnboardingState(userId));
  const [tourOpen, setTourOpen] = useState(false);

  if (isLoading) return null;

  const state = mergeAutoCompletedSteps(rawState, { hasProjects, hasTasks });
  const completedCount = state.completedIds.length;
  const allCompleted = completedCount >= ONBOARDING_STEPS.length;

  if (allCompleted) return null;

  const updateState = (next) => {
    setRawState(next);
    writeOnboardingState(userId, next);
  };

  if (state.dismissed) {
    return (
      <div className="mt-4 flex items-center justify-between rounded-2xl border border-zinc-200/70 bg-white/60 px-4 py-2.5 text-[12.5px] dark:border-white/[0.06] dark:bg-white/[0.02]">
        <span className="text-zinc-600 dark:text-zinc-400">
          Setup checklist paused ({completedCount}/{ONBOARDING_STEPS.length} completed)
        </span>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => updateState({ ...state, dismissed: false })}
        >
          Resume onboarding
        </Button>
      </div>
    );
  }

  return (
    <>
      <Card className="mt-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
                Welcome to Collabrix
              </h2>
              <Badge tone="indigo" dot>
                {completedCount}/{ONBOARDING_STEPS.length} completed
              </Badge>
            </div>
            <p className="mt-0.5 text-[12.5px] text-zinc-500 dark:text-zinc-400">
              Complete these quick steps to set up your team workflow, or skip anytime.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => setTourOpen(true)}>
              Quick tour
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => updateState({ ...state, dismissed: true })}
            >
              Skip for now
            </Button>
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {ONBOARDING_STEPS.map((step) => {
            const done = state.completedIds.includes(step.id);
            return (
              <div
                key={step.id}
                className={`flex flex-col justify-between rounded-xl border p-3.5 transition-colors ${
                  done
                    ? "border-emerald-200/80 bg-emerald-50/40 dark:border-emerald-500/20 dark:bg-emerald-500/[0.04]"
                    : "border-zinc-200/70 bg-white/60 dark:border-white/[0.06] dark:bg-white/[0.02]"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold text-zinc-900 dark:text-zinc-100">
                      {step.title}
                    </span>
                    {done && <Badge tone="emerald">Done</Badge>}
                  </div>
                  <p className="mt-1 text-[12px] leading-relaxed text-zinc-500 dark:text-zinc-400">
                    {step.description}
                  </p>
                </div>

                <div className="mt-3 flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      if (!done) {
                        updateState({
                          ...state,
                          completedIds: [...state.completedIds, step.id],
                        });
                      }
                      navigate(step.to);
                    }}
                    className="text-[12px] font-semibold text-indigo-600 hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
                  >
                    {step.actionLabel} →
                  </button>
                  {!done && (
                    <button
                      type="button"
                      onClick={() =>
                        updateState({
                          ...state,
                          completedIds: [...state.completedIds, step.id],
                        })
                      }
                      className="text-[11px] text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-300"
                    >
                      Mark done
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      <Modal
        open={tourOpen}
        onClose={() => setTourOpen(false)}
        title="Collabrix Quick Tour"
        subtitle="Key modules and productivity shortcuts"
        footer={
          <Button size="sm" onClick={() => setTourOpen(false)}>
            Got it
          </Button>
        }
      >
        <div className="space-y-3 text-[13px] text-zinc-600 dark:text-zinc-300">
          {ONBOARDING_STEPS.map((step, index) => (
            <div
              key={step.id}
              className="rounded-xl border border-zinc-200/70 p-3 dark:border-white/[0.06]"
            >
              <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                {index + 1}. {step.title}
              </p>
              <p className="mt-0.5 text-[12.5px] text-zinc-500 dark:text-zinc-400">
                {step.description}
              </p>
            </div>
          ))}
          <p className="rounded-xl bg-indigo-50/70 px-3 py-2 text-[12px] text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300">
            Tip: Press <kbd className="font-semibold">⌘K</kbd> (or <kbd className="font-semibold">Ctrl+K</kbd>) anytime to search or jump between modules.
          </p>
        </div>
      </Modal>
    </>
  );
}
