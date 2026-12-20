import { useCallback, useEffect, useState } from "react";
import { LogOut, Plus, RefreshCw, Send } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import Navbar from "../../components/Navbar";
import ChatWindow from "../../components/ChatWindow";
import { askQuestion } from "../../services/chatService";
import { downloadDepartmentDocument, getDepartmentWorkspace } from "../../services/officerService";
import "./index.css";

const OfficerDashboard = () => {
  const { user, logout } = useAuth();
  const [workspace, setWorkspace] = useState({ department: null, documents: [] });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [question, setQuestion] = useState("");
  const [category, setCategory] = useState("Government Services");
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState("");

  const loadDepartment = useCallback(async () => {
    setError("");
    try { setWorkspace(await getDepartmentWorkspace()); }
    catch (requestError) { setError(requestError.response?.data?.detail || "Unable to load your department resources."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { loadDepartment(); }, [loadDepartment]);

  const startNewQuestion = () => {
    setConversationId(null);
    setMessages([]);
    setAskError("");
  };

  const submitQuestion = async (event) => {
    event.preventDefault();
    const currentQuestion = question.trim();
    if (!currentQuestion || asking) return;
    setAsking(true);
    setAskError("");
    setQuestion("");
    try {
      const result = await askQuestion({
        question: currentQuestion,
        category,
        conversation_id: conversationId
      });
      setConversationId(result.conversation_id);
      setMessages((items) => [
        ...items,
        { role: "user", content: result.question },
        { role: "assistant", content: result.answer, sources: result.sources }
      ]);
    } catch (requestError) {
      setQuestion(currentQuestion);
      setAskError(requestError.response?.data?.detail || "Unable to answer from your department's approved documents.");
    } finally {
      setAsking(false);
    }
  };

  return <><Navbar /><main className="officer-page"><header className="officer-heading"><div><p className="eyebrow">OFFICER WORKSPACE</p><h1>{workspace.department?.name || "Department resources"}</h1><p>Signed in as {user?.full_name}. Only resources assigned to your department are shown.</p></div><div><button onClick={loadDepartment}><RefreshCw size={16} /> Refresh</button><button onClick={logout}><LogOut size={16} /> Sign out</button></div></header>
    {error && <p className="officer-error" role="alert">{error}</p>}
    {!loading && workspace.department && <section className="officer-chat-panel">
      <div className="officer-chat-heading"><div><h2>Ask about department information</h2><p>Answers use approved documents assigned to {workspace.department.name}.</p></div><button type="button" onClick={startNewQuestion}><Plus size={15} /> New question</button></div>
      <div className="officer-chat-body"><ChatWindow messages={messages} busy={asking} /></div>
      {askError && <p className="officer-error" role="alert">{askError}</p>}
      <form className="officer-question-form" onSubmit={submitQuestion}>
        <label htmlFor="officer-category">Category</label>
        <select id="officer-category" value={category} disabled={Boolean(conversationId)} onChange={(event) => setCategory(event.target.value)}>
          <option>Government Services</option><option>Legal Assistance</option><option>Police Assistance</option><option>Healthcare</option>
        </select>
        <div className="officer-question-entry"><textarea aria-label="Ask about department information" rows="2" maxLength="2000" placeholder="Ask about your department's approved documents..." value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); submitQuestion(event); } }} /><button aria-label="Send question" disabled={asking || !question.trim()}><Send size={16} /></button></div>
      </form>
    </section>}
    {loading ? <p className="officer-empty">Loading department documents...</p> : <section className="officer-documents"><h2>Approved documents</h2>{workspace.documents.map((document) => <article key={document.id} className="officer-document"><div><h3>{document.title}</h3><p>{document.filename} - {document.category}</p>{document.description && <p>{document.description}</p>}</div><small>{document.uploaded_at ? new Date(document.uploaded_at).toLocaleDateString() : ""}</small><button className="officer-download" onClick={() => downloadDepartmentDocument(document.id, document.filename).catch(() => setError("Could not download this department document."))}>Download</button></article>)}{workspace.documents.length === 0 && !error && <p className="officer-empty">There are no approved documents for this department yet.</p>}</section>}
  </main></>;
};

export default OfficerDashboard;
