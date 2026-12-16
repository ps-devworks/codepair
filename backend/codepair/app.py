"""CodePair web API.

Rooms in five modes, all on the same building blocks:
  solo       practise a problem alone, untimed, with hints on demand
  interview  interviewer + candidate share one editor; private notes, hints,
             scorecard; full replay with insights afterwards
  practice   two peers share one editor (mock interview), rate each other
  duel       two players, same problem, separate editors; live progress bars,
             first to pass all tests wins, Elo ratings; spectators see both
  contest    a host runs a timed round for many people with a live leaderboard
             and a similarity report afterwards

Editors are CRDT documents (ops log per editor, synced over Server-Sent
Events); code runs in a Linux-namespace sandbox; every keystroke is kept, so
any session can be replayed.

    uvicorn codepair.app:app --port 8000
"""
import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import os
import random
import secrets
import sqlite3
import threading
import time

import jwt
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import insights as I
from . import plagiarism as P
from .crdt import Doc, op_uid
from .languages import LANGUAGES
from .problems import DUEL_POOL, LEVELS, PROBLEMS, STARTERS, public, summary, tests_for
from .ratelimit import Limiter
from .runner import execute

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.environ.get("CODEPAIR_DB", os.path.join(ROOT, "data", "codepair.db"))
DIST = os.path.join(ROOT, "frontend", "dist")
MODES = ("solo", "interview", "practice", "duel", "contest")
DEFAULT_DURATION = {"solo": 7 * 86400, "interview": 60 * 60, "practice": 60 * 60, "duel": 30 * 60, "contest": 90 * 60}
MAX_CODE = 64_000
MAX_BODY = 2_000_000
PRESENCE_TTL = 15
PRODUCTION = os.environ.get("CODEPAIR_ENV") == "production"
TRUST_PROXY = os.environ.get("CODEPAIR_TRUST_PROXY") == "1"
MAX_OPEN_ROOMS = 10            # rooms a user can have waiting/live at once (solo excluded)
MAX_CONTESTANTS = 300
MAX_STREAMS_PER_USER = 8
RESERVED = {"admin", "root", "codepair", "support", "api", "system", "moderator", "staff", "help"}
log = logging.getLogger("codepair")
LIMITS = Limiter({
    "login": (10, 60),          # per IP: 10 attempts a minute
    "register": (5, 3600),      # per IP: 5 accounts an hour
    "run": (30, 60),            # per user: 30 runs/submits a minute
    "room": (30, 3600),         # per user: 30 new rooms an hour
    "ops": (600, 10),           # per user: edit batches
    "note": (60, 60),
}, enabled=os.environ.get("CODEPAIR_RATE_LIMITS", "on") != "off")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  password_hash TEXT NOT NULL, rating INTEGER NOT NULL DEFAULT 1200, duels INTEGER NOT NULL DEFAULT 0,
  wins INTEGER NOT NULL DEFAULT 0, created_at REAL);
CREATE TABLE IF NOT EXISTS rooms (id TEXT PRIMARY KEY, mode TEXT NOT NULL, title TEXT NOT NULL, host_id INTEGER NOT NULL,
  problems TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'waiting', created_at REAL, started_at REAL, ended_at REAL,
  duration_s INTEGER NOT NULL, winner_id INTEGER, result TEXT);
CREATE TABLE IF NOT EXISTS members (room_id TEXT NOT NULL, user_id INTEGER NOT NULL, role TEXT NOT NULL, joined_at REAL,
  PRIMARY KEY (room_id, user_id));
CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, room_id TEXT NOT NULL, owner_id INTEGER, problem_id TEXT NOT NULL,
  lang TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS docs_room ON docs(room_id);
CREATE TABLE IF NOT EXISTS ops (seq INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT NOT NULL, uid TEXT NOT NULL,
  user_id INTEGER, op TEXT NOT NULL, ts REAL NOT NULL, UNIQUE (doc_id, uid));
CREATE INDEX IF NOT EXISTS ops_doc ON ops(doc_id, seq);
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, room_id TEXT NOT NULL, doc_id TEXT NOT NULL, user_id INTEGER NOT NULL,
  problem_id TEXT NOT NULL, kind TEXT NOT NULL, lang TEXT NOT NULL, code TEXT NOT NULL, verdict TEXT, passed INTEGER,
  total INTEGER, result TEXT, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS runs_room ON runs(room_id, ts);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, room_id TEXT NOT NULL, audience TEXT NOT NULL,
  data TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS events_room ON events(room_id, id);
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, room_id TEXT NOT NULL, user_id INTEGER NOT NULL, text TEXT NOT NULL,
  at_s INTEGER NOT NULL, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS hints (room_id TEXT NOT NULL, problem_id TEXT NOT NULL, level INTEGER NOT NULL,
  PRIMARY KEY (room_id, problem_id));
CREATE TABLE IF NOT EXISTS scorecards (room_id TEXT NOT NULL, author_id INTEGER NOT NULL, about_id INTEGER NOT NULL,
  data TEXT NOT NULL, ts REAL, PRIMARY KEY (room_id, author_id));
