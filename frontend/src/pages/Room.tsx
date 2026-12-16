import { useEffect, useMemo, useRef, useState } from "react";
import { api, clock, cx, go, me } from "../api";
import { RoomSession } from "../room";
import CodeEditor from "../CodeEditor";
import { stagger } from "../motion";

const VERDICT: Record<string, [string, string]> = {
  AC: ["Accepted", "text-emerald-300 border-emerald-400/30 bg-emerald-400/10"],
  OK: ["Ran", "text-sky-300 border-sky-400/30 bg-sky-400/10"],
  WA: ["Wrong answer", "text-rose-300 border-rose-400/30 bg-rose-400/10"],
  TLE: ["Time limit", "text-amber-300 border-amber-400/30 bg-amber-400/10"],
  MLE: ["Memory limit", "text-amber-300 border-amber-400/30 bg-amber-400/10"],
  RE: ["Runtime error", "text-rose-300 border-rose-400/30 bg-rose-400/10"],
  CE: ["Compile error", "text-rose-300 border-rose-400/30 bg-rose-400/10"],
  OLE: ["Output limit", "text-amber-300 border-amber-400/30 bg-amber-400/10"],
};
const LANGS: [string, string][] = [["python", "Python"], ["cpp", "C++"], ["c", "C"]];

export function md(s: string) {
  return s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]!))
    .replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

export default function Room({ id }: { id: string }) {
  const [s, setS] = useState<RoomSession | null>(null);
  const [, force] = useState(0);
  const [err, setErr] = useState("");
  const [toast, setToast] = useState<string | null>(null);
  const [running, setRunning] = useState<Record<string, string>>({});
  const [lastRun, setLastRun] = useState<Record<string, any>>({});
  const [active, setActive] = useState<string>("");
  const [now, setNow] = useState(Date.now() / 1000);
  const offset = useRef(0);

  useEffect(() => {
    const ses = new RoomSession(id);
    const off = ses.on((e) => {
      force((x) => x + 1);
      if (!e) return;
      if (e.type === "hint") flash(`Hint ${e.level} revealed`);
      if (e.type === "joined") flash(`${e.user} joined`);
      if (e.type === "running") setRunning((r) => ({ ...r, [e.doc]: e.user }));
      if (e.type === "run") {
        setRunning((r) => { const n = { ...r }; delete n[e.run.doc_id]; return n; });
        setLastRun((l) => ({ ...l, [e.run.doc_id]: e.run }));
      }
      if (e.type === "progress") ses.load();
    });
    ses.load().then((d) => {
      offset.current = d.now - Date.now() / 1000;
      const mine = d.docs?.find((x: any) => x.owner_id === me()?.id) || d.docs?.[0];
      if (mine) setActive(mine.id);
      const runs: Record<string, any> = {};
      for (const r of d.runs || []) if (r.result) runs[r.doc_id] = r;
      setLastRun(runs);
      ses.connect();
      setS(ses);
    }).catch((e) => setErr(e.message));
    const t = setInterval(() => setNow(Date.now() / 1000 + offset.current), 1000);
    return () => { off(); ses.close(); clearInterval(t); };
  }, [id]);

  function flash(t: string) { setToast(t); setTimeout(() => setToast(null), 2600); }
  if (err) return <div className="p-10 text-rose-400">{err}</div>;
  if (!s) return <div className="p-10 text-zinc-500">Connecting…</div>;
  const d = s.data;
  if (!d.role) return <JoinScreen s={s} />;

  const myId = me()?.id;
  const role = d.role;
  const ended = d.status === "ended";
  const left = d.started_at ? d.started_at + d.duration_s - now : d.duration_s;
  const editors = [...s.editors.values()];
  const mine = editors.filter((e) => e.owner_id === myId || e.owner_id == null);
  const activeEd = s.editors.get(active) || mine[0] || editors[0];
  const problem = d.problems.find((p: any) => p.id === activeEd?.problem_id) || d.problems[0];
  const staff = role === "interviewer" || role === "host";
  const invite = `${location.origin}/#/room/${d.id}`;

  async function run(kind: "run" | "submit", input?: string) {
    if (!activeEd) return;
    setRunning((r) => ({ ...r, [activeEd.id]: me()?.name }));
    await s!.settle(activeEd.id);
    try {
      const r = await api(`/rooms/${d.id}/run`, { doc: activeEd.id, kind, input });
      setLastRun((l) => ({ ...l, [activeEd.id]: r }));
    } catch (e: any) { flash(e.message); }
    setRunning((r) => { const n = { ...r }; delete n[activeEd.id]; return n; });
  }

  return (
    <div className="flex h-screen flex-col">
      <div className="fixed inset-0 z-[60] flex flex-col items-center justify-center gap-3 bg-[#0a0a0a] p-8 text-center lg:hidden">
        <div className="font-mono text-violet-300">&lt;/&gt;</div>
        <div className="text-lg text-white">Open this on a laptop</div>
        <p className="max-w-xs text-sm text-zinc-400">The editor, problem and console need a wider screen. Your session is saved, so open the same link on a computer.</p>
        <a href="#/" className="btn btn-ghost mt-2">Back</a>
      </div>
      <TopBar s={s} left={left} invite={invite} flash={flash} />
      {ended && <div className="slide-up"><EndBanner d={d} myId={myId} /></div>}
      {d.mode === "contest" && role === "host" ? <HostContest s={s} /> :
       d.mode === "duel" && role === "spectator" ? <Spectate s={s} lastRun={lastRun} running={running} /> : (
        <div className="grid min-h-0 flex-1 grid-cols-[360px_1fr_340px]">
          <div className="slide-right fill min-h-0 overflow-hidden"><ProblemPanel s={s} problem={problem} /></div>
          <div className="flex min-h-0 min-w-0 flex-col border-x border-white/5">
            {d.mode === "contest" && (
              <div className="flex gap-1 border-b border-white/5 px-3 pt-2">
                {mine.map((e) => {
                  const p = d.problems.find((x: any) => x.id === e.problem_id);
                  const st = d.standings?.find((r: any) => r.user_id === myId)?.problems[e.problem_id];
                  return <button key={e.id} onClick={() => setActive(e.id)} className={cx("rounded-t-lg px-3 py-2 text-sm",
                    e.id === activeEd?.id ? "bg-white/[0.05] text-white" : "text-zinc-500 hover:text-zinc-300")}>
                    {st?.solved && <span className="mr-1 text-emerald-400">✓</span>}{p?.title}</button>;
                })}
              </div>
            )}
            {activeEd && <EditorBar s={s} ed={activeEd} running={!!running[activeEd.id]} onRun={run} />}
            <div className="min-h-0 flex-1">{activeEd && <CodeEditor key={activeEd.id} s={s} docId={activeEd.id} />}</div>
            {activeEd && <Console run={lastRun[activeEd.id]} busy={running[activeEd.id]} onRun={run} editable={activeEd.editable} />}
          </div>
          <div style={{ "--d": "80ms" } as any} className="slide-left fill min-h-0 overflow-hidden"><SidePanel s={s} staff={staff} flash={flash} now={now} /></div>
        </div>
      )}
      {toast && <div key={toast} className="toast-in fixed bottom-6 left-1/2 z-50 rounded-full border border-white/10 bg-zinc-900/90 px-4 py-2 text-sm text-zinc-200 shadow-xl backdrop-blur">{toast}</div>}
    </div>
  );
}

