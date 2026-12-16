import { useEffect, useRef, useState } from "react";
import { api, ago, cx, go } from "../api";

const MODES = [
  { mode: "solo", title: "Practice", sub: "Pick from 41 problems and solve at your own pace, with hints when you need them.", icon: "◇", accent: "from-fuchsia-500/20" },
  { mode: "interview", title: "Interview", sub: "Run a live coding interview. Shared editor, private notes, hints, scorecard and a full replay.", icon: "◎", accent: "from-violet-500/20" },
  { mode: "practice", title: "Mock interview", sub: "Pair up with a friend, take turns interviewing, rate each other.", icon: "⇄", accent: "from-sky-500/20" },
  { mode: "duel", title: "Duel", sub: "Same problem, separate editors. First to pass every test wins rating.", icon: "⚔", accent: "from-emerald-500/20" },
  { mode: "contest", title: "Contest", sub: "Host a timed round for your class or club with a live leaderboard.", icon: "▲", accent: "from-amber-500/20" },
];
const DIFF: Record<string, string> = { Easy: "text-emerald-300", Medium: "text-amber-300", Hard: "text-rose-300" };

export default function Lobby() {
  const [d, setD] = useState<any>(null);
  const [ladder, setLadder] = useState<any[]>([]);
  const [modal, setModal] = useState<string | null>(null);
  const [queue, setQueue] = useState<any>(null);
  const qTimer = useRef<any>(null);
  useEffect(() => {
    const load = () => { api("/lobby").then(setD); api("/ladder").then(setLadder); };
    load(); const t = setInterval(load, 8000);
    return () => { clearInterval(t); clearTimeout(qTimer.current); };
  }, []);

  async function quickMatch() {
    setQueue({ status: "waiting", waited_s: 0 });
    const poll = async () => {
      const r = await api("/queue", {});
      if (r.status === "matched") { setQueue(null); go(`#/room/${r.room}`); return; }
      setQueue(r); qTimer.current = setTimeout(poll, 1000);
    };
    poll();
  }
  async function leaveQueue() { clearTimeout(qTimer.current); await api("/queue", undefined, "DELETE"); setQueue(null); }

  if (!d) return <div className="p-10 text-zinc-500">Loading…</div>;
  const winRate = d.me.duels ? Math.round((d.me.wins / d.me.duels) * 100) : null;
  return (
    <div className="mx-auto max-w-6xl px-5 py-10 sm:px-8 fade-in">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <div className="label">Welcome back</div>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-white">{d.me.name}</h1>
        </div>
        <div className="flex gap-3">
          <Stat label="Rating" value={d.me.rating} accent />
          <Stat label="Duels" value={d.me.duels} />
          <Stat label="Win rate" value={winRate == null ? "–" : `${winRate}%`} />
        </div>
      </div>

      <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {MODES.map((m) => (
          <button key={m.mode} onClick={() => (m.mode === "solo" ? go("#/problems") : setModal(m.mode))}
            className={cx("card card-hover group relative flex flex-col items-start justify-start overflow-hidden p-5 text-left")}>
            <div className={cx("pointer-events-none absolute -right-10 -top-10 h-32 w-32 rounded-full bg-gradient-to-br to-transparent blur-2xl", m.accent)} />
            <div className="text-2xl text-zinc-400 transition group-hover:text-violet-300">{m.icon}</div>
            <div className="mt-6 font-medium text-white">{m.title}</div>
            <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-400">{m.sub}</p>
          </button>
        ))}
      </div>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1fr_320px]">
        <div className="space-y-8">
          {(d.live_duels.length > 0 || d.contests.length > 0) && (
            <section>
              <h2 className="label mb-3">Live now</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                {d.live_duels.map((x: any) => (
                  <a key={x.id} href={`#/room/${x.id}`} className="card card-hover flex items-center justify-between p-4">
                    <div><div className="text-sm text-white">{x.players.join(" vs ")}</div><div className="text-xs text-zinc-500">{x.problem}</div></div>
                    <span className="flex items-center gap-1.5 text-xs text-emerald-300"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />watch</span>
                  </a>
                ))}
                {d.contests.map((x: any) => (
                  <a key={x.id} href={`#/room/${x.id}`} className="card card-hover flex items-center justify-between p-4">
                    <div><div className="text-sm text-white">{x.title}</div><div className="text-xs text-zinc-500">by {x.host} · {x.problems} problems · {x.n} joined</div></div>
                    <span className={cx("chip", x.status === "live" ? "text-emerald-300" : "text-amber-300")}>{x.status === "live" ? "running" : "open"}</span>
                  </a>
                ))}
              </div>
            </section>
          )}
          <section>
            <h2 className="label mb-3">Your sessions</h2>
            <div className="card divide-y divide-white/5">
              {d.rooms.map((r: any) => (
                <a key={r.id} href={r.status === "ended" && r.mode !== "contest" ? `#/replay/${r.id}` : `#/room/${r.id}`}
                  className="flex items-center gap-4 px-5 py-3.5 transition hover:bg-white/[0.03]">
                  <span className="w-24 text-xs capitalize text-zinc-500">{r.mode === "practice" ? "mock" : r.mode === "solo" ? "practice" : r.mode}</span>
                  <div className="min-w-0 flex-1"><div className="truncate text-sm text-zinc-100">{r.title}</div><div className="truncate text-xs text-zinc-500">{r.problems.join(" · ")}</div></div>
                  <span className={cx("chip", r.status === "live" ? "text-emerald-300" : r.status === "waiting" ? "text-amber-300" : "text-zinc-400")}>
                    {r.status === "ended" ? (r.mode === "duel" ? (r.winner_id === d.me.id ? "won" : r.winner_id ? "lost" : "draw") : "replay") : r.status}</span>
                  <span className="w-20 text-right text-xs text-zinc-500">{ago(r.created_at)}</span>
                </a>
              ))}
              {!d.rooms.length && <div className="px-5 py-8 text-center text-sm text-zinc-500">No sessions yet. Start an interview or jump into a duel.</div>}
            </div>
          </section>
        </div>
        <aside>
          <h2 className="label mb-3">Ladder</h2>
          <div className="card p-2">
            {ladder.slice(0, 10).map((u, i) => (
              <div key={u.id} className={cx("flex items-center gap-3 rounded-lg px-3 py-2 text-sm", u.id === d.me.id && "bg-violet-500/10")}>
                <span className={cx("w-5 text-right font-mono text-xs", i < 3 ? "text-violet-300" : "text-zinc-500")}>{i + 1}</span>
                <a href={`#/u/${u.username}`} className="flex-1 truncate text-zinc-200 hover:text-white">{u.name}</a>
                <span className="font-mono text-xs text-zinc-400">{u.rating}</span>
              </div>
            ))}
            {!ladder.length && <div className="p-4 text-center text-xs text-zinc-500">Ratings appear after the first duels.</div>}
          </div>
        </aside>
      </div>

      {modal && modal !== "duel" && <CreateRoom mode={modal} problems={d.problems} onClose={() => setModal(null)} />}
      {modal === "duel" && <DuelModal problems={d.problems} onClose={() => setModal(null)} onQuick={() => { setModal(null); quickMatch(); }} />}
      {queue && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
          <div className="card glow w-96 p-8 text-center fade-in">
            <div className="mx-auto h-14 w-14 animate-spin rounded-full border-2 border-white/10 border-t-violet-400" />
            <div className="mt-6 text-lg font-medium text-white">Finding an opponent…</div>
            <div className="mt-1 text-sm text-zinc-400">{queue.waited_s || 0}s · {queue.in_queue || 1} in queue · ±{queue.window || 100} rating</div>
            <button onClick={leaveQueue} className="btn btn-ghost mt-6">Cancel</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value, accent }: { label: string; value: any; accent?: boolean }) {
  return (
    <div className={cx("card min-w-[110px] px-4 py-3", accent && "glow")}>
      <div className="label">{label}</div>
      <div className={cx("mt-1 font-mono text-xl", accent ? "text-violet-300" : "text-white")}>{value}</div>
    </div>
  );
}

