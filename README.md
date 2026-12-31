# crawlrules

A small edit in robots.txt can shut Google out of a site or open pages that were closed, and comparing the lines doesn't show it. crawlrules compares two versions by meaning, for each robot, and shows which line decides for any address.

![Two versions of a robots.txt file and what changed for Bingbot](demo/screenshot.png)

## Quick start

```sh
uv run crawlrules demo
uv run crawlrules diff old.txt new.txt
uv run crawlrules check robots.txt Googlebot https://shop.example/tea
uv run crawlrules notes robots.txt      # lines that robots skip or misread
uv run pytest
```

```
bingbot
    NOW BLOCKED /old/
        before: no rule
        after:  line 14, Disallow: /old/
    now open    /cart/
        before: line 3, Disallow: /cart/
        after:  no rule
```

`diff` ends with exit code 1 when something changes, and `check` when an address is blocked, so both work in a test. `--json` gives JSON. `--google` reads the file as Google's reader does.

## How it works

1. The file is read by the written standard, [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.txt). A robot follows its own groups, or else the groups for `*`. The longest rule that fits wins, and Allow wins a tie.
2. To compare two versions, every rule becomes a small pattern machine. All of them run side by side, over every kind of address that can lead to a different state.
3. Where the two versions disagree, it keeps an example for each deciding rule. When the walk ends without one, no address changes.
4. If the rules are so tangled that this would take too long, it stops and says that more may have changed.

No language model is used, and nothing is fetched.

## Measured results

**Reading one file.** Google publishes its reader and a file with 145 checks. My script could read 142 of them. The other three build very long lines in code.

| Reader | All 142 | The 72 not marked as Google's own habits |
|---|---|---|
| **crawlrules `--google`** | **142** | **72** |
| crawlrules, the standard | 137 | 68 |
| protego (Python package) | 130 | 62 |
| Python 3.14.8 `urllib.robotparser` | 128 | 61 |
| Python 3.12.3 `urllib.robotparser` | 88 | 50 |
| Always say allowed | 75 | 38 |

- Python's reader became much better: 3.13.16 and 3.15.0 also get 128. The gap to crawlrules is large only on older versions.
- The normal mode differs from Google on five checks by choice. Google forgives a missing colon, opens a folder when its index.html is allowed, and doesn't convert percent signs in the address or in ordinary letters. The standard says otherwise, or says nothing.
- On 200,000 random files, `--google` gave the same answer and the same deciding line as Google's own program, built from its source. Of these, 11,644 were blocked and 20,895 had a deciding line.

**Comparing two versions.** On 650 random pairs of files, trying up to 19,531 short addresses on each found 346 kinds of change. The comparison had all of them, and every example that it gave was right.

The simple way is to try each rule's own path as an address:

| Files | Pairs | Kinds of change | Found by the simple way |
|---|---|---|---|
| Random edits | 2,000 | 2,426 | 1,498 (62%) |
| Drupal's robots.txt, 7 to 11 | 4 | 64 | 64 |
| ai.robots.txt, all tagged versions | 58 | 66 | 66 |

**On these real files the simple way finds everything too.** The gain is in files that mix Allow, `*` and `$`, and in being sure. In 459 of the 1,879 random edits that changed a rule's text, nothing changed in meaning.

One thing the notes showed: 9 of the 210 robot names in ai.robots.txt v2.4 are read differently by Google's reader. The standard allows only letters, `_` and `-` in a name, so Google's reader takes `AI2Bot` as `AI`.

**What was scored twice.** My script first misread two checks with a Japanese letter. After fixing the script I scored all readers again; crawlrules itself had not changed. Later I gave the comparison a time limit, and repeated the random tests with new seeds. The first scores are in `study/first-google-checks.json`.

## Limits

- robots.txt is a request. A robot may ignore it or have rules of its own.
- `/` and `%2F`, or `:` and `%3A`, count as different, as in Google's reader. The standard's text can be read in another way here.
- A name with a digit or a dot is not legal. The normal mode still takes it as written, up to the first space or slash.
- An example address is short and may not exist on the site.
- Google's crawler may do more than the reader that Google publishes.

## Reproduce

```sh
sh scripts/fetch.sh
uv run --with protego python scripts/score.py
uv run python scripts/fuzz.py google 101 200000
uv run python scripts/fuzz.py diff 102 600
uv run python scripts/fuzz.py diff 103 50
uv run python scripts/versions.py
```

Sources and licences: [DATA_LICENSES.md](DATA_LICENSES.md). The code is MIT.
