"""The comparison against two simple methods, on random pairs and on real files that changed over time.
Method 1, lines: a rule line was added or taken away. Method 2, probing: try each rule's own path as an address."""
import json, random, subprocess, sys, time
from pathlib import Path
from crawlrules.compare import compare
from crawlrules.reader import Robots


def probe(x, y, bot):
    out = set()
    for f in (x, y):
        for r in f.rules(bot)[1]:
            p = "http://x" + r.raw.replace("*", "").rstrip("$")
            d, e = x.decide(bot, p), y.decide(bot, p)
            if d.allowed != e.allowed:
                out.add((e.allowed, (d if e.allowed else e).rule.pattern))
    return out


def look(a, b):
    x, y = Robots(a), Robots(b)
    rules = lambda f: sorted((r.allow, r.pattern, tuple(g.names)) for g in f.groups for r in g.rules)
    kinds = found = 0
    whole = True
    for o in compare(x, y):
        got = {(c.opened, (c.old if c.opened else c.new).pattern) for c in o.changes}
        kinds += len(got)
        found += len(got & probe(x, y, o.bots[0]))
        whole &= o.complete
    return {"text": rules(x) != rules(y), "kinds": kinds, "probing": found, "complete": whole}


def total(rows):
    return {"pairs": len(rows), "rules differ in text": sum(r["text"] for r in rows), "of these no change in meaning": sum(r["text"] and not r["kinds"] for r in rows),
            "kinds of change": sum(r["kinds"] for r in rows), "found by probing": sum(r["probing"] for r in rows), "walk finished": sum(r["complete"] for r in rows)}


r = random.Random(21)
word = lambda: r.choice(["a", "b", "admin", "cart", "search", "print", "x.pdf", "index.php"])
path = lambda: "/" + "/".join(r.choice([word(), word(), "*"]) for _ in range(r.randint(1, 3))) + r.choice(["", "/", "$", "*", ".html"])
rule = lambda: f"{r.choice(['Disallow', 'Disallow', 'Allow'])}: {path()}"


def edit(rules):
    out = list(rules)
    for _ in range(r.randint(1, 3)):
        k = r.random()
        if k < .3 or not out: out.insert(r.randint(0, len(out)), rule())
        elif k < .55: out.pop(r.randrange(len(out)))
        elif k < .7: i = r.randrange(len(out)); out[i] = out[i][:-1] if out[i].endswith("/") and len(out[i].split(": ")[1]) > 1 else out[i] + "/"
        elif k < .85: i = r.randrange(len(out)); out[i] = out[i][:-1] if out[i].endswith("$") else out[i] + "$"
        else: r.shuffle(out)
    return out


rows = []
for _ in range(2000):
    a = [rule() for _ in range(r.randint(2, 12))]
    rows.append(look("User-agent: *\n" + "\n".join(a), "User-agent: *\n" + "\n".join(edit(a))))
res = {"random": total(rows)}
drupal = [Path(f"data/real/drupal-{v}.txt").read_bytes() for v in ("7.0", "8.0.0", "9.0.0", "10.0.0", "11.0.0")]
t0 = time.time()
res["drupal"] = total([look(a, b) for a, b in zip(drupal, drupal[1:])])
git = lambda *a: subprocess.run(["git", "-C", "data/real/ai", *a], capture_output=True, check=True).stdout
tags = sorted(git("tag").decode().split(), key=lambda t: [int(x) for x in t.strip("v").split(".")])
files = [f for t in tags if (f := subprocess.run(["git", "-C", "data/real/ai", "show", t + ":robots.txt"], capture_output=True).stdout)]
res["ai.robots.txt"] = total([look(a, b) for a, b in zip(files, files[1:])])
last = Robots(files[-1])
res["names"] = {"in the last version": len(last.bots()), "that Google's reader reads differently": len(set(last.bots()) - set(Robots(files[-1], google=True).bots())), "version": tags[-1]}
print(json.dumps(res, indent=1), round(time.time() - t0, 1), "s for the real files")
Path("study/versions.json").write_text(json.dumps(res, indent=1))
