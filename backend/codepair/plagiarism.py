"""Code similarity that survives the usual disguises.

Same idea as Stanford's MOSS:
  1. tokenize, dropping comments/whitespace, and normalise every identifier to
     `V` and every literal to `N`/`S`, so renaming variables or changing
     constants changes nothing;
  2. hash every run of K consecutive tokens (k-grams);
  3. winnowing: in each window of W hashes keep the smallest. This keeps a
     guaranteed sample of fingerprints: any shared run of ≥ W + K − 1 tokens
     is detected, while the fingerprint set stays small;
  4. similarity = shared fingerprints / fingerprints of the smaller program,
     which also catches code pasted inside a longer file.

Reordering functions changes nothing either: fingerprints are a set.
"""
import hashlib
import re

K, W = 6, 5

KEYWORDS = set("""auto break case char const continue default do double else enum extern float for goto if inline int long
register return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false
class public private protected template typename namespace using new delete this virtual operator nullptr vector
string map set pair auto cin cout endl include define
def lambda in is not and or None True False elif pass import from as with yield try except finally raise global
nonlocal assert del print range len int str list dict set tuple""".split())

TOKEN = re.compile(r"""
    (?P<comment>//[^\n]*|/\*.*?\*/|\#(?!include)[^\n]*)
  | (?P<pre>\#include[^\n]*)
  | (?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<num>\d+\.?\d*(?:[eE][+-]?\d+)?[uUlLfF]*)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op><<=|>>=|\*\*=|//=|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|::|[^\s\w])
""", re.S | re.X)


def tokens(code):
    """[(token, line)] with identifiers → V, numbers → N, strings → S."""
    out = []
    for m in TOKEN.finditer(code):
        kind = m.lastgroup
        if kind in ("comment", "pre"):
            continue
        line = code.count("\n", 0, m.start()) + 1
        t = m.group()
        if kind == "id":
            t = t if t in KEYWORDS else "V"
        elif kind == "num":
            t = "N"
        elif kind == "str":
            t = "S"
        elif t in ";{}":                 # C/C++ punctuation that Python lacks: ignore
            continue
        out.append((t, line))
    return out


def fingerprints(code):
    """{hash: (first_line, last_line)} chosen by winnowing."""
    toks = tokens(code)
    grams = []
    for i in range(len(toks) - K + 1):
        h = int.from_bytes(hashlib.blake2b(" ".join(t for t, _ in toks[i:i + K]).encode(), digest_size=8).digest(), "big")
        grams.append((h, toks[i][1], toks[i + K - 1][1]))
    if not grams:
        return {}
    fp = {}
    last = None
    for i in range(max(1, len(grams) - W + 1)):
        win = grams[i:i + W]
        j = min(range(len(win)), key=lambda k: (win[k][0], -k))      # rightmost minimum
        pick = i + j
        if pick != last:
            h, a, b = grams[pick]
            fp.setdefault(h, (a, b))
            last = pick
    return fp


def similarity(a, b, fa=None, fb=None, base=()):
    """base: starter/template code everyone was given; its fingerprints don't count."""
    fa = fa if fa is not None else fingerprints(a)
    fb = fb if fb is not None else fingerprints(b)
    for code in base:
        for h in fingerprints(code):
            fa.pop(h, None)
            fb.pop(h, None)
    if not fa or not fb:
        return 0.0, []
    shared = set(fa) & set(fb)
    score = len(shared) / min(len(fa), len(fb))
    lines = sorted({(fa[h][0], fa[h][1], fb[h][0], fb[h][1]) for h in shared})
    return round(score, 3), merge_ranges(lines)


def merge_ranges(pairs):
    """Shared fingerprints → a few (a_from, a_to, b_from, b_to) line ranges for the UI."""
    out = []
    for a1, a2, b1, b2 in pairs:
        if out and a1 <= out[-1][1] + 1 and abs(b1 - out[-1][3]) <= 2:
            o = out[-1]
            out[-1] = (o[0], max(o[1], a2), min(o[2], b1), max(o[3], b2))
        else:
            out.append((a1, a2, b1, b2))
    return out[:12]


def report(subs, threshold=0.5, base=()):
    """subs: [{id, user, code, lang}] → pairs at or above the threshold, most similar first."""
    skip = set()
    for code in base:
        skip |= set(fingerprints(code))
    fps = [{h: v for h, v in fingerprints(s["code"]).items() if h not in skip} for s in subs]
    pairs = []
    for i in range(len(subs)):
        for j in range(i + 1, len(subs)):
            if subs[i]["user"] == subs[j]["user"]:
                continue
            score, ranges = similarity(subs[i]["code"], subs[j]["code"], fps[i], fps[j])
            if score >= threshold:
                pairs.append({"a": subs[i]["id"], "b": subs[j]["id"], "user_a": subs[i]["user"],
                              "user_b": subs[j]["user"], "score": score, "ranges": ranges})
    return sorted(pairs, key=lambda p: -p["score"])
