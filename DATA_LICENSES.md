# Data

All fetched on 2026-12-31. None of these files is in this repo.

| What | Where | Licence | Used for |
|---|---|---|---|
| Google's reader and its checks: `robots.cc`, `robots.h`, `robots_test.cc` | https://github.com/google/robotstxt, download from raw.githubusercontent.com | Its `LICENSE`: "Apache License Version 2.0, January 2004" | right answers, and the program to compare with |
| Abseil 20240116.2 | https://github.com/abseil/abseil-cpp, release archive | Apache 2.0 | needed to build Google's reader |
| RFC 9309 | https://www.rfc-editor.org/rfc/rfc9309.txt | "Copyright (c) 2022 IETF Trust and the persons identified as the document authors." | the rules, put in our own words and code |
| Drupal's robots.txt, versions 7.0, 8.0.0, 9.0.0, 10.0.0 and 11.0.0 | https://github.com/drupal/drupal, download from raw.githubusercontent.com | GNU General Public License 2, from `core/LICENSE.txt` there | real edits; only counts are here |
| ai.robots.txt, all tagged versions up to v2.4 | https://github.com/ai-robots-txt/ai.robots.txt, `git clone` | MIT: "Permission is hereby granted, free of charge, to any person obtaining a copy" | real edits; only counts are here |

`src/crawlrules/` has no code copied from Google. The `--google` mode was written after reading `robots.cc`, and knows the same eight misspellings.

The two shop files in `src/crawlrules/bundled/` were written for this project.
