import "./index.css";

const MessageBubble = ({ message }) => <article className={`message-bubble ${message.role}`}>
  <p>{message.content}</p>
  {message.source_status && <small className={`source-status ${message.source_status}`}>{message.source_status === "general" ? "General information" : message.source_status === "unverified" ? "AI answer · not verified against official sources" : message.source_status === "unavailable" ? "AI service temporarily unavailable" : "Grounded in retrieved sources"}</small>}
  {message.sources?.length > 0 && <div className="message-sources"><strong>Sources</strong>{message.sources.map((source, index) => <span key={`${source.url || source.file_name}-${source.page}-${index}`}>{source.url ? <a href={source.url} target="_blank" rel="noreferrer">{source.title || source.file_name}</a> : (source.title || source.file_name)}{source.page ? ` · page ${source.page}` : ""}{source.source_type === "external" ? " · Official government website" : " · Approved document"}</span>)}</div>}
</article>;

export default MessageBubble;
