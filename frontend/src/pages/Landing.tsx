import { useEffect, useState } from "react";
import { api, auth, cx, go, setMe } from "../api";
import { DIFF } from "./Problems";
import { Reveal } from "../motion";

const CODE = [
  [["k", "def "], ["f", "pair_sum"], ["", "(a, t):"]],
  [["", "    seen, count = {}, "], ["n", "0"]],
  [["k", "    for "], ["", "x "], ["k", "in "], ["", "a:"]],
  [["", "        count += seen.get(t - x, "], ["n", "0"], ["", ")"]],
  [["", "        seen[x] = seen.get(x, "], ["n", "0"], ["", ") + "], ["n", "1"]],
  [["k", "    return "], ["", "count"]],
];

export default function Landing() {
  const [stats, setStats] = useState<any>(null);
  const [probs, setProbs] = useState<any[]>([]);
  useEffect(() => {
    api("/stats").then(setStats).catch(() => {});
    api("/problems").then((r) => setProbs(r.problems)).catch(() => {});
  }, []);
  const pick = ["valid-brackets", "subarray-sum-k", "rotting-oranges", "lru-cache", "largest-rectangle", "course-order"]
    .map((id) => probs.find((p) => p.id === id)).filter(Boolean);
  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute left-1/2 top-0 h-[560px] w-[900px] -translate-x-1/2 rounded-full bg-violet-600/15 blur-[140px]" />
      <section className="relative mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-16 sm:px-8 lg:grid-cols-[1.05fr_1fr] lg:pt-24">
        <div>
          <span className="chip slide-up text-violet-200"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />{stats ? `${stats.live_now} live sessions right now` : "Live coding, together"}</span>
          <h1 style={{ "--d": "90ms" } as any} className="slide-up mt-6 text-5xl font-semibold leading-[1.04] tracking-tight text-white sm:text-6xl">Code together.<br /><span className="text-zinc-500">Interview, practise, compete.</span></h1>
          <p style={{ "--d": "200ms" } as any} className="slide-up mt-6 max-w-lg text-[17px] leading-relaxed text-zinc-400">A shared editor where two people type at once, code that runs in a secure sandbox, and a replay of every keystroke. Use it for interviews, mock practice with friends, or rated 1v1 duels.</p>
          <div style={{ "--d": "300ms" } as any} className="slide-up mt-8 flex flex-wrap gap-3">
            <a href="#/signup" className="btn btn-primary !px-5 !py-2.5">Start free</a>
            <a href="#/problems" className="btn btn-ghost !px-5 !py-2.5">Browse {stats?.problems || 41} problems</a>
          </div>
        </div>
        <div style={{ "--d": "250ms" } as any} className="slide-left"><EditorMock /></div>
      </section>

      {probs.length > 0 && (
        <div className="marquee relative -mt-6 mb-16 overflow-hidden py-2">
          <div className="marquee-track gap-3">
            {[...probs, ...probs].map((p: any, i: number) => (
              <a key={i} href={`#/problem/${p.id}`} className="chip shrink-0 !px-3 !py-1.5 !text-[13px] text-zinc-400 transition hover:border-violet-400/40 hover:text-white">
                <span className={cx("h-1.5 w-1.5 rounded-full", { Easy: "bg-emerald-400", Medium: "bg-amber-400", Hard: "bg-rose-400" }[p.difficulty as string])} />{p.title}</a>
            ))}
          </div>
        </div>
      )}

      <section className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <div className="grid gap-4 md:grid-cols-3">
          {[
            ["Interview", "Run a real coding interview. Private notes, hints you reveal one at a time, a scorecard, and a replay that shows thinking pauses and pastes.", "◎"],
            ["Practice", "Solve alone at your own pace, or pair up with a friend for a mock interview and rate each other afterwards.", "⇄"],
            ["Compete", "Quick-match a 1v1 duel near your rating, or host a contest for your class or club with a live leaderboard.", "⚔"],
          ].map(([t, s, i], k) => (
            <Reveal key={t} delay={k * 110} className="card card-hover p-6"><div className="text-2xl text-violet-300">{i}</div><div className="mt-5 text-lg font-medium text-white">{t}</div><p className="mt-2 text-sm leading-relaxed text-zinc-400">{s}</p></Reveal>
          ))}
        </div>
      </section>

      <section className="relative mx-auto mt-20 max-w-6xl px-5 sm:px-8">
        <Reveal className="grid gap-px overflow-hidden rounded-2xl border border-white/[0.07] bg-white/[0.07] sm:grid-cols-4">
          {[["Problems", stats?.problems], ["Coders", stats?.users], ["Duels played", stats?.duels], ["Submissions judged", stats?.submissions]].map(([l, v]) => (
            <div key={l} className="bg-[#0c0c0e] px-6 py-6"><div className="font-mono text-3xl text-white">{v ?? "–"}</div><div className="mt-1 text-sm text-zinc-500">{l}</div></div>
          ))}
        </Reveal>
      </section>

      <section className="relative mx-auto mt-20 max-w-6xl px-5 sm:px-8">
        <Reveal className="flex items-end justify-between"><h2 className="text-2xl font-semibold tracking-tight text-white">Start with a problem</h2><a href="#/problems" className="text-sm text-violet-300 hover:text-violet-200">See all →</a></Reveal>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {pick.map((p: any, k: number) => (
            <Reveal key={p.id} delay={(k % 3) * 90 + Math.floor(k / 3) * 60}>
              <a href={`#/problem/${p.id}`} className="card card-hover block p-5">
                <div className="flex items-center justify-between"><span className="text-white">{p.title}</span><span className={cx("text-xs", DIFF[p.difficulty])}>{p.difficulty}</span></div>
                <div className="mt-2 text-xs text-zinc-500">{p.tags.join(" · ")} · ~{p.minutes} min</div>
              </a>
            </Reveal>
          ))}
        </div>
      </section>

      <section className="relative mx-auto mt-20 max-w-6xl px-5 sm:px-8">
        <div className="grid gap-8 md:grid-cols-3">
          {[["Real sandbox", "Code runs in isolated Linux namespaces with no network, as an unprivileged user, under strict CPU, memory and output limits."],
            ["Fair tests", "Every problem has 12 hidden tests, and every reference solution is checked against a brute force before it goes live."],
            ["Honest contests", "A copy checker compares code structure, so renaming variables or adding comments doesn't hide copying."]].map(([t, s], k) => (
            <Reveal key={t} delay={k * 110}><div className="text-white">{t}</div><p className="mt-2 text-sm leading-relaxed text-zinc-500">{s}</p></Reveal>
          ))}
        </div>
      </section>

      <footer className="mx-auto mt-24 flex max-w-6xl flex-wrap items-center justify-between gap-4 border-t border-white/5 px-5 py-8 text-sm text-zinc-500 sm:px-8">
        <span className="font-mono"><span className="text-violet-400">&lt;/&gt;</span> CodePair</span>
        <span>Built by Priyanshi Misra · <a className="hover:text-white" href="https://github.com/ps-devworks/codepair" target="_blank" rel="noreferrer">GitHub</a></span>
      </footer>
    </div>
  );
}

