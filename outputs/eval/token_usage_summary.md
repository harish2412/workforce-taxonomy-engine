| Stage | Provider | Model | Calls | Prompt tokens | Completion tokens | Total | Cached answers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sprint 6: initiative decomposition (demo and gold set) | gemini | gemini-3.5-flash-lite | 35 | 5,181 | 2,532 | 7,713 | 35 |
| Sprint 6: initiative decomposition (demo and gold set) | anthropic | claude-opus-5-5 | 35 | 8,541 | 6,120 | 14,661 | 35 |
| Sprint 6: hierarchy review and rebuild | anthropic | claude-opus-5-5 | 65 | 35,657 | 19,235 | 54,892 | 65 |
| Sprint 6: hierarchy review and rebuild | anthropic | claude-fable-5-2 | 91 | 24,420 | 18,507 | 42,927 | 91 |
| Skill extraction bake-off and v3 run (Gemini) | gemini | gemini-3.5-flash-lite | 601 | 913,494 | 885,485 | 1,798,979 | 601 |
| Final: same-corpus task extraction | anthropic | claude-opus-5-5 | 400 | 904,048 | 955,683 | 1,859,731 | 400 |
| Final: task extraction verification | anthropic | claude-sonnet-5-5 | 409 | 976,443 | 145,308 | 1,121,751 | 398 |
| **Total** | | | 1,636 | 2,867,784 | 2,032,870 | 4,900,654 | 1,625 |

Calls and tokens: API calls actually sent, from outputs/logs/token_usage.csv. Cached answers: responses stored in outputs/llm_cache, reused on re-runs at no cost. Steps that called an API outside src/llm.py (for example the original topic naming in src/name_clusters.py) are not in this log.