function Modal({ title, children, onClose }: { title: string; children: any; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm" onMouseDown={onClose}>
      <div className="card glow w-full max-w-lg bg-[#111113] p-6 fade-in" onMouseDown={(e) => e.stopPropagation()}>
        <div className="mb-5 flex items-center justify-between"><h3 className="text-lg font-medium text-white">{title}</h3>
          <button onClick={onClose} className="text-zinc-500 hover:text-white">✕</button></div>
        {children}
      </div>
    </div>
  );
}

function ProblemPick({ problems, value, onChange, multi }: { problems: any[]; value: string[]; onChange: (v: string[]) => void; multi?: boolean }) {
  const [q, setQ] = useState("");
  const [lvl, setLvl] = useState("All");
  const shown = problems.filter((p) => (lvl === "All" || p.difficulty === lvl) &&
    (!q || p.title.toLowerCase().includes(q.toLowerCase()) || p.tags?.some((t: string) => t.includes(q.toLowerCase()))));
  return (
    <div>
    <div className="mb-2 flex gap-2">
      <input className="input !py-1.5" placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="flex shrink-0 rounded-lg border border-white/10 bg-white/[0.02] p-0.5 text-xs">
        {["All", "Easy", "Medium", "Hard"].map((l) => <button key={l} onClick={() => setLvl(l)} className={cx("rounded-md px-2", lvl === l ? "bg-white/10 text-white" : "text-zinc-500")}>{l}</button>)}
      </div>
    </div>
    {multi && value.length > 0 && <div className="mb-2 text-xs text-zinc-500">{value.length} selected</div>}
    <div className="grid max-h-64 gap-1.5 overflow-y-auto scroll-thin pr-1">
      {shown.map((p) => {
        const on = value.includes(p.id);
        return (
          <button key={p.id} onClick={() => onChange(multi ? (on ? value.filter((x) => x !== p.id) : [...value, p.id]) : [p.id])}
            className={cx("flex items-center justify-between rounded-lg border px-3 py-2 text-left text-sm transition",
              on ? "border-violet-400/50 bg-violet-500/10 text-white" : "border-white/5 bg-white/[0.02] text-zinc-300 hover:border-white/15")}>
            {p.title}<span className={cx("text-xs", DIFF[p.difficulty])}>{p.difficulty}</span>
          </button>
        );
      })}
      {!shown.length && <div className="py-4 text-center text-xs text-zinc-500">No match</div>}
    </div>
    </div>
  );
}

