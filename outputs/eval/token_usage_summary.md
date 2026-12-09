| Stage | Provider | Model | Calls | Prompt tokens | Completion tokens | Total | Cached answers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sprint 6: initiative decomposition (demo and gold set) | gemini | gemini-3.5-flash-lite | 35 | 5,181 | 2,532 | 7,713 | 35 |
| Sprint 6: initiative decomposition (demo and gold set) | anthropic | claude-opus-5-5 | 35 | 8,541 | 6,120 | 14,661 | 35 |
| Sprint 6: hierarchy review and rebuild | anthropic | claude-opus-5-5 | 65 | 35,657 | 19,235 | 54,892 | 65 |
| Sprint 6: hierarchy review and rebuild | anthropic | claude-fable-5-2 | 91 | 24,420 | 18,507 | 42,927 | 91 |
| Skill extraction bake-off and v3 run (Gemini) | gemini | gemini-3.5-flash-lite | 201 | 290,175 | 259,689 | 549,864 | 201 |
| Final: task topic naming | anthropic | claude-opus-5-5 | 60 | 56,951 | 11,029 | 67,980 | 60 |
| Final: task hierarchy | anthropic | claude-opus-5-5 | 1 | 6,874 | 3,154 | 10,028 | 1 |
| **Total** | | | 488 | 427,799 | 320,266 | 748,065 | 488 |

Calls and tokens: API calls actually sent, from outputs/logs/token_usage.csv. Cached answers: responses stored in outputs/llm_cache, reused on re-runs at no cost. Steps that called an API outside src/llm.py (for example the original topic naming in src/name_clusters.py) are not in this log.
