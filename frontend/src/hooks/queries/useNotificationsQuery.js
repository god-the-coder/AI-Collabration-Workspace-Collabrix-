import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  clearAllNotifications,
  deleteNotification,
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../../api/notification.api";
import { queryKeys } from "../../lib/queryClient";
import { mapNotification } from "../../utils/notifications";

export function useNotificationsQuery() {
  return useQuery({
    queryKey: queryKeys.notifications.all,
    queryFn: async () => {
      const res = await getNotifications();
      const raw = res.data?.notifications || res.data?.results || res.data || [];
      return Array.isArray(raw) ? raw.map(mapNotification) : [];
    },
  });
}

export function useNotificationMutations() {
  const qc = useQueryClient();
  const invalidate = () =>
    qc.invalidateQueries({ queryKey: queryKeys.notifications.all });

  const markRead = useMutation({
    mutationFn: (notificationId) => markNotificationRead(notificationId),
    onSuccess: invalidate,
  });

  const markAllRead = useMutation({
    mutationFn: () => markAllNotificationsRead(),
    onSuccess: invalidate,
  });

  const remove = useMutation({
    mutationFn: (notificationId) => deleteNotification(notificationId),
    onSuccess: invalidate,
  });

  const clearAll = useMutation({
    mutationFn: () => clearAllNotifications(),
    onSuccess: invalidate,
  });

  return { markRead, markAllRead, remove, clearAll, invalidate };
}
