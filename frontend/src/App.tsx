import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import {
  ChatResult,
  InsightCard,
  KnowledgeMode,
  Message,
  ResponseMode,
  Session,
  deleteSession,
  listSessions,
  loadMessages,
  sendFeedback,
  streamChat,
} from "./api";

const SUGGESTIONS = [
  "我总担心自己选错，迟迟做不了决定",
  "一段关系结束了，我还是放不下",
  "父母不理解我，我该怎么沟通",
  "很努力却没有结果，怎样面对挫败",
];

const MODE_LABELS: Record<ResponseMode, string> = {
  brief: "点一句",
  deep: "想深一点",
  practice: "给个练习",
};

function Insight({ card }: { card: InsightCard }) {
  const rows = [
    ["真正的难处", card.difficulty],
    ["可能的执着", card.attachment],
    ["可影响的部分", card.controllable],
    ["下一小步", card.next_step],
  ].filter(([, value]) => value);
  return (
    <section className="insight-card">
      <div className="card-kicker">这一念，可以这样照见</div>
      {rows.map(([label, value]) => (
        <div className="insight-row" key={label}>
          <span>{label}</span>
          <p>{value}</p>
        </div>
      ))}
      {card.reminder && <blockquote>{card.reminder}</blockquote>}
    </section>
  );
}

function App() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSession, setActiveSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [responseMode, setResponseMode] = useState<ResponseMode>("deep");
  const [knowledgeMode, setKnowledgeMode] = useState<KnowledgeMode>("life");
  const [stage, setStage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState<Record<string, string>>({});
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const refreshSessions = () => listSessions().then(setSessions).catch(() => undefined);

  useEffect(() => {
    refreshSessions();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, stage]);

  async function selectSession(id: string) {
    if (busy) return;
    setError("");
    setActiveSession(id);
    setSidebarOpen(false);
    try {
      setMessages(await loadMessages(id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "无法载入会话");
    }
  }

  function newConversation() {
    if (busy) return;
    setActiveSession(null);
    setMessages([]);
    setInput("");
    setError("");
    setSidebarOpen(false);
  }

  async function removeSession(id: string) {
    await deleteSession(id);
    if (activeSession === id) newConversation();
    refreshSessions();
  }

  async function submit(event?: FormEvent) {
    event?.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    const localId = `local-${Date.now()}`;
    setMessages((current) => [...current, { id: localId, role: "user", content: text }]);
    setInput("");
    setError("");
    setBusy(true);
    setStage("正在确认你现在最需要什么");
    try {
      const result: ChatResult = await streamChat(
        {
          message: text,
          session_id: activeSession,
          response_mode: responseMode,
          knowledge_mode: knowledgeMode,
        },
        setStage,
      );
      setActiveSession(result.session_id);
      setMessages((current) => [
        ...current,
        {
          id: result.message_id,
          role: "assistant",
          content: result.answer,
          metadata: { card: result.card, safety_level: result.safety_level },
        },
      ]);
      refreshSessions();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "暂时无法回答，请稍后再试");
    } finally {
      setBusy(false);
      setStage("");
    }
  }

  function keyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit();
    }
  }

  async function rate(messageId: string, label: string) {
    setFeedback((current) => ({ ...current, [messageId]: label }));
    try {
      await sendFeedback(messageId, label);
    } catch {
      setFeedback((current) => ({ ...current, [messageId]: "" }));
    }
  }

  return (
    <div className="app-shell">
      <aside className={sidebarOpen ? "sidebar open" : "sidebar"}>
        <div className="brand">
          <div className="brand-mark">照</div>
          <div><strong>明照</strong><small>AI 反思伙伴</small></div>
        </div>
        <button className="new-button" onClick={newConversation}>＋ 开始一次新对话</button>
        <div className="history-title">最近的对话</div>
        <nav className="history-list">
          {sessions.map((session) => (
            <div className={session.id === activeSession ? "history-item active" : "history-item"} key={session.id}>
              <button onClick={() => selectSession(session.id)}>{session.title}</button>
              <button className="delete" aria-label="删除会话" onClick={() => removeSession(session.id)}>×</button>
            </div>
          ))}
          {!sessions.length && <p className="history-empty">还没有留下对话</p>}
        </nav>
        <p className="side-note">答案用于帮助你看清处境，不替代医疗、心理、法律等专业支持。</p>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <button className="menu" onClick={() => setSidebarOpen((value) => !value)}>☰</button>
          <div className="mode-group" aria-label="回答方式">
            {(Object.keys(MODE_LABELS) as ResponseMode[]).map((mode) => (
              <button className={mode === responseMode ? "selected" : ""} onClick={() => setResponseMode(mode)} key={mode}>
                {MODE_LABELS[mode]}
              </button>
            ))}
          </div>
          <label className="knowledge-toggle">
            <input
              type="checkbox"
              checked={knowledgeMode === "buddhist"}
              onChange={(event) => setKnowledgeMode(event.target.checked ? "buddhist" : "life")}
            />
            <span>佛教修学</span>
          </label>
        </header>

        <section className="conversation">
          {!messages.length && (
            <div className="welcome">
              <div className="ensō">◯</div>
              <h1>不急着求答案，先把心里的结看清。</h1>
              <p>你可以讲一件此刻放不下、想不通，或不知道该怎么选择的事。</p>
              <div className="suggestions">
                {SUGGESTIONS.map((suggestion) => (
                  <button key={suggestion} onClick={() => setInput(suggestion)}>{suggestion}</button>
                ))}
              </div>
            </div>
          )}

          <div className="messages">
            {messages.map((message) => (
              <article className={`message ${message.role}`} key={message.id}>
                {message.role === "assistant" && <div className="avatar">照</div>}
                <div className="message-body">
                  <div className="message-content">{message.content}</div>
                  {message.role === "assistant" && message.metadata?.card && <Insight card={message.metadata.card} />}
                  {message.role === "assistant" && !message.id.startsWith("local-") && (
                    <div className="feedback-row">
                      <span>这次回答</span>
                      <button className={feedback[message.id] === "helpful" ? "chosen" : ""} onClick={() => rate(message.id, "helpful")}>有帮助</button>
                      <button className={feedback[message.id] === "missed_me" ? "chosen" : ""} onClick={() => rate(message.id, "missed_me")}>没说到点上</button>
                      <button className={feedback[message.id] === "too_preachy" ? "chosen" : ""} onClick={() => rate(message.id, "too_preachy")}>有点说教</button>
                    </div>
                  )}
                </div>
              </article>
            ))}
            {busy && (
              <article className="message assistant thinking">
                <div className="avatar">照</div>
                <div className="message-body"><span className="pulse" />{stage}</div>
              </article>
            )}
            {error && <div className="error-banner">{error}</div>}
            <div ref={endRef} />
          </div>
        </section>

        <form className="composer-wrap" onSubmit={submit}>
          <div className="composer">
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={keyDown}
              placeholder="写下正在困扰你的事……"
              rows={2}
              disabled={busy}
            />
            <button className="send" disabled={!input.trim() || busy} aria-label="发送">↑</button>
          </div>
          <div className="composer-meta">
            <span>Enter 发送 · Shift + Enter 换行</span>
            <span>{knowledgeMode === "buddhist" ? "已开启佛教修学语料" : "默认：现代生活视角"}</span>
          </div>
        </form>
      </main>
      {sidebarOpen && <button className="backdrop" aria-label="关闭菜单" onClick={() => setSidebarOpen(false)} />}
    </div>
  );
}

export default App;