"""


_TL = threading.local()


def connect():
    """One SQLite connection per thread, reused across requests. All request
    handlers run on the event-loop thread and never await inside a transaction,
    so sharing it is safe."""
    c = getattr(_TL, "conn", None)
    if c is None:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        c = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA synchronous=NORMAL")
        c.execute("PRAGMA foreign_keys=ON")
        _TL.conn = c
    return c


def _secret():
    s = os.environ.get("CODEPAIR_SECRET")
    if PRODUCTION and (not s or len(s) < 32):
        raise SystemExit("CODEPAIR_ENV=production needs CODEPAIR_SECRET set to a random string of at least 32 characters")
    if s:
        return s
    p = os.path.join(os.path.dirname(DB_PATH), "secret.key")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        open(p, "w").write(secrets.token_hex(32))
    return open(p).read().strip()


SECRET = _secret()
from . import problems as _problems  # noqa: E402

_problems.CACHE_DIR = os.path.join(os.path.dirname(DB_PATH), "tests-cache")
STREAMS = {}            # user id -> open SSE streams
DOCS = {}
LOCKS = {}
GUARD = threading.RLock()
PRESENCE = {}           # room -> site -> {...}
PRESENCE_VER = {}
QUEUE = {}              # user id -> {rating, since, room}
RUNNING = {}            # user id -> True while their code runs


def lock_for(key):
    with GUARD:
        return LOCKS.setdefault(key, threading.RLock())


# ------------------------------------------------------------------ auth
def hash_password(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + "$" + hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32).hex()


def verify_password(pw, stored):
    salt, h = stored.split("$")
    return hmac.compare_digest(hash_password(pw, bytes.fromhex(salt)).split("$")[1], h)


def token_for(uid):
    return jwt.encode({"sub": str(uid), "exp": int(time.time()) + 30 * 86400}, SECRET, algorithm="HS256")


def client_ip(request):
    if TRUST_PROXY:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "?"


def limit(bucket, key):
    if not LIMITS.hit(bucket, key):
        raise HTTPException(429, "too many requests, slow down a little")


def optional_user(request, c):
    try:
        return current_user(request, c)
    except HTTPException:
        return None


def current_user(request, c):
    auth = request.headers.get("authorization", "")
    tok = auth[7:] if auth.lower().startswith("bearer ") else request.query_params.get("token")
    if tok:
        try:
            uid = int(jwt.decode(tok, SECRET, algorithms=["HS256"])["sub"])
            r = c.execute("SELECT id, username, name, rating, duels, wins FROM users WHERE id=?", (uid,)).fetchone()
            if r:
                return dict(r)
        except jwt.PyJWTError:
            pass
    raise HTTPException(401, "login required")


def err(code, msg):
    return JSONResponse({"error": msg}, status_code=code)


async def body(request):
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "request too large")
    try:
        b = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(400, "invalid JSON")
    if not isinstance(b, dict):
        raise HTTPException(400, "expected a JSON object")
    return b


async def register(request):
    limit("register", client_ip(request))
    b = await body(request)
    u = str(b.get("username") or "").strip().lower()
    pw = str(b.get("password") or "")
    if not (3 <= len(u) <= 24 and all(ch.isascii() and (ch.isalnum() or ch in "_-") for ch in u)) or u in RESERVED:
        return err(400, "username: 3-24 letters, digits, _ or - (and not a reserved name)")
    if not 8 <= len(pw) <= 200:
        return err(400, "password must be at least 8 characters")
    if pw.lower() in {"password", "12345678", "123456789", "password1", "qwertyui", u}:
        return err(400, "that password is too easy to guess")
    name = " ".join(str(b.get("name") or u).split())[:40] or u
    c = connect()
    try:
        uid = c.execute("INSERT INTO users (username, name, password_hash, created_at) VALUES (?, ?, ?, ?)",
                        (u, name, hash_password(pw), time.time())).lastrowid
    except sqlite3.IntegrityError:
        return err(409, "username taken")
    return JSONResponse({"token": token_for(uid), "user": me_dict(c, uid)})


DUMMY_HASH = hash_password("timing-equaliser")


async def login(request):
    limit("login", client_ip(request))
    b = await body(request)
    c = connect()
    r = c.execute("SELECT * FROM users WHERE username=?", (str(b.get("username") or "").strip().lower(),)).fetchone()
    pw = str(b.get("password") or "")[:200]
    if not r:
        verify_password(pw, DUMMY_HASH)                 # same work either way: no username probing by timing
        return err(401, "wrong username or password")
    if not verify_password(pw, r["password_hash"]):
        return err(401, "wrong username or password")
    return JSONResponse({"token": token_for(r["id"]), "user": me_dict(c, r["id"])})


def me_dict(c, uid):
    r = c.execute("SELECT id, username, name, rating, duels, wins FROM users WHERE id=?", (uid,)).fetchone()
    return dict(r)


async def me(request):
    c = connect()
    u = current_user(request, c)
    return JSONResponse(u)


async def change_password(request):
    c = connect()
    u = current_user(request, c)
    limit("login", f"u{u['id']}")
    b = await body(request)
    r = c.execute("SELECT password_hash FROM users WHERE id=?", (u["id"],)).fetchone()
    if not verify_password(str(b.get("old") or ""), r["password_hash"]):
        return err(403, "current password is wrong")
    new = str(b.get("new") or "")
    if not 8 <= len(new) <= 200:
        return err(400, "password must be at least 8 characters")
    c.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new), u["id"]))
    return JSONResponse({"ok": True})


# ------------------------------------------------------------------ CRDT replicas
def replica(c, doc_id):
    d = DOCS.get(doc_id)
    if d is None:
        d = Doc("srv")
        for r in c.execute("SELECT op FROM ops WHERE doc_id=? ORDER BY seq", (doc_id,)):
            d.apply(json.loads(r[0]))
        DOCS[doc_id] = d
    return d


def valid_op(op, uid):
    if not isinstance(op, dict) or op.get("t") not in ("ins", "del"):
        return False
    i = op.get("id")
    if not (isinstance(i, list) and len(i) == 2 and isinstance(i[0], int) and 0 < i[0] < 2 ** 53
            and isinstance(i[1], str) and len(i[1]) <= 40):
        return False
    if op["t"] == "ins":
        a = op.get("after")
        if not (a is None or (isinstance(a, list) and len(a) == 2 and isinstance(a[0], int) and isinstance(a[1], str))):
            return False
        ch = op.get("ch")
        if not (isinstance(ch, str) and len(ch) == 1) or 0xD800 <= ord(ch) <= 0xDFFF:
            return False
        if not i[1].startswith(f"u{uid}."):
            return False
    return True


def commit_ops(c, doc_id, ops, uid):
    now = time.time()
    with lock_for(doc_id):
        d = replica(c, doc_id)
        new = []
        c.execute("BEGIN IMMEDIATE")
        try:
            for op in ops:
                cur = c.execute("INSERT OR IGNORE INTO ops (doc_id, uid, user_id, op, ts) VALUES (?, ?, ?, ?, ?)",
                                (doc_id, op_uid(op), uid, json.dumps(op, separators=(",", ":")), now))
                if cur.rowcount:
                    new.append(op)
            for op in new:
                d.apply(op)
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            DOCS.pop(doc_id, None)
            raise
        seq = c.execute("SELECT MAX(seq) FROM ops WHERE doc_id=?", (doc_id,)).fetchone()[0] or 0
    return len(new), seq


def new_doc(c, room_id, owner_id, problem_id, lang):
    did = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
    c.execute("INSERT INTO docs (id, room_id, owner_id, problem_id, lang) VALUES (?, ?, ?, ?, ?)",
              (did, room_id, owner_id, problem_id, lang))
    DOCS[did] = Doc("srv")
    seed = Doc("srv")
    commit_ops(c, did, seed.local_insert(0, STARTERS[lang]), None)
    return did


# ------------------------------------------------------------------ rooms
def add_event(c, room_id, data, audience="all"):
    c.execute("INSERT INTO events (room_id, audience, data, ts) VALUES (?, ?, ?, ?)",
              (room_id, audience, json.dumps(data, separators=(",", ":")), time.time()))


def load_room(c, rid):
    r = c.execute("SELECT * FROM rooms WHERE id=?", (rid,)).fetchone()
    if not r:
        raise HTTPException(404, "no such room")
    r = dict(r)
    r["problems"] = json.loads(r["problems"])
    return r


def role_of(c, rid, uid):
    r = c.execute("SELECT role FROM members WHERE room_id=? AND user_id=?", (rid, uid)).fetchone()
    return r["role"] if r else None


def is_staff(room, role):
    return role in ("interviewer", "host") or (room["mode"] == "practice" and role == "peer")


def can_hint(room, role):
    return role == "interviewer" or (room["mode"] == "practice" and role == "peer") or role == "solver"


def visible_docs(c, room, uid, role):
    docs = [dict(d) for d in c.execute("SELECT * FROM docs WHERE room_id=?", (room["id"],))]
    if room["mode"] in ("interview", "practice"):
        return docs
    if role in ("spectator", "host") or room["status"] == "ended":
        return docs
    return [d for d in docs if d["owner_id"] == uid]


def can_edit(room, role, doc, uid):
    if room["status"] == "ended":
        return False
    if room["mode"] in ("interview", "practice"):
        return role in ("interviewer", "candidate", "peer")
    if room["mode"] == "contest" and room["status"] != "live":
        return False
    return doc["owner_id"] == uid


def audience_ok(aud, uid, role, room):
    if aud == "all":
        return True
    if aud == "staff":
        return role in ("interviewer", "host")
    if aud.startswith("u:"):
        return aud == f"u:{uid}" or role in ("host",) or (room["mode"] == "duel" and role == "spectator")
    return False


def check_clock(c, room):
    """End a room whose time ran out (called lazily on every access)."""
    if room["status"] == "live" and room["started_at"] and time.time() > room["started_at"] + room["duration_s"]:
        finish(c, room, reason="time")
        return load_room(c, room["id"])
    return room


def finish(c, room, reason, winner=None):
    with lock_for("room:" + room["id"]):
        cur = c.execute("SELECT status FROM rooms WHERE id=?", (room["id"],)).fetchone()
        if cur["status"] == "ended":
            return
        result = {"reason": reason}
        if room["mode"] == "duel":
            players = [r["user_id"] for r in c.execute("SELECT user_id FROM members WHERE room_id=? AND role='player'", (room["id"],))]
            if len(players) == 2:
                if winner is None:                               # time up: most tests passed wins
                    best = {p: (c.execute("SELECT MAX(passed) FROM runs WHERE room_id=? AND user_id=? AND kind='submit'",
                                          (room["id"], p)).fetchone()[0] or 0) for p in players}
                    if best[players[0]] != best[players[1]]:
                        winner = max(players, key=best.get)
                a, b = players
                ua = c.execute("SELECT rating, duels FROM users WHERE id=?", (a,)).fetchone()
                ub = c.execute("SELECT rating, duels FROM users WHERE id=?", (b,)).fetchone()
                score_a = 0.5 if winner is None else (1.0 if winner == a else 0.0)
                na, nb = I.elo(ua["rating"], ub["rating"], score_a, ua["duels"], ub["duels"])
                c.execute("UPDATE users SET rating=?, duels=duels+1, wins=wins+? WHERE id=?", (na, int(winner == a), a))
                c.execute("UPDATE users SET rating=?, duels=duels+1, wins=wins+? WHERE id=?", (nb, int(winner == b), b))
                result.update(winner=winner, ratings={str(a): [ua["rating"], na], str(b): [ub["rating"], nb]})
        c.execute("UPDATE rooms SET status='ended', ended_at=?, winner_id=?, result=? WHERE id=?",
                  (time.time(), winner, json.dumps(result), room["id"]))
        add_event(c, room["id"], {"type": "ended", **result})


def new_room_id():
    return secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")


async def create_room(request):
    c = connect()
    u = current_user(request, c)
    b = await body(request)
    mode = b.get("mode")
    if mode not in MODES:
        return err(400, "mode must be solo, interview, practice, duel or contest")
    probs = b.get("problems") or ([b["problem"]] if b.get("problem") else [])
    if not isinstance(probs, list):
        return err(400, "problems must be a list")
    if mode != "contest":
        probs = probs[:1] or [random.choice(list(PROBLEMS))]
    probs = list(dict.fromkeys(p for p in probs if isinstance(p, str) and p in PROBLEMS))[:8]
    if not probs:
        return err(400, "pick at least one problem")
    if mode == "solo":                                   # resume an open practice session on the same problem
        r = c.execute("SELECT r.id FROM rooms r WHERE r.mode='solo' AND r.host_id=? AND r.status='live' AND r.problems=? "
                      "ORDER BY r.created_at DESC LIMIT 1", (u["id"], json.dumps(probs))).fetchone()
        if r:
            return JSONResponse({"id": r["id"], "resumed": True})
    else:
        open_n = c.execute("SELECT COUNT(*) FROM rooms WHERE host_id=? AND mode!='solo' AND status!='ended'", (u["id"],)).fetchone()[0]
        if open_n >= MAX_OPEN_ROOMS:
            return err(429, f"you already have {open_n} open rooms; end some first")
    limit("room", u["id"])
    lang = b.get("lang") if b.get("lang") in LANGUAGES else "python"
    try:
        duration = int(b.get("duration_min") or DEFAULT_DURATION[mode] // 60) * 60
    except (TypeError, ValueError):
        return err(400, "duration_min must be a number")
    duration = DEFAULT_DURATION["solo"] if mode == "solo" else max(5 * 60, min(4 * 3600, duration))
    rid = new_room_id()
    default_title = {"solo": PROBLEMS[probs[0]]["title"], "interview": "Interview", "practice": "Mock interview",
                     "duel": "Duel", "contest": "Contest"}[mode]
    title = " ".join(str(b.get("title") or default_title).split())[:80] or default_title
    c.execute("INSERT INTO rooms (id, mode, title, host_id, problems, created_at, duration_s) VALUES (?, ?, ?, ?, ?, ?, ?)",
              (rid, mode, title, u["id"], json.dumps(probs), time.time(), duration))
    role = {"solo": "solver", "interview": "interviewer", "practice": "peer", "duel": "player", "contest": "host"}[mode]
    c.execute("INSERT INTO members (room_id, user_id, role, joined_at) VALUES (?, ?, ?, ?)", (rid, u["id"], role, time.time()))
    if mode in ("interview", "practice"):
        new_doc(c, rid, None, probs[0], lang)
    elif mode in ("duel", "solo"):
        new_doc(c, rid, u["id"], probs[0], lang)
    add_event(c, rid, {"type": "created"})
    if mode == "solo":
        start(c, load_room(c, rid))
    return JSONResponse({"id": rid})


def join_room(c, room, u, lang="python"):
    role = role_of(c, room["id"], u["id"])
    if role:
        return role
    n = {r["role"]: r["n"] for r in c.execute("SELECT role, COUNT(*) n FROM members WHERE room_id=? GROUP BY role", (room["id"],))}
    mode = room["mode"]
    if mode == "solo":
        raise HTTPException(403, "this is a private practice session")
    if mode == "interview":
        role = "candidate" if not n.get("candidate") else None
    elif mode == "practice":
        role = "peer" if n.get("peer", 0) < 2 else None
    elif mode == "duel":
        role = "player" if n.get("player", 0) < 2 and room["status"] == "waiting" else "spectator"
    else:
        role = "contestant" if room["status"] != "ended" and n.get("contestant", 0) < MAX_CONTESTANTS else None
    if role is None:
        raise HTTPException(409, "this room is full")
    c.execute("INSERT INTO members (room_id, user_id, role, joined_at) VALUES (?, ?, ?, ?)", (room["id"], u["id"], role, time.time()))
    add_event(c, room["id"], {"type": "joined", "user": u["name"], "user_id": u["id"], "role": role})
    if mode == "duel" and role == "player":
        new_doc(c, room["id"], u["id"], room["problems"][0], lang)
    if mode == "contest" and role == "contestant":
        for pid in room["problems"]:
            new_doc(c, room["id"], u["id"], pid, lang)
    if mode in ("interview", "practice", "duel") and room["status"] == "waiting":
        need = {"interview": ("candidate", 1), "practice": ("peer", 2), "duel": ("player", 2)}[mode]
        have = c.execute("SELECT COUNT(*) FROM members WHERE room_id=? AND role=?", (room["id"], need[0])).fetchone()[0]
        if have >= need[1]:
            start(c, room)
    return role


def start(c, room):
    c.execute("UPDATE rooms SET status='live', started_at=? WHERE id=? AND status='waiting'", (time.time(), room["id"]))
    add_event(c, room["id"], {"type": "started", "at": time.time()})


async def room_join(request):
    c = connect()
    u = current_user(request, c)
    room = check_clock(c, load_room(c, request.path_params["id"]))
    b = await body(request)
    role = join_room(c, room, u, b.get("lang") if b.get("lang") in LANGUAGES else "python")
    return JSONResponse({"role": role})


def member_list(c, rid):
    return [dict(r) for r in c.execute(
        "SELECT u.id, u.name, u.username, u.rating, m.role FROM members m JOIN users u ON u.id=m.user_id WHERE m.room_id=? "
        "ORDER BY m.joined_at", (rid,))]


async def get_room(request):
    c = connect()
    u = current_user(request, c)
    room = check_clock(c, load_room(c, request.path_params["id"]))
    role = role_of(c, room["id"], u["id"])
    data = {k: room[k] for k in ("id", "mode", "title", "host_id", "status", "created_at", "started_at", "ended_at",
                                 "duration_s", "winner_id")}
    data["result"] = json.loads(room["result"]) if room["result"] else None
    data["role"] = role
    data["members"] = member_list(c, room["id"])
    data["now"] = time.time()
    data["problems"] = [public(p) for p in room["problems"]]
    if role is None:
        return JSONResponse(data)                              # lobby view: can join
    hints = {r["problem_id"]: r["level"] for r in c.execute("SELECT * FROM hints WHERE room_id=?", (room["id"],))}
    for p in data["problems"]:
        lvl = hints.get(p["id"], 0)
        show_all = is_staff(room, role) and role != "solver"
        p["hints"] = PROBLEMS[p["id"]]["hints"] if show_all else PROBLEMS[p["id"]]["hints"][:lvl]
        p["revealed"] = lvl
    docs = []
    for d in visible_docs(c, room, u["id"], role):
        with lock_for(d["id"]):
            rep = replica(c, d["id"])
            snap = rep.snapshot()
            seq = c.execute("SELECT MAX(seq) FROM ops WHERE doc_id=?", (d["id"],)).fetchone()[0] or 0
        docs.append({**d, "snapshot": snap, "seq": seq, "editable": can_edit(room, role, d, u["id"])})
    data["docs"] = docs
    data["last_event"] = c.execute("SELECT COALESCE(MAX(id), 0) FROM events WHERE room_id=?", (room["id"],)).fetchone()[0]
    runs = c.execute("SELECT * FROM runs WHERE room_id=? ORDER BY ts", (room["id"],)).fetchall()
    data["runs"] = [run_view(dict(r), u["id"], role, room) for r in runs if run_visible(dict(r), u["id"], role, room)]
    if room["mode"] in ("duel", "contest"):
        data["standings"] = standings(c, room)
    if role in ("interviewer", "host") or (room["mode"] == "practice"):
        data["notes"] = [dict(r) for r in c.execute("SELECT * FROM notes WHERE room_id=? AND user_id=? ORDER BY ts",
                                                    (room["id"], u["id"]))]
    sc = c.execute("SELECT data FROM scorecards WHERE room_id=? AND author_id=?", (room["id"], u["id"])).fetchone()
    data["scorecard"] = json.loads(sc["data"]) if sc else None
    if room["status"] == "ended" and room["mode"] in ("interview", "practice"):
        data["scorecards_about_me"] = [json.loads(r["data"]) for r in c.execute(
            "SELECT data FROM scorecards WHERE room_id=? AND about_id=?", (room["id"], u["id"]))] if room["mode"] == "practice" else []
    return JSONResponse(data)


def run_visible(r, uid, role, room):
    if room["mode"] in ("interview", "practice") or room["status"] == "ended":
        return True
    return r["user_id"] == uid or role in ("host", "spectator")


def run_view(r, uid, role, room):
    res = json.loads(r["result"]) if r["result"] else None
    if res:
        reveal = room["status"] == "ended" and role in ("interviewer", "host")
        for case in res.get("cases", []):
            if case["hidden"] and not reveal:
                case["input"] = case["expected"] = case["output"] = ""
    return {"id": r["id"], "user_id": r["user_id"], "doc_id": r["doc_id"], "problem_id": r["problem_id"], "kind": r["kind"],
            "lang": r["lang"], "verdict": r["verdict"], "passed": r["passed"], "total": r["total"], "ts": r["ts"],
            "result": res if (r["user_id"] == uid or room["mode"] in ("interview", "practice") or role == "host") else None}


def standings(c, room):
    """Duel: best tests passed per player. Contest: ICPC rules: solved, then penalty minutes
    (time of first accept + 20 per earlier wrong submission)."""
    rows = []
    players = [r for r in member_list(c, room["id"]) if r["role"] in ("player", "contestant")]
    start_t = room["started_at"] or time.time()
    for p in players:
        solved, penalty, per = 0, 0, {}
        for pid in room["problems"]:
            subs = c.execute("SELECT verdict, passed, total, ts FROM runs WHERE room_id=? AND user_id=? AND problem_id=? "
                             "AND kind='submit' ORDER BY ts", (room["id"], p["id"], pid)).fetchall()
            wrong, ac_at, best = 0, None, 0
            for s in subs:
                best = max(best, s["passed"] or 0)
                if s["verdict"] == "AC":
                    ac_at = s["ts"]
                    break
                wrong += 1
            total = len(PROBLEMS[pid]["samples"]) + 12
            per[pid] = {"tries": len(subs), "solved": ac_at is not None, "best": best, "total": total,
                        "minute": round((ac_at - start_t) / 60) if ac_at else None}
            if ac_at:
                solved += 1
                penalty += round((ac_at - start_t) / 60) + 20 * wrong
        rows.append({"user_id": p["id"], "name": p["name"], "rating": p["rating"], "solved": solved,
                     "penalty": penalty, "problems": per})
    rows.sort(key=lambda r: (-r["solved"], r["penalty"], -sum(x["best"] for x in r["problems"].values())))
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows


# ------------------------------------------------------------------ editing
async def post_ops(request):
    c = connect()
    u = current_user(request, c)
    did = request.path_params["doc"]
    d = c.execute("SELECT * FROM docs WHERE id=?", (did,)).fetchone()
    if not d:
        return err(404, "no such editor")
    d = dict(d)
    room = check_clock(c, load_room(c, d["room_id"]))
    role = role_of(c, room["id"], u["id"])
    if not can_edit(room, role, d, u["id"]):
        return err(403, "read-only")
    limit("ops", u["id"])
    ops = (await body(request)).get("ops") or []
    if not isinstance(ops, list) or len(ops) > 20000 or not all(valid_op(o, u["id"]) for o in ops):
        return err(400, "malformed ops")
    if len(replica(c, did)) + len(ops) > MAX_CODE * 3:
        return err(413, "code too long")
    added, seq = commit_ops(c, did, ops, u["id"])
    return JSONResponse({"added": added, "seq": seq})


async def set_lang(request):
    c = connect()
    u = current_user(request, c)
    did = request.path_params["doc"]
    d = dict(c.execute("SELECT * FROM docs WHERE id=?", (did,)).fetchone() or {})
    if not d:
        return err(404, "no such editor")
    room = load_room(c, d["room_id"])
    role = role_of(c, room["id"], u["id"])
    if not can_edit(room, role, d, u["id"]):
        return err(403, "read-only")
    lang = (await body(request)).get("lang")
    if lang not in LANGUAGES:
        return err(400, "unknown language")
    c.execute("UPDATE docs SET lang=? WHERE id=?", (lang, did))
    with lock_for(did):
        text = replica(c, did).text().strip()
    # an untouched starter is swapped for the new language's starter
    if text in {s.strip() for s in STARTERS.values()} or not text:
        with lock_for(did):
            rep = replica(c, did)
            tmp = Doc.from_snapshot(f"u{u['id']}.lang{secrets.token_hex(2)}", rep.snapshot())
            ops = tmp.local_delete(0, tmp.visible_len()) + tmp.local_insert(0, STARTERS[lang])
        commit_ops(c, did, ops, u["id"])
    add_event(c, room["id"], {"type": "lang", "doc": did, "lang": lang, "by": u["name"]},
              "all" if room["mode"] in ("interview", "practice") else f"u:{d['owner_id']}")
    return JSONResponse({"ok": True})


# ------------------------------------------------------------------ running code
async def run_code(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = check_clock(c, load_room(c, rid))
    role = role_of(c, rid, u["id"])
    b = await body(request)
    d = c.execute("SELECT * FROM docs WHERE id=? AND room_id=?", (b.get("doc"), rid)).fetchone()
    if not d:
        return err(404, "no such editor")
    d = dict(d)
    if not can_edit(room, role, d, u["id"]):
        return err(403, "you can't run code here")
    kind = "submit" if b.get("kind") == "submit" else "run"
    limit("run", u["id"])
    if RUNNING.get(u["id"]):
        return err(429, "your previous run is still going")
    with lock_for(d["id"]):
        code = replica(c, d["id"]).text()
    if len(code) > MAX_CODE:
        return err(413, "code too long")
    p = PROBLEMS[d["problem_id"]]
    if kind == "run":
        tests = [(i, o, False) for i, o in p["samples"]]
        custom = b.get("input")
        if isinstance(custom, str) and custom.strip():
            tests.append((custom[:100_000], None, False))
    else:
        tests = list(tests_for(d["problem_id"]))
    public_aud = "all" if room["mode"] in ("interview", "practice") else f"u:{u['id']}"
    add_event(c, rid, {"type": "running", "user": u["name"], "user_id": u["id"], "kind": kind, "doc": d["id"]}, public_aud)
    RUNNING[u["id"]] = True
    try:
        res = await asyncio.to_thread(execute, code, d["lang"], tests, p["time_s"], 256)
    finally:
        RUNNING.pop(u["id"], None)
    now = time.time()
    rd = res.to_dict()
    rid_run = c.execute("INSERT INTO runs (room_id, doc_id, user_id, problem_id, kind, lang, code, verdict, passed, total, "
                        "result, ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (rid, d["id"], u["id"], d["problem_id"], kind, d["lang"], code, res.verdict, res.passed,
                         res.total, json.dumps(rd), now)).lastrowid
    run = {"id": rid_run, "user_id": u["id"], "doc_id": d["id"], "problem_id": d["problem_id"], "kind": kind,
           "lang": d["lang"], "verdict": res.verdict, "passed": res.passed, "total": res.total, "ts": now}
    for case in rd["cases"]:
        if case["hidden"]:
            case["input"] = case["expected"] = case["output"] = ""
    add_event(c, rid, {"type": "run", "run": {**run, "result": rd}}, public_aud)
    if room["mode"] in ("duel", "contest") and kind == "submit":
        add_event(c, rid, {"type": "progress", "user_id": u["id"], "name": u["name"], "problem_id": d["problem_id"],
                           "passed": res.passed, "total": res.total, "verdict": res.verdict})
        if room["mode"] == "duel" and res.verdict == "AC" and room["status"] == "live":
            finish(c, room, "solved", winner=u["id"])
    return JSONResponse({**run, "result": rd})


# ------------------------------------------------------------------ interviewer tools
async def reveal_hint(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = load_room(c, rid)
    role = role_of(c, rid, u["id"])
    if not can_hint(room, role) or room["status"] == "ended":
        return err(403, "only the interviewer can reveal hints")
    pid = (await body(request)).get("problem") or room["problems"][0]
    if pid not in room["problems"]:
        return err(400, "that problem isn't in this room")
    cur = c.execute("SELECT level FROM hints WHERE room_id=? AND problem_id=?", (rid, pid)).fetchone()
    lvl = min(len(PROBLEMS[pid]["hints"]), (cur["level"] if cur else 0) + 1)
    c.execute("INSERT OR REPLACE INTO hints (room_id, problem_id, level) VALUES (?, ?, ?)", (rid, pid, lvl))
    add_event(c, rid, {"type": "hint", "problem": pid, "level": lvl, "text": PROBLEMS[pid]["hints"][lvl - 1]})
    return JSONResponse({"level": lvl})


async def add_note(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = load_room(c, rid)
    role = role_of(c, rid, u["id"])
    if role not in ("interviewer", "host", "peer"):
        return err(403, "notes are for interviewers")
    limit("note", u["id"])
    text = ((await body(request)).get("text") or "").strip()[:2000]
    if not text:
        return err(400, "empty note")
    at = round(time.time() - (room["started_at"] or time.time()))
    nid = c.execute("INSERT INTO notes (room_id, user_id, text, at_s, ts) VALUES (?, ?, ?, ?, ?)",
                    (rid, u["id"], text, at, time.time())).lastrowid
    add_event(c, rid, {"type": "note", "note": {"id": nid, "text": text, "at_s": at}}, f"u:{u['id']}")
    return JSONResponse({"id": nid, "at_s": at})


RUBRIC = ("problem_solving", "code_quality", "communication", "testing")


async def scorecard(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = load_room(c, rid)
    role = role_of(c, rid, u["id"])
    if role not in ("interviewer", "peer"):
        return err(403, "only the interviewer (or a practice partner) fills the scorecard")
    b = await body(request)
    others = [m for m in member_list(c, rid) if m["id"] != u["id"] and m["role"] in ("candidate", "peer")]
    if not others:
        return err(400, "nobody to score yet")
    try:
        data = {k: max(1, min(4, int(b.get(k, 0) or 1))) for k in RUBRIC}
    except (TypeError, ValueError):
        return err(400, "scores must be numbers 1-4")
    data["recommendation"] = b.get("recommendation") if b.get("recommendation") in ("strong_no", "no", "yes", "strong_yes") else "no"
    data["summary"] = (b.get("summary") or "")[:3000]
    data["by"] = u["name"]
    c.execute("INSERT OR REPLACE INTO scorecards (room_id, author_id, about_id, data, ts) VALUES (?, ?, ?, ?, ?)",
              (rid, u["id"], others[0]["id"], json.dumps(data), time.time()))
    return JSONResponse({"ok": True})


async def end_room(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = load_room(c, rid)
    role = role_of(c, rid, u["id"])
    b = await body(request)
    if room["mode"] == "duel" and role == "player" and b.get("forfeit"):
        other = [m["id"] for m in member_list(c, rid) if m["role"] == "player" and m["id"] != u["id"]]
        if room["status"] == "live" and other:
            finish(c, room, "forfeit", winner=other[0])
        return JSONResponse({"ok": True})
    if role not in ("interviewer", "host", "peer", "solver"):
        return err(403, "only the host can end this room")
    if room["mode"] == "contest" and room["status"] == "waiting" and b.get("start"):
        start(c, room)
        return JSONResponse({"ok": True})
    finish(c, room, "ended by host")
    return JSONResponse({"ok": True})


# ------------------------------------------------------------------ live stream
def peers(rid):
    now = time.time()
    p = PRESENCE.get(rid, {})
    for s in [s for s, v in p.items() if now - v["ts"] > PRESENCE_TTL]:
        del p[s]
        PRESENCE_VER[rid] = PRESENCE_VER.get(rid, 0) + 1
    return [{"site": s, **{k: v[k] for k in ("name", "color", "anchor", "doc", "user_id")}} for s, v in p.items()]


COLORS = ["#a78bfa", "#38bdf8", "#34d399", "#fbbf24", "#f472b6", "#fb7185", "#818cf8", "#2dd4bf"]


async def presence(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    if not role_of(c, rid, u["id"]):
        return err(403, "not in this room")
    b = await body(request)
    site = str(b.get("site", ""))[:40]
    if not site.startswith(f"u{u['id']}."):
        return err(400, "bad site")
    p = PRESENCE.setdefault(rid, {})
    if b.get("leave"):
        p.pop(site, None)
    else:
        a = b.get("anchor")
        p[site] = {"name": u["name"], "user_id": u["id"], "color": COLORS[u["id"] % len(COLORS)],
                   "anchor": a if (a is None or (isinstance(a, list) and len(a) == 2)) else None,
                   "doc": str(b.get("doc", ""))[:20], "ts": time.time()}
    PRESENCE_VER[rid] = PRESENCE_VER.get(rid, 0) + 1
    return JSONResponse({"ok": True})


async def stream(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = load_room(c, rid)
    role = role_of(c, rid, u["id"])
    if not role:
        return err(403, "join the room first")
    try:
        last_ev = int(request.query_params.get("events", 0))
        cursors = {}
        for part in (request.query_params.get("docs") or "").split(",")[:50]:
            if ":" in part:
                k, v = part.split(":", 1)
                cursors[k[:20]] = int(v or 0)
    except ValueError:
        return err(400, "bad stream cursor")
    allowed = {d["id"] for d in visible_docs(c, room, u["id"], role)}
    cursors = {k: v for k, v in cursors.items() if k in allowed}
    if STREAMS.get(u["id"], 0) >= MAX_STREAMS_PER_USER:
        return err(429, "too many open tabs")

    async def gen():
        STREAMS[u["id"]] = STREAMS.get(u["id"], 0) + 1
        try:
            async for chunk in loop():
                yield chunk
        finally:
            STREAMS[u["id"]] = max(0, STREAMS.get(u["id"], 1) - 1)

    async def loop():
        nonlocal last_ev, room
        pver, tick = -1, 0
        yield "retry: 1000\n\n"
        while True:
            if tick % 10 == 0:
                room = check_clock(c, load_room(c, rid))
                vis = visible_docs(c, room, u["id"], role)
                for d in vis:
                    cursors.setdefault(d["id"], 0)
            for did, last in list(cursors.items()):
                rows = c.execute("SELECT seq, op FROM ops WHERE doc_id=? AND seq>? ORDER BY seq LIMIT 5000", (did, last)).fetchall()
                if rows:
                    cursors[did] = rows[-1]["seq"]
                    yield "data: " + json.dumps({"type": "ops", "doc": did, "seq": rows[-1]["seq"],
                                                 "ops": [json.loads(r["op"]) for r in rows]}, separators=(",", ":")) + "\n\n"
            for r in c.execute("SELECT id, audience, data FROM events WHERE room_id=? AND id>? ORDER BY id", (rid, last_ev)).fetchall():
                last_ev = r["id"]
                if audience_ok(r["audience"], u["id"], role, room):
                    yield f"id: {r['id']}\ndata: {r['data']}\n\n"
            v = PRESENCE_VER.get(rid, 0)
            ps = peers(rid)
            if v != pver:
                pver = PRESENCE_VER.get(rid, 0)
                vis = {d for d in cursors}
                yield "data: " + json.dumps({"type": "presence", "peers": [p for p in ps if p["doc"] in vis]}) + "\n\n"
            tick += 1
            if tick % 150 == 0:
                yield ": keep-alive\n\n"
            if await request.is_disconnected():
                return
            await asyncio.sleep(0.1)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------ replay + insights
async def replay(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = check_clock(c, load_room(c, rid))
    role = role_of(c, rid, u["id"])
    if not role:
        return err(403, "not in this room")
    if room["status"] != "ended" and role not in ("interviewer", "host"):
        return err(403, "the replay opens when the session ends")
    docs = visible_docs(c, room, u["id"], role)
    names = {m["id"]: m["name"] for m in member_list(c, rid)}
    out = []
    start_t = room["started_at"] or room["created_at"]
    for d in docs:
        rows = c.execute("SELECT op, user_id, ts FROM ops WHERE doc_id=? ORDER BY seq", (d["id"],)).fetchall()
        ops = []
        for r in rows:
            op = json.loads(r["op"])
            ops.append({"op": op, "ts": round(r["ts"], 3), "user": names.get(r["user_id"], "starter")})
        runs = [dict(r) for r in c.execute("SELECT id, user_id, kind, verdict, passed, total, ts FROM runs WHERE doc_id=? ORDER BY ts",
                                           (d["id"],))]
        analysis_ops = [{"ts": o["ts"], "t": o["op"]["t"], "site": o["op"]["id"][1] if o["op"]["t"] == "ins" else
                         f"u{rows[i]['user_id']}." if rows[i]["user_id"] else "srv"} for i, o in enumerate(ops)
                        if o["user"] != "starter"]
        owner = d["owner_id"]
        cand = [m for m in member_list(c, rid) if m["role"] in ("candidate",)]
        focus = owner or (cand[0]["id"] if cand else None)
        out.append({"doc": d["id"], "owner": names.get(owner) if owner else None, "problem_id": d["problem_id"],
                    "lang": d["lang"], "ops": ops, "runs": runs,
                    "insights": I.analyse(analysis_ops, runs, start_t, room["ended_at"],
                                          f"u{focus}." if focus else None)})
    notes = [dict(r) for r in c.execute("SELECT text, at_s FROM notes WHERE room_id=? AND user_id=? ORDER BY ts", (rid, u["id"]))]
    return JSONResponse({"room": {"id": rid, "title": room["title"], "mode": room["mode"], "started_at": start_t,
                                  "ended_at": room["ended_at"]}, "docs": out, "notes": notes})


async def similarity_report(request):
    c = connect()
    u = current_user(request, c)
    rid = request.path_params["id"]
    room = load_room(c, rid)
    if role_of(c, rid, u["id"]) not in ("host", "interviewer"):
        return err(403, "only the host can see the similarity report")
    names = {m["id"]: m["name"] for m in member_list(c, rid)}
    out = {}
    for pid in room["problems"]:
        latest = {}
        for r in c.execute("SELECT id, user_id, code, lang, verdict FROM runs WHERE room_id=? AND problem_id=? AND kind='submit' "
                           "ORDER BY ts", (rid, pid)):
            latest[r["user_id"]] = dict(r)
        subs = [{"id": r["id"], "user": names.get(r["user_id"]), "code": r["code"], "lang": r["lang"]} for r in latest.values()]
        pairs = P.report(subs, threshold=0.6, base=list(STARTERS.values()))
        code = {s["id"]: s["code"] for s in subs}
        for p in pairs:
            p["code_a"], p["code_b"] = code[p["a"]], code[p["b"]]
        out[pid] = {"submissions": len(subs), "pairs": pairs}
    return JSONResponse(out)


# ------------------------------------------------------------------ lobby, matchmaking, ladder
async def lobby(request):
    c = connect()
    u = current_user(request, c)
    mine = [dict(r) for r in c.execute(
        "SELECT r.id, r.mode, r.title, r.status, r.created_at, r.started_at, r.ended_at, r.winner_id, r.problems, m.role "
        "FROM rooms r JOIN members m ON m.room_id=r.id WHERE m.user_id=? ORDER BY r.created_at DESC LIMIT 30", (u["id"],))]
    for r in mine:
        r["problems"] = [PROBLEMS[p]["title"] for p in json.loads(r["problems"])]
    contests = [dict(r) for r in c.execute(
        "SELECT r.id, r.title, r.status, r.duration_s, r.started_at, r.problems, u.name host, "
        "(SELECT COUNT(*) FROM members m WHERE m.room_id=r.id AND m.role='contestant') n "
        "FROM rooms r JOIN users u ON u.id=r.host_id WHERE r.mode='contest' AND r.status!='ended' ORDER BY r.created_at DESC LIMIT 20")]
    for r in contests:
        r["problems"] = len(json.loads(r["problems"]))
    live_duels = [dict(r) for r in c.execute(
        "SELECT r.id, r.title, r.started_at, r.problems FROM rooms r WHERE r.mode='duel' AND r.status='live' "
        "ORDER BY r.started_at DESC LIMIT 10")]
    for r in live_duels:
        r["players"] = [m["name"] for m in member_list(c, r["id"]) if m["role"] == "player"]
        r["problem"] = PROBLEMS[json.loads(r["problems"])[0]]["title"]
    return JSONResponse({"me": u, "rooms": mine, "contests": contests, "live_duels": live_duels,
                         "problems": [summary(k) for k in PROBLEMS]})


def pick_problem(c, rating, users):
    """Difficulty follows the pair's average rating; prefer a problem neither player has duelled on."""
    lvl = "Easy" if rating < 1300 else "Medium" if rating < 1550 else random.choice(["Medium", "Hard"])
    pool = DUEL_POOL[lvl] or list(PROBLEMS)
    seen = set()
    for uid in users:
        for r in c.execute("SELECT r.problems FROM rooms r JOIN members m ON m.room_id=r.id WHERE m.user_id=? AND r.mode='duel' "
                           "ORDER BY r.created_at DESC LIMIT 200", (uid,)):
            seen.update(json.loads(r["problems"]))
    fresh = [p for p in pool if p not in seen]
    return random.choice(fresh or pool)


