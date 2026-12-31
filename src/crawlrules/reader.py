"""Read a robots.txt file and decide about one address.

The rules come from RFC 9309, https://www.rfc-editor.org/rfc/rfc9309.txt. With google=True the reader
also does what Google's open source reader does beyond the standard: spelling mistakes, a missing colon,
index.html, and no decoding of percent signs. Bytes are held as latin-1 text, so one character is one octet.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SPACE = " \t\n\v\f\r"
UNRESERVED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
NOT_IN_URLS = frozenset(' "<>\\^`{|}') | {chr(c) for c in range(32)} | {chr(c) for c in range(127, 256)}
TYPOS = {"user-agent": ("useragent", "user agent"), "disallow": ("dissallow", "dissalow", "disalow", "diasllow", "disallaw"), "sitemap": ("site-map",)}
HEX = re.compile("%([0-9A-Fa-f]{2})")


def octets(s: str | bytes) -> str:
    return (s if isinstance(s, bytes) else s.encode("utf-8", "surrogateescape")).decode("latin-1")


def shown(s: str) -> str:
    """Octets as text for people, with control characters made visible."""
    s = s.encode("latin-1").decode("utf-8", "replace")
    return "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in s)


@dataclass(frozen=True)
class Rule:
    line: int
    allow: bool
    pattern: str
    raw: str

    @property
    def weight(self) -> int:
        return len(self.pattern)

    def text(self) -> str:
        return ("Allow: " if self.allow else "Disallow: ") + shown(self.raw)


@dataclass
class Group:
    line: int
    names: list[str] = field(default_factory=list)  # lower case
    rules: list[Rule] = field(default_factory=list)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    rule: Rule | None
    why: str
    group: str | None  # the name of the group that counts, "*" or None
    beaten: tuple[Rule, ...] = ()


def fix(s: str, google: bool, pattern: bool) -> str:
    """One spelling for each address, so that rule and address can be compared octet by octet."""
    if google:
        if not pattern:
            return s
        s = HEX.sub(lambda m: m[0].upper(), s)
        return "".join(f"%{ord(c):02X}" if c > "\x7f" else c for c in s)
    end = "$" if pattern and s.endswith("$") else ""
    s = s[: len(s) - len(end)]

    def one(m: re.Match) -> str:
        c = chr(int(m[1], 16))
        return c if c in UNRESERVED else m[0].upper()

    special = NOT_IN_URLS | (frozenset("$") if pattern else frozenset("$*"))
    return "".join(HEX.sub(one, p) if p.startswith("%") and len(p) == 3 else "".join(f"%{ord(c):02X}" if c in special else c for c in p)
                   for p in re.split("(%[0-9A-Fa-f]{2})", s)) + end


def path_of(url: str) -> str:
    """The part of an address that rules look at: path and query, always starting with a slash."""
    start = 2 if url.startswith("//") else 0
    first = lambda chars, at: min((i for c in chars if (i := url.find(c, at)) >= 0), default=len(url))
    scheme = url.find("://", start)
    if scheme >= 0 and first("/?;", start) >= scheme:
        start = scheme + 3
        cut = url.find("#")
    else:
        cut = url.find("#", start)
    at = first("/?;", start)
    if at == len(url) or 0 <= cut < at:
        return "/"
    path = url[at: cut if cut >= 0 else len(url)]
    return path if path[0] == "/" else "/" + path


def matches(path: str, pattern: str) -> bool:
    exact = pattern.endswith("$")
    parts = (pattern[:-1] if exact else pattern).split("*")
    if not path.startswith(parts[0]):
        return False
    if len(parts) == 1:
        return not exact or len(path) == len(parts[0])
    at = len(parts[0])
    for p in parts[1:-1] if exact else parts[1:]:
        at = path.find(p, at)
        if at < 0:
            return False
        at += len(p)
    return not exact or (len(path) - at >= len(parts[-1]) and path.endswith(parts[-1]))


class Robots:
    def __init__(self, body: str | bytes, google: bool = False):
        self.google, self.groups, self.notes, self.unused = google, [], [], []
        body = octets(body)
        self.size = len(body)
        for want in "\xef\xbb\xbf":
            if not body.startswith(want):
                break
            body = body[1:]
        self.lines = re.split("\r\n|\r|\n", body)
        if self.size > 500 * 1024:
            self.note(0, "the file is over 500 KiB, and a robot may stop reading there")
        group = None
        for n, line in enumerate(self.lines, 1):
            kv = self.split(n, line)
            if kv is None:
                continue
            key, value = kv
            if key == "user-agent":
                if group is None or group.rules:
                    group = Group(n)
                    self.groups.append(group)
                name = self.name(n, value)
                if name:
                    group.names.append(name)
            elif key in ("allow", "disallow"):
                self.rule(n, group, key == "allow", value)
            elif key != "sitemap":
                self.note(n, f'"{shown(key)}" is not in the standard, so it changes nothing here')

    def note(self, line: int, text: str) -> None:
        self.notes.append((line, text))

    def split(self, n: int, line: str) -> tuple[str, str] | None:
        if self.google:
            line = line[:16663].split("\0")[0]
        line = line.split("#")[0].strip(SPACE)
        if not line:
            return None
        key, colon, value = line.partition(":")
        if not colon:
            words = re.split("[ \t]+", line)
            if len(words) != 2:
                return self.note(n, "this line can't be read, so it is skipped")
            if not self.google:
                return self.note(n, "the colon is missing, so the line is skipped. Google's reader accepts it")
            key, value = words
            self.note(n, "the colon is missing. Google's reader accepts it, the standard doesn't")
        key, value = key.strip(SPACE).lower(), value.strip(SPACE)
        if not key:
            return self.note(n, "this line can't be read, so it is skipped")
        for name in ("user-agent", "allow", "disallow", "sitemap"):
            if key == name:
                return name, value
            if key.startswith((name, *TYPOS.get(name, ()))):
                if self.google:
                    self.note(n, f'"{shown(key)}" is read as {name}. The standard doesn\'t do that')
                    return name, value
                return self.note(n, f'"{shown(key)}" is a misspelling, so the line is skipped. Google\'s reader takes it as {name}')
        return key, value

    def name(self, n: int, value: str) -> str:
        if value == "*" or value[:1] == "*" and value[1] in SPACE:
            return "*"
        legal = re.match("[A-Za-z_-]*", value)[0].lower()
        name = legal if self.google else re.split("[ \t/]", value)[0].lower()
        if legal != value.lower():
            self.note(n, f'"{shown(value)}" has signs that a robot name may not have. It is read here as "{shown(name)}"' + ("" if self.google or name == legal else f', and by Google\'s reader as "{shown(legal)}"'))
        return name

    def rule(self, n: int, group: Group | None, allow: bool, value: str) -> None:
        rule = Rule(n, allow, fix(value, self.google, True), value)
        if group is None:
            self.unused.append(rule)
            return self.note(n, "this rule stands before any User-agent line, so no robot follows it")
        group.rules.append(rule)
        if value and value[0] not in "/*" and value != "$":
            self.note(n, "a rule must start with / or *, so this one fits no address")

    def bots(self) -> list[str]:
        return sorted({x for g in self.groups for x in g.names} - {"*"})

    def rules(self, bot: str) -> tuple[str | None, list[Rule]]:
        """The rules that count for this robot: all groups with its name, else all groups for *."""
        bot = octets(bot).lower()
        for name in (bot, "*"):
            hit = [g for g in self.groups if name in g.names]
            if hit and name:
                return name, [r for g in hit for r in g.rules]
        return None, []

    def also(self, rule: Rule) -> Rule | None:
        """Google's reader lets Allow: /a/index.html also open /a/ itself."""
        at = rule.pattern.rfind("/")
        if self.google and rule.allow and at >= 0 and rule.pattern[at:].startswith("/index.htm"):
            return Rule(rule.line, True, rule.pattern[: at + 1] + "$", rule.raw)
        return None

    def decide(self, bot: str, url: str) -> Decision:
        path = fix(path_of(octets(url)), self.google, False)
        name, rules = self.rules(bot)
        if path == "/robots.txt" and not self.google:
            return Decision(True, None, "robots.txt itself may always be read", name)
        hit = []
        for r in rules:
            if not r.pattern:
                continue
            if matches(path, r.pattern):
                hit.append(r)
            elif (a := self.also(r)) and matches(path, a.pattern):
                hit.append(a)
        if not hit:
            why = "no rules are meant for this robot" if name is None else "it has no rules" if not rules else "none of its rules fit this address"
            return Decision(True, None, why, name)
        hit.sort(key=lambda r: (-r.weight, not r.allow, r.line))
        best = hit[0]
        why = "it is the only rule that fits"
        if len(hit) > 1:
            other = next((r for r in hit if r.allow != best.allow), None)
            why = "all rules that fit say the same" if other is None else "it is the longest rule that fits" if best.weight > other.weight else "two rules are equally long, and then Allow wins"
        return Decision(best.allow, best, why, name, tuple(hit[1:]))
