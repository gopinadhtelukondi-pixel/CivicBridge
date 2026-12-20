import { Plus, Trash2 } from "lucide-react";
import "./index.css";

const Sidebar = ({ conversations, activeId, onSelect, onNew, onDelete }) => <aside className="history-sidebar">
  <button className="new-chat-button" onClick={onNew}><Plus size={17} /> New question</button>
  <p className="history-label">RECENT CONVERSATIONS</p>
  <div className="history-list">{conversations.map((item) => <div className={`history-item ${activeId === item.id ? "active" : ""}`} key={item.id}>
    <button className="history-title" onClick={() => onSelect(item.id)}>{item.category}<small>{new Date(item.updated_at).toLocaleDateString()}</small></button>
    <button className="delete-chat" title="Delete conversation" aria-label="Delete conversation" onClick={() => onDelete(item.id)}><Trash2 size={15} /></button>
  </div>)}</div>
</aside>;

export default Sidebar;
