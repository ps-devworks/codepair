// Client replica of the RGA text CRDT (same algorithm and op format as
// backend/inkwell/crdt.py). Characters are Unicode code points, never UTF-16
// halves, so emoji survive concurrent edits.
export type Id = [number, string];
export type Op =
  | { t: "ins"; id: Id; after: Id | null; ch: string }
  | { t: "del"; id: Id }
  | { t: "title"; id: Id; v: string };

const k = (i: Id) => i[0] + "\u0001" + i[1];
const gt = (a: Id, b: Id) => a[0] > b[0] || (a[0] === b[0] && a[1] > b[1]);

type Chunk = { ids: Id[]; vis: number; n: number };
const CHUNK = 256;

/** Sequence of ids kept in chunks of ~256 with a visible-count per chunk, so
 *  position lookups and inserts cost O(sqrt n) even in long notes. */
export class Doc {
  site: string;
  clock = 0;
  chunks: Chunk[] = [{ ids: [], vis: 0, n: 0 }];
  where = new Map<string, Chunk>();
  chars = new Map<string, string>();
  deleted = new Set<string>();
  pending: Op[] = [];
  title = "";
  titleId: Id = [0, ""];

  constructor(site: string) { this.site = site; }

  get ids(): Id[] { return this.chunks.flatMap((c) => c.ids); }
  visibleLength() { return this.chars.size - this.deleted.size; }

  private insertAt(c: Chunk, at: number, id: Id) {
    c.ids.splice(at, 0, id); c.vis++; this.where.set(k(id), c);
    if (c.ids.length > 2 * CHUNK) {
      const tail = c.ids.splice(CHUNK);
      const half: Chunk = { ids: tail, vis: 0, n: c.n + 1 };
      for (const x of tail) { this.where.set(k(x), half); if (!this.deleted.has(k(x))) half.vis++; }
      c.vis -= half.vis;
      this.chunks.splice(c.n + 1, 0, half);
      for (let m = c.n + 2; m < this.chunks.length; m++) this.chunks[m].n = m;
    }
  }
  private visibleAt(pos: number): Id {
    for (const c of this.chunks) {
      if (pos < c.vis) for (const i of c.ids) { if (!this.deleted.has(k(i))) { if (pos === 0) return i; pos--; } }
      else pos -= c.vis;
    }
    throw new Error("position out of range");
  }
  private canApply(op: Op) {
    if (op.t === "ins") return op.after === null || this.chars.has(k(op.after));
    if (op.t === "del") return this.chars.has(k(op.id));
    return true;
  }
  private applyOne(op: Op): boolean {
    if (op.t === "ins") {
      const key = k(op.id);
      if (this.chars.has(key)) return false;
      let c: Chunk, at: number;
      if (op.after === null) { c = this.chunks[0]; at = 0; }
      else { const pk = k(op.after); c = this.where.get(pk)!; at = c.ids.findIndex((x) => k(x) === pk) + 1; }
      for (;;) {
        if (at === c.ids.length) { if (c.n + 1 < this.chunks.length) { c = this.chunks[c.n + 1]; at = 0; continue; } break; }
        if (gt(c.ids[at], op.id)) at++; else break;
      }
      this.chars.set(key, op.ch);
      this.insertAt(c, at, op.id);
      this.clock = Math.max(this.clock, op.id[0]);
      return true;
    }
    if (op.t === "del") {
      const key = k(op.id);
      if (this.deleted.has(key)) return false;
      this.deleted.add(key);
      this.where.get(key)!.vis--;
      return true;
    }
    this.clock = Math.max(this.clock, op.id[0]);
    if (gt(op.id, this.titleId)) { this.titleId = op.id; this.title = op.v; }
    return true;
  }
  apply(op: Op): boolean {
    if (!this.canApply(op)) { this.pending.push(op); return false; }
    let changed = this.applyOne(op);
    let progress = true;
    while (progress && this.pending.length) {
      progress = false;
      for (const q of [...this.pending]) if (this.canApply(q)) {
        this.pending.splice(this.pending.indexOf(q), 1);
        changed = this.applyOne(q) || changed;
        progress = true;
      }
    }
    return changed;
  }
  text() {
    const out: string[] = [];
    for (const c of this.chunks) for (const i of c.ids) { const key = k(i); if (!this.deleted.has(key)) out.push(this.chars.get(key)!); }
    return out.join("");
  }
  visible(): Id[] { return this.ids.filter((i) => !this.deleted.has(k(i))); }

