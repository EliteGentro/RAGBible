import { useState } from "react";

export default function App() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setAnswer("");
    setSources([]);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, limit: 5 }),
      });

      if (!res.ok) {
        const text = await res.text();
        throw new Error(text || "Request failed");
      }

      const data = await res.json();
      setAnswer(data.answer || "");
      setSources(data.sources || []);
    } catch (err) {
      setError(err.message || "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ maxWidth: 900, margin: "40px auto", padding: 20, fontFamily: "Arial, sans-serif" }}>
      <h1 style={{ fontSize: 32, marginBottom: 16 }}>RAG Chat</h1>
      <p style={{ marginBottom: 24 }}>
        Ask a question, retrieve the top 5 matching chunks from Postgres, then answer with Ollama.
      </p>

      <form onSubmit={handleSubmit} style={{ display: "flex", gap: 12, marginBottom: 24 }}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask something..."
          style={{
            flex: 1,
            padding: 12,
            fontSize: 16,
            borderRadius: 10,
            border: "1px solid #ccc",
          }}
        />
        <button
          type="submit"
          disabled={loading || !query.trim()}
          style={{
            padding: "12px 18px",
            fontSize: 16,
            borderRadius: 10,
            border: "none",
            cursor: "pointer",
          }}
        >
          {loading ? "Thinking..." : "Send"}
        </button>
      </form>

      {error ? (
        <div style={{ padding: 12, background: "#fee", borderRadius: 10, marginBottom: 20 }}>
          {error}
        </div>
      ) : null}

      {answer ? (
        <section style={{ marginBottom: 30 }}>
          <h2>Answer</h2>
          <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>{answer}</div>
        </section>
      ) : null}

      {sources.length > 0 ? (
        <section>
          <h2>Top 5 retrieved chunks</h2>
          <div style={{ display: "grid", gap: 12 }}>
            {sources.map((s, idx) => (
              <div
                key={idx}
                style={{
                  padding: 14,
                  borderRadius: 12,
                  border: "1px solid #ddd",
                  background: "#fafafa",
                }}
              >
                <div style={{ fontWeight: 700, marginBottom: 6 }}>
                  {s.book} · Chapter {s.chapter_number}
                </div>
                <div style={{ whiteSpace: "pre-wrap" }}>{s.content}</div>
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}