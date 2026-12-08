import { useEffect, useRef } from "react";
import ResultCard from "./ResultCard.jsx";

export default function ChatWindow({ messages, loading }) {
  const endRef = useRef(null);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [messages, loading]);

  return (
    <div className="chat-window" role="log" aria-live="polite" aria-label="Chat messages">
      {messages.map((m) => (
        <div key={m.id} className={`bubble ${m.from}`}>
          <span className="sender">{m.from === "patient" ? "You" : "Triage Bot"}</span>
          <p>{m.text}</p>
          {m.result && <ResultCard result={m.result} />}
        </div>
      ))}
      {loading && (
        <div className="bubble bot" aria-busy="true">
          <span className="spinner" aria-hidden="true" /> Analyzing your symptoms…
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
