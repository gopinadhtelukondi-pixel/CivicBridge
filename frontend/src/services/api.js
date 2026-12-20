import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api",
});

API.interceptors.request.use((config) => {
  const token = localStorage.getItem("civicbridge_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

API.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("civicbridge_token");
      if (window.location.pathname !== "/login") {
        window.dispatchEvent(new Event("civicbridge:unauthorized"));
      }
    }
    return Promise.reject(error);
  }
);

export default API;
