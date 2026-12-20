import API from "./api";

export const getUsers = () => API.get("/admin/users").then((response) => response.data);
export const updateUserRole = (id, role) => API.patch(`/admin/users/${id}/role`, { role }).then((response) => response.data);
export const updateUserStatus = (id, is_active) => API.patch(`/admin/users/${id}/status`, { is_active }).then((response) => response.data);
export const assignUserDepartment = (id, department_id) => API.patch(`/admin/users/${id}/department`, { department_id }).then((response) => response.data);
export const getDepartments = () => API.get("/admin/departments").then((response) => response.data);
export const createDepartment = (payload) => API.post("/admin/departments", payload).then((response) => response.data);
export const updateDepartment = (id, payload) => API.patch(`/admin/departments/${id}`, payload).then((response) => response.data);
export const deleteDepartment = (id) => API.delete(`/admin/departments/${id}`).then((response) => response.data);
