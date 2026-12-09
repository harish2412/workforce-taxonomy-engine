"""Seniority from skills: can the skills a posting asks for tell an entry-level role from a senior one?

Each posting becomes a 0/1 vector over our 107 skill topics (via its extracted statements).
A logistic regression predicts the posting's LinkedIn experience level, grouped into three bands:
    Junior = Internship, Entry level · Mid = Associate, Mid-Senior level · Senior = Director, Executive
("Not stated" postings are left out of training and get a prediction only.)

Everything is 5-fold cross-validated, so every posting's prediction comes from a model that never saw it.
A title-keyword baseline is reported next to it, so the slide can say honestly how much the skills add.
No GPU or LLM needed.

    python src/seniority.py
Writes outputs/seniority/: summary.csv, confusion.csv, topic_signals.csv, predictions.csv, model.joblib
"""
from __future__ import annotations

import re
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]


def _skill_paths():
    """The skill taxonomy in use (config.yaml skills: labels_npy, taxonomy_csv), so a rebuild needs no code change."""
    import yaml
    s = yaml.safe_load(open(ROOT / "config.yaml"))["skills"]
    return ROOT / s["labels_npy"], ROOT / s["taxonomy_csv"]
OUT = ROOT / "outputs/seniority"

BANDS = {"Internship": "Junior", "Entry level": "Junior", "Associate": "Mid",
         "Mid-Senior level": "Mid", "Director": "Senior", "Executive": "Senior"}
ORDER = ["Junior", "Mid", "Senior"]
TITLE_RULES = [  # baseline: seniority words in the job title only
    ("Senior", r"\b(director|vp|vice president|head of|chief|executive|principal|president)\b"),
    ("Junior", r"\b(intern|internship|trainee|junior|jr|entry|assistant|apprentice|associate)\b"),
]


def posting_topic_matrix():
    """Posting x skill topic presence. With skills.postings_csv in config.yaml (the Gemini statement table), every
    mention already carries its posting; otherwise Rule + NLP mentions are matched to their unique statement."""
    import yaml
    cfg = yaml.safe_load(open(ROOT / "config.yaml"))["skills"]
    if cfg.get("postings_csv") and (ROOT / cfg["postings_csv"]).exists():
        links = pd.read_csv(ROOT / cfg["postings_csv"], dtype={"job_id": str})
        u = pd.read_csv(ROOT / cfg["statements_csv"])
        lab = dict(zip(u["statement_id"], np.load(_skill_paths()[0])))
        links["topic"] = links["statement_id"].map(lab)
        mapped = links[links["topic"].notna() & (links["topic"] >= 0)].copy()
        mapped["topic"] = mapped["topic"].astype(int)
        mapped["job_id"] = pd.to_numeric(mapped["job_id"], errors="coerce")
        mapped = mapped[mapped["job_id"].notna()].astype({"job_id": "int64"})
        X = pd.crosstab(mapped["job_id"], mapped["topic"]).clip(upper=1)
        return X, mapped, len(links)
    s = pd.read_csv(ROOT / "data/extracted/skill_statements_sample.csv")
    u = pd.read_csv(ROOT / "data/processed/unique_statements_cleaned.csv")
    lab = np.load(_skill_paths()[0])
    lookup = {str(t).strip().lower(): int(l) for t, l in zip(u["statement"], lab)}
    key = s["statement"].astype(str).str.strip().str.lower().map(lookup)
    key = key.fillna(s["statement_norm"].astype(str).str.strip().str.lower().map(lookup))
    s["topic"] = key
    mapped = s[s["topic"].notna() & (s["topic"] >= 0)].copy()
    mapped["topic"] = mapped["topic"].astype(int)
    X = pd.crosstab(mapped["job_id"], mapped["topic"]).clip(upper=1)
    return X, mapped, len(s)


