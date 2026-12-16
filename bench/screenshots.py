"""README screenshots (after bench/demo_setup.py; the server must use the same database)."""
import os
DEMO_PW = os.environ.get("DEMO_PASSWORD", "codepair-demo")
import os, re, sys, time
import requests
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codepair.crdt import Doc   # noqa: E402

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
OUT = os.path.join(os.path.dirname(__file__), "..", "docs")
os.makedirs(OUT, exist_ok=True)

BRACKETS = "s = input().strip()\nstack = []\npairs = {')': '(', ']': '[', '}': '{'}\nok = True\nfor ch in s:\n    if ch in '([{':\n        stack.append(ch)\n    elif not stack or stack.pop() != pairs[ch]:\n        ok = False\n        break\nprint('YES' if ok and not stack else 'NO')\n"
KADANE = "import sys\nd = sys.stdin.read().split()\nn = int(d[0])\nbest, cur = None, 0\nfor x in map(int, d[1:1 + n]):\n    cur = max(x, cur + x)\n    best = cur if best is None else max(best, cur)\nprint(best)\n"


def login(u):
    r = requests.post(f"{URL}/api/auth/login", json={"username": u, "password": DEMO_PW}).json()
    return r, {"Authorization": "Bearer " + r["token"]}


def write(h, uid, rid, doc_id, code):
    room = requests.get(f"{URL}/api/rooms/{rid}", headers=h).json()
    d = next(x for x in room["docs"] if x["id"] == doc_id)
    doc = Doc.from_snapshot(f"u{uid}.shot{time.time_ns() % 99999}", d["snapshot"])
    ops = doc.local_delete(0, doc.visible_len()) + doc.local_insert(0, code)
    requests.post(f"{URL}/api/docs/{doc_id}/ops", headers=h, json={"ops": ops})


