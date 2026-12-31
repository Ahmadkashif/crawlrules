"""Score Google's own checks: this tool in both modes, protego, and the robots.txt reader of several Pythons."""
import collections, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, "scripts")
from cases import cases
from crawlrules.reader import Robots

CHILD = """
import json, sys
from urllib.robotparser import RobotFileParser
out = []
for body, bot, url in json.load(sys.stdin):
    try:
        r = RobotFileParser(); r.parse(body.splitlines()); out.append(r.can_fetch(bot, url))
    except Exception as e: out.append(repr(e))
print(json.dumps([sys.version.split()[0], out]))
"""
C, total = cases()
own = [c for c in C if "GoogleOnly" not in c[0]]
want = [c[4] for c in C]
ans = {"crawlrules --google": [Robots(c[1], google=True).decide(c[2], c[3]).allowed for c in C], "crawlrules, the standard": [Robots(c[1]).decide(c[2], c[3]).allowed for c in C]}
from protego import Protego
import protego
ans["protego"] = [Protego.parse(c[1]).can_fetch(c[3], c[2]) for c in C]
for py in [sys.executable, *sorted(map(str, Path("data/python").glob("cpython-3.*.*-linux*/bin/python3")))]:
    v, a = json.loads(subprocess.run([py, "-I", "-c", CHILD], input=json.dumps([c[1:4] for c in C]), capture_output=True, text=True, check=True).stdout)
    ans["Python " + v] = a
ans["always allow"] = [True] * len(C)
res = {"checks in the file": total, "read by our script": len(C), "of the standard": len(own), "tools": {}}
for k, a in ans.items():
    ok = [x == w for x, w in zip(a, want)]
    res["tools"][k] = {"all": sum(ok), "standard": sum(o for o, c in zip(ok, C) if "GoogleOnly" not in c[0]), "wrong in": dict(collections.Counter(c[0] for o, c in zip(ok, C) if not o))}
    print(f"{k:28} all {sum(ok)}/{len(C)}, without Google-only {res['tools'][k]['standard']}/{len(own)}")
Path("study/google-checks.json").write_text(json.dumps(res, indent=1))
print(total, "checks in the file;", res["tools"]["crawlrules, the standard"]["wrong in"])
