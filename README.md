# CodePair

A real-time collaborative coding platform, built to run as a public website:

- **Practice.** 41 interview problems (14 easy, 17 medium, 10 hard), each with 12 hidden tests and 3 hints. Solve them alone, untimed, and track what you've solved on your profile.
- **Interview.** An interviewer and a candidate share one editor. Code runs in a sandbox against hidden tests. The interviewer has private notes, hints, a scorecard, and a full keystroke replay with insights afterwards.
- **Mock interview.** Two peers solve a problem together and rate each other.
- **Battle.** 1v1 duels with Elo ratings and quick-match, plus ICPC-style contests with a live leaderboard, spectators, and a plagiarism check that sees through renamed variables.

Everything is built from scratch: the shared editor (a CRDT), the sandbox, the judge, the replay system, and the similarity checker. Runtime dependencies are only `starlette`, `uvicorn` and `pyjwt` on the server, and `react` on the client.

![Landing page](docs/landing.png)

![Interview](docs/interview.png)

| | |
|---|---|
| ![Problems](docs/problems.png) | ![Solo practice](docs/solo.png) |
| ![Profile](docs/profile.png) | ![Lobby](docs/lobby.png) |
| ![Replay](docs/replay.png) | ![Duel](docs/duel.png) |
| ![Contest](docs/contest.png) | ![Similarity check](docs/similarity.png) |
| ![Candidate view](docs/candidate.png) | ![Problem page](docs/problem.png) |

## Measured results

All numbers come from `python bench/benchmark.py` (raw output in `bench/results.json`) on a 2-core cloud VM.

| What | Result |
|---|---|
| Live sync, keystroke → other screen (1 room) | p50 **57 ms**, p95 105 ms |
| Live sync with 25 rooms / 50 people typing at once | p50 **71 ms**, p95 134 ms (2,000 deliveries, none lost) |
| Browser end-to-end (Playwright, real Chromium) | typing appears for the interviewer in **0.18 s**; 0 console errors |
| Problem bank | **41 / 41** reference solutions match a brute force on 300 random inputs each and pass in the sandbox with ≥ 2.5× time to spare; **15 / 15** naive O(n²) solutions are rejected by the hidden tests |
| Replay exactness | **2,400 / 2,400** document states rebuilt exactly from the edit log (200 random two-person sessions) |
| Sandbox | **13 / 13** attacks contained (fork bomb, network, reading secrets, privilege escalation, memory/disk/output floods, …) |
| Judge throughput (14 tests per submission, 2 workers) | **138 submissions/min**; sandbox overhead ≈ 93 ms per run |
| Plagiarism: disguised copies caught | **100%** for every disguise (see below) |
| Plagiarism: false positives on independent solutions | **0 / 12** pairs |

About 50 ms of the sync latency is the server's 100 ms check interval for new edits. A push-based notifier would lower it; it is fast enough that typing feels live.

### Problem bank checks

A wrong reference solution would mark correct answers wrong, so every problem is checked before it ships (`bench/validate_bank.py`, results in `bench/bank_validation.json`):

1. **Brute-force cross-check.** Each problem has an obviously-correct slow solution next to the fast reference. They must agree on 300 random small inputs. The pytest suite repeats this with 120 inputs per problem.
2. **Fair time limits.** The reference is submitted as an ordinary Python program, the slowest language, and must pass all 14 tests in the sandbox with room to spare.
3. **Tests that bite.** For 15 problems where a tempting slow approach exists, that approach is submitted too and must fail with TLE or MLE on the large hidden tests.

### Plagiarism check vs plain text diff

There are 12 independently written solutions to 4 problems (`bench/plag_dataset.py`). Each is disguised automatically in 5 ways, 3 times each (36 copies per disguise). Copying is flagged at similarity ≥ 0.6. The baseline is Python's `difflib`, given its *best possible* threshold chosen on this same data, which is generous to it.

| Disguise | CodePair (winnowing) | Text diff baseline |
|---|---|---|
| Exact copy | 100% | 100% |
| Variables renamed | 100% | 97% |
| Comments and blank lines added | 100% | 100% |
| Renamed + comments | 100% | 72% |
| Pasted inside a longer file | 100% | 83% |
| False positives (independent pairs) | 0% | 0% |

The highest score between two genuinely different solutions was 0.455, well below the 0.6 threshold. This is a small dataset, so these numbers show the method works; they are not a guarantee at scale.

## How it works

**Shared editor.** Each editor is an RGA sequence CRDT (`backend/codepair/crdt.py`, mirrored in `frontend/src/crdt.ts`). Every character has a unique id `(site, counter)`, so two people typing at the same spot always converge to the same text with no locking. The sequence is stored in chunks of about √n, so inserts stay fast in long files. The server checks that each op's site id belongs to the user who sent it, so nobody can forge someone else's edits.

**Live updates.** Each room has one Server-Sent Events stream. It carries editor ops, presence (cursors) and room events. Events have an audience (`all`, `staff`, or `u:<id>`), so an interviewer's private notes and hidden-test details never reach the candidate.

**Sandbox.** Code runs in fresh Linux namespaces (`unshare`: no network, private mount/PID/IPC), as user `nobody`, with CPU, memory, process, file-size and file-descriptor limits. A small C helper (`vrun.c`) enforces wall time and measures CPU time and memory. Verdicts follow the usual order: CE → RE → TLE → MLE → OLE → WA → AC.

