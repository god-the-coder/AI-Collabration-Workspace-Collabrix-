import axiosInstance from "./axios";

export function globalSearch({
  q,
  type = "all",
  workspaceId,
  limit = 8,
  signal,
} = {}) {
  const params = { q, type, limit };
  if (workspaceId) params.workspace_id = workspaceId;
  return axiosInstance.get("/search/", { params, signal });
}
