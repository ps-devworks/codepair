const KEY = "codepair.token", UKEY = "codepair.user";
export const auth = {
  get token(): string | null { try { return localStorage.getItem(KEY); } catch { return null; } },
  set token(t: string | null) { try { t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY); } catch {} },
};
export function me(): any { try { return JSON.parse(localStorage.getItem(UKEY) || "null"); } catch { return null; } }
export function setMe(u: any) { try { u ? localStorage.setItem(UKEY, JSON.stringify(u)) : localStorage.removeItem(UKEY); } catch {} }
export async function api<T = any>(path: string, body?: any, method?: string): Promise<T> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (auth.token) h.Authorization = `Bearer ${auth.token}`;
  const r = await fetch(`/api${path}`, { method: method || (body ? "POST" : "GET"), headers: h, body: body ? JSON.stringify(body) : undefined });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && auth.token) { auth.token = null; setMe(null); location.hash = "#/"; location.reload(); }
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
export const cx = (...c: any[]) => c.filter(Boolean).join(" ");
export const go = (h: string) => { location.hash = h; };
export function ago(ts: number) {
  const s = Date.now() / 1000 - ts;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}
export function clock(s: number) {
  s = Math.max(0, Math.round(s));
  const m = Math.floor(s / 60), r = s % 60;
  return `${m}:${String(r).padStart(2, "0")}`;
}
