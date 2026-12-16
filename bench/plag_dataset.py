"""Independent solutions (written separately, different approaches/styles) for
four problems, used to measure false positives of the similarity checker.
Disguised copies are generated from them automatically in benchmark.py."""

SOLUTIONS = {
    "pair-sum": [
        """import sys
data = sys.stdin.read().split()
n, t = int(data[0]), int(data[1])
seen = {}
count = 0
for x in map(int, data[2:2 + n]):
    count += seen.get(t - x, 0)
    seen[x] = seen.get(x, 0) + 1
print(count)
""",
        """from collections import Counter
import sys
nums = list(map(int, sys.stdin.read().split()))
n, target = nums[0], nums[1]
c = Counter(nums[2:2 + n])
res = 0
for v, k in c.items():
    w = target - v
    if w in c:
        if v < w:
            res += k * c[w]
        elif v == w:
            res += k * (k - 1) // 2
print(res)
""",
        """def solve():
    n, t = map(int, input().split())
    arr = sorted(map(int, input().split()))
    lo, hi, total = 0, n - 1, 0
    while lo < hi:
        s = arr[lo] + arr[hi]
        if s < t:
            lo += 1
        elif s > t:
            hi -= 1
        elif arr[lo] == arr[hi]:
            m = hi - lo + 1
            total += m * (m - 1) // 2
            break
        else:
            a, b = 1, 1
            while lo + 1 < hi and arr[lo + 1] == arr[lo]:
                lo += 1; a += 1
            while hi - 1 > lo and arr[hi - 1] == arr[hi]:
                hi -= 1; b += 1
            total += a * b
            lo += 1; hi -= 1
    print(total)
solve()
""",
    ],
    "valid-brackets": [
        """s = input().strip()
stack = []
pairs = {')': '(', ']': '[', '}': '{'}
ok = True
for ch in s:
    if ch in '([{':
        stack.append(ch)
    elif not stack or stack.pop() != pairs[ch]:
        ok = False
        break
print('YES' if ok and not stack else 'NO')
""",
        """import sys
line = sys.stdin.readline().strip()
opening, closing = '([{', ')]}'
buf = []
valid = True
for c in line:
    k = opening.find(c)
    if k >= 0:
        buf.append(k)
    else:
        j = closing.index(c)
        if buf and buf[-1] == j:
            buf.pop()
        else:
            valid = False
            break
if buf:
    valid = False
print('YES' if valid else 'NO')
""",
        """def balanced(text):
    depth = []
    match = dict(zip(')]}', '([{'))
    for symbol in text:
        if symbol in match.values():
            depth.append(symbol)
            continue
        if len(depth) == 0:
            return False
        top = depth[-1]
        del depth[-1]
        if top != match[symbol]:
            return False
    return len(depth) == 0

print("YES" if balanced(input().strip()) else "NO")
""",
    ],
    "max-subarray": [
        """import sys
d = sys.stdin.read().split()
n = int(d[0])
best, cur = None, 0
for x in map(int, d[1:1 + n]):
    cur = max(x, cur + x)
    best = cur if best is None else max(best, cur)
print(best)
""",
        """import sys
vals = list(map(int, sys.stdin.read().split()))
n = vals[0]
prefix = 0
lowest = 0
answer = -10 ** 18
for v in vals[1:n + 1]:
    prefix += v
    answer = max(answer, prefix - lowest)
    lowest = min(lowest, prefix)
print(answer)
""",
        """def best_sum(a, lo, hi):
    if lo == hi:
        return a[lo], a[lo], a[lo], a[lo]
    mid = (lo + hi) // 2
    l_tot, l_pre, l_suf, l_best = best_sum(a, lo, mid)
    r_tot, r_pre, r_suf, r_best = best_sum(a, mid + 1, hi)
    tot = l_tot + r_tot
    pre = max(l_pre, l_tot + r_pre)
    suf = max(r_suf, r_tot + l_suf)
    return tot, pre, suf, max(l_best, r_best, l_suf + r_pre)

n = int(input())
arr = list(map(int, input().split()))
print(best_sum(arr, 0, n - 1)[3])
""",
    ],
    "longest-unique": [
        """s = input().strip()
last, start, best = {}, 0, 0
for i, ch in enumerate(s):
    if last.get(ch, -1) >= start:
        start = last[ch] + 1
    last[ch] = i
    best = max(best, i - start + 1)
print(best)
""",
        """text = input().strip()
window = set()
left = 0
longest = 0
for right in range(len(text)):
    while text[right] in window:
        window.remove(text[left])
        left += 1
    window.add(text[right])
    if right - left + 1 > longest:
        longest = right - left + 1
print(longest)
""",
        """import sys

def main():
    word = sys.stdin.readline().rstrip("\\n")
    pos = [-1] * 26
    lo = 0
    out = 0
    for idx, letter in enumerate(word):
        code = ord(letter) - 97
        lo = max(lo, pos[code] + 1)
        pos[code] = idx
        out = max(out, idx - lo + 1)
    print(out)

main()
""",
    ],
}
