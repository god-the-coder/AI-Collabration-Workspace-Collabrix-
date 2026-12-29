import api from "./axios";

export const getWorkspaceFiles = (workspaceId) => {
    return api.get(`v1/workspaces/${workspaceId}/files/`);
};

export const uploadWorkspaceFile = (workspaceId, file) => {
    const formData = new FormData();
    formData.append("file", file);

    return api.post(`v1/workspaces/${workspaceId}/files/`, formData, {
        headers: { "Content-Type": undefined },
    });
};

export const renameFile = (fileId, originalName) => {
    return api.patch(`v1/files/${fileId}/`, { original_name: originalName });
};

export const deleteFile = (fileId) => {
    return api.delete(`v1/files/${fileId}/`);
};
