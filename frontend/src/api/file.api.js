import api from "./axios";
import { env } from "../config";

export const getWorkspaceFiles = (workspaceId, params) => {
  return api.get(`v1/workspaces/${workspaceId}/files/`, { params });
};

export const uploadWorkspaceFile = (
  workspaceId,
  file,
  { onUploadProgress, signal } = {},
) => {
  const formData = new FormData();
  formData.append("file", file);

  return api.post(`v1/workspaces/${workspaceId}/files/`, formData, {
    headers: { "Content-Type": undefined },
    onUploadProgress,
    signal,
  });
};

export const getFileDownloadUrl = (fileId) => {
  const base = (env.API_URL || "").replace(/\/+$/, "");
  return `${base}/v1/files/${fileId}/download/`;
};

export const renameFile = (fileId, originalName) => {
  return api.patch(`v1/files/${fileId}/`, { original_name: originalName });
};

export const deleteFile = (fileId) => {
  return api.delete(`v1/files/${fileId}/`);
};
