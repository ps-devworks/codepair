import { useEffect, useMemo, useRef, useState } from "react";
import { api, clock, cx } from "../api";
import { Doc } from "../crdt";
import { highlight } from "../CodeEditor";

const VCOL: Record<string, string> = { AC: "#34d399", OK: "#38bdf8", WA: "#fb7185", RE: "#fb7185", CE: "#fb7185", TLE: "#fbbf24", MLE: "#fbbf24", OLE: "#fbbf24" };

export default function Replay({ id }: { id: string }) {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");
  const [tab, setTab] = useState(0);
  useEffect(() => { api(`/rooms/${id}/replay`).then(setData).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <div className="p-10 text-rose-400">{err}</div>;
  if (!data) return <div className="p-10 text-zinc-500">Loading replay…</div>;
  const doc = data.docs[tab];
  return (
    <div className="mx-auto max-w-7xl px-8 py-8 fade-in">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><a href="#/" className="text-sm text-zinc-500 hover:text-white">← Lobby</a>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-white">Replay · {data.room.title}</h1></div>
        {data.docs.length > 1 && (
          <div className="flex rounded-lg border border-white/10 p-0.5 text-sm">
            {data.docs.map((d: any, i: number) => <button key={d.doc} onClick={() => setTab(i)} className={cx("rounded-md px-3 py-1.5", i === tab ? "bg-white/10 text-white" : "text-zinc-500")}>{d.owner || `Editor ${i + 1}`}</button>)}
          </div>
        )}
      </div>
      <Player key={doc.doc} doc={doc} room={data.room} notes={data.notes} />
    </div>
  );
}

function Player({ doc, room, notes }: { doc: any; room: any; notes: any[] }) {
  const start = room.started_at;
  const end = Math.max(room.ended_at || 0, doc.ops.length ? doc.ops[doc.ops.length - 1].ts : start, ...doc.runs.map((r: any) => r.ts)) ;
  const span = Math.max(1, end - start);
  const [t, setT] = useState(span);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(8);
  const state = useRef<{ d: Doc; i: number; t: number }>({ d: new Doc("replay"), i: 0, t: -1 });
  const [code, setCode] = useState("");

  // apply ops up to time t (forward incrementally; rebuild when scrubbing back)
  useEffect(() => {
    const st = state.current;
    const target = start + t;
    if (target < st.t) { st.d = new Doc("replay"); st.i = 0; }
    while (st.i < doc.ops.length && doc.ops[st.i].ts <= target) { st.d.apply(doc.ops[st.i].op); st.i++; }
    st.t = target;
    setCode(st.d.text());
  }, [t]);
  useEffect(() => {
    if (!playing) return;
    const iv = setInterval(() => setT((x) => { const n = x + speed * 0.1; if (n >= span) { setPlaying(false); return span; } return n; }), 100);
    return () => clearInterval(iv);
  }, [playing, speed, span]);

  const ins = doc.insights;
  const pct = (s: number) => `${Math.min(100, (s / span) * 100)}%`;
  const html = useMemo(() => highlight(code, doc.lang), [code, doc.lang]);
  const lastRun = [...doc.runs].reverse().find((r: any) => r.ts - start <= t);

  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_340px]">
      <div className="space-y-4">
        <div className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/5 px-4 py-2.5 text-xs">
            <span className="font-mono text-zinc-400">{clock(t)} / {clock(span)}</span>
            {lastRun && <span className="flex items-center gap-2 text-zinc-400">last {lastRun.kind}: <span style={{ color: VCOL[lastRun.verdict] }}>{lastRun.verdict}</span>{lastRun.total ? ` ${lastRun.passed}/${lastRun.total}` : ""}</span>}
          </div>
          <pre className="h-[460px] overflow-auto bg-[#0b0b0d] p-4 font-mono text-[13px] leading-[22px] text-zinc-200 scroll-thin" dangerouslySetInnerHTML={{ __html: html }} />
        </div>
        <div className="card p-4">
          <div className="flex items-center gap-3">
            <button onClick={() => { if (t >= span) setT(0); setPlaying(!playing); }} className="btn btn-primary !w-20">{playing ? "Pause" : "Play"}</button>
            <div className="flex rounded-lg border border-white/10 p-0.5 text-xs">
              {[1, 4, 8, 32].map((v) => <button key={v} onClick={() => setSpeed(v)} className={cx("rounded-md px-2 py-1", speed === v ? "bg-white/10 text-white" : "text-zinc-500")}>{v}×</button>)}
            </div>
            <span className="ml-auto text-xs text-zinc-500">{doc.ops.length.toLocaleString()} edits recorded</span>
          </div>
          <div className="relative mt-5 h-10">
            <div className="absolute inset-x-0 top-4 h-1.5 rounded-full bg-white/5" />
            <div className="absolute left-0 top-4 h-1.5 rounded-full bg-violet-500/60" style={{ width: pct(t) }} />
            {ins.pauses.map((p: any, i: number) => <div key={"p" + i} title={`${p.length_s}s without typing`} className="absolute top-4 h-1.5 rounded-full bg-zinc-500/50" style={{ left: pct(p.at_s), width: pct(p.length_s) }} />)}
            {doc.runs.map((r: any) => <div key={r.id} title={`${r.kind} · ${r.verdict}`} className="absolute top-2 h-5 w-1 -translate-x-1/2 rounded-full" style={{ left: pct(r.ts - start), background: VCOL[r.verdict] || "#888" }} />)}
            {ins.pastes.map((p: any, i: number) => <div key={"x" + i} title={`pasted ${p.chars} characters`} className="absolute -top-1 -translate-x-1/2 text-[10px] text-amber-300" style={{ left: pct(p.at_s) }}>▼</div>)}
            {notes.map((n: any, i: number) => <div key={"n" + i} title={n.text} className="absolute top-8 -translate-x-1/2 text-[9px] text-violet-300" style={{ left: pct(n.at_s) }}>◆</div>)}
            <input type="range" min={0} max={span} step={0.5} value={t} onChange={(e) => { setPlaying(false); setT(+e.target.value); }}
              className="absolute inset-x-0 top-2 h-6 w-full cursor-pointer opacity-0" />
          </div>
          <div className="mt-1 flex gap-4 text-[11px] text-zinc-500">
            <span><span className="text-emerald-400">|</span> run / submit</span><span><span className="text-zinc-400">▬</span> thinking pause</span>
            <span><span className="text-amber-300">▼</span> paste</span>{notes.length > 0 && <span><span className="text-violet-300">◆</span> your note</span>}
          </div>
        </div>
        {notes.length > 0 && (
          <div className="card p-4"><div className="label mb-2">Your notes</div>
            {notes.map((n: any, i: number) => <button key={i} onClick={() => setT(n.at_s)} className="block w-full py-1 text-left text-sm text-zinc-300 hover:text-white"><span className="mr-2 font-mono text-xs text-violet-300">{clock(n.at_s)}</span>{n.text}</button>)}
          </div>
        )}
      </div>
      <Insights ins={ins} span={span} onJump={setT} />
    </div>
  );
}

