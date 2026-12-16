"""Public-site features and production hardening."""
import random

import pytest
from starlette.testclient import TestClient

import codepair.app as A
from codepair.problems import DUEL_POOL, LEVELS, PROBLEMS
from test_api import GOOD, WRONG, user, write_code


@pytest.fixture(scope="module")
def cl():
    with TestClient(A.app) as c:
        yield c


# ---------------------------------------------------------------- problem bank
def test_bank_size_and_shape():
    assert len(PROBLEMS) >= 40
    counts = {lvl: sum(p["difficulty"] == lvl for p in PROBLEMS.values()) for lvl in LEVELS}
    assert all(n >= 10 for n in counts.values()), counts
    for pid, p in PROBLEMS.items():
        assert len(p["hints"]) == 3 and len(p["samples"]) == 2 and p["tags"] and p["minutes"] > 0, pid
        assert all(o.strip() for _, o in p["samples"]), pid
    assert all(DUEL_POOL[lvl] for lvl in LEVELS)


@pytest.mark.parametrize("pid", list(PROBLEMS))
def test_reference_matches_brute_force(pid):
    """Every reference solution agrees with an obviously-correct slow one on random small inputs."""
    p = PROBLEMS[pid]
    rng = random.Random(hash(pid) % 1000)
    for _ in range(120):
        inp = p["gen"](rng, "small")
        assert p["ref"](inp).split() == p["brute"](inp).split(), (pid, inp)


# ---------------------------------------------------------------- public pages
def test_problem_list_and_detail_are_public(cl):
    r = cl.get("/api/problems").json()
    assert len(r["problems"]) == len(PROBLEMS) and r["problems"][0]["difficulty"] == "Easy"
    d = cl.get("/api/problems/lru-cache").json()
    assert d["title"] == "LRU Cache" and "ref" not in d and "hints" not in d and len(d["samples"]) == 2
    assert cl.get("/api/problems/nope").status_code == 404
    assert cl.get("/api/stats").json()["problems"] == len(PROBLEMS)
    assert cl.get("/healthz").json() == {"ok": True}


def test_solo_practice_and_profile(cl):
    h, uid = user(cl, "solo1")
    hx, _ = user(cl, "nosy1")
    r = cl.post("/api/rooms", headers=h, json={"mode": "solo", "problem": "pair-sum"}).json()
    assert cl.post("/api/rooms", headers=h, json={"mode": "solo", "problem": "pair-sum"}).json() == {"id": r["id"], "resumed": True}
    room = cl.get(f"/api/rooms/{r['id']}", headers=h).json()
    assert room["status"] == "live" and room["role"] == "solver" and room["problems"][0]["hints"] == []
    assert cl.post(f"/api/rooms/{r['id']}/join", headers=hx, json={}).status_code == 403     # private
    assert cl.post(f"/api/rooms/{r['id']}/hint", headers=h, json={}).json()["level"] == 1    # hints on demand
    doc = room["docs"][0]["id"]
    write_code(cl, h, uid, r["id"], doc, WRONG)
    assert cl.post(f"/api/rooms/{r['id']}/run", headers=h, json={"doc": doc, "kind": "submit"}).json()["verdict"] == "WA"
    assert cl.get("/api/problems/pair-sum", headers=h).json()["status"] == "tried"
    write_code(cl, h, uid, r["id"], doc, GOOD["pair-sum"], "b")
    assert cl.post(f"/api/rooms/{r['id']}/run", headers=h, json={"doc": doc, "kind": "submit"}).json()["verdict"] == "AC"
    lst = {p["id"]: p for p in cl.get("/api/problems", headers=h).json()["problems"]}
    assert lst["pair-sum"]["status"] == "solved" and lst["pair-sum"]["acceptance"] is not None
    prof = cl.get("/api/users/solo1").json()
    assert prof["solved"]["Easy"] == 1 and prof["solved_list"][0]["id"] == "pair-sum" and "password_hash" not in prof
    assert cl.get("/api/users/nobody-here").status_code == 404


# ---------------------------------------------------------------- hardening
def test_password_and_username_rules(cl):
    bad = [({"username": "ab", "password": "long-enough-1"}, 400), ({"username": "admin", "password": "long-enough-1"}, 400),
           ({"username": "okname", "password": "short"}, 400), ({"username": "okname", "password": "password"}, 400),
           ({"username": "okname", "password": "okname"}, 400), ({"username": "名前", "password": "long-enough-1"}, 400)]
    for b, code in bad:
        assert cl.post("/api/auth/register", json=b).status_code == code, b
    assert cl.post("/api/auth/register", json=[1, 2]).status_code == 400
    assert cl.post("/api/auth/register", content=b"{not json").status_code == 400
    h, _ = user(cl, "pwchanger")
    assert cl.post("/api/me/password", headers=h, json={"old": "wrong", "new": "brand-new-pass"}).status_code == 403
    assert cl.post("/api/me/password", headers=h, json={"old": "secret-pass-1", "new": "brand-new-pass"}).status_code == 200
    assert cl.post("/api/auth/login", json={"username": "pwchanger", "password": "brand-new-pass"}).status_code == 200


def test_rate_limits(cl):
    A.LIMITS.enabled = True
    A.LIMITS.reset()
    try:
        codes = [cl.post("/api/auth/login", json={"username": "x", "password": "y"}).status_code for _ in range(12)]
        assert codes[:10] == [401] * 10 and codes[10:] == [429, 429]
    finally:
        A.LIMITS.enabled = False
        A.LIMITS.reset()


def test_security_headers_and_limits(cl):
    r = cl.get("/")
    for k in ("x-content-type-options", "x-frame-options", "content-security-policy", "referrer-policy"):
        assert k in r.headers
    assert cl.get("/api/stats").headers["cache-control"] == "no-store"
    assert r.headers["cache-control"] == "no-cache" and "/assets/app.js?v=" in r.text      # new builds show up at once
    big = b'{"username": "' + b"a" * (A.MAX_BODY + 10) + b'"}'
    assert cl.post("/api/auth/login", content=big, headers={"content-type": "application/json"}).status_code == 413
    h, _ = user(cl, "roomhog")
    codes = [cl.post("/api/rooms", headers=h, json={"mode": "interview", "problem": "pair-sum"}).status_code
             for _ in range(A.MAX_OPEN_ROOMS + 1)]
    assert codes[:A.MAX_OPEN_ROOMS] == [200] * A.MAX_OPEN_ROOMS and codes[-1] == 429
    assert cl.post("/api/rooms", headers=h, json={"mode": "interview", "problem": "pair-sum", "duration_min": "x"}).status_code in (400, 429)


def test_production_requires_secret(monkeypatch):
    monkeypatch.setattr(A, "PRODUCTION", True)
    monkeypatch.setenv("CODEPAIR_SECRET", "too-short")
    with pytest.raises(SystemExit):
        A._secret()
