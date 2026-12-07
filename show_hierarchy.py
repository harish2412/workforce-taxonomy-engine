"""Print a hierarchy CSV for hand review: domain -> group -> leaf topics, with descriptions.
    python show_hierarchy.py outputs/topics/hierarchy_k100_v2.csv
"""
import sys

import pandas as pd

path = sys.argv[1] if len(sys.argv) > 1 else "outputs/topics/hierarchy_k100_v2.csv"
h = pd.read_csv(path)
for d, dd in h.groupby("top_level_domain"):
    branch = dd["branch"].iloc[0] if "branch" in dd else ""
    print(f"\n== {d}  [{branch}]  ({len(dd)} topics)")
    if "domain_description" in dd:
        print(f"   {dd['domain_description'].iloc[0]}")
    for g, gg in dd.groupby("parent_group"):
        print(f"\n   -- {g}  ({len(gg)})")
        if "group_description" in gg:
            print(f"      {gg['group_description'].iloc[0]}")
        for _, r in gg.iterrows():
            print(f"        {r['skill_id']:>4}  {r['skill_name']}")
