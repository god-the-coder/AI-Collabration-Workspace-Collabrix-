export const ONBOARDING_STEPS = [
  {
    id: "workspace",
    title: "Create a Workspace",
    description: "Organize teams, files, and permissions in one shared hub.",
    actionLabel: "Open Workspaces",
    to: "/workspaces",
  },
  {
    id: "project",
    title: "Launch a Project",
    description: "Group related deliverables, milestones, and team members.",
    actionLabel: "Open Projects",
    to: "/projects",
  },
  {
    id: "task",
    title: "Track Tasks",
    description: "Assign priorities, due dates, and collaborate via comments.",
    actionLabel: "Open Tasks",
    to: "/tasks",
  },
  {
    id: "chat",
    title: "Collaborate in Chat & AI",
    description: "Message teammates in real time or ask Collabrix AI for summaries.",
    actionLabel: "Open Chats",
    to: "/chats",
  },
];

function getKey(userId) {
  return `collabrix:onboarding:${userId || "anon"}`;
}

function getSafeStorage(storage) {
  if (storage) return storage;
  try {
    return typeof window !== "undefined" ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function readOnboardingState(userId, storage) {
  const store = getSafeStorage(storage);
  const fallback = { dismissed: false, completedIds: [] };
  if (!store) return fallback;
  try {
    const raw = store.getItem(getKey(userId));
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return {
      dismissed: Boolean(parsed?.dismissed),
      completedIds: Array.isArray(parsed?.completedIds) ? parsed.completedIds : [],
    };
  } catch {
    return fallback;
  }
}

export function writeOnboardingState(userId, state, storage) {
  const store = getSafeStorage(storage);
  if (!store) return state;
  try {
    store.setItem(getKey(userId), JSON.stringify(state));
  } catch {
    // ignore storage quota errors
  }
  return state;
}

export function mergeAutoCompletedSteps(state, { hasProjects = false, hasTasks = false } = {}) {
  const set = new Set(state?.completedIds || []);
  if (hasProjects) {
    set.add("workspace");
    set.add("project");
  }
  if (hasTasks) {
    set.add("task");
  }
  return {
    dismissed: Boolean(state?.dismissed),
    completedIds: Array.from(set),
  };
}
