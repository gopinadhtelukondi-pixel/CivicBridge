import API from "./api";

export const getDocuments = () => API.get("/admin/documents").then((response) => response.data);
export const uploadDocument = (formData) => API.post("/admin/documents/upload", formData).then((response) => response.data);
export const approveDocument = (id) => API.post(`/admin/documents/${id}/approve`).then((response) => response.data);
export const rejectDocument = (id, reason) => API.post(`/admin/documents/${id}/reject`, { reason }).then((response) => response.data);
export const reprocessDocument = (id) => API.post(`/admin/documents/${id}/reprocess`).then((response) => response.data);
export const deleteDocument = (id) => API.delete(`/admin/documents/${id}`).then((response) => response.data);
