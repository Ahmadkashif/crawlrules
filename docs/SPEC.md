# crawlrules: spec

**User.** Someone who looks after a website and edits its robots.txt, or writes a robot that has to obey one.

**Core idea.** Compare two versions of the file by meaning. For each robot, find every pair of rules through which an address gets another answer, and give an example address. When there is none, say so for all addresses, and not only for the ones tried.

## Criteria

1. It answers "may this robot fetch this address?" as RFC 9309 says.
2. It names the line that decided, says why, and lists the other rules that fit. It notes lines that robots skip.
3. With `--google` it answers as Google's open source reader does, with the same deciding line.
4. The comparison misses no change that trying all short addresses can find, and each example address does change. If a file is too tangled to finish, it says so.
5. The program gives text or JSON and an exit code. The demo runs offline.

## Out of scope

Fetching files, HTTP status codes, crawl delays, meta tags, and whether a robot obeys.
