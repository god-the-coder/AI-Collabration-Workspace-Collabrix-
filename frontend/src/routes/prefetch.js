const ROUTE_PREFETCHERS = {
  dashboard: () => import("../pages/Dashboard/Dashboard"),
  workspaces: () => import("../pages/Workspaces/Workspaces"),
  projects: () => import("../pages/Projects/Projects"),
  tasks: () => import("../pages/Tasks/Tasks"),
  chats: () => import("../pages/chats/Chats"),
  "ai-assistant": () => import("../pages/AIAssistant/AiAssistant"),
};

const prefetched = new Set();

export function prefetchRoute(path) {
  const key = String(path || "").replace(/^\//, "");
  if (!key || prefetched.has(key)) return;
  const loader = ROUTE_PREFETCHERS[key];
  if (loader) {
    prefetched.add(key);
    loader().catch(() => {
      prefetched.delete(key);
    });
  }
}
