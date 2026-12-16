import { useEffect, useMemo, useState } from "react";
import { api, auth, cx, go } from "../api";
import { md } from "./Room";

export const DIFF: Record<string, string> = { Easy: "text-emerald-300", Medium: "text-amber-300", Hard: "text-rose-300" };

export function StatusDot({ status }: { status?: string | null }) {
  if (status === "solved") return <span title="Solved" className="text-emerald-400">✓</span>;
  if (status === "tried") return <span title="Attempted" className="text-amber-300">•</span>;
  return <span className="text-zinc-700">·</span>;
}

export default function Problems() {
  const [d, setD] = useState<any>(null);
  const [q, setQ] = useState("");
  const [lvl, setLvl] = useState("All");
  const [tag, setTag] = useState("");
  const [hideSolved, setHideSolved] = useState(false);
  useEffect(() => { api("/problems").then(setD).catch(() => setD({ problems: [] })); }, []);
  const tags = useMemo(() => [...new Set((d?.problems || []).flatMap((p: any) => p.tags))].sort() as string[], [d]);
  if (!d) return <div className="p-10 text-zinc-500">Loading…</div>;
  const rows = d.problems.filter((p: any) =>
    (lvl === "All" || p.difficulty === lvl) && (!tag || p.tags.includes(tag)) && (!hideSolved || p.status !== "solved") &&
    (!q || p.title.toLowerCase().includes(q.toLowerCase()) || p.tags.some((t: string) => t.includes(q.toLowerCase()))));
  const solved = d.problems.filter((p: any) => p.status === "solved").length;
  return (
    <div className="mx-auto max-w-6xl px-5 py-10 sm:px-8 fade-in">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-white">Problems</h1>
          <p className="mt-1 text-sm text-zinc-400">{d.problems.length} interview problems, each with hidden tests, hints and a reference solution checked against brute force.</p>
        </div>
        {auth.token && <div className="card glow px-4 py-3"><div className="label">Solved</div><div className="mt-1 font-mono text-xl text-violet-300">{solved}<span className="text-sm text-zinc-500"> / {d.problems.length}</span></div></div>}
      </div>

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <input className="input !w-64" placeholder="Search problems or topics" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="flex rounded-lg border border-white/10 bg-white/[0.02] p-0.5 text-sm">
          {["All", ...d.levels].map((l: string) => (
            <button key={l} onClick={() => setLvl(l)} className={cx("rounded-md px-3 py-1.5", lvl === l ? "bg-white/10 text-white" : "text-zinc-400 hover:text-zinc-200")}>{l}</button>
          ))}
        </div>
        <select className="input !w-48" value={tag} onChange={(e) => setTag(e.target.value)}>
          <option value="">All topics</option>
          {tags.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        {auth.token && <label className="flex items-center gap-2 text-sm text-zinc-400"><input type="checkbox" checked={hideSolved} onChange={(e) => setHideSolved(e.target.checked)} className="accent-violet-500" />Hide solved</label>}
      </div>

      <div className="card mt-5 overflow-hidden">
        <div className="hidden grid-cols-[28px_1fr_220px_90px_90px] gap-4 border-b border-white/5 px-5 py-2.5 text-[11px] uppercase tracking-wider text-zinc-500 md:grid">
          <span /><span>Title</span><span>Topics</span><span>Difficulty</span><span className="text-right">Solved by</span>
        </div>
        {rows.map((p: any) => (
          <a key={p.id} href={`#/problem/${p.id}`} className="grid grid-cols-[28px_1fr_auto] items-center gap-4 border-b border-white/[0.04] px-5 py-3 transition last:border-0 hover:bg-white/[0.03] md:grid-cols-[28px_1fr_220px_90px_90px]">
            <StatusDot status={p.status} />
            <div className="min-w-0"><div className="truncate text-sm text-zinc-100">{p.title}</div><div className="text-xs text-zinc-600 md:hidden">{p.tags.join(" · ")}</div></div>
            <div className="hidden truncate text-xs text-zinc-500 md:block">{p.tags.join(" · ")}</div>
            <span className={cx("text-xs", DIFF[p.difficulty])}>{p.difficulty}</span>
            <span className="hidden text-right font-mono text-xs text-zinc-500 md:block">{p.solvers}</span>
          </a>
        ))}
        {!rows.length && <div className="px-5 py-10 text-center text-sm text-zinc-500">No problems match these filters.</div>}
      </div>
    </div>
  );
}

export function ProblemPage({ id }: { id: string }) {
  const [p, setP] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/problems/${id}`).then(setP).catch((e) => setErr(e.message)); }, [id]);
  async function start(mode: string) {
    if (!auth.token) { go("#/signup"); return; }
    try { const r = await api("/rooms", { mode, problem: id }); go(`#/room/${r.id}`); } catch (e: any) { setErr(e.message); }
  }
  if (err && !p) return <NotFound text={err} />;
  if (!p) return <div className="p-10 text-zinc-500">Loading…</div>;
  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-5 py-10 sm:px-8 lg:grid-cols-[1fr_300px] fade-in">
      <div>
        <a href="#/problems" className="text-sm text-zinc-500 hover:text-white">← All problems</a>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight text-white">{p.title}</h1>
          <span className={cx("chip", DIFF[p.difficulty])}>{p.difficulty}</span>
          {p.status === "solved" && <span className="chip text-emerald-300">✓ Solved</span>}
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">{p.tags.map((t: string) => <span key={t} className="chip text-zinc-400">{t}</span>)}</div>
        <p className="prose-p mt-6 text-[15px] leading-relaxed text-zinc-300" dangerouslySetInnerHTML={{ __html: md(p.statement) }} />
        <div className="mt-6 grid gap-4 text-sm sm:grid-cols-2">
          <div><div className="label mb-1">Input</div><p className="prose-p text-zinc-400" dangerouslySetInnerHTML={{ __html: md(p.input) }} /></div>
          <div><div className="label mb-1">Output</div><p className="prose-p text-zinc-400" dangerouslySetInnerHTML={{ __html: md(p.output) }} /></div>
        </div>
        <div className="mt-4"><div className="label mb-1">Constraints</div><p className="text-sm text-zinc-400">{p.constraints}</p></div>
        {p.samples.map((x: any, i: number) => (
          <div key={i} className="mt-5 grid gap-3 sm:grid-cols-2">
            <div><div className="label mb-1">Sample {i + 1} input</div><pre className="overflow-x-auto rounded-lg border border-white/5 bg-black/40 p-3 font-mono text-xs text-zinc-300">{x.input}</pre></div>
            <div><div className="label mb-1">Output</div><pre className="overflow-x-auto rounded-lg border border-white/5 bg-black/40 p-3 font-mono text-xs text-zinc-300">{x.output}</pre></div>
          </div>
        ))}
      </div>
      <aside className="space-y-4 lg:pt-12">
        <div className="card glow p-5">
          <button onClick={() => start("solo")} className="btn btn-primary w-full !py-2.5">{auth.token ? "Solve it" : "Sign up to solve"}</button>
          <p className="mt-2 text-center text-xs text-zinc-500">Untimed · Python, C or C++ · hints when you want them</p>
          {auth.token && <div className="mt-4 grid grid-cols-2 gap-2">
            <button onClick={() => start("duel")} className="btn btn-ghost">Duel a friend</button>
            <button onClick={() => start("interview")} className="btn btn-ghost">Interview</button>
          </div>}
          {err && <p className="mt-3 text-sm text-rose-400">{err}</p>}
        </div>
        <div className="card grid grid-cols-3 divide-x divide-white/5 text-center">
          {[["Tests", "14"], ["Time limit", `${p.time_s}s`], ["Solved by", p.solvers]].map(([l, v]) => (
            <div key={l} className="px-2 py-3"><div className="text-[10px] uppercase tracking-wider text-zinc-500">{l}</div><div className="mt-0.5 font-mono text-sm text-white">{v}</div></div>
          ))}
        </div>
        {p.acceptance != null && <div className="text-center text-xs text-zinc-500">{p.acceptance}% of people who submitted solved it · about {p.minutes} min</div>}
        {p.sessions?.length > 0 && (
          <div className="card p-4">
            <div className="label mb-2">Your sessions</div>
            {p.sessions.map((s: any) => (
              <a key={s.id} href={s.status === "ended" && s.mode !== "contest" ? `#/replay/${s.id}` : `#/room/${s.id}`} className="flex justify-between rounded-md px-2 py-1.5 text-sm text-zinc-300 hover:bg-white/[0.04]">
                <span className="capitalize">{s.mode === "solo" ? "practice" : s.mode}</span><span className="text-xs text-zinc-500">{s.status}</span></a>
            ))}
          </div>
        )}
      </aside>
    </div>
  );
}

export function NotFound({ text }: { text?: string }) {
  return (
    <div className="mx-auto max-w-md px-6 py-24 text-center fade-in">
      <div className="font-mono text-6xl text-violet-300/60">404</div>
      <p className="mt-4 text-zinc-400">{text || "This page doesn't exist."}</p>
      <a href="#/" className="btn btn-ghost mt-6">Go home</a>
    </div>
  );
}
