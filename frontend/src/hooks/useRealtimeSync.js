import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getSharedRealtimeClient } from "../api/chatSocket";
import { queryKeys } from "../lib/queryClient";

/**
 * Maintains one shared WebSocket connection per authenticated user session
 * and keeps TanStack Query caches synchronized across tasks, projects,
 * comments, and workspace overviews.
 */
export function useRealtimeSync(userId) {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!userId) return undefined;

    const client = getSharedRealtimeClient();
    const release = client.acquire();

    const unsubscribe = client.subscribe({
      onEvent: (event) => {
        const type = event?.type || "";

        if (type.startsWith("task.")) {
          queryClient.invalidateQueries({ queryKey: queryKeys.tasks.all });
          queryClient.invalidateQueries({ queryKey: queryKeys.tasks.global });
          queryClient.invalidateQueries({ queryKey: queryKeys.activity.me(1) });
          if (event.workspace_id) {
            queryClient.invalidateQueries({
              queryKey: queryKeys.workspaces.detail(event.workspace_id),
            });
          }
          window.dispatchEvent(new CustomEvent("collabrix:realtime", { detail: event }));
        } else if (type.startsWith("comment.")) {
          window.dispatchEvent(new CustomEvent("collabrix:realtime", { detail: event }));
        } else if (type.startsWith("project.")) {
          queryClient.invalidateQueries({ queryKey: queryKeys.projects.all });
          queryClient.invalidateQueries({ queryKey: queryKeys.activity.me(1) });
          if (event.workspace_id) {
            queryClient.invalidateQueries({
              queryKey: queryKeys.workspaces.detail(event.workspace_id),
            });
          }
          window.dispatchEvent(new CustomEvent("collabrix:realtime", { detail: event }));
        } else if (type.startsWith("notification.")) {
          queryClient.invalidateQueries({ queryKey: queryKeys.notifications.all });
        }
      },
      onReconnect: () => {
        // Reconcile any updates missed while disconnected.
        queryClient.invalidateQueries({ queryKey: queryKeys.tasks.all });
        queryClient.invalidateQueries({ queryKey: queryKeys.tasks.global });
        queryClient.invalidateQueries({ queryKey: queryKeys.projects.all });
        queryClient.invalidateQueries({ queryKey: queryKeys.activity.me(1) });
        queryClient.invalidateQueries({ queryKey: queryKeys.notifications.all });
      },
    });

    return () => {
      unsubscribe();
      release();
    };
  }, [userId, queryClient]);
}