# ------------------------------------------------------------------ public pages: problems, profiles, stats
def solved_sets(c, uid):
    solved, tried = set(), set()
    for r in c.execute("SELECT problem_id, MAX(verdict='AC') ac FROM runs WHERE user_id=? AND kind='submit' GROUP BY problem_id", (uid,)):
        (solved if r["ac"] else tried).add(r["problem_id"])
    return solved, tried


def problem_stats(c):
    out = {}
    for r in c.execute("SELECT problem_id, COUNT(DISTINCT user_id) tried, COUNT(DISTINCT CASE WHEN verdict='AC' THEN user_id END) solved "
                       "FROM runs WHERE kind='submit' GROUP BY problem_id"):
        out[r["problem_id"]] = {"tried": r["tried"], "solved": r["solved"]}
    return out


async def list_problems(request):
    c = connect()
    u = optional_user(request, c)
    solved, tried = solved_sets(c, u["id"]) if u else (set(), set())
    st = problem_stats(c)
    rows = []
    for k in PROBLEMS:
        x = summary(k)
        s_ = st.get(k, {"tried": 0, "solved": 0})
        x.update(solvers=s_["solved"], acceptance=round(100 * s_["solved"] / s_["tried"]) if s_["tried"] else None,
                 status="solved" if k in solved else "tried" if k in tried else None)
        rows.append(x)
    return JSONResponse({"problems": rows, "levels": LEVELS})


