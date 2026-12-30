import { QueryClient } from "@tanstack/react-query";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30 * 1000,
      gcTime: 5 * 60 * 1000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export const queryKeys = {
  notifications: {
    all: ["notifications"],
  },
  workspaces: {
    all: ["workspaces"],
    detail: (workspaceId) => ["workspaces", String(workspaceId)],
  },
  projects: {
    all: ["projects"],
    detail: (projectId) => ["projects", String(projectId)],
    overview: (projectId) => ["projects", String(projectId), "overview"],
  },
  tasks: {
    all: ["tasks"],
    global: ["tasks", "global"],
    detail: (taskId) => ["tasks", "detail", String(taskId)],
    comments: (taskId) => ["tasks", "comments", String(taskId)],
  },
  activity: {
    me: (page = 1) => ["activity", "me", page],
  },
  profiles: {
    me: ["profiles", "me"],
    detail: (userId) => ["profiles", String(userId)],
  },
  ai: {
    intelligence: (workspaceId, projectId = null) => [
      "ai",
      "intelligence",
      String(workspaceId),
      projectId ? String(projectId) : "all",
    ],
  },
};
