import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import {
  clearAllNotifications,
  deleteNotification,
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../../api/notification.api";
import { queryKeys } from "../../lib/queryClient";
import {
  applyMarkAllRead,
  applyMarkRead,
  applyRemoveNotification,
} from "../../lib/notificationOptimistic";
import { mapNotification } from "../../utils/notifications";

export { applyMarkAllRead, applyMarkRead, applyRemoveNotification };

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
  const key = queryKeys.notifications.all;
  const invalidate = () => qc.invalidateQueries({ queryKey: key });

  const withOptimistic = (updater, errorMessage) => ({
    onMutate: async (variables) => {
      await qc.cancelQueries({ queryKey: key });
      const previous = qc.getQueryData(key);
      qc.setQueryData(key, (current) => updater(current || [], variables));
      return { previous };
    },
    onError: (_err, _variables, context) => {
      if (context?.previous !== undefined) {
        qc.setQueryData(key, context.previous);
      }
      toast.error(errorMessage);
    },
    onSettled: invalidate,
  });

  const markRead = useMutation({
    mutationFn: (notificationId) => markNotificationRead(notificationId),
    ...withOptimistic(applyMarkRead, "Failed to mark notification as read."),
  });

  const markAllRead = useMutation({
    mutationFn: () => markAllNotificationsRead(),
    ...withOptimistic(applyMarkAllRead, "Failed to mark all notifications as read."),
  });

  const remove = useMutation({
    mutationFn: (notificationId) => deleteNotification(notificationId),
    ...withOptimistic(applyRemoveNotification, "Failed to delete notification."),
  });

  const clearAll = useMutation({
    mutationFn: () => clearAllNotifications(),
    ...withOptimistic(() => [], "Failed to clear notifications."),
  });

  return { markRead, markAllRead, remove, clearAll, invalidate };
}
