export type ResponseMode = "brief" | "deep" | "practice";
export type KnowledgeMode = "life" | "buddhist";

export interface InsightCard {
  difficulty: string;
  attachment: string;
  controllable: string;
  next_step: string;
  reminder: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at?: string;
  metadata?: {
    card?: InsightCard | null;
    safety_level?: string;
  };
}

export interface Session {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatResult {
  session_id: string;
  message_id: string;
  answer: string;
  card: InsightCard | null;
  safety_level: string;
  retrieved_ids: string[];
}

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || body.message || `请求失败（${response.status}）`);
  }
  return response.json() as Promise<T>;
}

export function listSessions(): Promise<Session[]> {
  return json("/api/sessions");
}

export function loadMessages(sessionId: string): Promise<Message[]> {
  return json(`/api/sessions/${sessionId}/messages`);
}

export function deleteSession(sessionId: string): Promise<{ success: boolean }> {
  return json(`/api/sessions/${sessionId}`, { method: "DELETE" });
}

export function sendFeedback(messageId: string, label: string): Promise<unknown> {
  return json("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message_id: messageId, label, note: "" }),
  });
}

export async function streamChat(
  payload: {
    message: string;
    session_id: string | null;
    response_mode: ResponseMode;
    knowledge_mode: KnowledgeMode;
  },
  onStage: (stage: string) => void,
): Promise<ChatResult> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok || !response.body) throw new Error("无法连接回答服务");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: ChatResult | null = null;

  const consume = (block: string) => {
    let event = "message";
    let data = "";
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      if (line.startsWith("data:")) data += line.slice(5).trim();
    }
    if (!data) return;
    const parsed = JSON.parse(data);
    if (event === "stage") onStage(parsed.message);
    if (event === "result") result = parsed as ChatResult;
    if (event === "error") throw new Error(parsed.message || "生成失败");
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done }).replace(/\r\n/g, "\n");
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    blocks.forEach(consume);
    if (done) break;
  }
  if (buffer.trim()) consume(buffer);
  if (!result) throw new Error("服务没有返回完整回答");
  return result;
}
