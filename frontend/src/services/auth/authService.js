import api from "../../api/axios";
import {ENDPOINTS} from "../../api/endpoints";
 

export const login = async (credentials) => {
    const response = await api.post(
        ENDPOINTS.AUTH.LOGIN,
        credentials
    );

    return response.data;
};

export const logout = async () => {
    const response = await api.post(
        ENDPOINTS.AUTH.LOGOUT
    );

    return response.data;
}

export const getProfile = async () => {
    const response = await api.get(
        ENDPOINTS.AUTH.PROFILE
    );

    return response.data;
};

export const getOAuthUrl = async (provider, redirectUri) => {
    const response = await api.get(
        `/auth/oauth/${provider}/url/`,
        { params: { redirect_uri: redirectUri } }
    );

    return response.data;
};

export const oauthCallback = async (provider, payload) => {
    const response = await api.post(
        `/auth/oauth/${provider}/callback/`,
        payload
    );

    return response.data;
};