async def get_problem(request):
    pid = request.path_params["id"]
    if pid not in PROBLEMS:
        return err(404, "no such problem")
    c = connect()
    u = optional_user(request, c)
    x = public(pid)
    x.pop("starters", None)
    s_ = problem_stats(c).get(pid, {"tried": 0, "solved": 0})
    x["solvers"] = s_["solved"]
    x["acceptance"] = round(100 * s_["solved"] / s_["tried"]) if s_["tried"] else None
    if u:
        solved, tried = solved_sets(c, u["id"])
        x["status"] = "solved" if pid in solved else "tried" if pid in tried else None
        x["sessions"] = [dict(r) for r in c.execute(
            "SELECT r.id, r.mode, r.status, r.created_at FROM rooms r JOIN members m ON m.room_id=r.id "
            "WHERE m.user_id=? AND r.problems LIKE ? ORDER BY r.created_at DESC LIMIT 10", (u["id"], f'%"{pid}"%'))]
    return JSONResponse(x)


async def profile(request):
    c = connect()
    name = request.path_params["username"].lower()
    r = c.execute("SELECT id, username, name, rating, duels, wins, created_at FROM users WHERE username=?", (name,)).fetchone()
    if not r:
        return err(404, "no such user")
    u = dict(r)
    solved, _ = solved_sets(c, u["id"])
    u["solved"] = {lvl: sum(1 for p in solved if p in PROBLEMS and PROBLEMS[p]["difficulty"] == lvl) for lvl in LEVELS}
    u["totals"] = {lvl: sum(1 for p in PROBLEMS.values() if p["difficulty"] == lvl) for lvl in LEVELS}
    u["solved_list"] = [summary(p) for p in PROBLEMS if p in solved]
    history, duels = [], []
    for row in c.execute("SELECT r.id, r.title, r.ended_at, r.winner_id, r.result, r.problems FROM rooms r JOIN members m ON m.room_id=r.id "
                         "WHERE m.user_id=? AND m.role='player' AND r.mode='duel' AND r.status='ended' ORDER BY r.ended_at", (u["id"],)):
        res = json.loads(row["result"] or "{}")
        ch = (res.get("ratings") or {}).get(str(u["id"]))
        if not ch:
            continue
        history.append({"t": row["ended_at"], "rating": ch[1]})
        opp = [m["name"] for m in member_list(c, row["id"]) if m["role"] == "player" and m["id"] != u["id"]]
        duels.append({"id": row["id"], "opponent": opp[0] if opp else "?", "problem": PROBLEMS.get(json.loads(row["problems"])[0], {}).get("title"),
                      "result": "draw" if row["winner_id"] is None else "won" if row["winner_id"] == u["id"] else "lost",
                      "delta": ch[1] - ch[0], "ended_at": row["ended_at"]})
    u["rating_history"] = ([{"t": u["created_at"], "rating": 1200}] if history else []) + history[-100:]
    u["recent_duels"] = duels[::-1][:15]
    u["rank"] = (c.execute("SELECT COUNT(*) FROM users WHERE duels>0 AND rating>?", (u["rating"],)).fetchone()[0] + 1) if u["duels"] else None
    return JSONResponse(u)


