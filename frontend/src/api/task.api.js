import api from "./axios";

export const createTask = (workspaceId, data) => {
    return api.post(`v1/tasks/${workspaceId}/tasks/`, data);
};

export const getGlobalTasks = () => {
    return api.get("v1/tasks/global_tasks/");
};

export const getDetailedTask = (taskId) => {
    return api.get(`v1/tasks/detailed_task/${taskId}/`);
};

export const updateTask = (taskId, data) => {
    return api.patch(`v1/tasks/${taskId}/`, data);
};

export const completeTask = (taskId) => {
    return api.post(`v1/tasks/${taskId}/complete/`);
};

export const deleteTask = (taskId) => {
    return api.delete(`v1/tasks/${taskId}/`);
};



