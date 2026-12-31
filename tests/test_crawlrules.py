import itertools
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from crawlrules.compare import compare
from crawlrules.reader import Robots, fix, matches, path_of

HERE = Path(__file__).parents[1]
BASE = HERE / "src/crawlrules/bundled"


def ask(body, bot="FooBot", url="https://x.example/", google=False):
    return Robots(body, google).decide(bot, url)


# 1. The standard, RFC 9309. The section stands behind each case.
@pytest.mark.parametrize("body,url,allowed,line", [
    ("user-agent: foobot\ndisallow: /a\nUSER-AGENT: FOOBOT\nDISALLOW: /b", "/b/c", False, 4),  # 2.2.1 groups are joined, names in any case
    ("user-agent: *\ndisallow: /\nuser-agent: foobot\ndisallow: /a", "/b", True, None),  # 2.2.1 the own group replaces *
    ("user-agent: *\ndisallow: /\nuser-agent: foobot", "/b", True, None),  # 2.1 a last group without rules allows everything
    ("user-agent: barbot\ndisallow: /", "/", True, None),
    ("disallow: /\nuser-agent: *\ndisallow: /a", "/b", True, None),  # 2.2.2 rules outside a group are ignored
    ("user-agent: *\ndisallow: /a\nallow: /a", "/a", True, 3),  # 2.2.2 equal: allow
    ("user-agent: *\nallow: /a\ndisallow: /a/b", "/a/b/c", False, 3),  # the longest
    ("user-agent: *\ndisallow: /", "/robots.txt", True, None),
    ("user-agent: *\ndisallow: /A", "/a", True, None),  # paths are case-sensitive
    ("user-agent: *\ndisallow: /foo/bar/%62%61%7A", "/foo/bar/baz", False, 2),
    ("user-agent: *\ndisallow: /foo/ツ", "/foo/%e3%83%84", False, 2),
    ("user-agent: *\ndisallow: /a%2Fb", "/a/b", True, None),  # reserved signs keep their spelling
    ("user-agent: *\ndisallow: /this/*/exactly$", "/this/a/b/exactly", False, 2),  # 2.2.3
    ("user-agent: *\ndisallow: /this/*/exactly$", "/this/a/exactly/", True, None),
    ("user-agent: *\ndisallow: /file-with-a-%2A.html", "/file-with-a-*.html", False, 2),
    ("user-agent: *\ndisallow: /foo-%24", "/foo-$", False, 2),
    ("user-agent: *\nsitemap: /s\ndisallow: / # all", "/a", False, 3),  # 2.2.4 other lines don't end a group
    ("user-agent: *\ndisallow:", "/a", True, None),
])
def test_standard(body, url, allowed, line):
    d = ask(body, url="https://x.example" + url)
    assert (d.allowed, d.rule and d.rule.line) == (allowed, line)


def test_line_ends_and_mark_at_the_start():
    for end in ("\n", "\r", "\r\n"):
        assert ask(("\ufeffuser-agent: *" + end + end + "disallow: /a").encode(), url="/a").rule.line == 3


# 2. The answer is explained
def test_reasons():
    d = ask("user-agent: *\ndisallow: /a\nallow: /a/b\nallow: /a/", url="/a/b")
    assert d.rule.line == 3 and "longest" in d.why and [r.line for r in d.beaten] == [4, 2] and d.group == "*"
    assert "Allow wins" in ask("user-agent: *\ndisallow: /a\nallow: /a", url="/a").why


def test_notes():
    text = dict(Robots("allow: /x\nuser-agent: AI2Bot\ndisalow: /\ndisallow /\nfoo: 1\ndisallow: a\nwords in a row").notes)
    assert "before any" in text[1] and '"ai"' in text[2] and "misspelling" in text[3] and "colon" in text[4]
    assert "not in the standard" in text[5] and "no address" in text[6] and "can't be read" in text[7]


# 3. As Google reads
@pytest.mark.parametrize("body,url,standard,google", [
    ("user-agent foobot\ndisallow /", "/a", True, False),
    ("useragent: foobot\ndisalow: /", "/a", True, False),
    ("user-agent: foobot\nallow: /d/index.html\ndisallow: /", "/d/", False, True),
    ("user-agent: foobot\ndisallow: /%62", "/b", False, True),
    ("user-agent: foobot\ndisallow: /", "/robots.txt", True, False),
])
def test_two_modes(body, url, standard, google):
    assert ask(body, url=url).allowed == standard and ask(body, url=url, google=True).allowed == google


def test_google_cuts_very_long_lines():
    body = "user-agent: foobot\ndisallow: /" + "x" * 17000 + "y"
    assert not ask(body, url="/" + "x" * 17000, google=True).allowed and ask(body, url="/" + "x" * 17000).allowed


def test_names_with_digits():
    f = "user-agent: AI2Bot\ndisallow: /"
    assert not ask(f, "AI2Bot").allowed and ask(f, "AI2Bot", google=True).allowed and not ask(f, "AI", google=True).allowed