async def stats(request):
    c = connect()
    q = lambda sql: c.execute(sql).fetchone()[0]  # noqa: E731
    return JSONResponse({"users": q("SELECT COUNT(*) FROM users"), "problems": len(PROBLEMS),
                         "duels": q("SELECT COUNT(*) FROM rooms WHERE mode='duel' AND status='ended'"),
                         "submissions": q("SELECT COUNT(*) FROM runs WHERE kind='submit'"),
                         "live_now": q("SELECT COUNT(*) FROM rooms WHERE status='live' AND mode!='solo'")})


async def healthz(request):
    connect().execute("SELECT 1").fetchone()
    return JSONResponse({"ok": True})


async def queue(request):
    """Quick match: pair with the closest rating; the acceptable gap widens the longer you wait."""
    c = connect()
    u = current_user(request, c)
    now = time.time()
    with GUARD:
        if request.method == "DELETE":
            QUEUE.pop(u["id"], None)
            return JSONResponse({"status": "left"})
        e = QUEUE.get(u["id"])
        if e and e.get("room"):
            QUEUE.pop(u["id"], None)
            return JSONResponse({"status": "matched", "room": e["room"]})
        if not e:
            e = QUEUE[u["id"]] = {"rating": u["rating"], "since": now, "room": None, "name": u["name"]}
        for uid in [k for k, v in QUEUE.items() if not v["room"] and now - v.get("seen", v["since"]) > 20]:
            QUEUE.pop(uid, None)                      # stale: stopped polling
        e["seen"] = now
        window = 100 + 25 * (now - e["since"])
        best = None
        for uid, o in QUEUE.items():
            if uid == u["id"] or o["room"]:
                continue
            gap = abs(o["rating"] - e["rating"])
            if gap <= window + 25 * (now - o["since"]) and (best is None or gap < best[0]):
                best = (gap, uid)
        if best:
            rid = new_room_id()
            pid = pick_problem(c, (e["rating"] + QUEUE[best[1]]["rating"]) / 2, (u["id"], best[1]))
            c.execute("INSERT INTO rooms (id, mode, title, host_id, problems, created_at, duration_s) VALUES (?, 'duel', ?, ?, ?, ?, ?)",
                      (rid, f"{e['name']} vs {QUEUE[best[1]]['name']}", u["id"], json.dumps([pid]), now, DEFAULT_DURATION["duel"]))
            room = load_room(c, rid)
            for uid in (u["id"], best[1]):
                c.execute("INSERT INTO members (room_id, user_id, role, joined_at) VALUES (?, ?, 'player', ?)", (rid, uid, now))
                new_doc(c, rid, uid, pid, "python")
            start(c, room)
            QUEUE[best[1]]["room"] = rid
            QUEUE.pop(u["id"], None)
            return JSONResponse({"status": "matched", "room": rid})
        waiting = sum(1 for v in QUEUE.values() if not v["room"])
        return JSONResponse({"status": "waiting", "waited_s": round(now - e["since"]), "in_queue": waiting,
                             "window": round(window)})


