import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { cpIndex, diffToOps, Id, u16Index } from "./crdt";
import { RoomSession } from "./room";
import { cx } from "./api";

// ---------------------------------------------------------------- tiny highlighter
const KW: Record<string, Set<string>> = {
  python: new Set("def return if elif else for while in not and or import from as class with try except finally raise pass break continue lambda None True False is yield global nonlocal assert del".split(" ")),
  c: new Set("int long short char double float void unsigned signed const static struct typedef enum union return if else for while do switch case break continue default sizeof goto include define".split(" ")),
  cpp: new Set("int long short char double float void unsigned signed const static struct class typedef enum union return if else for while do switch case break continue default sizeof auto bool true false using namespace template typename public private protected new delete nullptr vector string map set pair unordered_map priority_queue include define".split(" ")),
};
const esc = (s: string) => s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]!));
export function highlight(code: string, lang: string) {
  const kw = KW[lang] || KW.python;
  const re = lang === "python"
    ? /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(\d+\.?\d*)\b|\b([A-Za-z_]\w*)\b(\s*\()?/g
    : /(\/\/[^\n]*|\/\*[\s\S]*?\*\/|#\s*\w+[^\n]*)|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(\d+\.?\d*[uUlLfF]*)\b|\b([A-Za-z_]\w*)\b(\s*\()?/g;
  let out = "", last = 0, m: RegExpExecArray | null;
  while ((m = re.exec(code))) {
    out += esc(code.slice(last, m.index));
    if (m[1]) out += `<span class="tk-c">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="tk-s">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="tk-n">${esc(m[3])}</span>`;
    else if (m[4]) out += kw.has(m[4]) ? `<span class="tk-k">${m[4]}</span>${m[5] ? esc(m[5]) : ""}`
      : m[5] ? `<span class="tk-f">${m[4]}</span>${esc(m[5])}` : esc(m[4]);
    last = re.lastIndex;
  }
  return out + esc(code.slice(last)) + "\n";
}

const TEXT = "font-mono text-[13.5px] leading-[22px] whitespace-pre tab-[4]";

/** Collaborative code editor: CRDT-backed textarea over a highlighted layer,
 *  with line numbers and the other people's cursors. */
export default function CodeEditor({ s, docId, readOnly, height = "100%" }: { s: RoomSession; docId: string; readOnly?: boolean; height?: string }) {
  const ed = s.editors.get(docId)!;
  const ta = useRef<HTMLTextAreaElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const last = useRef(ed.doc.text());
  const sel = useRef<[Id | null, Id | null]>([null, null]);
  const [text, setText] = useState(last.current);
  const [, force] = useState(0);
  const lang = ed.lang;
  const html = useMemo(() => highlight(text, lang), [text, lang]);
  const lines = text.split("\n").length;
  const widest = text.split("\n").reduce((m, l) => Math.max(m, l.length), 0);
  const editable = ed.editable && !readOnly;

  function remember() {
    const el = ta.current; if (!el) return;
    sel.current = [ed.doc.anchorAt(cpIndex(el.value, el.selectionStart)), ed.doc.anchorAt(cpIndex(el.value, el.selectionEnd))];
    s.setCaret(docId, sel.current[1]);
  }
  function commit(v: string) {
    const ops = diffToOps(ed.doc, last.current, v);
    last.current = ed.doc.text();
    s.push(docId, ops);
    setText(last.current);
    remember();
  }
  function replace(a: number, b: number, ins: string, caret?: number) {
    const el = ta.current!;
    const v = el.value.slice(0, a) + ins + el.value.slice(b);
    el.value = v;
    const p = caret ?? a + ins.length;
    el.setSelectionRange(p, p);
    commit(v);
  }
  useEffect(() => s.onRemote((d) => {
    if (d !== docId) return;
    const el = ta.current;
    const v = ed.doc.text();
    last.current = v;
    setText(v);
    if (el) {
      el.value = v;
      if (document.activeElement === el) {
        const a = u16Index(v, ed.doc.posOf(sel.current[0])), b = u16Index(v, ed.doc.posOf(sel.current[1]));
        el.setSelectionRange(Math.min(a, b), Math.max(a, b));
      }
    }
  }), [s, docId]);
  useEffect(() => s.on(() => force((x) => x + 1)), [s]);
  // external reloads (language switch) replace the text wholesale
  useLayoutEffect(() => {
    const v = ed.doc.text();
    if (v !== last.current) { last.current = v; setText(v); if (ta.current) ta.current.value = v; }
  });

  function onKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    const el = e.currentTarget, { selectionStart: a, selectionEnd: b, value: v } = el;
    if (e.key === "Tab") {
      e.preventDefault();
      if (e.shiftKey) {
        const ls = v.lastIndexOf("\n", a - 1) + 1;
        const n = v.slice(ls).match(/^ {1,4}/)?.[0].length || 0;
        if (n) replace(ls, ls + n, "", Math.max(ls, a - n));
      } else replace(a, b, "    ");
    } else if (e.key === "Enter") {
      e.preventDefault();
      const ls = v.lastIndexOf("\n", a - 1) + 1;
      const line = v.slice(ls, a);
      let ind = line.match(/^\s*/)![0];
      if (/[:{(\[]\s*$/.test(line)) ind += "    ";
      replace(a, b, "\n" + ind);
    } else if (e.key === "}" && a === b) {
      const ls = v.lastIndexOf("\n", a - 1) + 1;
      if (/^ {4,}$/.test(v.slice(ls, a))) { e.preventDefault(); replace(a - 4, a, "}"); }
    }
  }

  const marks = s.peers.filter((p) => p.doc === docId).map((p) => ({ p, at: u16Index(text, ed.doc.posOf(p.anchor)) })).sort((x, y) => x.at - y.at);
  const overlay: React.ReactNode[] = [];
  let prev = 0;
  for (const m of marks) {
    overlay.push(text.slice(prev, m.at));
    overlay.push(<span key={m.p.site} className="remote-caret" style={{ borderColor: m.p.color }}><span className="remote-tag" style={{ background: m.p.color }}>{m.p.name}</span></span>);
    prev = m.at;
  }
  overlay.push(text.slice(prev) + "\n");

  return (
    <div ref={scroller} className="relative flex overflow-auto bg-[#0b0b0d]" style={{ height }}>
      <div aria-hidden className={cx(TEXT, "sticky left-0 z-10 select-none border-r border-white/5 bg-[#0b0b0d] px-3 py-3 text-right text-zinc-600")}>
        {Array.from({ length: lines }, (_, i) => <div key={i}>{i + 1}</div>)}
      </div>
      <div className={cx(TEXT, "relative flex-1")} style={{ minWidth: `calc(${widest + 4}ch + 2rem)` }}>
        <pre aria-hidden className={cx(TEXT, "pointer-events-none absolute inset-0 m-0 px-4 py-3 text-zinc-200")} dangerouslySetInnerHTML={{ __html: html }} />
        <div aria-hidden className={cx(TEXT, "pointer-events-none absolute inset-0 px-4 py-3 text-transparent")}>{overlay}</div>
        <textarea
          ref={ta} defaultValue={text} readOnly={!editable} spellCheck={false} autoCapitalize="off" autoComplete="off"
          wrap="off" rows={lines + 2}
          className={cx(TEXT, "relative block min-h-full w-full resize-none overflow-hidden bg-transparent px-4 py-3 text-transparent caret-violet-400 outline-none selection:bg-violet-500/30")}
          style={{ height: lines * 22 + 30 }}
          onInput={(e) => commit(e.currentTarget.value)}
          onSelect={remember} onKeyDown={onKeyDown}
        />
      </div>
    </div>
  );
}
