import api from "./axios";

export const myActivityWS = (page = 1) => {
    return api.get("v1/activity/me/", { params: { page } });
}
