import Markdown from "react-markdown";
import type { ChatMessage } from "../api";
import Citation from "./Citation";

export default function Message({ m }: { m: ChatMessage }) {
  if (m.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-md bg-brand-600 px-4 py-2.5 whitespace-pre-wrap text-white">
          {m.content}
        </div>
      </div>
    );
  }

  // Show each cited page once, in page order.
  const citations = [...new Map((m.citations ?? []).map((c) => [`${c.source}#${c.page}`, c])).values()].sort(
    (a, b) => a.page - b.page,
  );

  return (
    <div className="flex gap-3">
      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-warn-400 text-sm font-bold text-stone-900">
        ⛑
      </div>
      <div className="min-w-0 flex-1">
        <div className="rounded-2xl rounded-tl-md border border-stone-200 bg-white px-4 py-3 shadow-sm">
          {m.content ? (
            <div className={`prose-answer ${m.pending ? "cursor-blink" : ""}`}>
              <Markdown>{m.content}</Markdown>
            </div>
          ) : m.pending && !m.error ? (
            <div className="flex items-center gap-2 text-stone-500">
              <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500" />
              <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500 [animation-delay:150ms]" />
              <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500 [animation-delay:300ms]" />
              <span className="ml-1 text-sm">กำลังค้นหาในคู่มือ…</span>
            </div>
          ) : null}
          {m.error && (
            <div className="mt-1 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">⚠ {m.error}</div>
          )}
        </div>
        {citations.length > 0 && !m.pending && m.content && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            <span className="text-xs text-stone-500">แหล่งอ้างอิง:</span>
            {citations.map((c) => (
              <Citation key={`${c.source}#${c.page}`} c={c} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