  localInsert(pos: number, s: string): Op[] {
    let after: Id | null = pos > 0 ? this.visibleAt(pos - 1) : null;
    const ops: Op[] = [];
    for (const ch of Array.from(s)) {
      const id: Id = [++this.clock, this.site];
      const op: Op = { t: "ins", id, after, ch };
      this.applyOne(op); ops.push(op); after = id;
    }
    return ops;
  }
  localDelete(pos: number, n = 1): Op[] {
    const ops: Op[] = [];
    n = Math.min(n, this.visibleLength() - pos);
    for (let j = 0; j < n; j++) { const op: Op = { t: "del", id: this.visibleAt(pos) }; this.applyOne(op); ops.push(op); }
    return ops;
  }
  localTitle(v: string): Op {
    const op: Op = { t: "title", id: [++this.clock, this.site], v };
    this.applyOne(op); return op;
  }

  /** Character the caret sits after (null = start of document). */
  anchorAt(pos: number): Id | null { return pos > 0 && pos <= this.visibleLength() ? this.visibleAt(pos - 1) : null; }
  /** Visible position just after an anchor; if the anchor was deleted, after its nearest visible predecessor. */
  posOf(anchor: Id | null): number {
    if (!anchor) return 0;
    const target = k(anchor);
    const c = this.where.get(target);
    if (!c) return 0;
    let n = 0;
    for (let m = 0; m < c.n; m++) n += this.chunks[m].vis;
    for (const i of c.ids) { const key = k(i); if (!this.deleted.has(key)) n++; if (key === target) return n; }
    return n;
  }

  snapshot() {
    // runs of consecutive ids from one site: [first counter, site, text, deleted offsets]
    const runs: [number, string, string, number[]][] = [];
    const parts: string[][] = [];
    let len = 0;
    for (const c of this.chunks) for (const i of c.ids) {
      const key = k(i);
      let r = runs[runs.length - 1];
      if (r && r[1] === i[1] && r[0] + len === i[0]) { parts[parts.length - 1].push(this.chars.get(key)!); len++; }
      else { r = [i[0], i[1], "", []]; runs.push(r); parts.push([this.chars.get(key)!]); len = 1; }
      if (this.deleted.has(key)) r[3].push(len - 1);
    }
    runs.forEach((r, n) => { r[2] = parts[n].join(""); });
    return { runs, title: this.title, title_id: this.titleId, clock: this.clock };
  }
  static fromSnapshot(site: string, snap: any): Doc {
    const d = new Doc(site);
    const seq: Id[] = [];
    for (const [c0, s, text, dels] of snap.runs) {
      Array.from(text as string).forEach((ch, n) => { const id: Id = [c0 + n, s]; seq.push(id); d.chars.set(k(id), ch); });
      for (const n of dels) d.deleted.add(k([c0 + n, s]));
    }
    d.chunks = [];
    for (let j = 0; j < seq.length; j += CHUNK) {
      const c: Chunk = { ids: seq.slice(j, j + CHUNK), vis: 0, n: d.chunks.length };
      for (const i of c.ids) { d.where.set(k(i), c); if (!d.deleted.has(k(i))) c.vis++; }
      d.chunks.push(c);
    }
    if (!d.chunks.length) d.chunks = [{ ids: [], vis: 0, n: 0 }];
    d.title = snap.title; d.titleId = snap.title_id; d.clock = snap.clock;
    return d;
  }
}

/** Turn "old text -> new text" (one contiguous change, as produced by typing,
 *  pasting or deleting a selection) into CRDT ops. Works in code points. */
export function diffToOps(doc: Doc, before: string, after: string): Op[] {
  const a = Array.from(before), b = Array.from(after);
  let p = 0;
  while (p < a.length && p < b.length && a[p] === b[p]) p++;
  let s = 0;
  while (s < a.length - p && s < b.length - p && a[a.length - 1 - s] === b[b.length - 1 - s]) s++;
  const ops: Op[] = [];
  const del = a.length - p - s;
  if (del > 0) ops.push(...doc.localDelete(p, del));
  const ins = b.slice(p, b.length - s).join("");
  if (ins) ops.push(...doc.localInsert(p, ins));
  return ops;
}

export const cpIndex = (s: string, u16: number) => Array.from(s.slice(0, u16)).length;
export function u16Index(s: string, cp: number) {
  let n = 0, i = 0;
  for (const ch of s) { if (n === cp) return i; i += ch.length; n++; }
  return s.length;
}