async def ladder(request):
    c = connect()
    current_user(request, c)
    rows = [dict(r) for r in c.execute("SELECT id, name, username, rating, duels, wins FROM users WHERE duels>0 "
                                       "ORDER BY rating DESC LIMIT 100")]
    return JSONResponse(rows)


# ------------------------------------------------------------------ app
async def spa(request):
    if request.url.path.startswith("/api/"):
        return err(404, "not found")
    index = os.path.join(DIST, "index.html")
    if not os.path.exists(index):
        return err(404, "frontend not built")
    # stamp asset URLs with their modification time so a rebuilt frontend is
    # picked up immediately, while unchanged files stay cached
    html = open(index, encoding="utf-8").read()
    for name in ("app.js", "app.css"):
        f = os.path.join(DIST, "assets", name)
        if os.path.exists(f):
            html = html.replace(f"/assets/{name}", f"/assets/{name}?v={int(os.path.getmtime(f))}")
    return Response(html, media_type="text/html", headers={"Cache-Control": "no-cache"})


async def http_error(request, exc):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


async def server_error(request, exc):
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"error": "something went wrong on our side"}, status_code=500)


CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > MAX_BODY:
            return JSONResponse({"error": "request too large"}, status_code=413)
        resp: Response = await call_next(request)
        h = resp.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        h.setdefault("Content-Security-Policy", CSP)
        if request.url.path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")
        elif request.url.path.startswith("/assets/"):
            # index.html adds ?v=<mtime>, so a new build gets a new URL
            h.setdefault("Cache-Control", "public, max-age=31536000, immutable" if request.url.query else "no-cache")
        return resp


