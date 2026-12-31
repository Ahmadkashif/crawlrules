"""Compare the two bundled files and write the page."""
from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

from .cli import decision_json, outcome_json, told
from .compare import compare
from .reader import Robots

ORDER = ["bingbot", "googlebot", "*", "gptbot"]
SPELL = {"bingbot": "Bingbot", "googlebot": "Googlebot", "gptbot": "GPTBot", "*": "Any other robot"}


def write(out: Path) -> None:
    base = resources.files("crawlrules.bundled")
    old, new = (base / "before.txt").read_text(), (base / "after.txt").read_text()
    a, b = Robots(old), Robots(new)
    bots = []
    for bot in ORDER:
        [o] = compare(a, b, [bot])
        lines = [[r.line for g in f.groups if (f.rules(bot)[0]) in g.names for r in [g, *g.rules]] for f in (a, b)]
        bots.append(outcome_json(o) | {"name": SPELL[bot], "lines": lines})
        print(SPELL[bot])
        for c in o.changes:
            print(f"  {'now open   ' if c.opened else 'NOW BLOCKED'} {c.path:14} {told(c.old if c.opened else c.new)} ({'before' if c.opened else 'after'})")
        if not o.changes:
            print("  nothing changes, for any address")
    r = json.loads((base / "results.json").read_text())
    asked = []
    for q in r["asked"]:
        asked.append(q | decision_json(Robots(q["file"]).decide(q["robot"], q["url"])))
    g = r["checks"]
    print(f"\nRecorded on {r['date']}: {g['tools']['crawlrules --google']['all']} of {g['read by our script']} of Google's checks right with --google. Python 3.12.3's reader: {g['tools']['Python 3.12.3']['all']}")
    data = json.dumps({"old": old, "new": new, "bots": bots, "asked": asked, "checks": g}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("</", "<\\/")
    page = (base / "page.html").read_text().replace("{{DATE}}", r["date"]).replace("{{DATA}}", data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print("Page:", out)
