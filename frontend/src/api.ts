export const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:7860").replace(/\/$/, "");

export type Role = "user" | "assistant";

export interface Citation {
  source: string;
  page: number;
  section: string;
  snippet: string;
}

export interface ChatMessage {
  role: Role;
  content: string;
  citations?: Citation[];
  error?: string;
  pending?: boolean;
}

export interface StreamHandlers {
  onCitations: (c: Citation[]) => void;
  onToken: (t: string) => void;
  onError: (message: string) => void;
}

export async function checkHealth(signal?: AbortSignal): Promise<"ok" | "loading"> {
  const res = await fetch(`${API_URL}/health`, { signal });
  if (!res.ok) throw new Error(`health ${res.status}`);
  return (await res.json()).status;
}

/** POST /chat and parse the server-sent events from the response body. */
export async function streamChat(
  question: string,
  history: { role: Role; content: string }[],
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_URL}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history }),
    signal,
  });
  if (!res.ok || !res.body) {
    let message = `เซิร์ฟเวอร์ตอบกลับผิดพลาด (${res.status})`;
    try {
      message = (await res.json()).message ?? message;
    } catch {
      /* not JSON */
    }
    handlers.onError(message);
    return;
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      let event = "message";
      let data = "";
      for (const line of raw.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      if (!data) continue;
      const payload = JSON.parse(data);
      if (event === "citations") handlers.onCitations(payload);
      else if (event === "token") handlers.onToken(payload.t);
      else if (event === "error") handlers.onError(payload.message);
    }
  }
}
