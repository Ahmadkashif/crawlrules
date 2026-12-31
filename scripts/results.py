"""Put the recorded numbers and the older Python's answers into the package. Run with Python 3.12.3."""
import json, sys
from datetime import date
from pathlib import Path
from crawlrules.cli import python_says
Q = [("User-agent: *\nDisallow: /\nAllow: /news/", "ExampleBot", "https://site.example/news/today"),
     ("User-agent: *\nDisallow: /*.pdf$", "ExampleBot", "https://site.example/menu.pdf"),
     ("User-agent: *\nDisallow: /tmp/\n\nUser-agent: ExampleBot\nDisallow: /old/", "ExampleBot", "https://site.example/tmp/a"),
     ("User-agent: ExampleBot\nDisallow: /a/\n\nUser-agent: ExampleBot\nDisallow: /b/", "ExampleBot", "https://site.example/b/1")]
rows = [{"file": f, "robot": b, "url": u, "python": python_says(f.encode(), b, u)} for f, b, u in Q]
out = {"date": str(date.today()), "python": sys.version.split()[0], "asked": rows, "checks": json.loads(Path("study/google-checks.json").read_text()), "versions": json.loads(Path("study/versions.json").read_text())}
Path("src/crawlrules/bundled/results.json").write_text(json.dumps(out, indent=1))
print([r["python"] for r in rows])