function JoinScreen({ s }: { s: RoomSession }) {
  const d = s.data;
  const [err, setErr] = useState("");
  const host = d.members.find((m: any) => m.id === d.host_id);
  const label = { solo: "This is someone's private practice session", interview: "You've been invited to a coding interview", practice: "Join a mock interview", duel: d.status === "waiting" ? "You've been challenged to a duel" : "Watch this duel", contest: "Join this contest" }[d.mode as string];
  return (
    <div className="flex min-h-screen items-center justify-center bg-grid p-6">
      <div className="card glow pop-in w-full max-w-md p-8 text-center">
        <div className="label">{d.mode}</div>
        <h1 className="mt-2 text-2xl font-semibold text-white">{label}</h1>
        <p className="mt-2 text-sm text-zinc-400">{d.title} · hosted by {host?.name} · {Math.round(d.duration_s / 60)} min</p>
        <p className="mt-1 text-sm text-zinc-500">{d.problems.map((p: any) => p.title).join(" · ")}</p>
        {err && <p className="mt-4 text-sm text-rose-400">{err}</p>}
        <button className="btn btn-primary mt-6 w-full" onClick={async () => {
          try { await api(`/rooms/${d.id}/join`, {}); location.reload(); } catch (e: any) { setErr(e.message); }
        }}>{d.mode === "duel" && d.status !== "waiting" ? "Watch" : "Join"}</button>
      </div>
    </div>
  );
}

