"""Compare two versions of a file by what they mean.

Every rule is a small pattern machine. All machines run side by side, held in one whole number, one bit
for each place in a rule. Walking through every state that some address can reach shows each way in which
the two versions can disagree, with a short address for it. When the walk ends, nothing was missed.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .reader import NOT_IN_URLS, UNRESERVED, Robots, Rule

WORK = 40_000_000  # steps times rules, more for long rules: some 10 seconds
HEXES = "0123456789ABCDEF"


@dataclass(frozen=True)
class Change:
    opened: bool  # True: blocked before and allowed now
    path: str
    old: Rule | None
    new: Rule | None


@dataclass(frozen=True)
class Outcome:
    bots: tuple[str, ...]  # "*" stands for every robot that neither file names
    changes: tuple[Change, ...]
    complete: bool
    states: int


class Side:
    """The rules of one version, laid out in the bits from `base` on."""

    def __init__(self, rules: list[Rule], base: int, steps: dict[str, int]):
        self.star = self.keep = self.start = 0
        self.items = []  # (weight, allow, rule, final bit, all bits, only at the end)
        for r in rules:
            p, exact = r.pattern, r.pattern.endswith("$")
            p = p[:-1] if exact else p
            while "**" in p:
                p = p.replace("**", "*")
            for i, c in enumerate(p):
                if c == "*":
                    self.star |= 1 << base + i
                else:
                    steps[c] = steps.get(c, 0) | 1 << base + i
            final = 1 << base + len(p)
            if not exact:
                self.keep |= final
            self.start |= 1 << base
            self.items.append((r.weight, r.allow, r, final, (final << 1) - (1 << base), exact))
            base += len(p) + 1
        self.items.sort(key=lambda x: (-x[0], not x[1], x[2].line))
        self.base = base

    def trim(self, s: int) -> int:
        """Forget what can't change the answer any more: all rules below one that fits for good."""
        out = 0
        for *_, final, bits, exact in self.items:
            if not exact and s & final:
                return out | final
            out |= s & bits
        return out

    def answer(self, s: int) -> Rule | None:
        return next((x[2] for x in self.items if s & x[3]), None)


def changes(old: list[Rule], new: list[Rule], google: bool) -> tuple[list[Change], bool, int]:
    if [(r.allow, r.pattern) for r in old] == [(r.allow, r.pattern) for r in new]:
        return [], True, 0
    if not google:  # the standard: robots.txt itself is always open
        free = Rule(0, True, "/robots.txt$", "")
        old, new = [*old, free], [*new, free]
    steps: dict[str, int] = {}
    a = Side([r for r in old if r.pattern], 0, steps)
    b = Side([r for r in new if r.pattern], a.base, steps)
    top = {r for r in (old + new) if r.line == 0}
    for side in (a, b):  # that rule goes first, whatever its length
        side.items.sort(key=lambda x: x[2] not in top)
    star, keep = a.star | b.star, a.keep | b.keep

    legal = [c for c in steps if c not in NOT_IN_URLS and c not in "#%" and (google or c not in "$*")]
    spare = next((c for c in "xyzwvutsrqponmlkjihgXYZWVUTSRQPONMLKJIHG-_~" if c not in steps), None)
    letters = sorted({*legal, *([spare] if spare else [])}, key=lambda c: (not c.isalnum(), c))
    hexes = [c for c in HEXES + ("abcdef" if google else "") if c in steps]
    hexes += [c for c in HEXES if c not in steps][:16]
    percent = "%" in steps

    def close(s: int) -> int:
        return s | (s & star) << 1

    def step(s: int, c: str) -> int:
        s = close((s & steps.get(c, 0)) << 1 | s & (star | keep))
        return a.trim(s) | b.trim(s)

    first = step(close(a.start | b.start), "/")
    seen, queue, found, ends = {(first, "")}, deque([(first, "", "/")]), {}, a.keep | b.keep
    left = int(WORK / (len(a.items) + len(b.items) + 1) / (1 + b.base / 2000))
    while queue:
        s, phase, path = queue.popleft()
        if not phase:
            x, y = a.answer(s), b.answer(s)
            if (x is None or x.allow) != (y is None or y.allow):
                key = (x, None) if x and not x.allow else (None, y)
                found.setdefault(key, Change(key[0] is not None, path, x, y))
            if not s & ~ends:
                continue
            nexts = [(c, "") for c in letters] + ([("%", "%")] if percent else [])
        elif phase == "%":
            nexts = [(c, "%" + c) for c in hexes]
        else:
            nexts = [(c, "") for c in hexes if google or chr(int(phase[1] + c, 16)) not in UNRESERVED]
        left -= len(nexts)
        if left < 0:
            return list(found.values()), False, len(seen)
        for c, p in nexts:
            t = step(s, c)
            if (t, p) not in seen:
                seen.add((t, p))
                queue.append((t, p, path + c))
    return list(found.values()), True, len(seen)


def nicer(old: Robots, new: Robots, bot: str, c: Change) -> Change:
    """The walk prefers short addresses such as //print. Show /x/print if the answers stay the same."""
    path = c.path.replace("//", "/x/").replace("/.", "/x.")
    if path != c.path:
        a, b = (f.decide(bot, "http://x" + path) for f in (old, new))
        same = lambda d, r: (d.rule and d.rule.line) == (r and r.line or None)
        if a.allowed != b.allowed and b.allowed == c.opened and same(a, c.old) and same(b, c.new):
            return Change(c.opened, path, c.old, c.new)
    return c


def compare(old: Robots, new: Robots, bots: list[str] | None = None) -> list[Outcome]:
    """What changes for every robot named in either file, and for all others ("*")."""
    def ready(f: Robots, bot: str) -> list[Rule]:
        rules = f.rules(bot)[1]
        return rules + [a for r in rules if (a := f.also(r))]

    done: dict[tuple, list] = {}
    for bot in bots or [*sorted({*old.bots(), *new.bots()}), "*"]:
        x, y = ready(old, bot), ready(new, bot)
        key = (tuple(x), tuple(y))
        if key not in done:
            c, whole, n = changes(x, y, old.google)
            done[key] = [[], ([nicer(old, new, bot, d) for d in c], whole, n)]
        done[key][0].append(bot)
    return [Outcome(tuple(names), tuple(sorted(c, key=lambda c: (c.opened, (c.old or c.new).line if c.opened else c.new.line))), whole, n) for names, (c, whole, n) in done.values()]
