import API from "./api";

export const askQuestion = (payload) => API.post("/ask", payload).then((response) => response.data);
export const getConversations = () => API.get("/conversations").then((response) => response.data);
export const getConversation = (id) => API.get(`/conversations/${id}`).then((response) => response.data);
export const deleteConversation = (id) => API.delete(`/conversations/${id}`).then((response) => response.data);