def warm_tests():
    """Generate every problem's hidden tests in the background so the first submit isn't slow."""
    for pid in PROBLEMS:
        try:
            tests_for(pid)
        except Exception:  # noqa: BLE001
            log.exception("test generation failed for %s", pid)


@contextlib.asynccontextmanager
async def lifespan(app):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    connect().executescript(SCHEMA)
    if os.environ.get("CODEPAIR_WARM", "1") == "1":
        threading.Thread(target=warm_tests, daemon=True).start()
    log.info("CodePair ready: %d problems, production=%s", len(PROBLEMS), PRODUCTION)
    yield


routes = [
    Route("/api/auth/register", register, methods=["POST"]),
    Route("/api/auth/login", login, methods=["POST"]),
    Route("/api/me", me),
    Route("/api/me/password", change_password, methods=["POST"]),
    Route("/api/stats", stats),
    Route("/api/problems", list_problems),
    Route("/api/problems/{id}", get_problem),
    Route("/api/users/{username}", profile),
    Route("/healthz", healthz),
    Route("/api/lobby", lobby),
    Route("/api/ladder", ladder),
    Route("/api/queue", queue, methods=["POST", "DELETE"]),
    Route("/api/rooms", create_room, methods=["POST"]),
    Route("/api/rooms/{id}", get_room),
    Route("/api/rooms/{id}/join", room_join, methods=["POST"]),
    Route("/api/rooms/{id}/run", run_code, methods=["POST"]),
    Route("/api/rooms/{id}/hint", reveal_hint, methods=["POST"]),
    Route("/api/rooms/{id}/notes", add_note, methods=["POST"]),
    Route("/api/rooms/{id}/scorecard", scorecard, methods=["POST"]),
    Route("/api/rooms/{id}/end", end_room, methods=["POST"]),
    Route("/api/rooms/{id}/presence", presence, methods=["POST"]),
    Route("/api/rooms/{id}/stream", stream),
    Route("/api/rooms/{id}/replay", replay),
    Route("/api/rooms/{id}/similarity", similarity_report),
    Route("/api/docs/{doc}/ops", post_ops, methods=["POST"]),
    Route("/api/docs/{doc}/lang", set_lang, methods=["POST"]),
]
if os.path.isdir(os.path.join(DIST, "assets")):
    routes.append(Mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets"))))
routes.append(Route("/{path:path}", spa))
app = Starlette(routes=routes, lifespan=lifespan, exception_handlers={HTTPException: http_error, Exception: server_error},
                middleware=[Middleware(SecurityHeaders), Middleware(GZipMiddleware, minimum_size=1000)])
