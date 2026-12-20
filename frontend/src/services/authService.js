import API from "./api";

export const getProfile = () => API.get("/auth/me").then((response) => response.data);
