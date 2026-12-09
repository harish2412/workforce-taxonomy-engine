"""Internal mobility view: within one job family, which skills separate senior postings from junior ones?

This answers "same kind of job, different seniority" (e.g. what a junior data analyst would need to grow
into a senior role), rather than predicting seniority across all families at once (src/seniority.py).

For each job family:
  share_junior = share of that family's Junior postings asking for the skill topic
  share_senior = share of that family's Senior postings asking for it
  gap          = share_senior - share_junior   (positive = a step-up skill; negative = an entry-level skill)
Requirement topics (degrees, schedules, generic hiring terms) are left out. A topic is listed only when at least 2 postings in the larger group ask for it. With about 6 postings per band
per family, gaps are indicative, so counts are always shown next to the shares.

Exact occupation titles are too sparse in the 400-posting sample (no title repeats at both levels), so the job
family is the closest "same occupation" unit available. Bands: Junior = Internship, Entry level;
Senior = Director, Executive (Mid is left out to sharpen the contrast).

    python src/internal_mobility.py
    python src/internal_mobility.py --family "Software & IT"
Writes outputs/seniority/mobility_by_family.csv (all families) and prints the top gaps.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import load_config, requirement_ids  # noqa: E402
from seniority import BANDS, _skill_paths, posting_topic_matrix  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/seniority/mobility_by_family.csv"
MIN_COUNT = 2


def build() -> pd.DataFrame:
    tax = pd.read_csv(_skill_paths()[1])
    name = dict(zip(tax["skill_id"], tax["skill_name"]))
    posts = pd.read_csv(ROOT / "data/raw/sample_postings.csv")
    posts["band"] = posts["experience_level"].map(BANDS)
    X, _, _ = posting_topic_matrix()
    df = posts.set_index("job_id").join(X, how="inner")
    req = requirement_ids(load_config())            # degrees, schedules, generic terms: not skills
    cols = [c for c in X.columns if c not in req]
    df[cols] = df[cols].fillna(0)
    df = df[df["band"].isin(["Junior", "Senior"])]

    rows = []
    for fam, d in df.groupby("job_family"):
        j, s = d[d["band"] == "Junior"], d[d["band"] == "Senior"]
        if len(j) < 3 or len(s) < 3:
            continue
        for c in cols:
            nj, ns = int((j[c] > 0).sum()), int((s[c] > 0).sum())
            if max(nj, ns) < MIN_COUNT:
                continue
            sj, ss = nj / len(j), ns / len(s)
            rows.append({"job_family": fam, "skill_id": c, "skill": name.get(c, c),
                         "junior_postings": len(j), "junior_with_skill": nj, "share_junior": round(sj, 2),
                         "senior_postings": len(s), "senior_with_skill": ns, "share_senior": round(ss, 2),
                         "gap": round(ss - sj, 2)})
    return pd.DataFrame(rows).sort_values(["job_family", "gap"], ascending=[True, False])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family")
    ap.add_argument("--top", type=int, default=4)
    a = ap.parse_args()
    m = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    m.to_csv(OUT, index=False)
    fams = [a.family] if a.family else sorted(m["job_family"].unique())
    for fam in fams:
        d = m[m["job_family"] == fam]
        if d.empty:
            print(f"\n{fam}: no data")
            continue
        up, entry = d.nlargest(a.top, "gap"), d.nsmallest(a.top, "gap")
        nj, ns = d["junior_postings"].iloc[0], d["senior_postings"].iloc[0]
        print(f"\n== {fam}  ({nj} junior, {ns} senior postings)")
        print("   step-up skills (more common in senior postings):")
        for r in up[up["gap"] > 0].itertuples():
            print(f"     {r.skill:48s} junior {r.junior_with_skill}/{nj}  senior {r.senior_with_skill}/{ns}  gap {r.gap:+.2f}")
        print("   entry-level skills (more common in junior postings):")
        for r in entry[entry["gap"] < 0].itertuples():
            print(f"     {r.skill:48s} junior {r.junior_with_skill}/{nj}  senior {r.senior_with_skill}/{ns}  gap {r.gap:+.2f}")
    print(f"\nSaved -> {OUT}")


if __name__ == "__main__":
    main()