function TopBar({ s, left, invite, flash }: { s: RoomSession; left: number; invite: string; flash: (t: string) => void }) {
  const d = s.data;
  const myId = me()?.id;
  const label = { solo: "Practice", interview: "Interview", practice: "Mock interview", duel: "Duel", contest: "Contest" }[d.mode as string];
  const waiting = d.status === "waiting";
  return (
    <div className="flex h-14 shrink-0 items-center gap-4 border-b border-white/5 px-4">
      <a href="#/" className="text-zinc-500 hover:text-white">←</a>
      <span className="chip">{label}</span>
      <span className="truncate text-sm font-medium text-white">{d.title}</span>
      <span className={cx("flex items-center gap-1.5 text-xs", s.live ? "text-emerald-300" : "text-zinc-500")}>
        <span className={cx("h-1.5 w-1.5 rounded-full", s.live ? "bg-emerald-400" : "bg-zinc-600")} />{s.live ? "live" : "connecting"}</span>
      <div className="ml-auto flex items-center gap-3">
        <div className="flex -space-x-2">
          {d.members.map((m: any) => (
            <span key={m.id} title={`${m.name} · ${m.role}`} className={cx("flex h-7 w-7 items-center justify-center rounded-full border-2 border-[#0a0a0a] text-[11px] font-semibold",
              s.peers.some((p) => p.user_id === m.id) || m.id === myId ? "bg-violet-500/80 text-white" : "bg-zinc-800 text-zinc-400")}>{m.name[0]}</span>
          ))}
        </div>
        {waiting && d.mode !== "contest" ? (
          <button className="btn btn-primary !py-1.5" onClick={() => { navigator.clipboard?.writeText(invite); flash("Invite link copied"); }}>
            Copy invite link</button>
        ) : d.status === "live" && d.mode === "solo" ? (
          <span className="text-xs text-zinc-500">untimed</span>
        ) : d.status === "live" ? (
          <span className={cx("font-mono text-sm tabular-nums", left < 300 ? "text-rose-300" : "text-zinc-300")}>{clock(left)}</span>
        ) : null}
        {d.mode === "contest" && d.role === "host" && waiting && (
          <><button className="btn btn-ghost !py-1.5" onClick={() => { navigator.clipboard?.writeText(invite); flash("Invite link copied"); }}>Copy link</button>
          <button className="btn btn-primary !py-1.5" onClick={() => api(`/rooms/${d.id}/end`, { start: true }).then(() => s.load())}>Start contest</button></>
        )}
        {d.status !== "ended" && ["interviewer", "host", "peer", "solver"].includes(d.role) && !(d.mode === "contest" && waiting) && (
          <button className="btn btn-ghost !py-1.5" onClick={() => confirm(d.mode === "solo" ? "Finish this practice session? You can watch its replay afterwards." : "End the session for everyone?") && api(`/rooms/${d.id}/end`, {}).then(() => s.load())}>{d.mode === "solo" ? "Finish" : "End"}</button>
        )}
        {d.status === "live" && d.mode === "duel" && d.role === "player" && (
          <button className="btn btn-ghost !py-1.5" onClick={() => confirm("Forfeit this duel?") && api(`/rooms/${d.id}/end`, { forfeit: true })}>Forfeit</button>
        )}
        {d.status === "ended" && d.mode !== "contest" && <a href={`#/replay/${d.id}`} className="btn btn-primary !py-1.5">Watch replay</a>}
      </div>
    </div>
  );
}

function EndBanner({ d, myId }: { d: any; myId: number }) {
  const r = d.result || {};
  let text = "This session has ended.";
  if (d.mode === "duel") {
    const ch = r.ratings?.[String(myId)];
    const delta = ch ? ch[1] - ch[0] : 0;
    text = r.winner == null ? "Draw." : r.winner === myId ? "You won." : `${d.members.find((m: any) => m.id === r.winner)?.name} won.`;
    if (r.reason === "forfeit") text += " (forfeit)";
    if (ch) text += ` Rating ${ch[0]} → ${ch[1]} (${delta >= 0 ? "+" : ""}${delta})`;
  }
  return <div className="border-b border-violet-400/20 bg-violet-500/10 px-4 py-2 text-center text-sm text-violet-200">{text}</div>;
}

