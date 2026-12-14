"""Labels from the board's department field, for departments that clearly fit one class.

PROPOSED MAPPING: for Aniso to review. Not used for any label until approved.

Rules are regular expressions matched case-insensitively against the full
department path (Greenhouse paths look like "Engineering > Software Engineering").
A department gets a class only when exactly one class's rules match. A path that
matches an Other rule and also mentions engineering ("Sales > Sales Engineering")
is unclear. Unclear and missing departments go to the LLM labeler instead.

Department names are short board categories, not posting text; the review report
lists them with counts.

Usage:
    python -m rolesort.department_labels    # writes reports/department_mapping_review.md
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from rolesort.weak_labels import LABELS

REPO_ROOT = Path(__file__).resolve().parent.parent
EXPORT = REPO_ROOT / "data" / "postings.jsonl"  # latest export: has department and team
FROZEN = REPO_ROOT / "data" / "frozen" / "postings.jsonl"
TO_LABEL = REPO_ROOT / "labels" / "to_label.csv"
REVIEW = REPO_ROOT / "reports" / "department_mapping_review.md"

DEPARTMENT_RULES: dict[str, list[str]] = {
    "AI/ML": [
        r"machine learning", r"\bml\b", r"\bai research", r"research & engineering",
        r"applied (ml|machine learning)", r"\bai/ml\b",
    ],
    "Software": [
        r"software eng", r"\bsw eng", r"\bbackend\b", r"back-end", r"\bfrontend\b", r"front-end",
        r"\bmobile\b", r"\bios\b", r"\bandroid\b", r"infrastructure platform eng",
        r"site reliability", r"\bsre\b", r"developer (productivity|tools|experience)",
    ],
    "Data": [
        r"data science", r"data engineering", r"\banalytics\b", r"business intelligence",
    ],
    "Other": [
        r"\bsales\b", r"go[ -]to[ -]market", r"\bgtm\b", r"marketing", r"\bpeople\b", r"finance",
        r"\blegal\b", r"recruit", r"\btalent\b", r"customer success", r"customer experience",
        r"customer support", r"communications", r"\brevenue\b", r"product management",
        r"\bdesign\b", r"\bpolicy\b", r"workplace", r"real estate", r"accounting",
        r"user operations", r"business development", r"partnerships", r"\bbrand\b", r"\bhr\b",
        r"human resources", r"\bg&a\b", r"\bpr\b",
    ],
}
_COMPILED = {label: [re.compile(p, re.I) for p in pats] for label, pats in DEPARTMENT_RULES.items()}
_ENGINEERING = re.compile(r"engineer", re.I)


def department_text(department: str, team: str) -> str:
    """The text the rules read: department path, plus team when it adds something."""
    parts = [p for p in (department.strip(), team.strip()) if p]
    if len(parts) == 2 and parts[1].lower() in parts[0].lower():
        parts = parts[:1]
    return " > ".join(parts)


def matched(text: str) -> set[str]:
    return {label for label, pats in _COMPILED.items() if any(p.search(text) for p in pats)}


def department_label(department: str, team: str = "") -> str | None:
    """The class a department clearly points to, or None (missing or unclear)."""
    text = department_text(department, team)
    if not text:
        return None
    labels = matched(text)
    if labels == {"Other"} and _ENGINEERING.search(text):
        return None  # e.g. "Sales > Sales Engineering": technical role inside a business org
    return labels.pop() if len(labels) == 1 else None


# ------------------------------------------------------------------ review


def load_departments(export: Path = EXPORT) -> dict[str, tuple[str, str]]:
    deps = {}
    for line in export.open(encoding="utf-8"):
        r = json.loads(line)
        deps[r["posting_id"]] = (r.get("department", ""), r.get("team", ""))
    return deps


def review() -> str:
    deps = load_departments()
    frozen = [json.loads(line) for line in FROZEN.open(encoding="utf-8")]
    sample = {r["posting_id"]: r["split"] for r in csv.DictReader(TO_LABEL.open())}

    def label_of(pid):
        d, t = deps.get(pid, ("", ""))
        return department_label(d, t)

    out = ["# Department mapping review (proposal)", ""]
    out.append("Rules are in `rolesort/department_labels.py`. Nothing is labeled until Aniso approves them.")
    out.append("")

    # Coverage on the 300 sample.
    out += ["## Coverage on the 300 postings to label", "", "| Set | n | " + " | ".join(LABELS) + " | Unclear | No department |", "|---|---|" + "---|" * (len(LABELS) + 2)]
    for split, name in (("val", "Validation"), ("test", "Test")):
        pids = [p for p, s in sample.items() if s == split]
        c = Counter((label_of(p) or ("missing" if not department_text(*deps.get(p, ("", ""))) else "unclear")) for p in pids)
        out.append(f"| {name} | {len(pids)} | " + " | ".join(str(c[l]) for l in LABELS) + f" | {c['unclear']} | {c['missing']} |")
    out.append("")

    # Agreement with title weak labels, train companies only.
    out += [
        "## Check against title labels (train companies only)", "",
        "For train postings whose title has a weak label: how often the department label agrees.",
        "Validation and test postings are not used to judge the rules.", "",
        "| Department label | Train postings | With title label | Agree with title |", "|---|---|---|---|",
    ]
    train = [r for r in frozen if r["split"] == "train"]
    per = defaultdict(lambda: [0, 0, 0])
    disagreements = defaultdict(Counter)
    for r in train:
        dl = label_of(r["posting_id"])
        if not dl:
            continue
        per[dl][0] += 1
        if r["weak_label"]:
            per[dl][1] += 1
            per[dl][2] += r["weak_label"] == dl
            if r["weak_label"] != dl:
                disagreements[dl][r["weak_label"]] += 1
    for label in LABELS:
        n, with_title, agree = per[label]
        pct = f"{agree / with_title:.0%}" if with_title else "n/a"
        why = ", ".join(f"{k} {v}" for k, v in disagreements[label].most_common(3))
        out.append(f"| {label} | {n} | {with_title} | {agree} ({pct}){'; title says ' + why if why else ''} |")
    out.append("")

    # What each class's rules capture, and what's left unclear (all postings, for counts).
    all_text = Counter(department_text(*deps[r["posting_id"]]) for r in frozen if r["posting_id"] in deps)
    for label in LABELS:
        out += [f"## Departments mapped to {label} (top 25 by postings)", ""]
        rows = [(n, t) for t, n in all_text.items() if t and department_label(t) == label]
        for n, t in sorted(rows, reverse=True)[:25]:
            out.append(f"- {n} · {t}")
        out += [f"- ({len(rows)} distinct departments in total)", ""]
    out += ["## Most common unclear departments (go to the LLM)", ""]
    rows = [(n, t) for t, n in all_text.items() if t and department_label(t) is None]
    for n, t in sorted(rows, reverse=True)[:40]:
        out.append(f"- {n} · {t}")
    return "\n".join(out) + "\n"


def main() -> None:
    text = review()
    REVIEW.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