function LangPick({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="grid grid-cols-3 gap-1 rounded-lg border border-white/10 bg-white/[0.02] p-1 text-sm">
      {[["python", "Python"], ["cpp", "C++"], ["c", "C"]].map(([k, n]) => (
        <button key={k} onClick={() => onChange(k)} className={cx("rounded-md py-1.5", value === k ? "bg-white/10 text-white" : "text-zinc-400")}>{n}</button>
      ))}
    </div>
  );
}

function CreateRoom({ mode, problems, onClose }: { mode: string; problems: any[]; onClose: () => void }) {
  const [p, setP] = useState<string[]>([problems[0].id]);
  const [lang, setLang] = useState("python");
  const [title, setTitle] = useState("");
  const [mins, setMins] = useState(mode === "contest" ? 90 : 45);
  const [err, setErr] = useState("");
  async function create() {
    try {
      const r = await api("/rooms", { mode, problems: p, problem: p[0], lang, title: title || undefined, duration_min: mins });
      go(`#/room/${r.id}`);
    } catch (e: any) { setErr(e.message); }
  }
  return (
    <Modal title={{ interview: "New interview", practice: "New mock interview", contest: "New contest" }[mode] || "New room"} onClose={onClose}>
      <div className="space-y-4">
        {mode === "contest" && <input className="input" placeholder="Contest name, e.g. Coding Club Round 1" value={title} onChange={(e) => setTitle(e.target.value)} />}
        <div><div className="label mb-2">{mode === "contest" ? "Problems (pick several)" : "Problem"}</div>
          <ProblemPick problems={problems} value={p} onChange={setP} multi={mode === "contest"} /></div>
        {mode !== "contest" && <div><div className="label mb-2">Starting language</div><LangPick value={lang} onChange={setLang} /></div>}
        <div className="flex items-center justify-between"><span className="label">Duration</span>
          <div className="flex items-center gap-2"><input type="number" min={5} max={240} value={mins} onChange={(e) => setMins(+e.target.value)} className="input !w-20 text-right" /><span className="text-sm text-zinc-500">min</span></div></div>
        {err && <p className="text-sm text-rose-400">{err}</p>}
        <button onClick={create} disabled={!p.length} className="btn btn-primary w-full">Create & get invite link</button>
      </div>
    </Modal>
  );
}

function DuelModal({ problems, onClose, onQuick }: { problems: any[]; onClose: () => void; onQuick: () => void }) {
  const [p, setP] = useState<string[]>([problems[0].id]);
  async function challenge() { const r = await api("/rooms", { mode: "duel", problem: p[0] }); go(`#/room/${r.id}`); }
  return (
    <Modal title="Duel" onClose={onClose}>
      <button onClick={onQuick} className="card card-hover glow w-full p-5 text-left">
        <div className="font-medium text-white">Quick match</div>
        <div className="mt-1 text-sm text-zinc-400">Paired with someone near your rating. The problem's difficulty follows your rating.</div>
      </button>
      <div className="my-5 flex items-center gap-3 text-xs text-zinc-600"><div className="h-px flex-1 bg-white/10" />or challenge a friend<div className="h-px flex-1 bg-white/10" /></div>
      <ProblemPick problems={problems} value={p} onChange={setP} />
      <button onClick={challenge} className="btn btn-ghost mt-4 w-full">Create duel & copy link</button>
    </Modal>
  );
}
