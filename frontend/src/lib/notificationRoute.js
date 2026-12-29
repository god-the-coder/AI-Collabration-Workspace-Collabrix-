export function getNotificationRoute(notif) {
  if (!notif) return null;
  if (notif.targetType === "PROJECT" && notif.targetId) {
    return `/projects/${notif.targetId}`;
  }
  if (notif.targetType === "TASK") {
    return "/tasks";
  }
  if (notif.targetType === "MESSAGE") {
    return notif.workspaceId ? `/workspaces/${notif.workspaceId}/chat` : "/chats";
  }
  if (notif.targetType === "INVITATION") {
    return null;
  }
  return notif.workspaceId ? `/workspaces/${notif.workspaceId}` : null;
}
