import MessageBubble from "../MessageBubble";
import "./index.css";

const ChatWindow = ({ messages, busy }) => <div className="chat-messages" aria-live="polite">
  {messages.length === 0 && <div className="chat-empty"><span>✦</span><h2>What can we help you understand?</h2><p>Ask about public services, legal assistance, police procedures, or healthcare.</p></div>}
  {messages.map((message, index) => <MessageBubble key={message.id || `${message.role}-${index}`} message={message} />)}
  {busy && <p className="chat-working">Checking approved civic information…</p>}
</div>;

export default ChatWindow;
