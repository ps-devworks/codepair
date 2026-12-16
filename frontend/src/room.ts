// A live room: every editor the user can see (as a CRDT replica), one
// Server-Sent Events stream for edits / runs / hints / results, an outbox
// per editor, and presence (remote cursors).
import { api, auth, me } from "./api";
import { Doc, Id, Op } from "./crdt";

export type Peer = { site: string; name: string; color: string; anchor: Id | null; doc: string; user_id: number };
export type Editor = { id: string; owner_id: number | null; problem_id: string; lang: string; editable: boolean; doc: Doc; seq: number; outbox: Op[] };

export class RoomSession {
  id: string;
  data: any = null;
  editors = new Map<string, Editor>();
  peers: Peer[] = [];
  live = false;
  site: string;
  private es: EventSource | null = null;
  private lastEvent = 0;
  private listeners = new Set<(e?: any) => void>();
  private remote = new Set<(doc: string) => void>();
  private timers = new Map<string, any>();
  private caret: { doc: string; anchor: Id | null } = { doc: "", anchor: null };
  private heartbeat: any;
  private closed = false;

  constructor(id: string) {
    this.id = id;
    this.site = `u${me()?.id ?? 0}.${Math.random().toString(36).slice(2, 8)}`;
  }
  on(f: (e?: any) => void) { this.listeners.add(f); return () => { this.listeners.delete(f); }; }
  onRemote(f: (doc: string) => void) { this.remote.add(f); return () => { this.remote.delete(f); }; }
  emit(e?: any) { this.listeners.forEach((f) => f(e)); }

  async load() {
    const d = await api(`/rooms/${this.id}`);
    this.data = d;
    for (const x of d.docs || []) {
      const old = this.editors.get(x.id);
      if (old) { old.editable = x.editable; old.lang = x.lang; continue; }
      this.editors.set(x.id, { id: x.id, owner_id: x.owner_id, problem_id: x.problem_id, lang: x.lang, editable: x.editable,
        doc: Doc.fromSnapshot(this.site, x.snapshot), seq: x.seq, outbox: [] });
    }
    if (!this.lastEvent) this.lastEvent = d.last_event || 0;
    this.emit();
    return d;
  }

  connect() {
    if (this.closed || !this.data?.role) return;
    this.es?.close();
    const docs = [...this.editors.values()].map((e) => `${e.id}:${e.seq}`).join(",");
    const es = new EventSource(`/api/rooms/${this.id}/stream?events=${this.lastEvent}&docs=${docs}&token=${encodeURIComponent(auth.token || "")}`);
    this.es = es;
    es.onopen = () => { this.live = true; this.emit(); this.sendPresence(); this.editors.forEach((e) => this.flush(e.id)); };
    es.onmessage = (m) => {
      const e = JSON.parse(m.data);
      if (m.lastEventId) this.lastEvent = Math.max(this.lastEvent, +m.lastEventId);
      if (e.type === "ops") {
        let ed = this.editors.get(e.doc);
        if (!ed) { this.load().then(() => this.emit()); return; }
        let changed = false;
        for (const op of e.ops) changed = ed.doc.apply(op) || changed;
        ed.seq = Math.max(ed.seq, e.seq);
        if (changed) this.remote.forEach((f) => f(e.doc));
      } else if (e.type === "presence") {
        this.peers = e.peers.filter((p: Peer) => p.site !== this.site);
      } else if (["joined", "started", "ended", "lang", "hint"].includes(e.type)) {
        this.load();
      }
      this.emit(e);
    };
    es.onerror = () => {
      es.close();
      if (this.es !== es) return;
      this.live = false; this.emit();
      setTimeout(() => { if (this.es === es) this.connect(); }, 1500);
    };
    clearInterval(this.heartbeat);
    this.heartbeat = setInterval(() => this.sendPresence(), 5000);
  }

  push(docId: string, ops: Op[]) {
    const ed = this.editors.get(docId);
    if (!ed || !ops.length) return;
    ed.outbox.push(...ops);
    clearTimeout(this.timers.get(docId));
    this.timers.set(docId, setTimeout(() => this.flush(docId), 60));
  }
  private flushing = new Set<string>();
  async flush(docId: string) {
    const ed = this.editors.get(docId);
    if (!ed || !ed.outbox.length || this.flushing.has(docId)) return;
    this.flushing.add(docId);
    const batch = ed.outbox.slice(0, 5000);
    try {
      await api(`/docs/${docId}/ops`, { ops: batch });
      ed.outbox = ed.outbox.slice(batch.length);
    } catch (e: any) {
      if (/read-only|malformed/.test(e.message)) ed.outbox = [];
    } finally {
      this.flushing.delete(docId);
      if (ed.outbox.length) setTimeout(() => this.flush(docId), 200);
    }
  }
  /** Make sure the server has every keystroke before running the code. */
  async settle(docId: string) {
    clearTimeout(this.timers.get(docId));
    for (let i = 0; i < 50; i++) {
      const ed = this.editors.get(docId);
      if (!ed || (!ed.outbox.length && !this.flushing.has(docId))) return;
      await this.flush(docId);
      await new Promise((r) => setTimeout(r, 40));
    }
  }

  setCaret(doc: string, anchor: Id | null) {
    this.caret = { doc, anchor };
    clearTimeout(this.timers.get("presence"));
    this.timers.set("presence", setTimeout(() => this.sendPresence(), 80));
  }
  private sendPresence() {
    if (!this.live || this.closed) return;
    api(`/rooms/${this.id}/presence`, { site: this.site, ...this.caret }).catch(() => {});
  }
  close() {
    this.closed = true;
    clearInterval(this.heartbeat);
    this.es?.close();
    if (this.live) api(`/rooms/${this.id}/presence`, { site: this.site, leave: true }).catch(() => {});
  }
}
