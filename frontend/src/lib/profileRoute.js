export function getUserProfilePath(userId, currentUserId) {
  if (!userId) return null;
  if (currentUserId && String(currentUserId) === String(userId)) {
    return "/profile";
  }
  return `/profile/${userId}`;
}