function EditorMock() {
  const [n, setN] = useState(0);
  useEffect(() => { const t = setInterval(() => setN((x) => (x + 1) % 140), 90); return () => clearInterval(t); }, []);
  const flat = CODE.map((l) => l.map(([, t]) => t).join(""));
  let left = n;
  return (
    <div className="card glow relative overflow-hidden bg-[#0d0d10]/90 fade-in">
      <div className="flex items-center gap-2 border-b border-white/5 px-4 py-2.5">
        <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" /><span className="h-2.5 w-2.5 rounded-full bg-zinc-700" /><span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
        <span className="ml-3 text-xs text-zinc-500">Pair Sum · interview</span>
        <span className="ml-auto flex items-center gap-1.5 text-xs text-emerald-300"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />2 online</span>
      </div>
      <pre className="min-h-[220px] p-5 font-mono text-[13px] leading-[22px] text-zinc-200">
        {CODE.map((line, li) => {
          const len = flat[li].length;
          const show = Math.max(0, Math.min(len, left));
          left -= len;
          let used = 0;
          return (
            <div key={li} className="whitespace-pre">
              <span className="mr-4 inline-block w-4 text-right text-zinc-700">{li + 1}</span>
              {line.map(([k, t], i) => { const s = t.slice(0, Math.max(0, show - used)); used += t.length; return <span key={i} className={k ? `tk-${k}` : ""}>{s}</span>; })}
              {show > 0 && show < len && <span className="remote-caret" style={{ borderColor: "#38bdf8" }}><span className="remote-tag" style={{ background: "#38bdf8" }}>Arjun</span></span>}
            </div>
          );
        })}
      </pre>
      <div className="flex items-center gap-3 border-t border-white/5 px-4 py-2.5 text-xs">
        <span className={cx("chip", n > 120 ? "text-emerald-300" : "text-zinc-500")}>{n > 120 ? "Accepted · 14/14" : "Waiting for submit"}</span>
        <span className="ml-auto text-zinc-500">Priya is watching</span>
      </div>
    </div>
  );
}

export function AuthPage({ mode, onDone }: { mode: "login" | "signup"; onDone: () => void }) {
  const [f, setF] = useState({ username: "", password: "", name: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const r = await api(`/auth/${mode === "login" ? "login" : "register"}`, f);
      auth.token = r.token; setMe(r.user); onDone(); go("#/");
    } catch (x: any) { setErr(x.message); }
    setBusy(false);
  }
  return (
    <div className="relative flex min-h-[calc(100vh-56px)] items-center justify-center px-5">
      <div className="pointer-events-none absolute left-1/2 top-1/3 h-[420px] w-[420px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-violet-600/15 blur-[120px]" />
      <form onSubmit={submit} className="card glow pop-in relative w-full max-w-sm space-y-3 bg-[#0f0f11]/80 p-7">
        <h1 className="text-xl font-medium text-white">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
        <p className="!mt-1 text-sm text-zinc-500">{mode === "login" ? "Log in to continue." : "Free. Takes ten seconds."}</p>
        {mode === "signup" && <input className="input" placeholder="Your name" autoComplete="name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />}
        <input className="input" placeholder="Username" autoComplete="username" value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} />
        <input className="input" type="password" placeholder={mode === "signup" ? "Password (8+ characters)" : "Password"} autoComplete={mode === "login" ? "current-password" : "new-password"} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
        {err && <p className="text-sm text-rose-400">{err}</p>}
        <button disabled={busy} className="btn btn-primary w-full !py-2.5">{mode === "login" ? "Log in" : "Sign up"}</button>
        <p className="pt-1 text-center text-sm text-zinc-500">{mode === "login" ? "New here? " : "Have an account? "}
          <a className="text-violet-300 hover:text-violet-200" href={mode === "login" ? "#/signup" : "#/login"}>{mode === "login" ? "Sign up" : "Log in"}</a></p>
      </form>
    </div>
  );
}
