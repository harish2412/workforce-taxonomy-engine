| Stage | Provider | Model | Calls | Prompt tokens | Completion tokens | Total | Cached answers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sprint 6: initiative decomposition (demo and gold set) | gemini | gemini-3.5-flash-lite | 35 | 5,181 | 2,532 | 7,713 | 35 |
| Sprint 6: initiative decomposition (demo and gold set) | anthropic | claude-opus-5-5 | 35 | 8,541 | 6,120 | 14,661 | 35 |
| Sprint 6: hierarchy review and rebuild | anthropic | claude-opus-5-5 | 65 | 35,657 | 19,235 | 54,892 | 65 |
| Sprint 6: hierarchy review and rebuild | anthropic | claude-fable-5-2 | 91 | 24,420 | 18,507 | 42,927 | 91 |
| Skill extraction bake-off and v3 run (Gemini) | gemini | gemini-3.5-flash-lite | 601 | 913,494 | 885,485 | 1,798,979 | 201 |
| Final: same-corpus task extraction | anthropic | claude-opus-5-5 | 400 | 904,048 | 955,683 | 1,859,731 | 0 |
| Final: task extraction verification | anthropic | claude-sonnet-5-5 | 409 | 976,443 | 145,308 | 1,121,751 | 0 |
| Final: task topic naming | anthropic | claude-opus-5-5 | 251 | 238,334 | 45,273 | 283,607 | 0 |
| Final: task hierarchy | anthropic | claude-opus-5-5 | 3 | 29,199 | 11,741 | 40,940 | 0 |
| Final: hierarchy review (second model) | anthropic | claude-fable-5-2 | 3 | 18,044 | 9,515 | 27,559 | 0 |
| Final: skill topic naming | anthropic | claude-opus-5-5 | 130 | 97,201 | 23,147 | 120,348 | 0 |
| Final: skill hierarchy | anthropic | claude-opus-5-5 | 1 | 10,715 | 6,083 | 16,798 | 0 |
| **Total** | | | 2,024 | 3,261,277 | 2,128,629 | 5,389,906 | 427 |

Calls and tokens: API calls actually sent, from outputs/logs/token_usage*.csv (all machines, duplicates counted once). Cached answers: responses stored in outputs/llm_cache, reused on re-runs at no cost. Steps that called an API outside src/llm.py (for example the original topic naming in src/name_clusters.py) are not in this log.
