import type { Citation as CitationT } from "../api";

const BASE = import.meta.env.BASE_URL;

export default function Citation({ c }: { c: CitationT }) {
  const href = `${BASE}docs/${encodeURIComponent(c.source)}#page=${c.page}`;
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      title={`${c.section ? c.section + "\n\n" : ""}${c.snippet}…`}
      className="inline-flex items-center gap-1 rounded-full border border-brand-100 bg-brand-50 px-2.5 py-0.5 text-xs text-brand-700 hover:border-brand-500 hover:bg-white"
    >
      <svg viewBox="0 0 16 16" className="h-3 w-3" fill="currentColor" aria-hidden>
        <path d="M4 1h5l4 4v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V2a1 1 0 0 1 1-1Zm5 1v3h3" />
      </svg>
      หน้า {c.page}
      {c.section && <span className="max-w-40 truncate text-stone-500">· {c.section}</span>}
    </a>
  );
}
