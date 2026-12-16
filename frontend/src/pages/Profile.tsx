import { useEffect, useState } from "react";
import { api, ago, cx, me } from "../api";
import { DIFF, NotFound } from "./Problems";
import { Reveal, stagger } from "../motion";

export default function Profile({ username }: { username: string }) {
  const [u, setU] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { setU(null); api(`/users/${username}`).then(setU).catch((e) => setErr(e.message)); }, [username]);
  if (err) return <NotFound text="No one goes by that username." />;
  if (!u) return <div className="p-10 text-zinc-500">Loading…</div>;
  const isMe = me()?.username === u.username;
  const total = Object.values(u.solved).reduce((a: number, b: any) => a + b, 0) as number;
  return (
    <div className="mx-auto max-w-6xl px-5 py-10 sm:px-8">
      <div className="slide-right flex flex-wrap items-center gap-5">
        <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-violet-500/20 text-2xl font-semibold text-violet-200">{u.name[0]}</div>
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-white">{u.name}</h1>
          <div className="mt-1 text-sm text-zinc-500">@{u.username} · joined {new Date(u.created_at * 1000).toLocaleDateString(undefined, { month: "short", year: "numeric" })}</div>
        </div>
        {isMe && <a href="#/settings" className="btn btn-ghost ml-auto">Settings</a>}
      </div>

      <div className="mt-8 grid gap-3 sm:grid-cols-4">
        {[["Rating", u.rating, true], ["Ladder rank", u.rank ? `#${u.rank}` : "–"], ["Duels", u.duels ? `${u.wins}W · ${u.duels - u.wins}L` : "0"], ["Solved", total]].map(([l, v, a], i) => (
          <div key={l as string} style={stagger(i + 1, 70)} className={cx("slide-up card px-4 py-3", a && "glow")}><div className="label">{l}</div><div className={cx("mt-1 font-mono text-xl", a ? "text-violet-300" : "text-white")}>{v as any}</div></div>
        ))}
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_340px]">
        <div className="space-y-8">
          <section style={stagger(5, 70)} className="slide-up">
            <h2 className="label mb-3">Rating</h2>
            <div className="card p-5"><RatingChart points={u.rating_history} /></div>
          </section>
          <section>
            <h2 className="label mb-3">Recent duels</h2>
            <div className="card divide-y divide-white/5">
              {u.recent_duels.map((d: any, i: number) => (
                <div key={d.id} style={stagger(i + 7, 45)} className="slide-up flex items-center gap-4 px-5 py-3 text-sm">
                  <span className={cx("w-12 text-xs font-medium", d.result === "won" ? "text-emerald-300" : d.result === "lost" ? "text-rose-300" : "text-zinc-400")}>{d.result}</span>
                  <span className="flex-1 truncate text-zinc-200">vs {d.opponent} <span className="text-zinc-500">· {d.problem}</span></span>
                  <span className={cx("font-mono text-xs", d.delta >= 0 ? "text-emerald-300" : "text-rose-300")}>{d.delta >= 0 ? "+" : ""}{d.delta}</span>
                  <span className="w-16 text-right text-xs text-zinc-500">{ago(d.ended_at)}</span>
                </div>
              ))}
              {!u.recent_duels.length && <div className="px-5 py-8 text-center text-sm text-zinc-500">No rated duels yet.</div>}
            </div>
          </section>
        </div>
        <aside style={{ "--d": "250ms" } as any} className="slide-left space-y-8">
          <section>
            <h2 className="label mb-3">Problems solved</h2>
            <div className="card space-y-4 p-5">
              {Object.keys(u.solved).map((l) => (
                <div key={l}>
                  <div className="mb-1.5 flex justify-between text-sm"><span className={DIFF[l]}>{l}</span><span className="font-mono text-xs text-zinc-400">{u.solved[l]} / {u.totals[l]}</span></div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/5"><div className={cx("h-full rounded-full transition-[width] duration-1000 ease-out", { Easy: "bg-emerald-400", Medium: "bg-amber-400", Hard: "bg-rose-400" }[l])} style={{ width: `${(u.solved[l] / Math.max(1, u.totals[l])) * 100}%` }} /></div>
                </div>
              ))}
            </div>
          </section>
          {u.solved_list.length > 0 && (
            <section>
              <h2 className="label mb-3">Solved</h2>
              <div className="flex flex-wrap gap-1.5">
                {u.solved_list.map((p: any) => <a key={p.id} href={`#/problem/${p.id}`} className="chip hover:border-violet-400/40 hover:text-white">{p.title}</a>)}
              </div>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}

function RatingChart({ points }: { points: { t: number; rating: number }[] }) {
  if (points.length < 2) return <div className="py-8 text-center text-sm text-zinc-500">Play a few duels to see a rating graph.</div>;
  const W = 640, H = 160, P = 8;
  const rs = points.map((p) => p.rating);
  const lo = Math.min(...rs) - 20, hi = Math.max(...rs) + 20;
  const x = (i: number) => P + (i / (points.length - 1)) * (W - 2 * P);
  const y = (r: number) => H - P - ((r - lo) / (hi - lo)) * (H - 2 * P);
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.rating).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-40 w-full" preserveAspectRatio="none">
      <defs><linearGradient id="rg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#8b5cf6" stopOpacity=".35" /><stop offset="1" stopColor="#8b5cf6" stopOpacity="0" /></linearGradient></defs>
      <path d={`${path} L${x(points.length - 1)},${H} L${x(0)},${H} Z`} fill="url(#rg)" />
      <path d={path} fill="none" stroke="#a78bfa" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      <text x={W - P} y={y(rs[rs.length - 1]) - 6} textAnchor="end" className="fill-violet-200 font-mono text-[11px]">{rs[rs.length - 1]}</text>
    </svg>
  );
}

export function Settings() {
  const [f, setF] = useState({ old: "", new: "", again: "" });
  const [msg, setMsg] = useState<[boolean, string] | null>(null);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (f.new !== f.again) { setMsg([false, "The new passwords don't match."]); return; }
    try { await api("/me/password", { old: f.old, new: f.new }); setMsg([true, "Password changed."]); setF({ old: "", new: "", again: "" }); }
    catch (x: any) { setMsg([false, x.message]); }
  }
  return (
    <div className="mx-auto max-w-md px-6 py-12">
      <h1 className="text-2xl font-semibold text-white">Settings</h1>
      <form onSubmit={save} className="card mt-6 space-y-3 p-6">
        <div className="label">Change password</div>
        <input className="input" type="password" autoComplete="current-password" placeholder="Current password" value={f.old} onChange={(e) => setF({ ...f, old: e.target.value })} />
        <input className="input" type="password" autoComplete="new-password" placeholder="New password (8+ characters)" value={f.new} onChange={(e) => setF({ ...f, new: e.target.value })} />
        <input className="input" type="password" autoComplete="new-password" placeholder="New password again" value={f.again} onChange={(e) => setF({ ...f, again: e.target.value })} />
        {msg && <p className={cx("text-sm", msg[0] ? "text-emerald-300" : "text-rose-400")}>{msg[1]}</p>}
        <button className="btn btn-primary w-full">Save</button>
      </form>
    </div>
  );
}
