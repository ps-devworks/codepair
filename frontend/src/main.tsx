import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import { api, auth, cx, go, me, setMe } from "./api";
import Lobby from "./pages/Lobby";
import Room from "./pages/Room";
import Replay from "./pages/Replay";
import Landing, { AuthPage } from "./pages/Landing";
import Problems, { NotFound, ProblemPage } from "./pages/Problems";
import Profile, { Settings } from "./pages/Profile";
import { useSlidingBar } from "./motion";

function useHash() {
  const [h, setH] = useState(location.hash || "#/");
  useEffect(() => {
    const f = () => { setH(location.hash || "#/"); window.scrollTo(0, 0); };
    addEventListener("hashchange", f); return () => removeEventListener("hashchange", f);
  }, []);
  return h;
}

function App() {
  const [authed, setAuthed] = useState(!!auth.token);
  const hash = useHash();
  useEffect(() => { if (authed) api("/me").then(setMe).catch(() => {}); }, [authed, hash]);
  let m;
  if ((m = hash.match(/^#\/room\/([\w-]+)/))) return authed ? <Room key={m[1]} id={m[1]} /> : <Shell><AuthPage mode="login" onDone={() => { setAuthed(true); go(hash); }} /></Shell>;
  let page;
  if (hash === "#/login" || hash === "#/signup") page = authed ? <Lobby /> : <AuthPage mode={hash === "#/login" ? "login" : "signup"} onDone={() => setAuthed(true)} />;
  else if (hash === "#/problems") page = <Problems />;
  else if ((m = hash.match(/^#\/problem\/([\w-]+)/))) page = <ProblemPage key={m[1]} id={m[1]} />;
  else if ((m = hash.match(/^#\/u\/([\w-]+)/))) page = <Profile key={m[1]} username={m[1]} />;
  else if (hash === "#/settings") page = authed ? <Settings /> : <AuthPage mode="login" onDone={() => setAuthed(true)} />;
  else if ((m = hash.match(/^#\/replay\/([\w-]+)/))) page = authed ? <Replay id={m[1]} /> : <AuthPage mode="login" onDone={() => setAuthed(true)} />;
  else if (hash === "#/" || hash === "#" || hash === "") page = authed ? <Lobby /> : <Landing />;
  else page = <NotFound />;
  return <Shell><div key={hash.split("?")[0]} className="page-enter">{page}</div></Shell>;
}

function Shell({ children }: { children: any }) {
  return <div className="min-h-screen"><Nav />{children}</div>;
}

function Nav() {
  const u = me();
  const h = location.hash || "#/";
  const active = h === "#/" || h === "#" ? "play" : h.startsWith("#/problem") ? "problems" : "";
  const { ref, bar } = useSlidingBar(active);
  const link = (key: string, href: string, text: string, on: boolean) => (
    <a data-nav={key} href={href} className={cx("rounded-md px-2.5 py-1.5 text-sm transition-colors duration-300", on ? "text-white" : "text-zinc-400 hover:text-white")}>{text}</a>
  );
  return (
    <div className="sticky top-0 z-40 border-b border-white/5 bg-[#0a0a0a]/80 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-2 px-5 sm:px-8">
        <a href="#/" className="mr-4 flex items-center gap-2 font-mono text-sm text-white"><span className="text-violet-400">&lt;/&gt;</span>CodePair</a>
        <div ref={ref} className="relative flex h-14 items-center">
          {u && link("play", "#/", "Play", active === "play")}
          {link("problems", "#/problems", "Problems", active === "problems")}
          {bar}
        </div>
        <div className="ml-auto flex items-center gap-3 text-sm">
          {u ? (
            <>
              <a href={`#/u/${u.username}`} className="flex items-center gap-2 text-zinc-300 hover:text-white">
                <span className="hidden sm:inline">{u.name}</span><span className="chip font-mono text-violet-300">{u.rating}</span></a>
              <button className="text-zinc-500 hover:text-white" onClick={() => { auth.token = null; setMe(null); go("#/"); location.reload(); }}>Log out</button>
            </>
          ) : (
            <>
              <a href="#/login" className="text-zinc-400 hover:text-white">Log in</a>
              <a href="#/signup" className="btn btn-primary !py-1.5">Sign up</a>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
