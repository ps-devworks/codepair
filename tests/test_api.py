import json, threading, time
import pytest
from starlette.testclient import TestClient
import codepair.app as A
from codepair.crdt import Doc

GOOD = {
    "pair-sum": "import sys\nd=sys.stdin.read().split();n,t=int(d[0]),int(d[1]);s={};c=0\nfor x in map(int,d[2:2+n]):\n    c+=s.get(t-x,0);s[x]=s.get(x,0)+1\nprint(c)\n",
    "valid-brackets": "s=input().strip();st=[];m={')':'(',']':'[','}':'{'}\nok=True\nfor ch in s:\n    if ch in '([{': st.append(ch)\n    elif not st or st.pop()!=m[ch]: ok=False;break\nprint('YES' if ok and not st else 'NO')\n",
    "max-subarray": "import sys\nd=sys.stdin.read().split();n=int(d[0]);b=None;c=0\nfor x in map(int,d[1:1+n]):\n    c=max(x,c+x);b=c if b is None else max(b,c)\nprint(b)\n",
}
WRONG = "print(0)\n"


@pytest.fixture(scope="module")
def cl():
    with TestClient(A.app) as c:
        yield c


def user(cl, name):
    r = cl.post("/api/auth/register", json={"username": name, "password": "secret-pass-1", "name": name.title()}).json()
    return {"Authorization": "Bearer " + r["token"]}, r["user"]["id"]


def write_code(cl, h, uid, room_id, doc_id, code, tag="a"):
    """Replace the editor's contents the way a browser tab would: through CRDT ops."""
    room = cl.get(f"/api/rooms/{room_id}", headers=h).json()
    d = next(x for x in room["docs"] if x["id"] == doc_id)
    doc = Doc.from_snapshot(f"u{uid}.{tag}{time.time_ns() % 10000}", d["snapshot"])
    ops = doc.local_delete(0, doc.visible_len()) + doc.local_insert(0, code)
    r = cl.post(f"/api/docs/{doc_id}/ops", headers=h, json={"ops": ops})
    assert r.status_code == 200, r.text
    return doc


def test_interview_flow(cl):
    hi, ui = user(cl, "interviewer1")
    hc, uc = user(cl, "candidate1")
    hx, _ = user(cl, "stranger1")
    rid = cl.post("/api/rooms", headers=hi, json={"mode": "interview", "problem": "pair-sum"}).json()["id"]
    assert cl.get(f"/api/rooms/{rid}", headers=hi).json()["status"] == "waiting"
    assert cl.post(f"/api/rooms/{rid}/join", headers=hc, json={}).json()["role"] == "candidate"
    assert cl.post(f"/api/rooms/{rid}/join", headers=hx, json={}).status_code == 409          # one candidate per interview
    room = cl.get(f"/api/rooms/{rid}", headers=hc).json()
    assert room["status"] == "live" and len(room["docs"]) == 1
    assert room["problems"][0]["hints"] == []                     # candidate sees no hints yet
    doc = room["docs"][0]["id"]
    write_code(cl, hc, uc, rid, doc, WRONG)
    r = cl.post(f"/api/rooms/{rid}/run", headers=hc, json={"doc": doc, "kind": "run", "input": "3 4\n1 3 2\n"}).json()
    assert r["verdict"] == "WA" and r["result"]["cases"][-1]["verdict"] == "OK"                # custom input just shows output
    cl.post(f"/api/rooms/{rid}/hint", headers=hi, json={})
    assert cl.post(f"/api/rooms/{rid}/hint", headers=hc, json={}).status_code == 403
    assert len(cl.get(f"/api/rooms/{rid}", headers=hc).json()["problems"][0]["hints"]) == 1
    cl.post(f"/api/rooms/{rid}/notes", headers=hi, json={"text": "started with brute force"})
    assert "notes" not in cl.get(f"/api/rooms/{rid}", headers=hc).json()
    write_code(cl, hc, uc, rid, doc, GOOD["pair-sum"], "b")
    r = cl.post(f"/api/rooms/{rid}/run", headers=hc, json={"doc": doc, "kind": "submit"}).json()
    assert r["verdict"] == "AC" and r["passed"] == r["total"] == 14
    assert all(c["input"] == "" for c in r["result"]["cases"] if c["hidden"])              # hidden tests stay hidden
    assert cl.post(f"/api/rooms/{rid}/scorecard", headers=hc, json={}).status_code == 403
    cl.post(f"/api/rooms/{rid}/scorecard", headers=hi, json={"problem_solving": 4, "code_quality": 3, "communication": 3,
                                                             "testing": 2, "recommendation": "yes", "summary": "solid"})
    assert cl.get(f"/api/rooms/{rid}/replay", headers=hc).status_code == 403                # not until it ends
    cl.post(f"/api/rooms/{rid}/end", headers=hi, json={})
    rp = cl.get(f"/api/rooms/{rid}/replay", headers=hc).json()["docs"][0]
    final = Doc("view")
    for o in rp["ops"]:
        final.apply(o["op"])
    assert final.text() == GOOD["pair-sum"]                                                  # replay rebuilds the code exactly
    ins = rp["insights"]
    assert ins["runs"] == 1 and ins["submissions"] == 1 and ins["first_pass_s"] is not None
    assert ins["pastes"]                                                                     # whole-file insert counts as a paste
    assert cl.post(f"/api/docs/{doc}/ops", headers=hc, json={"ops": []}).status_code == 403  # ended: read-only