# 4. Two versions
def small(r):
    return f"{r.choice(['Allow', 'Disallow', 'Disallow'])}: /" + "".join(r.choice("aab/*$") for _ in range(r.randint(0, 5)))


@pytest.mark.parametrize("google", [False, True])
def test_comparison_against_trying_every_short_address(google):
    r, paths, kinds = random.Random(5), ["/" + "".join(p) for k in range(5) for p in itertools.product("ab/z", repeat=k)], 0
    for _ in range(80):
        a = [small(r) for _ in range(r.randint(0, 5))]
        b = [x for x in a if r.random() < .8] + [small(r)]
        x, y = (Robots("User-agent: *\n" + "\n".join(z), google) for z in (a, b))
        [o] = compare(x, y, ["*"])
        assert o.complete
        got = set()
        for c in o.changes:  # every reported address does change
            d, e = (f.decide("q", "http://x" + c.path) for f in (x, y))
            assert d.allowed != e.allowed == c.opened
            got.add((c.opened, (c.old if c.opened else c.new).pattern))
        for p in paths:  # and nothing found by trying is missing
            d, e = (f.decide("q", "http://x" + p) for f in (x, y))
            if d.allowed != e.allowed:
                kinds += 1
                assert (e.allowed, (d if e.allowed else e).rule.pattern) in got
    assert kinds > 100


def test_same_meaning_in_other_words():
    a = Robots("user-agent: *\ndisallow: /a\nallow: /b")
    b = Robots("user-agent: x\nuser-agent: *\ndisallow: /a*\ndisallow: /a/b/\ndisallow: /%61")
    assert all(not o.changes and o.complete for o in compare(a, b))


def test_escaped_signs_in_examples_are_valid():
    [o] = compare(Robots("user-agent: *"), Robots("user-agent: *\ndisallow: /*%C3%A9\ndisallow: /a b"), ["*"])
    assert {c.path for c in o.changes} == {"/%C3%A9", "/a%20b"}


def test_too_tangled_is_said():
    rules = "\n".join("disallow: /" + "*".join(p) for p in itertools.permutations("abcdefg", 5))
    t0 = time.time()
    [o] = compare(Robots("user-agent: *"), Robots("user-agent: *\n" + rules), ["*"])
    assert not o.complete and time.time() - t0 < 60


def test_many_stars_stay_fast():
    t0 = time.time()
    assert not matches("/" + "a" * 5000, "/" + "a*" * 500 + "b")
    assert time.time() - t0 < 1


@pytest.mark.parametrize("url,path", [("http://a.b", "/"), ("http://a.b/c?d#e", "/c?d"), ("a.b?c", "/?c"), ("//a/b", "/b"), ("/a?u=http://b/c", "/a?u=http://b/c"), ("http://a#/b", "/"), ("", "/")])
def test_path_of(url, path):
    assert path_of(url) == path


def test_valid_addresses_keep_one_spelling():
    r = random.Random(3)
    for _ in range(3000):
        s = "/" + "".join(r.choice(["a", "%61", "%2f", "é", "$", "*", " "]) for _ in range(5)).encode().decode("latin-1")
        assert fix(fix(s, False, True), False, True) == fix(s, False, True)


# 5. The program and the demo
def cli(*a, **k):
    return subprocess.run([sys.executable, "-m", "crawlrules.cli", *map(str, a)], capture_output=True, text=True, **k)


def test_program():
    r = cli("check", BASE / "after.txt", "Googlebot", "https://shop.example/tea")
    assert r.returncode == 1 and "BLOCKED" in r.stdout and "line 11" in r.stdout
    r = cli("diff", BASE / "before.txt", BASE / "after.txt", "--json")
    assert r.returncode == 1 and {b for o in json.loads(r.stdout) for b in o["robots"]} == {"*", "bingbot", "googlebot", "gptbot"}
    assert cli("diff", BASE / "after.txt", BASE / "after.txt").returncode == 0
    assert cli("notes", "-", input="disalow: /").returncode == 1
    assert "short name" in cli("check", BASE / "after.txt", "Mozilla/5.0 (x)", "/").stderr
    assert "\x1b" not in cli("check", "-", "a", "/", input="user-agent: *\ndisallow: /\ndisallow: /*\x1b[31m\nallow: /\x1b").stdout


def test_demo(tmp_path):
    assert cli("demo", "--out", tmp_path / "x.html").returncode == 0
    t = (tmp_path / "x.html").read_text()
    assert "{{" not in t and not re.search(r'(?:src|href)="http', t)


def test_results_match_the_study():
    r = json.loads((BASE / "results.json").read_text())
    assert r["checks"] == json.loads((HERE / "study/google-checks.json").read_text()) and r["versions"] == json.loads((HERE / "study/versions.json").read_text())
    assert r["checks"]["tools"]["crawlrules --google"]["all"] == 142
