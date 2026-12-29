import api from "./axios";


export const globalProjects = () => {
    return api.get("v1/projects/list/");
};

export const createProject = (data) => {
    return api.post("v1/projects/create/", data);
}

export const detailedProject = (projectId) => {
    return api.get(`v1/projects/${projectId}/`);
}

export const projectOverview = (projectId) => {
    return api.get(`v1/projects/${projectId}/overview/`);
}

export const projectTasks = (projectId) => {
    return api.get(`v1/projects/${projectId}/tasks/`);
}

export const projectMembers = (projectId) => {
    return api.get(`v1/projects/${projectId}/members/`);
}

export const availableProjectMembers = (projectId) => {
    return api.get(`v1/projects/${projectId}/members/available/`);
}

export const addProjectMembers = (projectId, members) => {
    return api.post(`v1/projects/${projectId}/members/`, { members });
}

export const projectActivity = (projectId, page = 1) => {
    return api.get(`v1/projects/${projectId}/activity/`, { params: { page } });
}

export const setProjectArchived = (projectId, isArchived) => {
    return api.patch(`v1/projects/${projectId}/archive/`, { is_archived: isArchived });
}

export const updateProjectLogo = (projectId, logoFile) => {
    const formData = new FormData();
    formData.append("logo", logoFile);

    return api.patch(`v1/projects/${projectId}/logo/`, formData, {
        headers: { "Content-Type": undefined },
    });
}

export const getProjectMilestones = (projectId) => {
    return api.get(`v1/projects/${projectId}/milestones/`);
}

export const createMilestone = (projectId, data) => {
    return api.post(`v1/projects/${projectId}/milestones/`, data);
}

export const updateMilestone = (projectId, milestoneId, data) => {
    return api.patch(`v1/projects/${projectId}/milestones/${milestoneId}/`, data);
}

export const deleteMilestone = (projectId, milestoneId) => {
    return api.delete(`v1/projects/${projectId}/milestones/${milestoneId}/`);
}