def title_baseline(titles: pd.Series) -> np.ndarray:
    out = []
    for t in titles.fillna("").str.lower():
        label = "Mid"
        for band, pat in TITLE_RULES:
            if re.search(pat, t):
                label = band
                break
        out.append(label)
    return np.array(out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tax = pd.read_csv(_skill_paths()[1])
    name = dict(zip(tax["skill_id"], tax["skill_name"]))
    group = dict(zip(tax["skill_id"], tax["parent_group"]))

    posts = pd.read_csv(ROOT / "data/raw/sample_postings.csv")
    posts["band"] = posts["experience_level"].map(BANDS)
    X, mapped, n_raw = posting_topic_matrix()
    print(f"{len(mapped):,} of {n_raw:,} extracted statements map to a skill topic; "
          f"{len(X)} postings have at least one")

    df = posts.set_index("job_id").join(X, how="inner")
    cols = list(X.columns)
    df[cols] = df[cols].fillna(0)
    train = df[df["band"].notna()]
    y = train["band"].to_numpy(dtype=object)
    Xtr = train[cols].values

    clf = LogisticRegression(max_iter=5000, C=0.5, class_weight="balanced")
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    proba = cross_val_predict(clf, Xtr, y, cv=cv, method="predict_proba")
    classes = sorted(set(y))
    pred = np.array(classes)[proba.argmax(1)]
    base = title_baseline(train["title"])

    js = y != "Mid"
    clf_js = LogisticRegression(max_iter=5000, C=0.5, class_weight="balanced")
    pred_js = cross_val_predict(clf_js, Xtr[js], y[js], cv=cv)

    # does the skill signal hold once job family is controlled for?
    fam = pd.get_dummies(train["job_family"]).to_numpy(float)
    def cv_eval(M, yy):
        pr = cross_val_predict(LogisticRegression(max_iter=5000, C=0.5, class_weight="balanced"), M, yy, cv=cv)
        return (pr == yy).mean(), f1_score(yy, pr, average="macro"), pr
    fam_acc, fam_f1, _ = cv_eval(fam, y)
    both_acc, both_f1, _ = cv_eval(np.c_[Xtr, fam], y)
    famjs_acc, famjs_f1, _ = cv_eval(fam[js], y[js])
    per_family = (pd.DataFrame({"job_family": train["job_family"].to_numpy()[js], "correct": pred_js == y[js]})
                  .groupby("job_family").agg(junior_senior_postings=("correct", "size"), accuracy=("correct", "mean"))
                  .sort_values("accuracy", ascending=False).round(3))
    per_family.to_csv(OUT / "by_family.csv")

    summary = pd.DataFrame([
        {"model": "Skills only (3 bands)", "postings": len(y), "accuracy": (pred == y).mean(),
         "macro_f1": f1_score(y, pred, average="macro")},
        {"model": "Title keywords (3 bands)", "postings": len(y), "accuracy": (base == y).mean(),
         "macro_f1": f1_score(y, base, average="macro")},
        {"model": "Skills only (Junior vs Senior)", "postings": int(js.sum()),
         "accuracy": (pred_js == y[js]).mean(), "macro_f1": f1_score(y[js], pred_js, average="macro")},
        {"model": "Majority class (3 bands)", "postings": len(y),
         "accuracy": pd.Series(y).value_counts(normalize=True).max(), "macro_f1": np.nan},
        {"model": "Job family only (3 bands)", "postings": len(y), "accuracy": fam_acc, "macro_f1": fam_f1},
        {"model": "Skills + job family (3 bands)", "postings": len(y), "accuracy": both_acc, "macro_f1": both_f1},
        {"model": "Job family only (Junior vs Senior)", "postings": int(js.sum()), "accuracy": famjs_acc,
         "macro_f1": famjs_f1},
    ]).round(3)
    summary.to_csv(OUT / "summary.csv", index=False)
    pd.DataFrame(confusion_matrix(y, pred, labels=ORDER), index=[f"true {b}" for b in ORDER],
                 columns=[f"pred {b}" for b in ORDER]).to_csv(OUT / "confusion.csv")

    # which skills signal which band: lift = P(band | topic present) / P(band)
    rows = []
    for c in cols:
        has = train[c].values > 0
        if has.sum() < 8:
            continue
        r = {"skill_id": c, "skill": name.get(c, c), "group": group.get(c, ""), "postings": int(has.sum())}
        for b in ORDER:
            r[f"lift_{b.lower()}"] = round((y[has] == b).mean() / (y == b).mean(), 2)
        rows.append(r)
    signals = pd.DataFrame(rows).sort_values("lift_senior", ascending=False)
    signals.to_csv(OUT / "topic_signals.csv", index=False)

    # final model on all labelled postings, used for 'Not stated' postings and the demo page
    clf.fit(Xtr, y)
    joblib.dump({"model": clf, "columns": cols, "classes": list(clf.classes_)}, OUT / "model.joblib")

    preds = pd.DataFrame(proba, columns=[f"p_{c.lower()}" for c in classes], index=train.index)
    preds["predicted"] = pred
    unl = df[df["band"].isna()]
    if len(unl):
        pu = clf.predict_proba(unl[cols].values)
        extra = pd.DataFrame(pu, columns=[f"p_{c.lower()}" for c in clf.classes_], index=unl.index)
        extra["predicted"] = np.array(clf.classes_)[pu.argmax(1)]
        preds = pd.concat([preds, extra])
    preds["cross_validated"] = preds.index.isin(train.index)
    preds = posts.set_index("job_id")[["title", "job_family", "experience_level", "band"]].join(preds, how="inner")
    preds["n_skill_topics"] = df.loc[preds.index, cols].sum(1).astype(int)
    preds.reset_index().to_csv(OUT / "predictions.csv", index=False)

    print("\n" + summary.to_string(index=False))
    print("\nConfusion (rows = true):\n" + pd.read_csv(OUT / "confusion.csv", index_col=0).to_string())
    print("\nMean skill topics per posting:",
          pd.Series(Xtr.sum(1)).groupby(y).mean().round(1).to_dict())
    print("\nStrongest senior signals:\n" + signals.head(6)[["skill", "postings", "lift_senior", "lift_junior"]].to_string(index=False))
    print("\nStrongest junior signals:\n" + signals.sort_values("lift_junior", ascending=False).head(6)[["skill", "postings", "lift_junior", "lift_senior"]].to_string(index=False))
    print("\nJunior vs Senior accuracy within each job family (skills-only model, cross-validated):\n"
          + per_family.to_string())
    print(f"\nSaved -> {OUT}")


if __name__ == "__main__":
    sys.exit(main())