function ProblemPanel({ s, problem }: { s: RoomSession; problem: any }) {
  return (
    <div className="min-h-0 overflow-y-auto scroll-thin p-6">
      <div className="flex items-center gap-2"><h2 className="text-xl font-semibold tracking-tight text-white">{problem.title}</h2>
        <span className={cx("text-xs", { Easy: "text-emerald-300", Medium: "text-amber-300", Hard: "text-rose-300" }[problem.difficulty as string])}>{problem.difficulty}</span></div>
      <p className="prose-p mt-4 text-[14px] leading-relaxed text-zinc-300" dangerouslySetInnerHTML={{ __html: md(problem.statement) }} />
      <div className="mt-5 space-y-3 text-[13px]">
        <div><div className="label mb-1">Input</div><p className="prose-p text-zinc-400" dangerouslySetInnerHTML={{ __html: md(problem.input) }} /></div>
        <div><div className="label mb-1">Output</div><p className="prose-p text-zinc-400" dangerouslySetInnerHTML={{ __html: md(problem.output) }} /></div>
        <div><div className="label mb-1">Constraints</div><p className="text-zinc-400">{problem.constraints}</p></div>
      </div>
      {problem.samples.map((x: any, i: number) => (
        <div key={i} className="mt-4 grid grid-cols-2 gap-2">
          <div><div className="label mb-1">Sample {i + 1} input</div><pre className="rounded-lg border border-white/5 bg-black/40 p-2.5 font-mono text-xs text-zinc-300">{x.input}</pre></div>
          <div><div className="label mb-1">Output</div><pre className="rounded-lg border border-white/5 bg-black/40 p-2.5 font-mono text-xs text-zinc-300">{x.output}</pre></div>
        </div>
      ))}
      {problem.hints?.length > 0 && (
        <div className="mt-6 space-y-2">
          <div className="label">Hints</div>
          {problem.hints.map((h: string, i: number) => (
            <div key={i} className={cx("rounded-lg border px-3 py-2 text-[13px]", i < problem.revealed ? "border-violet-400/25 bg-violet-500/[0.06] text-zinc-200" : "border-white/5 text-zinc-500")}>
              <span className="mr-2 font-mono text-xs text-violet-300">{i + 1}</span>{h}
              {i >= problem.revealed && s.data.role !== "solver" && <span className="ml-2 text-[11px] text-zinc-600">(not shown to the candidate)</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function EditorBar({ s, ed, running, onRun }: { s: RoomSession; ed: any; running: boolean; onRun: (k: "run" | "submit") => void }) {
  const others = s.peers.filter((p) => p.doc === ed.id);
  return (
    <div className="flex h-11 shrink-0 items-center gap-2 border-b border-white/5 px-3">
      <div className="flex rounded-lg border border-white/10 bg-white/[0.02] p-0.5 text-xs">
        {LANGS.map(([k, n]) => (
          <button key={k} disabled={!ed.editable} onClick={() => api(`/docs/${ed.id}/lang`, { lang: k })}
            className={cx("rounded-md px-2.5 py-1", ed.lang === k ? "bg-white/10 text-white" : "text-zinc-500 hover:text-zinc-300")}>{n}</button>
        ))}
      </div>
      {others.map((p) => <span key={p.site} className="flex items-center gap-1 text-xs text-zinc-400"><span className="h-2 w-2 rounded-full" style={{ background: p.color }} />{p.name}</span>)}
      {!ed.editable && <span className="chip text-zinc-400">read-only</span>}
      <div className="ml-auto flex gap-2">
        <button disabled={!ed.editable || running} onClick={() => onRun("run")} className="btn btn-ghost !py-1.5">▷ Run</button>
        <button disabled={!ed.editable || running} onClick={() => onRun("submit")} className="btn btn-success !py-1.5">Submit</button>
      </div>
    </div>
  );
}

function Console({ run, busy, onRun, editable }: { run: any; busy?: string; onRun: (k: "run" | "submit", input?: string) => void; editable: boolean }) {
  const [tab, setTab] = useState<"result" | "custom">("result");
  const [pick, setPick] = useState(0);
  const [input, setInput] = useState("");
  const res = run?.result;
  const cases = res?.cases || [];
  const c = cases[Math.min(pick, cases.length - 1)];
  return (
    <div className="h-64 shrink-0 border-t border-white/5 bg-[#0c0c0e]">
      <div className="flex items-center gap-4 border-b border-white/5 px-4 text-xs">
        {(["result", "custom"] as const).map((t) => <button key={t} onClick={() => setTab(t)} className={cx("border-b py-2.5", tab === t ? "border-violet-400 text-white" : "border-transparent text-zinc-500")}>{t === "result" ? "Result" : "Custom input"}</button>)}
        {busy && <span className="ml-auto flex items-center gap-2 text-zinc-400"><span className="h-3 w-3 animate-spin rounded-full border border-zinc-600 border-t-violet-400" />{busy} is running the code…</span>}
      </div>
      <div className="h-[calc(100%-37px)] overflow-y-auto scroll-thin p-4">
        {tab === "custom" ? (
          <div className="flex h-full gap-3">
            <textarea className="input h-full flex-1 resize-none font-mono text-xs" placeholder="Paste any input here…" value={input} onChange={(e) => setInput(e.target.value)} />
            <button disabled={!editable || !!busy} className="btn btn-ghost self-start" onClick={() => { onRun("run", input); setTab("result"); }}>Run with this input</button>
          </div>
        ) : !res ? <div className="text-sm text-zinc-600">Run your code to see results here.</div> : (
          <div key={run?.id} className="slide-up">
            <div className="flex items-center gap-3">
              <span className={cx("rounded-md border px-2 py-0.5 text-sm font-medium", VERDICT[res.verdict]?.[1])}>{VERDICT[res.verdict]?.[0] || res.verdict}</span>
              {res.total > 0 && res.verdict !== "CE" && <span className="text-sm text-zinc-400">{res.passed}/{res.cases.filter((x: any) => x.expected !== "" || x.hidden).length || res.total} tests passed</span>}
              <span className="text-xs text-zinc-600">{run.kind === "submit" ? "full test set" : "samples"} · {res.cpu_ms} ms max</span>
            </div>
            {res.verdict === "CE" ? <pre className="mt-3 whitespace-pre-wrap font-mono text-xs text-rose-300">{res.compile_log}</pre> : (
              <>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {cases.map((x: any, i: number) => (
                    <button key={i} onClick={() => setPick(i)} title={x.hidden ? "hidden test" : ""}
                      className={cx("h-6 min-w-6 rounded-md px-1.5 font-mono text-[11px] transition", i === pick && "ring-1 ring-white/40",
                        x.verdict === "AC" ? "bg-emerald-400/15 text-emerald-300" : x.verdict === "OK" ? "bg-sky-400/15 text-sky-300" : "bg-rose-400/15 text-rose-300")}>
                      {x.hidden ? "•" : i + 1}</button>
                  ))}
                </div>
                {c && (c.hidden ? <p className="mt-3 text-xs text-zinc-500">Hidden test {c.index + 1}: {VERDICT[c.verdict]?.[0] || c.verdict} in {c.cpu_ms} ms{c.stderr ? "" : "."}</p> : (
                  <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                    {[["Input", c.input], ["Expected", c.expected], ["Your output", c.output || c.stderr]].map(([l, v]) => (
                      <div key={l}><div className="label mb-1">{l}</div><pre className="max-h-28 overflow-auto rounded-lg border border-white/5 bg-black/40 p-2 font-mono text-zinc-300 scroll-thin">{v || "—"}</pre></div>
                    ))}
                  </div>
                ))}
                {c?.stderr && <pre className="mt-2 max-h-24 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-rose-300/80">{c.stderr}</pre>}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function SidePanel({ s, staff, flash, now }: { s: RoomSession; staff: boolean; flash: (t: string) => void; now: number }) {
  const d = s.data;
  const myId = me()?.id;
  if (d.mode === "duel") return <DuelPanel s={s} now={now} />;
  if (d.mode === "contest") return <div className="overflow-y-auto scroll-thin p-5"><Leaderboard d={d} myId={myId} /></div>;
  if (d.mode === "solo") return <SoloPanel s={s} flash={flash} />;
  const canGuide = d.role === "interviewer" || d.mode === "practice";
  return (
    <div className="min-h-0 space-y-6 overflow-y-auto scroll-thin p-5">
      <LiveStats d={d} />
      {canGuide && <HintControl s={s} flash={flash} />}
      {canGuide && <Notes s={s} />}
      {canGuide && <Scorecard s={s} flash={flash} />}
      {!canGuide && <div className="card p-4 text-sm leading-relaxed text-zinc-400">Think out loud, ask clarifying questions, and test your code with the samples before submitting. Your interviewer can reveal hints if you get stuck.</div>}
    </div>
  );
}

function LiveStats({ d }: { d: any }) {
  const runs = d.runs || [];
  const subs = runs.filter((r: any) => r.kind === "submit");
  const best = Math.max(0, ...subs.map((r: any) => r.passed || 0));
  const total = subs[0]?.total || 14;
  return (
    <div>
      <div className="label mb-2">Session</div>
      <div className="grid grid-cols-3 gap-2">
        {[["Runs", runs.filter((r: any) => r.kind === "run").length], ["Submits", subs.length], ["Best", `${best}/${total}`]].map(([l, v]) => (
          <div key={l as string} className="card px-3 py-2"><div className="text-[10px] uppercase tracking-wider text-zinc-500">{l}</div><div className="font-mono text-sm text-white">{v}</div></div>
        ))}
      </div>
    </div>
  );
}

function SoloPanel({ s, flash }: { s: RoomSession; flash: (t: string) => void }) {
  const d = s.data;
  const solved = (d.runs || []).some((r: any) => r.kind === "submit" && r.verdict === "AC");
  return (
    <div className="min-h-0 space-y-6 overflow-y-auto scroll-thin p-5">
      {solved && (
        <div className="card glow border-emerald-400/30 p-4">
          <div className="font-medium text-emerald-300">Solved ✓</div>
          <p className="mt-1 text-sm text-zinc-400">Every hidden test passed.</p>
          <div className="mt-3 flex gap-2"><a href="#/problems" className="btn btn-primary !py-1.5">Next problem</a>
            <button className="btn btn-ghost !py-1.5" onClick={() => api(`/rooms/${d.id}/end`, {}).then(() => s.load())}>Finish & replay</button></div>
        </div>
      )}
      <LiveStats d={d} />
      {d.status !== "ended" && <HintControl s={s} flash={flash} self />}
      <div className="card p-4 text-sm leading-relaxed text-zinc-400">Run checks your code on the two samples (and your own input). Submit runs all 14 tests, 12 of them hidden. Take your time: practice is untimed, and you can come back to this session later.</div>
    </div>
  );
}

function HintControl({ s, flash, self }: { s: RoomSession; flash: (t: string) => void; self?: boolean }) {
  const p = s.data.problems[0];
  return (
    <div>
      <div className="label mb-2">{self ? "Hints" : "Hints shown to the candidate"}</div>
      <div className="flex items-center gap-2">
        {Array.from({ length: p.hint_count }, (_, i) => <div key={i} className={cx("h-1.5 flex-1 rounded-full", i < p.revealed ? "bg-violet-400" : "bg-white/10")} />)}
      </div>
      <button disabled={p.revealed >= p.hint_count} className="btn btn-ghost mt-3 w-full"
        onClick={() => api(`/rooms/${s.data.id}/hint`, {}).then(() => { s.load(); flash(self ? "Hint added under the problem" : "Hint revealed"); })}>
        {p.revealed >= p.hint_count ? "All hints revealed" : self ? `Show hint ${p.revealed + 1} of ${p.hint_count}` : `Reveal hint ${p.revealed + 1}`}</button>
    </div>
  );
}

function Notes({ s }: { s: RoomSession }) {
  const [text, setText] = useState("");
  const notes = s.data.notes || [];
  return (
    <div>
      <div className="label mb-2">Private notes <span className="normal-case tracking-normal text-zinc-600">· only you see these</span></div>
      <div className="max-h-40 space-y-1.5 overflow-y-auto scroll-thin">
        {notes.map((n: any) => <div key={n.id} className="text-[13px] text-zinc-300"><span className="mr-2 font-mono text-[11px] text-violet-300">{clock(n.at_s)}</span>{n.text}</div>)}
      </div>
      <form className="mt-2" onSubmit={(e) => { e.preventDefault(); if (!text.trim()) return; api(`/rooms/${s.data.id}/notes`, { text }).then(() => { setText(""); s.load(); }); }}>
        <input className="input" placeholder="e.g. considered edge cases first…" value={text} onChange={(e) => setText(e.target.value)} />
      </form>
    </div>
  );
}

const RUBRIC: [string, string][] = [["problem_solving", "Problem solving"], ["code_quality", "Code quality"], ["communication", "Communication"], ["testing", "Testing & edge cases"]];
function Scorecard({ s, flash }: { s: RoomSession; flash: (t: string) => void }) {
  const [sc, setSc] = useState<any>(s.data.scorecard || { problem_solving: 0, code_quality: 0, communication: 0, testing: 0, recommendation: "", summary: "" });
  return (
    <div>
      <div className="label mb-2">Scorecard</div>
      <div className="space-y-2">
        {RUBRIC.map(([k, l]) => (
          <div key={k} className="flex items-center justify-between text-[13px] text-zinc-300">{l}
            <div className="flex gap-1">{[1, 2, 3, 4].map((v) => <button key={v} onClick={() => setSc({ ...sc, [k]: v })}
              className={cx("h-6 w-6 rounded-md text-xs", sc[k] >= v ? "bg-violet-500 text-white" : "bg-white/5 text-zinc-500 hover:bg-white/10")}>{v}</button>)}</div>
          </div>
        ))}
      </div>
      <div className="mt-3 grid grid-cols-4 gap-1 text-[11px]">
        {[["strong_no", "Strong no"], ["no", "No"], ["yes", "Yes"], ["strong_yes", "Strong yes"]].map(([k, l]) => (
          <button key={k} onClick={() => setSc({ ...sc, recommendation: k })} className={cx("rounded-md border py-1.5",
            sc.recommendation === k ? (k.includes("yes") ? "border-emerald-400/50 bg-emerald-400/10 text-emerald-200" : "border-rose-400/50 bg-rose-400/10 text-rose-200") : "border-white/10 text-zinc-500")}>{l}</button>
        ))}
      </div>
      <textarea className="input mt-2 h-20 resize-none" placeholder="Summary" value={sc.summary} onChange={(e) => setSc({ ...sc, summary: e.target.value })} />
      <button className="btn btn-primary mt-2 w-full" onClick={() => api(`/rooms/${s.data.id}/scorecard`, sc).then(() => flash("Scorecard saved")).catch((e) => flash(e.message))}>Save scorecard</button>
    </div>
  );
}

function DuelPanel({ s, now }: { s: RoomSession; now: number }) {
  const d = s.data;
  const myId = me()?.id;
  const rows = d.standings || [];
  return (
    <div className="space-y-5 p-5">
      <div className="label">Race</div>
      {rows.map((r: any) => {
        const p = Object.values(r.problems)[0] as any;
        const pct = p ? (p.best / p.total) * 100 : 0;
        return (
          <div key={r.user_id} className={cx("card p-4", r.user_id === myId && "glow")}>
            <div className="flex items-center justify-between text-sm"><span className="text-white">{r.user_id === myId ? "You" : r.name}</span><span className="font-mono text-xs text-zinc-500">{r.rating}</span></div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/5"><div className={cx("h-full rounded-full transition-all duration-700", p?.solved ? "bg-emerald-400" : "bg-violet-400")} style={{ width: `${pct}%` }} /></div>
            <div className="mt-1.5 flex justify-between text-[11px] text-zinc-500"><span>{p?.best || 0}/{p?.total} tests</span><span>{p?.tries || 0} submissions</span></div>
          </div>
        );
      })}
      {d.status === "waiting" && <div className="card p-4 text-sm text-zinc-400">Waiting for your opponent. Send them the invite link. The clock starts when they join.</div>}
      <p className="text-xs leading-relaxed text-zinc-500">First to pass every test wins. If time runs out, whoever passed more tests wins. You can't see your opponent's code, only their progress.</p>
    </div>
  );
}

function Leaderboard({ d, myId }: { d: any; myId: number }) {
  const rows = d.standings || [];
  return (
    <div>
      <div className="label mb-3">Leaderboard</div>
      <div className="space-y-1">
        {rows.map((r: any) => (
          <div key={r.user_id} className={cx("flex items-center gap-3 rounded-lg px-3 py-2 text-sm", r.user_id === myId ? "bg-violet-500/10" : "bg-white/[0.02]")}>
            <span className="w-5 font-mono text-xs text-zinc-500">{r.rank}</span>
            <span className="flex-1 truncate text-zinc-200">{r.name}</span>
            <div className="flex gap-1">{d.problems.map((p: any) => {
              const x = r.problems[p.id];
              return <span key={p.id} title={p.title} className={cx("h-5 w-5 rounded text-center text-[10px] leading-5",
                x?.solved ? "bg-emerald-400/20 text-emerald-300" : x?.tries ? "bg-rose-400/15 text-rose-300" : "bg-white/5 text-zinc-600")}>
                {x?.solved ? `${x.minute}'` : x?.tries ? `-${x.tries}` : "·"}</span>;
            })}</div>
            <span className="w-14 text-right font-mono text-xs text-zinc-400">{r.solved} · {r.penalty}</span>
          </div>
        ))}
        {!rows.length && <div className="text-sm text-zinc-500">Nobody has joined yet.</div>}
      </div>
      <p className="mt-3 text-[11px] text-zinc-600">Ranked by problems solved, then penalty minutes (time of accept + 20 per wrong submission).</p>
    </div>
  );
}

function HostContest({ s }: { s: RoomSession }) {
  const d = s.data;
  const [sim, setSim] = useState<any>(null);
  return (
    <div className="mx-auto w-full max-w-5xl flex-1 overflow-y-auto scroll-thin px-8 py-8">
      <div className="grid gap-6 md:grid-cols-[1fr_300px]">
        <div className="card p-6"><Leaderboard d={d} myId={-1} /></div>
        <div className="space-y-4">
          <div className="card p-5"><div className="label mb-2">Problems</div>{d.problems.map((p: any, i: number) => <div key={p.id} className="py-1 text-sm text-zinc-300"><span className="mr-2 font-mono text-xs text-zinc-500">{String.fromCharCode(65 + i)}</span>{p.title}</div>)}</div>
          <div className="card p-5">
            <div className="label mb-2">Integrity</div>
            <p className="text-[13px] text-zinc-400">Compares everyone's latest submission per problem. Renaming variables or adding comments doesn't hide copying.</p>
            <button className="btn btn-ghost mt-3 w-full" onClick={() => api(`/rooms/${d.id}/similarity`).then(setSim)}>Run similarity check</button>
          </div>
        </div>
      </div>
      {sim && <SimilarityReport sim={sim} problems={d.problems} />}
    </div>
  );
}

function SimilarityReport({ sim, problems }: { sim: any; problems: any[] }) {
  const [open, setOpen] = useState<any>(null);
  return (
    <div className="mt-6 space-y-4 fade-in">
      {problems.map((p) => {
        const r = sim[p.id];
        return (
          <div key={p.id} className="card p-5">
            <div className="flex justify-between"><span className="font-medium text-white">{p.title}</span><span className="text-xs text-zinc-500">{r.submissions} submissions compared</span></div>
            {r.pairs.length === 0 ? <p className="mt-2 text-sm text-emerald-300/80">No suspicious pairs.</p> : r.pairs.map((x: any, i: number) => (
              <button key={i} onClick={() => setOpen(x)} className="mt-2 flex w-full items-center gap-3 rounded-lg bg-rose-500/[0.06] px-3 py-2 text-left text-sm">
                <span className="text-zinc-200">{x.user_a} ↔ {x.user_b}</span>
                <div className="h-1.5 flex-1 rounded-full bg-white/5"><div className="h-full rounded-full bg-rose-400" style={{ width: `${x.score * 100}%` }} /></div>
                <span className="font-mono text-xs text-rose-300">{Math.round(x.score * 100)}%</span>
              </button>
            ))}
          </div>
        );
      })}
      {open && (
        <div className="backdrop-in fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6 backdrop-blur-sm" onClick={() => setOpen(null)}>
          <div className="card glow pop-in grid max-h-[85vh] w-full max-w-5xl grid-cols-2 gap-4 overflow-auto bg-[#111113] p-5" onClick={(e) => e.stopPropagation()}>
            {[["a", open.user_a, open.code_a, 0], ["b", open.user_b, open.code_b, 2]].map(([k, name, code, off]: any) => (
              <div key={k}><div className="label mb-2">{name}</div>
                <pre className="font-mono text-[12px] leading-5">{code.split("\n").map((line: string, i: number) => {
                  const hit = open.ranges.some((r: number[]) => i + 1 >= r[off] && i + 1 <= r[off + 1]);
                  return <div key={i} className={hit ? "bg-rose-500/15 text-rose-100" : "text-zinc-400"}>{line || " "}</div>;
                })}</pre></div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Spectate({ s, lastRun, running }: { s: RoomSession; lastRun: any; running: any }) {
  const d = s.data;
  const eds = [...s.editors.values()];
  const name = (uid: number) => d.members.find((m: any) => m.id === uid)?.name;
  return (
    <div className="grid min-h-0 flex-1 grid-cols-2">
      {eds.map((e) => {
        const st = d.standings?.find((r: any) => r.user_id === e.owner_id);
        const p = st && (Object.values(st.problems)[0] as any);
        return (
          <div key={e.id} className="flex min-h-0 flex-col border-r border-white/5">
            <div className="flex h-12 shrink-0 items-center gap-3 border-b border-white/5 px-4">
              <span className="font-medium text-white">{name(e.owner_id!)}</span><span className="chip">{e.lang}</span>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/5"><div className={cx("h-full transition-all duration-700", p?.solved ? "bg-emerald-400" : "bg-violet-400")} style={{ width: `${p ? (p.best / p.total) * 100 : 0}%` }} /></div>
              <span className="font-mono text-xs text-zinc-400">{p?.best || 0}/{p?.total || "–"}</span>
              {running[e.id] && <span className="h-3 w-3 animate-spin rounded-full border border-zinc-600 border-t-violet-400" />}
            </div>
            <div className="min-h-0 flex-1"><CodeEditor s={s} docId={e.id} readOnly /></div>
          </div>
        );
      })}
    </div>
  );
}