def test_ops_validation(cl):
    hi, ui = user(cl, "interviewer2")
    hc, uc = user(cl, "candidate2")
    rid = cl.post("/api/rooms", headers=hi, json={"mode": "interview", "problem": "lis"}).json()["id"]
    cl.post(f"/api/rooms/{rid}/join", headers=hc, json={})
    doc = cl.get(f"/api/rooms/{rid}", headers=hc).json()["docs"][0]["id"]
    spoof = {"t": "ins", "id": [10 ** 6, f"u{ui}.x"], "after": None, "ch": "z"}               # pretending to be the interviewer
    assert cl.post(f"/api/docs/{doc}/ops", headers=hc, json={"ops": [spoof]}).status_code == 400
    hs, _ = user(cl, "nosy2")
    assert cl.post(f"/api/docs/{doc}/ops", headers=hs, json={"ops": []}).status_code == 403
    assert cl.get(f"/api/rooms/{rid}/stream", headers=hs).status_code == 403


def test_duel_quick_match_and_elo(cl):
    ha, ua = user(cl, "duela")
    hb, ub = user(cl, "duelb")
    hs, _ = user(cl, "watcher")
    assert cl.post("/api/queue", headers=ha).json()["status"] == "waiting"
    m = cl.post("/api/queue", headers=hb).json()
    assert m["status"] == "matched"
    rid = m["room"]
    assert cl.post("/api/queue", headers=ha).json() == {"status": "matched", "room": rid}
    ra = cl.get(f"/api/rooms/{rid}", headers=ha).json()
    assert ra["status"] == "live" and len(ra["docs"]) == 1 and ra["docs"][0]["owner_id"] == ua   # can't see the opponent's code
    assert cl.post(f"/api/rooms/{rid}/join", headers=hs, json={}).json()["role"] == "spectator"
    assert len(cl.get(f"/api/rooms/{rid}", headers=hs).json()["docs"]) == 2                      # spectators see both
    pid = ra["problems"][0]["id"]
    code = GOOD.get(pid, A.PROBLEMS[pid]["ref"].__name__)
    da = ra["docs"][0]["id"]
    db = next(d for d in cl.get(f"/api/rooms/{rid}", headers=hs).json()["docs"] if d["owner_id"] == ub)["id"]
    assert cl.post(f"/api/docs/{db}/ops", headers=ha, json={"ops": []}).status_code == 403       # can't type in theirs
    write_code(cl, hb, ub, rid, db, WRONG)
    cl.post(f"/api/rooms/{rid}/run", headers=hb, json={"doc": db, "kind": "submit"})
    solution = GOOD.get(pid) or ref_program(pid)
    write_code(cl, ha, ua, rid, da, solution)
    r = cl.post(f"/api/rooms/{rid}/run", headers=ha, json={"doc": da, "kind": "submit"}).json()
    assert r["verdict"] == "AC"
    room = cl.get(f"/api/rooms/{rid}", headers=ha).json()
    assert room["status"] == "ended" and room["winner_id"] == ua
    me_a = cl.get("/api/me", headers=ha).json()
    me_b = cl.get("/api/me", headers=hb).json()
    assert me_a["rating"] > 1200 > me_b["rating"] and me_a["wins"] == 1
    assert [r["id"] for r in cl.get("/api/ladder", headers=ha).json()][:2] == [ua, ub] or me_a["rating"] > me_b["rating"]


