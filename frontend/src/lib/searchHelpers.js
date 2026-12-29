export function flattenSearchResults(results) {
  if (!results) return [];
  const items = [];

  for (const t of results.tasks || []) {
    items.push({
      kind: "task",
      id: `task:${t.id}`,
      title: t.title,
      subtitle: [t.workspace_name, t.project_name, t.status].filter(Boolean).join(" · "),
      badge: t.priority || "TASK",
      to: t.project_id ? `/projects/${t.project_id}/tasks` : "/tasks",
    });
  }

  for (const p of results.projects || []) {
    items.push({
      kind: "project",
      id: `project:${p.id}`,
      title: p.name,
      subtitle: [p.workspace_name, p.status].filter(Boolean).join(" · "),
      badge: "PROJECT",
      to: `/projects/${p.id}`,
    });
  }

  for (const w of results.workspaces || []) {
    items.push({
      kind: "workspace",
      id: `workspace:${w.id}`,
      title: w.name,
      subtitle: w.description || `/${w.slug}`,
      badge: "WORKSPACE",
      to: `/workspaces/${w.id}`,
    });
  }

  for (const u of results.users || []) {
    items.push({
      kind: "user",
      id: `user:${u.id}`,
      title: u.full_name || u.username,
      subtitle: `@${u.username} · ${u.email}`,
      badge: "PERSON",
      to: u.workspace_id ? `/workspaces/${u.workspace_id}/members` : "/profile",
    });
  }

  return items;
}
