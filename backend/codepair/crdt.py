"""RGA (Replicated Growable Array) text CRDT + last-writer-wins title register.

Every character gets a globally unique id (lamport counter, site). An insert
names the character it was typed after ("parent", or None for the start).
Concurrent inserts after the same parent are ordered by id, larger first; since
a Lamport counter always exceeds every counter its author had seen, skipping
the run of larger ids after the parent skips exactly the concurrent siblings
and everything typed after them. Deletes leave tombstones, so later inserts can
still find their parent.

Properties (checked by tests/test_crdt.py on thousands of random sessions):
  * convergence: replicas that applied the same set of ops have the same text,
    whatever order the ops arrived in
  * idempotence: applying an op twice changes nothing
  * ops that arrive before their parent are buffered until it shows up

Op formats (JSON-friendly):
  {"t": "ins", "id": [counter, site], "after": [counter, site] | null, "ch": "x"}
  {"t": "del", "id": [counter, site]}                         target character
  {"t": "title", "id": [counter, site], "v": "My note"}      LWW register
"""


CHUNK = 256          # target chunk size for the sequence (split at 2x)


def key(i):
    return (i[0], i[1]) if i is not None else None


class _Chunk:
    __slots__ = ("ids", "vis", "n")

    def __init__(self, ids, vis, n):
        self.ids, self.vis, self.n = ids, vis, n     # n = index of this chunk in Doc.chunks