def ref_program(pid):
    """A Python program wrapping the trusted reference solution (for problems GOOD lacks)."""
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bench"))
    from validate_bank import program
    return program(A.PROBLEMS[pid])


def test_contest_standings_and_similarity(cl):
    hh, uh = user(cl, "host3")
    rid = cl.post("/api/rooms", headers=hh, json={"mode": "contest", "problems": ["valid-brackets", "max-subarray"],
                                                   "duration_min": 30}).json()["id"]
    people = [user(cl, f"contestant3{x}") for x in "abc"]
    for h, _ in people:
        assert cl.post(f"/api/rooms/{rid}/join", headers=h, json={}).json()["role"] == "contestant"
    h0, u0 = people[0]
    d0 = cl.get(f"/api/rooms/{rid}", headers=h0).json()["docs"]
    assert len(d0) == 2
    assert cl.post(f"/api/docs/{d0[0]['id']}/ops", headers=h0, json={"ops": []}).status_code == 403   # not started yet
    cl.post(f"/api/rooms/{rid}/end", headers=hh, json={"start": True})

    def solve(i, pid, code):
        h, u = people[i]
        d = next(x for x in cl.get(f"/api/rooms/{rid}", headers=h).json()["docs"] if x["problem_id"] == pid)
        write_code(cl, h, u, rid, d["id"], code, f"c{i}")
        return cl.post(f"/api/rooms/{rid}/run", headers=h, json={"doc": d["id"], "kind": "submit"}).json()["verdict"]

    assert solve(0, "valid-brackets", GOOD["valid-brackets"]) == "AC"
    assert solve(0, "max-subarray", GOOD["max-subarray"]) == "AC"
    assert solve(1, "valid-brackets", WRONG) == "WA"
    import re
    copied = "# my own work\n" + re.sub(r"\bst\b", "stack", re.sub(r"\bok\b", "good", re.sub(r"\bch\b", "c", GOOD["valid-brackets"])))
    assert solve(1, "valid-brackets", copied) == "AC"
    rows = cl.get(f"/api/rooms/{rid}", headers=hh).json()["standings"]
    assert [r["user_id"] for r in rows[:2]] == [u0, people[1][1]]
    assert rows[0]["solved"] == 2 and rows[1]["solved"] == 1 and rows[1]["penalty"] >= 20      # +20 for the wrong try
    assert cl.get(f"/api/rooms/{rid}/similarity", headers=h0).status_code == 403
    sim = cl.get(f"/api/rooms/{rid}/similarity", headers=hh).json()
    pairs = sim["valid-brackets"]["pairs"]
    assert pairs and pairs[0]["score"] >= 0.8 and {pairs[0]["user_a"], pairs[0]["user_b"]} == {"Contestant3A", "Contestant3B"}


@pytest.fixture(scope="module")
def live_url():
    import socket, uvicorn
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    server = uvicorn.Server(uvicorn.Config(A.app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True


def test_live_sync_between_two_people(cl, live_url):
    import requests
    hi, ui = user(cl, "interviewer4")
    hc, uc = user(cl, "candidate4")
    rid = cl.post("/api/rooms", headers=hi, json={"mode": "interview", "problem": "pair-sum"}).json()["id"]
    cl.post(f"/api/rooms/{rid}/join", headers=hc, json={})
    room = cl.get(f"/api/rooms/{rid}", headers=hi).json()
    doc = room["docs"][0]
    cand = Doc.from_snapshot(f"u{uc}.live", doc["snapshot"])
    sent = {}

    def typer():
        time.sleep(0.4)
        sent["t"] = time.perf_counter()
        requests.post(f"{live_url}/api/docs/{doc['id']}/ops", headers=hc, json={"ops": cand.local_insert(0, "# hi\n")})
    threading.Thread(target=typer).start()
    url = f"{live_url}/api/rooms/{rid}/stream?events={room['last_event']}&docs={doc['id']}:{doc['seq']}"
    with requests.get(url, headers=hi, stream=True, timeout=10) as r:
        for line in r.iter_lines(decode_unicode=True):
            if line and line.startswith("data: "):
                e = json.loads(line[6:])
                if e["type"] == "ops":
                    assert "".join(o["ch"] for o in e["ops"]) == "# hi\n"
                    assert time.perf_counter() - sent["t"] < 1.0
                    break