def main():
    users = {u: login(u) for u in ["priya", "arjun", "kavya", "rohan", "sneha", "dev", "tara", "yash", "aditi", "omar"]}
    # contest: priya hosts, six people take part, one copies another
    _, hp = users["priya"]
    cid = requests.post(f"{URL}/api/rooms", headers=hp, json={"mode": "contest", "title": "MUJ Coding Club · Round 3",
                                                              "problems": ["valid-brackets", "max-subarray", "pair-sum"],
                                                              "duration_min": 90}).json()["id"]
    contestants = ["kavya", "rohan", "sneha", "tara", "yash", "aditi"]
    for u in contestants:
        requests.post(f"{URL}/api/rooms/{cid}/join", headers=users[u][1], json={})
    requests.post(f"{URL}/api/rooms/{cid}/end", headers=hp, json={"start": True})
    copied = "# solved it myself\n" + re.sub(r"\bstack\b", "stk", re.sub(r"\bpairs\b", "match", re.sub(r"\bch\b", "c", BRACKETS)))
    from plag_dataset import SOLUTIONS
    plan = {"kavya": [("valid-brackets", BRACKETS), ("max-subarray", KADANE)], "rohan": [("valid-brackets", "print('YES')\n"), ("valid-brackets", SOLUTIONS["valid-brackets"][1])],
            "sneha": [("max-subarray", SOLUTIONS["max-subarray"][1]), ("valid-brackets", SOLUTIONS["valid-brackets"][2])], "tara": [("valid-brackets", copied)], "yash": [("max-subarray", "print(0)\n")], "aditi": []}
    for u, subs in plan.items():
        me, h = users[u]
        docs = requests.get(f"{URL}/api/rooms/{cid}", headers=h).json()["docs"]
        for pid, code in subs:
            d = next(x for x in docs if x["problem_id"] == pid)
            write(h, me["user"]["id"], cid, d["id"], code)
            requests.post(f"{URL}/api/rooms/{cid}/run", headers=h, json={"doc": d["id"], "kind": "submit"})
    replay_id = next(r["id"] for r in requests.get(f"{URL}/api/lobby", headers=hp).json()["rooms"] if r["mode"] == "interview" and r["status"] == "ended")

    with sync_playwright() as pw:
        b = pw.chromium.launch()

        def page(u, w=1500, h=920):
            me, _ = users[u]
            p = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1).new_page()
            p.goto(URL)
            p.evaluate("([t,u]) => { localStorage.setItem('codepair.token', t); localStorage.setItem('codepair.user', JSON.stringify(u)); }", [me["token"], me["user"]])
            return p

        def nav(p, h, wait=1.5):
            p.goto(f"{URL}/{h}"); p.reload(); time.sleep(wait)

        anon = b.new_context(viewport={"width": 1500, "height": 920}).new_page()
        anon.goto(URL); time.sleep(3)
        anon.screenshot(path=f"{OUT}/landing.png")
        anon.screenshot(path=f"{OUT}/landing_full.png", full_page=True)
        anon.goto(f"{URL}/#/login"); time.sleep(1)
        anon.screenshot(path=f"{OUT}/login.png")

        P = page("priya")
        nav(P, "#/")
        P.screenshot(path=f"{OUT}/lobby.png")

        # live interview: the candidate is mid-way through the brute force, cursor visible to the interviewer
        _, ha = users["arjun"]
        rid = requests.post(f"{URL}/api/rooms", headers=hp, json={"mode": "interview", "problem": "pair-sum", "title": "Backend intern · round 2"}).json()["id"]
        requests.post(f"{URL}/api/rooms/{rid}/join", headers=ha, json={})
        A = page("arjun")
        nav(A, f"#/room/{rid}")
        nav(P, f"#/room/{rid}")
        A.locator("textarea").first.click()
        A.keyboard.press("Control+a")
        A.keyboard.insert_text("import sys\n\ndef main():\n    data = sys.stdin.read().split()\n    n, t = int(data[0]), int(data[1])\n    a = list(map(int, data[2:2 + n]))\n    count = 0\n    for i in range(n):\n        for j in range(i + 1, n):\n            if a[i] + a[j] == t:\n                count += 1\n    print(count)\n\nmain()\n")
        A.get_by_role("button", name="Submit").click()
        A.wait_for_selector("text=tests passed", timeout=60000)
        P.wait_for_selector("text=Time limit", timeout=20000)
        P.get_by_role("button", name="Reveal hint 1").click()
        time.sleep(0.5)
        P.get_by_placeholder("e.g. considered edge cases first…").fill("Brute force first, clear explanation")
        P.keyboard.press("Enter")
        A.locator("textarea").first.click()
        A.keyboard.press("Control+End")
        A.keyboard.press("ArrowUp"); A.keyboard.press("ArrowUp"); A.keyboard.press("End")
        time.sleep(1.5)
        P.screenshot(path=f"{OUT}/interview.png")
        A.screenshot(path=f"{OUT}/candidate.png")

        # contest host view + similarity report
        nav(P, f"#/room/{cid}", 2)
        P.screenshot(path=f"{OUT}/contest.png")
        P.get_by_role("button", name="Run similarity check").click()
        time.sleep(1.2)
        P.locator("text=Tara").first.click()
        time.sleep(0.8)
        P.screenshot(path=f"{OUT}/similarity.png")

        # replay of the finished interview
        nav(P, f"#/replay/{replay_id}", 2)
        P.locator("input[type=range]").first.evaluate("(el) => { const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; s.call(el, 300); el.dispatchEvent(new Event('input', {bubbles: true})); }")
        time.sleep(1)
        P.screenshot(path=f"{OUT}/replay.png")

        # a live duel, seen by both a player and a spectator
        K = page("kavya"); D = page("dev"); S = page("omar")
        _, hk = users["kavya"]; me_d, hd = users["dev"]
        did_room = requests.post(f"{URL}/api/rooms", headers=hk, json={"mode": "duel", "problem": "max-subarray"}).json()["id"]
        requests.post(f"{URL}/api/rooms/{did_room}/join", headers=hd, json={})
        requests.post(f"{URL}/api/rooms/{did_room}/join", headers=users["omar"][1], json={})
        ddoc = next(x for x in requests.get(f"{URL}/api/rooms/{did_room}", headers=hd).json()["docs"])
        write(hd, me_d["user"]["id"], did_room, ddoc["id"], "import sys\nd = sys.stdin.read().split()\nprint(max(map(int, d[1:])))\n")
        requests.post(f"{URL}/api/rooms/{did_room}/run", headers=hd, json={"doc": ddoc["id"], "kind": "submit"})
        nav(K, f"#/room/{did_room}")
        K.locator("textarea").first.click(); K.keyboard.press("Control+a")
        K.keyboard.insert_text("import sys\n\ndata = sys.stdin.read().split()\nn = int(data[0])\nbest, cur = None, 0\nfor x in map(int, data[1:1 + n]):\n    cur = max(x, cur + x)\n")
        K.get_by_role("button", name="▷ Run").click()
        K.wait_for_selector("text=Wrong answer", timeout=20000)
        time.sleep(0.6)
        K.screenshot(path=f"{OUT}/duel.png")
        nav(S, f"#/room/{did_room}", 2)
        S.screenshot(path=f"{OUT}/spectate.png")

        # practice: problem list, a problem page, a solved solo session, a profile
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from validate_bank import program
        from codepair.problems import PROBLEMS
        hk, uk = users["kavya"][1], users["kavya"][0]["user"]["id"]
        for pid in ["pair-sum", "valid-brackets", "rotate-array", "subarray-sum-k", "coin-change", "lru-cache"]:
            r = requests.post(f"{URL}/api/rooms", headers=hk, json={"mode": "solo", "problem": pid}).json()
            room = requests.get(f"{URL}/api/rooms/{r['id']}", headers=hk).json()
            write(hk, uk, r["id"], room["docs"][0]["id"], program(PROBLEMS[pid]) if pid != "coin-change" else "print(-1)\n")
            requests.post(f"{URL}/api/rooms/{r['id']}/run", headers=hk, json={"doc": room["docs"][0]["id"], "kind": "submit"})
            if pid == "lru-cache":
                requests.post(f"{URL}/api/rooms/{r['id']}/hint", headers=hk, json={})
                solo_id = r["id"]
        Kp = page("kavya")
        nav(Kp, "#/problems", 2)
        Kp.screenshot(path=f"{OUT}/problems.png")
        nav(Kp, "#/problem/lru-cache", 2)
        Kp.screenshot(path=f"{OUT}/problem.png")
        nav(Kp, f"#/room/{solo_id}", 2.5)
        Kp.get_by_role("button", name="Submit").click()
        Kp.wait_for_selector("text=is running the code", state="detached", timeout=30000); time.sleep(0.8)
        Kp.screenshot(path=f"{OUT}/solo.png")
        nav(Kp, "#/u/kavya", 2)
        Kp.screenshot(path=f"{OUT}/profile.png")
        m = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2).new_page()
        m.goto(URL); time.sleep(2.5)
        m.screenshot(path=f"{OUT}/mobile.png")
        b.close()
    print("ok")


if __name__ == "__main__":
    main()
