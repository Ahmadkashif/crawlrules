"""Random robots.txt files. `google SEED N`: our --google mode against Google's program.
`diff SEED N`: every change that the comparison reports or misses, against trying all short addresses."""
import itertools, random, subprocess, sys, time
from crawlrules.compare import compare
from crawlrules.reader import Robots

BITS = ["a", "b", "ab", "/", "*", "$", ".html", "index.html", "index.htm", "é", "%C3%A9", "%c3%a9", "%62", "%2F", "%2f", "%2A", "%", "?", "=", "&", ":", " ", ";", "~"]
KEYS = ["Disallow", "Allow", "disallow", "ALLOW", "Disalow", "Dissallow", "diasllow", "Allowed", "Disallows", "Sitemap", "Crawl-delay", "Noindex", "allow "]
AGENTS = ["User-agent", "user-agent", "Useragent", "USER AGENT", "User-agents", "user-agent "]
NAMES = ["foo", "FooBot", "foobot/1.0", "foo bot", "bar", "BAR", "*", "* x", "*x", "foo2", "", "foo-bot", "foo_bot"]


def path(r):
    return "/" * (r.random() < .92) + "".join(r.choice(BITS) for _ in range(r.randint(0, 5)))


def body(r):
    out = []
    for _ in range(r.randint(1, 14)):
        x = r.random()
        if x < .3: line = r.choice(AGENTS) + r.choice([":", ": ", " : ", " "]) + r.choice(NAMES)
        elif x < .92: line = r.choice(KEYS) + r.choice([":", ": ", ": ", " ", "\t:\t"]) + path(r)
        else: line = r.choice(["", "# note", "words", ":", ": x", "a b c", "\0", "disallow: /a\0b"])
        out.append(r.choice(["", " ", ""]) + line + r.choice(["", "", " # x", "  "]))
    return r.choice(["", "", "", "\ufeff"]) + "".join(l + r.choice(["\n", "\n", "\r\n", "\r"]) for l in out)


def url(r):
    p = path(r).replace("$", r.choice(["$", ""])).replace("*", r.choice(["*", "", "a"]))
    return r.choice(["http://x.com", "https://x.com:8", "", "//x.com", "x.com"]) + p + r.choice(["", "", "", "#z", "?a=http://b/", ";a"])


def google(cases):
    data = b"".join(b"%d %d %d\n" % tuple(map(len, c)) + b"".join(c) for c in ([x.encode() for x in c] for c in cases))
    return [tuple(map(int, l.split())) for l in subprocess.run(["data/google/run"], input=data, capture_output=True, check=True).stdout.splitlines()]


def main(kind, seed, n):
    r, t0 = random.Random(seed), time.time()
    if kind == "google":
        cases = [(body(r), r.choice(["foo", "FooBot", "bar", "foo-bot", "other"]), url(r)) for _ in range(n)]
        bad = blocked = named = 0
        for c, (ok, line) in zip(cases, google(cases)):
            d = Robots(c[0], google=True).decide(c[1], c[2])
            blocked += not ok
            named += d.rule is not None
            if d.allowed != bool(ok) or d.rule and d.rule.line != line:
                bad += 1
                if bad < 6: print(c, "google", ok, line, "ours", d)
        print(f"{n} random files: {n - bad} the same as Google's reader in answer and deciding line; {blocked} blocked, {named} with a deciding line; {time.time() - t0:.0f} s")
    else:
        seen = lost = wrong = pairs = differ = 0
        small = lambda: "/" + "".join(r.choice("aab/*$c") for _ in range(r.randint(0, 5)))
        rules = lambda: [f"{r.choice(['Allow', 'Disallow', 'Disallow'])}: {small()}" for _ in range(r.randint(0, 5))]
        paths = ["/" + "".join(p) for k in range(7) for p in itertools.product("abc/z", repeat=k)] if n <= 60 else ["/" + "".join(p) for k in range(5) for p in itertools.product("abc/z", repeat=k)]
        for _ in range(n):
            a = rules(); b = [x for x in a if r.random() < .8] + rules()[: r.randint(0, 2)]; r.shuffle(b)
            g = r.random() < .5
            x, y = (Robots("User-agent: *\n" + "\n".join(z), google=g) for z in (a, b))
            [o] = compare(x, y, ["*"])
            assert o.complete
            pairs += 1
            truth = {}
            for p in paths:
                d, e = x.decide("q", "http://x" + p), y.decide("q", "http://x" + p)
                if d.allowed != e.allowed: truth.setdefault((e.allowed, (d if e.allowed else e).rule.pattern), p)
            got = {(c.opened, (c.old if c.opened else c.new).pattern): c.path for c in o.changes}
            differ += bool(got)
            seen += len(truth)
            for k, p in truth.items():
                if k not in got: lost += 1; print("LOST", a, b, k, p, got) if lost < 4 else 0
            for (opened, _), p in got.items():
                d, e = x.decide("q", "http://x" + p), y.decide("q", "http://x" + p)
                if d.allowed == e.allowed or e.allowed != opened: wrong += 1; print("WRONG", a, b, p) if wrong < 4 else 0
        print(f"{pairs} pairs of files, {differ} with a change, {len(paths)} addresses tried on each: {seen} kinds of change found by trying, {lost} missed by the comparison, {wrong} reported wrongly; {time.time() - t0:.0f} s")


main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
