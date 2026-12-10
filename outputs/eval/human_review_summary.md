# Human review

One team member reviewed the outputs below on 2026-12-10, using `human_review.xlsx` built from the sheets in `outputs/review/`. The answers are stored back in those sheets.

| What was reviewed | Rows | Result | Sheet |
|---|---|---|---|
| Gold set, expected task topics | 30 of 30 | 30 confirmed, 0 changed | `gold_remap_task.csv` |
| Gold set, expected skill topics | 30 of 30 | 30 confirmed, 0 changed | `gold_remap_skill.csv` |
| Topic names flagged by the AI pre-review | 27 (13 task, 14 skill) | 27 accepted, 0 renamed | `task_topic_names_check.csv`, `skill_topic_names_check.csv` (`human_ok`) |
| Groups a second model called mixed | 7 groups, 19 topics | 1 topic moved, 0 groups renamed | `task_hierarchy_check.csv` (`move_to_group`) |
| Extracted duties, about 4 from each of 10 postings | 37 | 34 real duties, 3 not (91.9%) | `task_extraction_spotcheck_10.csv` (`human_ok`, `human_note`) |

The move: "Present research findings and share insights" (OT041) went from "Clinical care, lab science and testing" to "Stakeholder communication and meetings". Presenting research is not clinical or lab work.

The three duties judged wrong:

| Statement | Duty | Reason |
|---|---|---|
| TSK_3900960548_003 | Help set direction and execute design and content development with creative leadership | Supported but vague, mixes the reporting line into the duty |
| TSK_3902364109_009 | Follow financial policies, cash handling procedures, and applicable laws and regulations | A rule the job follows, not a duty |
| TSK_3905306088_003 | Support department director with scheduling | Adds "department director", which is not in the quote |

Human precision on the duty sample is 91.9% (34 of 37), against 97.8% from the automated check on all 5,601 extracted tasks.

The gold set results and the 0.609 status threshold did not change, because no gold label changed.

Not reviewed by a person: the 173 topic names the AI pre-review rated good, and the 63 groups the second model called coherent. There was one reviewer, so there is no agreement score.
