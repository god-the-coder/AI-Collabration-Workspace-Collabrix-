export const applyMarkRead = (items = [], notificationId) =>
  items.map((n) => (n.id === notificationId ? { ...n, unread: false } : n));

export const applyMarkAllRead = (items = []) =>
  items.map((n) => ({ ...n, unread: false }));

export const applyRemoveNotification = (items = [], notificationId) =>
  items.filter((n) => n.id !== notificationId);
