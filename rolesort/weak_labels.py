"""Weak labels from job titles: a few keyword rules that label only the clear cases.

A title gets a weak label only when the rules point to exactly one class. A title
is *vague* (no weak label, never used for training) when it:
- matches a VAGUE pattern (roles whose class depends on the description, such as
  "Solutions Architect" or "Forward Deployed Engineer"; see LABELING_GUIDE.md),
- matches rules for two or more classes ("Software Engineer, AI"), or
- matches nothing.

The one exception to "matches nothing": a title that says "engineer" or
"engineering" but names no class is labeled Software, because at the companies
we scrape an unqualified engineer is almost always a software engineer.

Usage:
    python -m rolesort.weak_labels    # prints counts and writes reports/weak_labels_summary.json
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

LABELS = ("AI/ML", "Software", "Data", "Other")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_POSTINGS = REPO_ROOT / "data" / "postings.jsonl"
DEFAULT_SUMMARY = REPO_ROOT / "reports" / "weak_labels_summary.json"

# Patterns are regular expressions matched case-insensitively against the title.
# \b marks a word boundary, so r"\bai\b" matches "AI Engineer" but not "Email".
RULES: dict[str, list[str]] = {
    "AI/ML": [
        r"machine learning", r"\bml\b", r"\bai\b", r"artificial intelligence",
        r"deep learning", r"\bllms?\b", r"\bnlp\b", r"natural language",
        r"computer vision", r"research scientist", r"applied scientist",
        r"\bmlops\b", r"\bgenai\b", r"generative",
    ],
    "Software": [
        r"software", r"\bswe\b", r"back[- ]?end", r"front[- ]?end", r"full[- ]?stack",
        r"\bios\b", r"\bandroid\b", r"mobile engineer", r"web developer", r"developer\b",
        r"devops", r"site reliability", r"\bsre\b", r"infrastructure engineer",
        r"platform engineer", r"security engineer", r"systems engineer",
        r"reliability engineer", r"rendering engineer", r"build engineer",
        r"production engineer", r"\bqa\b", r"test engineer", r"quality engineer",
    ],
    "Data": [
        # Data scientists are labeled Data unless the title also names AI/ML (then the
        # title conflicts and is vague). Decision recorded in PLAN.md "Plan changes".
        r"data scien", r"data engineer", r"data analyst", r"\banalytics\b", r"business intelligence",
        r"\bbi\b", r"data warehouse", r"\betl\b", r"data platform", r"data infrastructure",
        r"insights analyst", r"product analyst", r"business analyst",
    ],
    "Other": [
        r"account executive", r"account manager", r"\bsales\b", r"recruit", r"talent",
        r"counsel", r"legal", r"attorney", r"paralegal", r"marketing", r"\bfinance\b",
        r"financial", r"accountant", r"accounting", r"comptab", r"\btax\b", r"payroll",
        r"people partner", r"\bhr\b", r"human resources", r"customer success",
        r"designer", r"product design", r"product manager", r"product management",
        r"head of product", r"director of product", r"program manager",
        r"\boperations\b", r"communications", r"public relations", r"executive assistant",
        r"workplace", r"real estate", r"benefits", r"compensation", r"partnerships",
        r"business development", r"\bbdr\b", r"\bsdr\b", r"account development",
        r"sales development", r"strategist", r"\brisk\b", r"compliance", r"\baudit",
        r"customer support", r"support specialist", r"enablement", r"\bpaid media\b",
        r"\bad ops\b", r"industry manager", r"\bprocurement\b", r"\bcontroller\b",
        r"\bbrand\b", r"creative", r"producer", r"administrative", r"payable", r"receivable",
        r"relations\b", r"strategy", r"business partner", r"transformation", r"government",
        r"\badvisor\b", r"corporate development", r"\bevents?\b", r"\bventes\b",
        r"comptes", r"\bpricing\b", r"technician", r"facilit", r"\bdeal desk\b",
        r"hardware", r"mechanical", r"electrical", r"industriali[sz]ation", r"manufacturing engineer",
        r"developer (relations|engagement|advocate)", r"\bdevrel\b", r"\bcontent\b",
        r"\bexecutive\b", r"\bsourcer\b", r"\bwriter\b", r"\beditor\b",
        r"manager, product", r"\bpolicy\b",
    ],
}

# Titles whose class depends on what the job actually does. Never weak-labeled.
VAGUE: list[str] = [
    r"solutions? architect", r"solutions? engineer", r"sales engineer",
    r"forward[- ]deployed", r"member of technical staff", r"technical staff",
    r"technical services? engineer", r"\btse\b", r"field engineer", r"customer engineer",
    r"\bconsultant\b", r"summer student", r"\bco-?op student\b", r"technology analyst",
    r"\bresearcher\b", r"research engineer", r"\bquant", r"\barchitect\b",
    r"consulting engineer", r"technical solutions", r"backline", r"support engineer",
    r"field cto", r"technical account manager", r"implementation engineer",
]

# Fallback: an engineer title that names no class is treated as Software.
ENGINEER_FALLBACK = r"\bengineer(ing)?\b"

_COMPILED = {label: [re.compile(p, re.I) for p in pats] for label, pats in RULES.items()}
_VAGUE = [re.compile(p, re.I) for p in VAGUE]
_FALLBACK = re.compile(ENGINEER_FALLBACK, re.I)


def matched_labels(title: str) -> set[str]:
    """Return every class whose rules match the title."""
    return {label for label, pats in _COMPILED.items() if any(p.search(title) for p in pats)}


def is_vague_pattern(title: str) -> bool:
    """True if the title names a role whose class depends on the description."""
    return any(p.search(title) for p in _VAGUE)


def weak_label(title: str) -> str | None:
    """Return the single class a clear title points to, or None if the title is vague."""
    if is_vague_pattern(title):
        return None
    labels = matched_labels(title)
    if len(labels) == 1:
        return labels.pop()
    if not labels and _FALLBACK.search(title):
        return "Software"
    return None


def vague_reason(title: str) -> str | None:
    """Why a title is vague ("pattern", "conflict" or "no_match"), or None if it is clear."""
    if is_vague_pattern(title):
        return "pattern"
    labels = matched_labels(title)
    if len(labels) > 1:
        return "conflict"
    if not labels and not _FALLBACK.search(title):
        return "no_match"
    return None


def summarise(titles: list[str]) -> dict:
    """Counts of weak labels and vague reasons. Contains no titles."""
    labels = Counter(weak_label(t) or "vague" for t in titles)
    reasons = Counter(r for r in (vague_reason(t) for t in titles) if r)
    return {
        "total": len(titles),
        "by_weak_label": {k: labels.get(k, 0) for k in (*LABELS, "vague")},
        "vague_by_reason": dict(reasons),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Weak-label postings by title and print counts.")
    parser.add_argument("--postings", type=Path, default=DEFAULT_POSTINGS)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--show", choices=[*LABELS, "vague"], help="print titles given this label")
    args = parser.parse_args(argv)

    rows = [json.loads(line) for line in args.postings.open(encoding="utf-8")]
    titles = [r["title"] for r in rows]
    summary = summarise(titles)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    if args.show:
        for title in sorted(set(titles)):
            if (weak_label(title) or "vague") == args.show:
                print(f"  {title}")


if __name__ == "__main__":
    main()
