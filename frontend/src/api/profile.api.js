import api from "./axios";

export const getMyProfile = () => api.get("v1/profiles/me/");

export const getUserProfile = (userId) => api.get(`v1/profiles/${userId}/`);
