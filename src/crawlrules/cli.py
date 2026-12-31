from __future__ import annotations

import argparse
import json
import platform
import re
import sys
from pathlib import Path
from urllib.robotparser import RobotFileParser

from .compare import Outcome, compare
from .reader import Decision, Robots, Rule, shown


def read(name: str) -> bytes:
    try:
        return sys.stdin.buffer.read() if name == "-" else Path(name).read_bytes()
    except OSError as e:
        sys.exit(f"crawlrules: cannot read {name}: {e.strerror}")


def told(r: Rule | None) -> str:
    return f"line {r.line}, {r.text()}" if r else "no rule"


def python_says(body: bytes, bot: str, url: str) -> bool | None:
    try:
        p = RobotFileParser()
        p.parse(body.decode("utf-8", "replace").splitlines())
        return p.can_fetch(bot, url)
    except Exception:
        return None


def rule_json(r: Rule | None) -> dict | None:
    return r and {"line": r.line, "allow": r.allow, "rule": r.text()}


def decision_json(d: Decision) -> dict:
    return {"allowed": d.allowed, "decided_by": rule_json(d.rule), "why": d.why, "group": d.group and shown(d.group), "also_fit": [rule_json(r) for r in d.beaten]}


def outcome_json(o: Outcome) -> dict:
    return {"robots": [shown(b) for b in o.bots], "complete": o.complete, "states": o.states,
            "changes": [{"now": "open" if c.opened else "blocked", "example": shown(c.path), "before": rule_json(c.old), "after": rule_json(c.new)} for c in o.changes]}


def check(a) -> int:
    body = read(a.file)
    f, rows, blocked = Robots(body, a.google), [], False
    for url in a.url:
        d, py = f.decide(a.robot, url), python_says(body, a.robot, url)
        blocked |= not d.allowed
        rows.append({"address": url} | decision_json(d) | {"python": py})
        if a.json:
            continue
        print(f"{'allowed' if d.allowed else 'BLOCKED'}  {shown(url.encode('utf-8', 'replace').decode('latin-1'))}")
        print(f"    {told(d.rule)}: {d.why}" if d.rule else f"    {d.why}")
        for r in d.beaten[:5]:
            print(f"    also fits: {told(r)}")
        if d.group == "*":
            print("    the file doesn't name this robot, so the rules for * count")
        if py is not None and py != d.allowed:
            print(f"    Python {platform.python_version()}'s own reader would say {'allowed' if py else 'blocked'}")
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
    return int(blocked)


def diff(a) -> int:
    old, new = Robots(read(a.old), a.google), Robots(read(a.new), a.google)
    out = compare(old, new, a.robot)
    if a.json:
        print(json.dumps([outcome_json(o) for o in out], indent=1, ensure_ascii=False))
    else:
        for o in sorted(out, key=lambda o: not o.changes):
            names = ["any robot not named" if b == "*" else shown(b) for b in o.bots]
            print(", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else ""))
            for c in o.changes:
                print(f"    {'now open   ' if c.opened else 'NOW BLOCKED'} {shown(c.path)}\n        before: {told(c.old)}\n        after:  {told(c.new)}")
            if not o.changes and o.complete:
                print("    nothing changes, for any address")
            if not o.complete:
                print("    the rules are too tangled to walk through completely, so more may have changed")
    return int(any(o.changes or not o.complete for o in out))


def notes(a) -> int:
    f = Robots(read(a.file), a.google)
    for line, text in f.notes:
        print(f"line {line}: {text}" if line else text)
    print(f"{len(f.groups)} groups, {sum(len(g.rules) for g in f.groups)} rules, {len(f.notes)} notes")
    return int(bool(f.notes))


def main() -> None:
    ap = argparse.ArgumentParser(prog="crawlrules", description="Reads robots.txt by the written standard, RFC 9309.")
    sub = ap.add_subparsers(required=True, metavar="check | diff | notes | demo")
    c = sub.add_parser("check", help="may this robot fetch these addresses?")
    c.add_argument("file")
    c.add_argument("robot", help="the robot's short name, such as Googlebot")
    c.add_argument("url", nargs="+")
    d = sub.add_parser("diff", help="what changes between two versions?")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--robot", action="append", help="only this robot; can be given again")
    n = sub.add_parser("notes", help="lines that robots skip or read in another way")
    n.add_argument("file")
    for p, run in ((c, check), (d, diff), (n, notes)):
        p.add_argument("--google", action="store_true", help="read the file as Google's reader does")
        p.set_defaults(run=run)
    for p in (c, d):
        p.add_argument("--json", action="store_true")
    m = sub.add_parser("demo", help="compare two small files and write a page")
    m.add_argument("--out", default="demo/index.html")

    def demo(a) -> int:
        from .demo import write
        write(Path(a.out))
        return 0

    m.set_defaults(run=demo)
    a = ap.parse_args()
    if getattr(a, "robot", None) and any(re.search(r"[\s/]", r) for r in ([a.robot] if isinstance(a.robot, str) else a.robot)):
        sys.exit("crawlrules: give the robot's short name, such as Googlebot, not its whole User-Agent text")
    sys.exit(a.run(a))


if __name__ == "__main__":
    main()
