"""Ask Google's own program the questions that score.py read out of the test file."""
import subprocess, sys
sys.path.insert(0, "scripts")
from cases import cases
from crawlrules.reader import Robots
C, total = cases()
data = b"".join(b"%d %d %d\n" % tuple(map(len, c)) + b"".join(c) for c in ([x.encode("utf-8", "surrogateescape") for x in c[1:4]] for c in C))
got = [l.split()[0] == b"1" for l in subprocess.run(["data/google/run"], input=data, capture_output=True, check=True).stdout.splitlines()]
print("Google's program agrees with", sum(g == c[4] for g, c in zip(got, C)), "of", len(C))
for g, c in zip(got, C):
    a, b = Robots(c[1], google=True).decide(*c[2:4]), Robots(c[1]).decide(*c[2:4])
    if not g == a.allowed == b.allowed == c[4]:
        print(c, "| program", g, "| google mode", a.allowed, "| standard", b.allowed)
print("not read:", cases.missed)
