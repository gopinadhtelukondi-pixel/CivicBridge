import { useState } from "react";
import { Check, RotateCw, Trash2, X } from "lucide-react";
import "./index.css";

const DocumentCard = ({ document, busy, onApprove, onReject, onReprocess, onDelete }) => {
  const [reason, setReason] = useState("");
  return <article className="document-card">
    <div className="document-card-main">
      <div><h3>{document.title}</h3><p>{document.filename} · {document.category}{document.department_name ? ` · ${document.department_name}` : ""}</p></div>
      <div className="document-statuses"><span className={`status-pill ${document.status}`}>{document.status}</span><span className={`processing-pill ${document.processing_status}`}>{document.processing_status}</span></div>
    </div>
    {document.description && <p className="document-description">{document.description}</p>}
    {(document.valid_from || document.valid_until) && <p className="document-description">Valid {document.valid_from ? `from ${document.valid_from}` : "from any date"}{document.valid_until ? ` through ${document.valid_until}` : " with no end date"}</p>}
    {document.rejection_reason && <p className="document-rejection">Review note: {document.rejection_reason}</p>}
    <div className="document-card-actions">
      {document.status === "pending" && <><button disabled={busy} onClick={() => onApprove(document.id)}><Check size={15} /> Approve and index</button><input aria-label="Rejection reason" placeholder="Reason for rejection" value={reason} onChange={(event) => setReason(event.target.value)} /><button disabled={busy || reason.trim().length < 3} onClick={() => onReject(document.id, reason)}><X size={15} /> Reject</button></>}
      {document.status === "approved" && <button disabled={busy} onClick={() => onReprocess(document.id)}><RotateCw size={15} /> Reprocess</button>}
      <button className="document-delete" disabled={busy} onClick={() => onDelete(document.id)}><Trash2 size={15} /> Delete</button>
    </div>
  </article>;
};

export default DocumentCard;
