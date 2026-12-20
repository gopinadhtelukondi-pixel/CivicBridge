import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogOut, Send } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import Navbar from "../../components/Navbar";
import Sidebar from "../../components/Sidebar";
import ChatWindow from "../../components/ChatWindow";
import { askQuestion, deleteConversation, getConversation, getConversations } from "../../services/chatService";
import "./index.css";

const categories = ["Government Services", "Legal Assistance", "Police Assistance", "Healthcare"];

const CitizenDashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [conversations, setConversations] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [category, setCategory] = useState(categories[0]);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refreshConversations = useCallback(async () => {
    try { setConversations((await getConversations()).conversations); } catch { setError("Could not load conversation history."); }
  }, []);

  useEffect(() => { refreshConversations(); }, [refreshConversations]);

  const startNew = () => { setConversationId(null); setMessages([]); setError(""); };

  const openConversation = async (id) => {
    setError("");
    try {
      const conversation = await getConversation(id);
      setConversationId(conversation.conversation_id);
      setCategory(conversation.category);
      setMessages(conversation.messages);
    } catch { setError("Could not open that conversation."); }
  };

  const removeConversation = async (id) => {
    try {
      await deleteConversation(id);
      setConversations((items) => items.filter((item) => item.id !== id));
      if (id === conversationId) startNew();
    } catch { setError("Could not delete that conversation."); }
  };

  const submit = async (event) => {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || busy) return;
    setBusy(true); setError(""); setQuestion("");
    try {
      const result = await askQuestion({ question: trimmed, category, conversation_id: conversationId });
      setConversationId(result.conversation_id);
      setMessages((items) => [...items, { role: "user", content: result.question }, { role: "assistant", content: result.answer, sources: result.sources, source_status: result.source_status }]);
      await refreshConversations();
    } catch (requestError) {
      setQuestion(trimmed);
      setError(requestError.response?.data?.detail || "Unable to answer right now. Please try again.");
    } finally { setBusy(false); }
  };

  const signOut = () => { logout(); navigate("/"); };

  return <><Navbar /><main className="citizen-app">
    <Sidebar conversations={conversations} activeId={conversationId} onSelect={openConversation} onNew={startNew} onDelete={removeConversation} />
    <section className="citizen-workspace">
      <header className="workspace-header"><div><p className="eyebrow">CITIZEN ASSISTANT</p><h1>Hello, {user?.full_name?.split(" ")[0]}</h1><p>Civic answers use approved documents and official sources; general questions use Gemini.</p></div><button className="signout-button" onClick={signOut}><LogOut size={16} /> Sign out</button></header>
      <ChatWindow messages={messages} busy={busy} />
      {error && <p className="chat-error" role="alert">{error}</p>}
      <form className="question-composer" onSubmit={submit}><label className="sr-only" htmlFor="question-category">Question category</label><select id="question-category" value={category} onChange={(event) => setCategory(event.target.value)} disabled={Boolean(conversationId)}>{categories.map((item) => <option key={item}>{item}</option>)}</select><div className="question-entry"><textarea aria-label="Your question" rows="2" maxLength="2000" placeholder="Ask a civic services question…" value={question} onChange={(event) => { setQuestion(event.target.value); setError(""); }} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); submit(event); } }} /><button aria-label="Send question" disabled={busy || !question.trim()}><Send size={17} /></button></div><small>Check official sources for urgent or time-sensitive decisions.</small></form>
    </section>
  </main></>;
};

export default CitizenDashboard;
