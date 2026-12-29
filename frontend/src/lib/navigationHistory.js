const STORAGE_KEY = "collabrix:recent_nav";
const MAX_RECENT = 6;

export const QUICK_NAV_COMMANDS = [
  { id: "nav:dashboard", title: "Go to Dashboard", subtitle: "Overview & metrics", badge: "G D", to: "/dashboard", shortcut: "d" },
  { id: "nav:workspaces", title: "Go to Workspaces", subtitle: "All workspaces", badge: "G W", to: "/workspaces", shortcut: "w" },
  { id: "nav:projects", title: "Go to Projects", subtitle: "All projects", badge: "G P", to: "/projects", shortcut: "p" },
  { id: "nav:tasks", title: "Go to My Tasks", subtitle: "Assigned & due tasks", badge: "G T", to: "/tasks", shortcut: "t" },
  { id: "nav:chats", title: "Go to Chats", subtitle: "Team & project conversations", badge: "G C", to: "/chats", shortcut: "c" },
  { id: "nav:ai", title: "Go to AI Assistant", subtitle: "Workspace AI chat", badge: "G A", to: "/ai-assistant", shortcut: "a" },
  { id: "nav:notifications", title: "Go to Notifications", subtitle: "Alerts & invitations", badge: "G N", to: "/notifications", shortcut: "n" },
  { id: "nav:settings", title: "Go to Settings", subtitle: "Account & preferences", badge: "G S", to: "/settings", shortcut: "s" },
];

export function getRecentItems(limit = 5, storage) {
  const store = storage ?? (typeof window !== "undefined" ? window.localStorage : null);
  if (!store) return [];
  try {
    const raw = store.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(0, limit) : [];
  } catch {
    return [];
  }
}

export function recordRecentItem(item, storage) {
  if (!item?.id || !item?.to || !item?.title) return [];
  const store = storage ?? (typeof window !== "undefined" ? window.localStorage : null);
  if (!store) return [];

  try {
    const existing = getRecentItems(MAX_RECENT, store);
    const filtered = existing.filter((entry) => entry.id !== item.id);
    const next = [
      {
        id: item.id,
        kind: item.kind || "page",
        title: item.title,
        subtitle: item.subtitle || "",
        badge: (item.kind || "RECENT").toUpperCase(),
        to: item.to,
        visitedAt: Date.now(),
      },
      ...filtered,
    ].slice(0, MAX_RECENT);
    store.setItem(STORAGE_KEY, JSON.stringify(next));
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("collabrix:recent-nav"));
    }
    return next;
  } catch {
    return [];
  }
}
