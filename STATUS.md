# Status: done

- **Tests, from a clean copy:** `45 passed in 16.46s`
- **Demo:** `uv run crawlrules demo` (under 1 second, offline, same page from a clean copy)
- Run on 2026-12-31.

| Criterion | Evidence |
|---|---|
| 1. The standard | `test_standard` (18 cases with the section of the RFC); 137 of 142 of Google's checks, the other five explained in the README |
| 2. Reasons and notes | `test_reasons`, `test_notes` |
| 3. As Google reads | 142 of 142 checks; 200,000 of 200,000 random files (`study/fuzz.txt`); `test_two_modes` |
| 4. Comparison | 650 random pairs, 0 missed, 0 wrong (`study/fuzz.txt`); `test_comparison_against_trying_every_short_address`, `test_too_tangled_is_said` |
| 5. Program and demo | `test_program`, `test_demo` |

## Known gaps

- On the real files tried, probing each rule's own path finds the same changes.
- Python 3.13 and later already read most files well.
- Three of Google's 145 checks (very long lines) were not read by the script. Long lines were compared with Google's program apart from it.
