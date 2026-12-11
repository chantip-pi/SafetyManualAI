import { useEffect, useRef, useState } from "react";
import { checkHealth, streamChat, type ChatMessage } from "./api";
import InputBox from "./components/InputBox";
import Message from "./components/Message";

const EXAMPLES = [
  "อุบัติเหตุจากการทำงานเกิดจากสาเหตุอะไรบ้าง",
  "ทำงานในที่เสียงดังต้องปฏิบัติอย่างไร",
  "เมื่อพบเหตุเพลิงไหม้ควรทำอย่างไร",
  "ลูกจ้างมีหน้าที่อะไรตามกฎหมายความปลอดภัย",
];

type ServerState = "checking" | "waking" | "ready" | "down";

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [server, setServer] = useState<ServerState>("checking");
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  // A free Hugging Face Space sleeps when idle; poll /health until it's up.
  useEffect(() => {
    let cancelled = false;
    const started = Date.now();
    const poll = async () => {
      while (!cancelled) {
        try {
          if ((await checkHealth()) === "ok") {
            setServer("ready");
            return;
          }
        } catch {
          /* still waking */
        }
        if (Date.now() - started > 180_000) {
          setServer("down");
          return;
        }
        setServer((s) => (s === "checking" && Date.now() - started > 2500 ? "waking" : s));
        await new Promise((r) => setTimeout(r, 3000));
      }
    };
    const t = setTimeout(() => setServer((s) => (s === "checking" ? "waking" : s)), 2500);
    poll();
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  const updateLast = (fn: (m: ChatMessage) => ChatMessage) =>
    setMessages((ms) => [...ms.slice(0, -1), fn(ms[ms.length - 1])]);

  const ask = async (question: string) => {
    const history = messages
      .filter((m) => !m.error && m.content)
      .map(({ role, content }) => ({ role, content }));
    setMessages((ms) => [
      ...ms,
      { role: "user", content: question },
      { role: "assistant", content: "", pending: true },
    ]);
    setBusy(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      await streamChat(
        question,
        history,
        {
          onCitations: (citations) => updateLast((m) => ({ ...m, citations })),
          onToken: (t) => updateLast((m) => ({ ...m, content: m.content + t })),
          onError: (error) => updateLast((m) => ({ ...m, error })),
        },
        ctrl.signal,
      );
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        updateLast((m) => ({ ...m, error: "เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาลองใหม่" }));
      }
    } finally {
      updateLast((m) => ({ ...m, pending: false }));
      setBusy(false);
      abortRef.current = null;
    }
  };

  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col">
      <header className="flex items-center gap-3 border-b border-stone-200 px-4 py-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-warn-400 text-xl">⛑</div>
        <div className="min-w-0 flex-1">
          <h1 className="truncate font-semibold">ผู้ช่วยคู่มือความปลอดภัยในการทำงาน</h1>
          <p className="truncate text-xs text-stone-500">
            ตอบจากคู่มือความปลอดภัยฯ สำหรับลูกจ้างทั่วไปและลูกจ้างเข้าทำงานใหม่
          </p>
        </div>
        {messages.length > 0 && (
          <button
            onClick={() => {
              abortRef.current?.abort();
              setMessages([]);
            }}
            className="rounded-lg px-3 py-1.5 text-sm text-stone-600 hover:bg-stone-200"
          >
            เริ่มใหม่
          </button>
        )}
      </header>

      {server !== "ready" && (
        <div
          className={`px-4 py-2 text-center text-sm ${server === "down" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-800"}`}
        >
          {server === "down"
            ? "ติดต่อเซิร์ฟเวอร์ไม่ได้ กรุณารีเฟรชหน้านี้ภายหลัง"
            : server === "waking"
              ? "กำลังปลุกเซิร์ฟเวอร์… ครั้งแรกอาจใช้เวลาประมาณ 30–60 วินาที"
              : "กำลังเชื่อมต่อเซิร์ฟเวอร์…"}
        </div>
      )}

      <main className="flex-1 space-y-5 overflow-y-auto px-4 py-6">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="mb-3 text-5xl">⛑</div>
            <h2 className="text-xl font-semibold">ถามอะไรเกี่ยวกับความปลอดภัยในการทำงานก็ได้</h2>
            <p className="mt-1 max-w-md text-sm text-stone-500">
              คำตอบมาจากคู่มือเท่านั้น พร้อมระบุหน้าที่อ้างอิง
            </p>
            <div className="mt-6 grid w-full max-w-xl gap-2 sm:grid-cols-2">
              {EXAMPLES.map((q) => (
                <button
                  key={q}
                  onClick={() => ask(q)}
                  disabled={server !== "ready"}
                  className="rounded-xl border border-stone-200 bg-white px-4 py-3 text-left text-sm hover:border-brand-500 hover:bg-brand-50 disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m, i) => <Message key={i} m={m} />)
        )}
        <div ref={bottomRef} />
      </main>

      <footer className="px-4 pb-4">
        <InputBox
          disabled={server !== "ready"}
          busy={busy}
          onSend={ask}
          onStop={() => abortRef.current?.abort()}
        />
        <p className="mt-2 text-center text-xs text-stone-400">
          AI อาจตอบผิดพลาดได้ โปรดตรวจสอบกับคู่มือฉบับจริงหรือเจ้าหน้าที่ความปลอดภัย (จป.)
        </p>
      </footer>
    </div>
  );
}
