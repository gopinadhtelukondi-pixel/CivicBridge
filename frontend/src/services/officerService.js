import API from "./api";

export const getDepartmentWorkspace = () => API.get("/officer/department").then((response) => response.data);

export const downloadDepartmentDocument = async (documentId, filename) => {
  const response = await API.get(`/officer/documents/${documentId}/download`, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