class Doc:
    """The character sequence (tombstones included) is stored as a list of
    chunks of ~256 ids, each knowing how many of its characters are visible.
    So 'visible position -> id', 'id -> position' and inserts are O(sqrt n)
    instead of O(n), and a long note stays fast to edit."""

    def __init__(self, site):
        self.site = site
        self.clock = 0
        self.chunks = [_Chunk([], 0, 0)]
        self.where = {}        # id -> chunk holding it
        self.chars = {}        # id -> char
        self.deleted = set()
        self.pending = []      # ops waiting for their dependencies
        self.title = ""
        self.title_id = (0, "")

    # ------------------------------------------------------------- sequence
    @property
    def ids(self):
        return [i for c in self.chunks for i in c.ids]

    def __len__(self):
        return len(self.chars)

    def visible_len(self):
        return len(self.chars) - len(self.deleted)

    def _insert_at(self, c, k, i):
        c.ids.insert(k, i)
        c.vis += 1
        self.where[i] = c
        if len(c.ids) > 2 * CHUNK:                      # split
            half = _Chunk(c.ids[CHUNK:], 0, c.n + 1)
            del c.ids[CHUNK:]
            half.vis = sum(1 for x in half.ids if x not in self.deleted)
            c.vis -= half.vis
            for x in half.ids:
                self.where[x] = half
            self.chunks.insert(c.n + 1, half)
            for m in range(c.n + 2, len(self.chunks)):
                self.chunks[m].n = m

    def _visible_at(self, pos):
        """Id of the pos-th visible character (0-based)."""
        for c in self.chunks:
            if pos < c.vis:
                for i in c.ids:
                    if i not in self.deleted:
                        if pos == 0:
                            return i
                        pos -= 1
            pos -= c.vis
        raise IndexError(pos)

    def _can_apply(self, op):
        if op["t"] == "ins":
            return op["after"] is None or key(op["after"]) in self.chars
        if op["t"] == "del":
            return key(op["id"]) in self.chars
        return True

    def _apply_one(self, op):
        t = op["t"]
        if t == "ins":
            i = key(op["id"])
            if i in self.chars:
                return False
            p = key(op["after"])
            if p is None:
                c, k = self.chunks[0], 0
            else:
                c = self.where[p]
                k = c.ids.index(p) + 1
            # skip concurrent inserts after the same parent that win (larger ids), and their descendants
            while True:
                if k == len(c.ids):
                    if c.n + 1 < len(self.chunks):
                        c, k = self.chunks[c.n + 1], 0
                        continue
                    break
                if c.ids[k] > i:
                    k += 1
                else:
                    break
            self.chars[i] = op["ch"]
            self._insert_at(c, k, i)
            self.clock = max(self.clock, i[0])
            return True
        if t == "del":
            i = key(op["id"])
            if i in self.deleted:
                return False
            self.deleted.add(i)
            self.where[i].vis -= 1
            return True
        if t == "title":
            i = key(op["id"])
            self.clock = max(self.clock, i[0])
            if i > self.title_id:
                self.title_id, self.title = i, op["v"]
            return True
        raise ValueError(f"unknown op {t}")

    # ------------------------------------------------------------- public API
    def apply(self, op):
        """Apply a remote (or replayed) op; returns True if the document changed.
        Ops with missing dependencies are queued and retried automatically."""
        if not self._can_apply(op):
            self.pending.append(op)
            return False
        changed = self._apply_one(op)
        progress = True
        while progress and self.pending:
            progress = False
            for q in list(self.pending):
                if self._can_apply(q):
                    self.pending.remove(q)
                    changed |= self._apply_one(q)
                    progress = True
        return changed

    def text(self):
        return "".join(self.chars[i] for c in self.chunks for i in c.ids if i not in self.deleted)

    def visible_ids(self):
        return [i for c in self.chunks for i in c.ids if i not in self.deleted]

    def local_insert(self, pos, s):
        """Type string s at visible position pos; returns the ops to broadcast."""
        after = self._visible_at(pos - 1) if pos > 0 else None
        ops = []
        for ch in s:
            self.clock += 1
            i = (self.clock, self.site)
            op = {"t": "ins", "id": list(i), "after": list(after) if after else None, "ch": ch}
            self._apply_one(op)
            ops.append(op)
            after = i
        return ops

    def local_delete(self, pos, n=1):
        ops = []
        n = min(n, self.visible_len() - pos)
        for _ in range(max(0, n)):
            i = self._visible_at(pos)            # the next visible char slides into pos
            op = {"t": "del", "id": list(i)}
            self._apply_one(op)
            ops.append(op)
        return ops

    def local_title(self, v):
        self.clock += 1
        op = {"t": "title", "id": [self.clock, self.site], "v": v}
        self._apply_one(op)
        return op

    # ------------------------------------------------------------- snapshots
    def snapshot(self):
        """Compact state: runs of consecutive ids from one site, typed in order.
        Each run is [counter0, site, text, deleted_offsets]."""
        runs = []
        for i in self.ids:
            r = runs[-1] if runs else None
            if r and r[1] == i[1] and r[0] + len(r[2]) == i[0]:
                r[2] += self.chars[i]
            else:
                r = [i[0], i[1], self.chars[i], []]
                runs.append(r)
            if i in self.deleted:
                r[3].append(len(r[2]) - 1)
        return {"runs": runs, "title": self.title, "title_id": list(self.title_id), "clock": self.clock}

    @classmethod
    def from_snapshot(cls, site, snap):
        d = cls(site)
        seq = []
        for c0, s, text, dels in snap["runs"]:
            for k, ch in enumerate(text):
                i = (c0 + k, s)
                seq.append(i)
                d.chars[i] = ch
            for k in dels:
                d.deleted.add((c0 + k, s))
        d.chunks = [_Chunk(seq[k:k + CHUNK], 0, n) for n, k in enumerate(range(0, len(seq), CHUNK))] or [_Chunk([], 0, 0)]
        for c in d.chunks:
            c.vis = sum(1 for i in c.ids if i not in d.deleted)
            for i in c.ids:
                d.where[i] = c
        d.title, d.title_id, d.clock = snap["title"], tuple(snap["title_id"]), snap["clock"]
        return d

    def authors(self):
        """Visible text split into runs by the site that typed each character."""
        out = []
        for i in self.ids:
            if i in self.deleted:
                continue
            if out and out[-1][1] == i[1]:
                out[-1][0] += self.chars[i]
            else:
                out.append([self.chars[i], i[1]])
        return out

    def stats(self):
        return {"chars": len(self.chars), "visible": self.visible_len(), "tombstones": len(self.deleted),
                "pending": len(self.pending), "chunks": len(self.chunks)}


def op_uid(op):
    """Stable identity of an op, for de-duplication on the server."""
    return f"{op['t']}:{op['id'][0]}:{op['id'][1]}"
