"""Read Google's checks out of robots_test.cc. Prints nothing about single checks unless asked."""
import re


def text(s):
    plain = {"n": "\n", "r": "\r", "t": "\t"}
    s = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', s))
    s = re.sub(r"\\x([0-9A-Fa-f]{2})|\\(.)", lambda m: chr(0xDC00 + int(m[1], 16)) if m[1] and int(m[1], 16) > 127 else chr(int(m[1], 16)) if m[1] else plain.get(m[2], m[2]), s)
    return s.encode("utf-8", "surrogateescape").decode("utf-8", "surrogateescape")


def cases(path="data/google/robots_test.cc"):
    out, left, missed = [], 0, []
    src = re.sub(r"^\s*//.*$", "", open(path, encoding="utf-8").read(), flags=re.M)
    for block in re.split(r"\nTEST\(", src)[1:]:
        name, known = block.split(")")[0].split(", ")[1], {}
        left += len(re.findall(r"EXPECT_(?:TRUE|FALSE)\(\s*IsUserAgentAllowed", block))
        for m in re.finditer(r'(?:const )?(?:std::string|absl::string_view|char\*?)\s+(\w+)(?:\[\])?\s*=\s*((?:\s*"(?:[^"\\]|\\.)*")+)\s*;|EXPECT_(TRUE|FALSE)\(\s*IsUserAgentAllowed\((.*?)\)\);', block, re.S):
            if m[1]:
                known[m[1]] = text(m[2])
                continue
            args = [text(a) if a.startswith('"') else known.get(a) for a in re.findall(r'(?:"(?:[^"\\]|\\.)*"\s*)+|\w+', m[4])]
            if len(args) != 3 or None in args:
                missed.append((name, m[0][:300]))
            else:
                out.append((name, *args, m[3] == "TRUE"))
    cases.missed = missed
    return out, left
