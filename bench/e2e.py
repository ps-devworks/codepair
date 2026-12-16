"""Two- and four-browser end-to-end check (Chromium via Playwright).

    python bench/e2e.py http://127.0.0.1:8000     (after bench/demo_setup.py)
Interview: typing reaches the interviewer, remote cursor, a run's result shows
on both screens, hints reach the candidate. Duel: two players quick-match from
the lobby, one solves, both see the result and ratings move.
"""
import os
DEMO_PW = os.environ.get("DEMO_PASSWORD", "codepair-demo")
import inspect, json, os, sys, time
import requests
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from codepair import problems   # noqa: E402

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
FAST = "import sys\nd=sys.stdin.read().split();n,t=int(d[0]),int(d[1]);seen={};c=0\nfor x in map(int,d[2:2+n]):\n    c+=seen.get(t-x,0);seen[x]=seen.get(x,0)+1\nprint(c)\n"


def solution(pid):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from validate_bank import program
    return program(problems.PROBLEMS[pid])


def tok(u):
    return requests.post(f"{URL}/api/auth/login", json={"username": u, "password": DEMO_PW}).json()


def main():
    out, errors = {}, []
    with sync_playwright() as pw:
        b = pw.chromium.launch()

        def page(u):
            t = tok(u)
            ctx = b.new_context(viewport={"width": 1500, "height": 920})
            p = ctx.new_page()
            p.on("pageerror", lambda e: errors.append(f"{u}: {e}"))
            p.on("console", lambda m: m.type == "error" and errors.append(f"{u}: {m.text}"))
            p.goto(URL)
            p.evaluate("([t,u]) => { localStorage.setItem('codepair.token', t); localStorage.setItem('codepair.user', JSON.stringify(u)); }", [t["token"], t["user"]])
            return p, {"Authorization": "Bearer " + t["token"]}

        # ---------------- interview
        I, hi = page("priya")
        C, hc = page("arjun")
        rid = requests.post(f"{URL}/api/rooms", headers=hi, json={"mode": "interview", "problem": "pair-sum"}).json()["id"]
        requests.post(f"{URL}/api/rooms/{rid}/join", headers=hc, json={})
        for p in (I, C):
            p.goto(f"{URL}/#/room/{rid}"); p.reload()
            p.wait_for_selector("text=live", timeout=10000)
        C.locator("textarea").first.click()
        C.keyboard.press("Control+a")
        t0 = time.perf_counter()
        C.keyboard.insert_text(FAST)
        I.wait_for_function("() => [...document.querySelectorAll('textarea')].some(t => t.value.includes('seen.get'))", timeout=8000)
        out["typing_reaches_interviewer_s"] = round(time.perf_counter() - t0, 2)
        I.wait_for_selector(".remote-caret", timeout=8000)
        out["remote_cursor"] = I.locator(".remote-tag").first.inner_text()
        C.get_by_role("button", name="▷ Run").click()
        C.wait_for_selector("text=Accepted", timeout=20000)
        I.wait_for_selector("text=Accepted", timeout=10000)
        out["run_result_on_both_screens"] = True
        I.get_by_role("button", name="Reveal hint 1").click()
        C.wait_for_selector("text=Checking every pair", timeout=8000)
        out["hint_reaches_candidate"] = True
        I.get_by_placeholder("e.g. considered edge cases first…").fill("explained complexity clearly")
        I.keyboard.press("Enter")
        I.wait_for_selector("text=explained complexity clearly", timeout=5000)
        C.get_by_role("button", name="Submit").click()
        C.wait_for_selector("text=14/14 tests passed", timeout=30000)
        out["submit_all_tests"] = "14/14"

        # ---------------- duel via the lobby's quick match
        K, hk = page("kavya")
        D, hd = page("dev")
        for p in (K, D):
            p.goto(URL); p.reload(); p.wait_for_selector("text=Ladder")
            p.get_by_role("button", name="Duel").first.click()
            p.get_by_role("button", name="Quick match").click()
        for p in (K, D):
            p.wait_for_url("**/#/room/*", timeout=15000)
            p.wait_for_selector("text=Race", timeout=10000)
        drid = K.url.split("/room/")[1]
        out["duel_matched_same_room"] = drid == D.url.split("/room/")[1]
        pid = requests.get(f"{URL}/api/rooms/{drid}", headers=hk).json()["problems"][0]["id"]
        K.locator("textarea").first.click()
        K.keyboard.press("Control+a")
        K.keyboard.insert_text(solution(pid))
        K.get_by_role("button", name="Submit").click()
        K.wait_for_selector("text=You won.", timeout=40000)
        D.wait_for_selector("text=Kavya Iyer won.", timeout=10000)
        out["duel_result_both_sides"] = K.locator("text=You won.").inner_text()
        out["console_errors"] = errors
        b.close()
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main()