function Insights({ ins, span, onJump }: { ins: any; span: number; onJump: (t: number) => void }) {
  const fmt = (s: number | null) => (s == null ? "—" : clock(s));
  const items: [string, string][] = [
    ["First keystroke", fmt(ins.first_keystroke_s)], ["First run", fmt(ins.first_run_s)], ["All tests passed", fmt(ins.first_pass_s)],
    ["Runs · submits", `${ins.runs} · ${ins.submissions}`], ["Typing speed", `${ins.chars_per_min ?? 0}/min`], ["Rewritten", `${Math.round((ins.rewrite_ratio || 0) * 100)}%`],
  ];
  const W = 300, H = 90;
  const subs = ins.progress.filter((p: any) => p.kind === "submit");
  const prog = subs.length ? subs : ins.progress;
  const maxA = Math.max(1, ...ins.activity);
  return (
    <div className="space-y-4">
      <div className="card p-4">
        <div className="label mb-3">Insights</div>
        <div className="grid grid-cols-2 gap-2">
          {items.map(([l, v]) => <div key={l} className="rounded-lg bg-white/[0.03] px-3 py-2"><div className="text-[10px] uppercase tracking-wider text-zinc-500">{l}</div><div className="font-mono text-sm text-white">{v}</div></div>)}
        </div>
      </div>
      <div className="card p-4">
        <div className="label mb-2">Tests passed per submission</div>
        {prog.length ? (
          <svg viewBox={`0 0 ${W} ${H}`} className="w-full">
            <path d={prog.map((p: any, i: number) => `${i ? "L" : "M"}${(p.at_s / span) * W},${H - (p.passed / p.total) * (H - 6)}`).join(" ")}
              fill="none" stroke="#a78bfa" strokeWidth="2" />
            {prog.map((p: any, i: number) => <circle key={i} cx={(p.at_s / span) * W} cy={H - (p.passed / p.total) * (H - 6)} r="3.5"
              fill={p.passed === p.total ? "#34d399" : "#a78bfa"} className="cursor-pointer" onClick={() => onJump(p.at_s)}><title>{`${clock(p.at_s)} · ${p.passed}/${p.total} (${p.kind})`}</title></circle>)}
          </svg>
        ) : <p className="text-xs text-zinc-500">No tests were run.</p>}
      </div>
      <div className="card p-4">
        <div className="label mb-2">Typing per minute</div>
        <svg viewBox={`0 0 ${W} 60`} className="w-full">
          {ins.activity.map((v: number, i: number) => {
            const bw = W / ins.activity.length;
            return <rect key={i} x={i * bw + 1} y={60 - (v / maxA) * 56} width={Math.max(1, bw - 2)} height={(v / maxA) * 56} rx="1.5" fill="#a78bfa" opacity={0.35 + 0.65 * (v / maxA)} className="cursor-pointer" onClick={() => onJump(i * 60)}><title>{`minute ${i + 1}: ${v} edits`}</title></rect>;
          })}
        </svg>
      </div>
      {(ins.pastes.length > 0 || ins.pauses.length > 0) && (
        <div className="card p-4 text-sm">
          <div className="label mb-2">Moments</div>
          {ins.pastes.map((p: any, i: number) => <button key={"x" + i} onClick={() => onJump(p.at_s)} className="block py-0.5 text-left text-amber-200/90 hover:text-amber-100"><span className="mr-2 font-mono text-xs">{clock(p.at_s)}</span>pasted {p.chars} characters at once</button>)}
          {ins.pauses.map((p: any, i: number) => <button key={"p" + i} onClick={() => onJump(p.at_s)} className="block py-0.5 text-left text-zinc-400 hover:text-white"><span className="mr-2 font-mono text-xs">{clock(p.at_s)}</span>{p.length_s}s thinking pause</button>)}
        </div>
      )}
    </div>
  );
}
