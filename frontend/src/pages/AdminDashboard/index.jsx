import { useCallback, useEffect, useState } from "react";
import { LogOut, Plus, RefreshCw } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import Navbar from "../../components/Navbar";
import DocumentCard from "../../components/DocumentCard";
import API from "../../services/api";
import { approveDocument, deleteDocument, getDocuments, rejectDocument, reprocessDocument, uploadDocument } from "../../services/documentService";
import { assignUserDepartment, createDepartment, deleteDepartment, getDepartments } from "../../services/adminService";
import "./index.css";

const categories = ["Government Services", "Legal Assistance", "Police Assistance", "Healthcare"];
const getError = (error, fallback) => {
  const detail = error.response?.data?.detail;
  return Array.isArray(detail) ? detail.map((item) => item.msg).join(" ") : detail || fallback;
};

const AdminDashboard = () => {
  const { user, logout } = useAuth();
  const [users, setUsers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [error, setError] = useState("");
  const [busyKey, setBusyKey] = useState("");
  const [departmentForm, setDepartmentForm] = useState({ name: "", description: "" });

  const refreshAll = useCallback(async () => {
    setError("");
    const results = await Promise.allSettled([
      API.get("/admin/users"), getDepartments(), getDocuments()
    ]);
    if (results[0].status === "fulfilled") setUsers(results[0].value.data);
    if (results[1].status === "fulfilled") setDepartments(results[1].value);
    if (results[2].status === "fulfilled") setDocuments(results[2].value);
    const failed = results.find((result) => result.status === "rejected");
    if (failed) setError(getError(failed.reason, "Some administration data could not be loaded."));
  }, []);

  useEffect(() => { refreshAll(); }, [refreshAll]);

  const perform = async (key, action, fallback = "The change could not be saved.") => {
    setBusyKey(key); setError("");
    try { await action(); await refreshAll(); }
    catch (requestError) {
      const message = getError(requestError, fallback);
      await refreshAll();
      setError(message);
    }
    finally { setBusyKey(""); }
  };

  const submitDepartment = async (event) => {
    event.preventDefault();
    await perform("department-new", () => createDepartment(departmentForm), "Could not create department.");
    setDepartmentForm({ name: "", description: "" });
  };

  const submitUpload = async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    if (!formData.get("department_id")) formData.delete("department_id");
    if (!formData.get("valid_from")) formData.delete("valid_from");
    if (!formData.get("valid_until")) formData.delete("valid_until");
    await perform("upload", () => uploadDocument(formData), "Could not upload document.");
    form.reset();
  };

  const editDepartment = (department) => {
    const name = window.prompt("Department name", department.name);
    if (name === null || !name.trim()) return;
    const description = window.prompt("Department description", department.description || "");
    if (description === null) return;
    perform(`department-${department.id}`, () => API.patch(`/admin/departments/${department.id}`, { name, description }), "Could not update department.");
  };

  return <><Navbar /><main className="admin-page">
    <header className="admin-heading"><div><p className="eyebrow">ADMINISTRATION</p><h1>Manage CivicBridge</h1><p>Accounts, departments, and the approved knowledge base.</p></div><div className="admin-actions"><button onClick={refreshAll}><RefreshCw size={16} /> Refresh</button><button onClick={logout}><LogOut size={16} /> Sign out</button></div></header>
    {error && <p className="admin-error" role="alert">{error}</p>}

    <section className="admin-panel admin-section"><div className="panel-heading"><div><h2>Registered users</h2><p>{users.length} accounts · signed in as {user?.full_name}</p></div></div><div className="users-table-wrap"><table className="users-table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Department</th><th>Account</th><th>Actions</th></tr></thead><tbody>{users.map((item) => <tr key={item.id}><td>{item.full_name}{item.id === user?.id && <small className="you-tag">You</small>}</td><td>{item.email}</td><td><select aria-label={`Role for ${item.full_name}`} value={item.role} disabled={busyKey === item.id || item.id === user?.id} onChange={(event) => perform(item.id, () => API.patch(`/admin/users/${item.id}/role`, { role: event.target.value }), "Could not change user role.")}><option value="citizen">Citizen</option><option value="officer">Officer</option><option value="admin">Admin</option></select></td><td><select aria-label={`Department for ${item.full_name}`} value={item.department_id ?? ""} disabled={item.role !== "officer" || busyKey === `dept-${item.id}`} onChange={(event) => perform(`dept-${item.id}`, () => assignUserDepartment(item.id, event.target.value ? Number(event.target.value) : null), "Could not assign department.")}><option value="">Unassigned</option>{departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}</select></td><td><span className={`status-pill ${item.is_active ? "active" : "inactive"}`}>{item.is_active ? "Active" : "Inactive"}</span></td><td><button className="account-action" disabled={busyKey === item.id || item.id === user?.id} onClick={() => perform(item.id, () => API.patch(`/admin/users/${item.id}/status`, { is_active: !item.is_active }), "Could not update account status.")}>{item.is_active ? "Deactivate" : "Activate"}</button></td></tr>)}</tbody></table>{users.length === 0 && <p className="empty-users">No user accounts found.</p>}</div></section>

    <section className="admin-panel admin-section"><div className="panel-heading"><div><h2>Departments</h2><p>Officer assignments and departmental document access use these departments.</p></div></div><form className="department-create" onSubmit={submitDepartment}><input required minLength="2" maxLength="120" aria-label="New department name" placeholder="Department name" value={departmentForm.name} onChange={(event) => setDepartmentForm({ ...departmentForm, name: event.target.value })} /><input maxLength="2000" aria-label="Department description" placeholder="Description (optional)" value={departmentForm.description} onChange={(event) => setDepartmentForm({ ...departmentForm, description: event.target.value })} /><button disabled={busyKey === "department-new"}><Plus size={16} /> Add department</button></form><div className="department-list">{departments.map((department) => <article className="department-row" key={department.id}><div><strong>{department.name}</strong><p>{department.description || "No description"}</p></div><div><button onClick={() => editDepartment(department)}>Edit</button><button className="delete-department" onClick={() => perform(`department-${department.id}`, () => deleteDepartment(department.id), "Reassign officers and documents before deleting this department.")}>Delete</button></div></article>)}{departments.length === 0 && <p className="empty-users">No departments have been created.</p>}</div></section>

    <section className="admin-panel admin-section"><div className="panel-heading"><div><h2>Upload a government document</h2><p>New files start pending. Approval indexes the document for retrieval.</p></div></div><form className="document-upload-form" onSubmit={submitUpload} encType="multipart/form-data"><label>Title<input name="title" maxLength="255" placeholder="Document title" /></label><label>Category<select name="category" required>{categories.map((category) => <option key={category}>{category}</option>)}</select></label><label>Department<select name="department_id" defaultValue=""><option value="">Available to all citizens</option>{departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}</select></label><label>Valid from<input name="valid_from" type="date" /></label><label>Valid until<input name="valid_until" type="date" /></label><label>File<input name="file" type="file" required accept=".pdf,.docx,.txt,.csv" /></label><label className="wide-field">Description<textarea name="description" maxLength="2000" rows="2" /></label><button disabled={busyKey === "upload"}>{busyKey === "upload" ? "Uploading…" : "Upload for review"}</button></form></section>

    <section className="admin-panel admin-section"><div className="panel-heading"><div><h2>Knowledge base documents</h2><p>{documents.length} documents · approval and processing status</p></div></div>{documents.map((document) => <DocumentCard key={document.id} document={document} busy={busyKey === `document-${document.id}`} onApprove={(id) => perform(`document-${id}`, () => approveDocument(id), "Document approval or indexing failed.")} onReject={(id, reason) => perform(`document-${id}`, () => rejectDocument(id, reason), "Document could not be rejected.")} onReprocess={(id) => perform(`document-${id}`, () => reprocessDocument(id), "Document reprocessing failed.")} onDelete={(id) => { if (window.confirm("Delete this document and its indexed vectors?")) perform(`document-${id}`, () => deleteDocument(id), "Document could not be deleted."); }} />)}{documents.length === 0 && <p className="empty-users">No documents uploaded yet.</p>}</section>
  </main></>;
};

export default AdminDashboard;