**Problems.** There are 41 problems, each with a fast reference solution, a brute-force check solution and a seeded random generator, giving 2 sample and 12 hidden tests per problem (6 small, 4 medium, 2 large enough that only the intended complexity passes). Hidden test inputs are never sent to candidates. Quick-match picks the difficulty from the two players' average rating and prefers a problem neither has duelled on.

**Replay and insights.** Every edit is logged with a timestamp, so the replay rebuilds the code at any moment exactly. It also marks:
- thinking pauses (≥ 45 s)
- pastes (≥ 40 characters arriving in a ≤ 0.35 s burst)
- runs, submits and notes

It also computes typing per minute, time to first keystroke, time to first run and time to all tests passed, and a chart of tests passed per submission.

**Similarity.** This is MOSS-style winnowing. Code is tokenised, and identifiers, numbers and strings are normalised (so renaming does nothing). Hashes of 6-token windows are taken, and the minimum hash in every 5-window range is kept as a fingerprint. Similarity is shared fingerprints ÷ the smaller set. Fingerprints from the starter code are removed first, so the template everyone receives doesn't count as copying. Matching lines are highlighted side by side.

**Battle mode.**
- Ratings use Elo, with K = 40 for a player's first 20 duels and 24 after that.
- Quick-match pairs the closest-rated players waiting in the queue, and the allowed rating gap widens the longer someone waits.
- A duel ends on the first fully accepted submission, on forfeit, or at time-up. At time-up, the player with more tests passed wins; if equal, it is a draw.
- Contests rank by problems solved, then penalty: the accept minute plus 20 for each wrong submission.

## Production features

- **Public pages:** a landing page, a problem browser (search, difficulty, topic, solved marks, solve counts), problem pages and public profiles (rating graph, solved by difficulty, recent duels). Room pages show a "use a laptop" screen on phones.
- **Accounts:**
  - passwords need 8+ characters, and common ones are rejected
  - passwords are stored with scrypt
  - login takes the same time whether or not the username exists
  - you can change your password
  - reserved usernames are blocked
- **Abuse limits:**
  - logins: 10 a minute per IP
  - sign-ups: 5 an hour per IP
  - code runs: 30 a minute per user, one at a time
  - edits are rate limited
  - open rooms: 10 per person
  - contests: 300 people at most
  - open live streams: 8 per user
  - request bodies: 2 MB at most
- **Hardening:**
  - security headers: CSP, no framing, nosniff, referrer policy
  - API responses aren't cached
  - errors are logged but never leaked to the browser
  - the server refuses to start in production without a strong secret
  - `/healthz` for monitoring
- **Fast restarts:** generated hidden tests are cached on disk, so the server is ready immediately after a restart. On the very first boot it generates them in the background (about 20 s).
- **Deployment kit** in `deploy/`:
  - one-command setup on Ubuntu 24.04
  - Caddy with automatic HTTPS
  - a systemd service that restarts on crash
  - firewall rules
  - nightly SQLite backups kept for 14 days
  - an update script

  See **[DEPLOY.md](DEPLOY.md)**.

## Run it

Needs Linux (or WSL on Windows), Python 3.11+, and root for the sandbox.

```bash
pip install -r requirements.txt
cd backend
export CODEPAIR_SECRET="$(python3 -c 'import secrets;print(secrets.token_hex(32))')"
sudo -E env "PATH=$PATH" uvicorn codepair.app:app --port 8000
```

Open http://localhost:8000.

To load demo users and history (10 users, a finished interview with replay, and 24 past duels):

```bash
python3 bench/demo_setup.py   # local demo only: password "codepair-demo" (refuses to run in production)
```

Other commands:

```bash
sudo -E env "PATH=$PATH" python3 -m pytest -q   # 72 tests: API flows, live sync, 13 sandbox attacks, judging, replay,
                                                  # similarity, Elo, all 41 problems vs brute force, rate limits, hardening
sudo python3 bench/validate_bank.py              # full problem-bank check in the sandbox (about 3 min)
python3 bench/benchmark.py                        # the numbers above
python3 bench/e2e.py http://localhost:8000        # browser test (needs Playwright)
```

The frontend is prebuilt in `frontend/dist`. To rebuild it: `cd frontend && npm install && node build.mjs`.

To put it online, see [DEPLOY.md](DEPLOY.md).

Docker: `docker compose up --build`. It needs `privileged: true` for the sandbox. Set a real `CODEPAIR_SECRET` first. The Dockerfile is provided but has not been tested; the `deploy/` scripts are the supported route.

## Layout

```
backend/codepair/
  app.py          HTTP API, SSE streams, rooms, roles, duels, contests
  crdt.py         RGA sequence CRDT
  sandbox.py      namespaces + limits; vrun.c helper
  runner.py       runs code against tests, produces verdicts
  problems.py     problem registry, test generation + disk cache, starters (original 8 problems)
  bank.py         33 more problems: reference, brute force, generator, hints, tags
  ratelimit.py    sliding-window rate limiter
  insights.py     replay analysis, Elo
  plagiarism.py   winnowing similarity
frontend/src/     React + TypeScript + Tailwind (landing, problems, profile, lobby, room, replay, editor)
deploy/           setup.sh, update.sh, backup.sh, systemd service, Caddyfile
tests/            pytest suite + sandbox attack programs
bench/            benchmark, e2e browser test, demo data, screenshots
```

## Limits

- One server process. That's fine for a class or club; scaling out would need a shared event bus such as Redis pub/sub.
- SQLite storage.
- Python, C and C++ only.
- The editor is a lightweight custom one, not Monaco.
- No email: there's no password-reset-by-email or email verification yet.
