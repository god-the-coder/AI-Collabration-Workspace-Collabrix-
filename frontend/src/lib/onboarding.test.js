import assert from "node:assert/strict";
import test from "node:test";
import {
  mergeAutoCompletedSteps,
  ONBOARDING_STEPS,
  readOnboardingState,
  writeOnboardingState,
} from "./onboarding.js";

function createMemoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
  };
}

test("onboarding state persists per user, supports skip/resume, and merges auto-progress", () => {
  const store = createMemoryStorage();
  const initial = readOnboardingState("u1", store);
  assert.deepEqual(initial, { dismissed: false, completedIds: [] });

  writeOnboardingState("u1", { dismissed: true, completedIds: ["workspace"] }, store);
  assert.equal(readOnboardingState("u1", store).dismissed, true);
  assert.equal(readOnboardingState("u2", store).dismissed, false);

  const merged = mergeAutoCompletedSteps(readOnboardingState("u1", store), {
    hasProjects: true,
    hasTasks: true,
  });
  assert.deepEqual(merged.completedIds.sort(), ["project", "task", "workspace"]);
  assert.equal(ONBOARDING_STEPS.length, 4);
});
