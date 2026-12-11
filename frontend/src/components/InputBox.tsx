import { useState, type KeyboardEvent } from "react";

interface Props {
  disabled: boolean;
  busy: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
}

export default function InputBox({ disabled, busy, onSend, onStop }: Props) {
  const [text, setText] = useState("");

  const send = () => {
    const q = text.trim();
    if (!q || disabled || busy) return;
    onSend(q);
    setText("");
  };

  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter sends; Shift+Enter adds a line. Skip while a Thai IME is composing.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="flex items-end gap-2 rounded-2xl border border-stone-300 bg-white p-2 shadow-sm focus-within:border-brand-500">
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKey}
        rows={1}
        maxLength={1000}
        placeholder="พิมพ์คำถามเกี่ยวกับความปลอดภัยในการทำงาน…"
        className="max-h-40 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 outline-none field-sizing-content"
      />
      {busy ? (
        <button
          onClick={onStop}
          className="h-10 rounded-xl bg-stone-200 px-4 text-sm font-medium text-stone-700 hover:bg-stone-300"
        >
          หยุด
        </button>
      ) : (
        <button
          onClick={send}
          disabled={disabled || !text.trim()}
          className="h-10 rounded-xl bg-brand-600 px-4 text-sm font-medium text-white hover:bg-brand-700 disabled:cursor-not-allowed disabled:bg-stone-300"
        >
          ส่ง
        </button>
      )}
    </div>
  );
}
