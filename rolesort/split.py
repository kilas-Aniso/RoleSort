"""Merge duplicate postings, then split by company into train, validation and test.

Why by company: one company's postings share template text ("About Stripe..."),
so a random split would let the model score well by recognising companies.
Every posting from a company goes into exactly one split.

Steps:
1. Dedup. Postings from the same company with the same description (after
   whitespace and case are normalised) are one posting. The one with the
   smallest posting_id is kept; the others are recorded as duplicates of it.
   If the merged titles disagree on their weak label, the posting is vague.
2. Assign companies. A seeded random search tries many company assignments and
   keeps the one whose validation and test pools come closest to the target
   share of every category (each weak-label class, plus vague titles), while
   meeting minimum counts so there is enough to hand-label in each pool.
3. Freeze. ``data/frozen/postings.jsonl`` (gitignored, has text) is the snapshot
   everything downstream reads, so re-running the export can't change the split.
   ``splits/`` (committed) holds posting IDs, companies and labels only.

Only weak labels and title vagueness are used to choose the split. No hand
labels exist yet, and no model has been trained.

Usage:
    python -m rolesort.split [--force]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from rolesort.weak_labels import LABELS, vague_reason, weak_label

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_POSTINGS = REPO_ROOT / "data" / "postings.jsonl"
FROZEN = REPO_ROOT / "data" / "frozen" / "postings.jsonl"
SPLITS_DIR = REPO_ROOT / "splits"
SUMMARY = REPO_ROOT / "reports" / "split_summary.json"

SPLITS = ("train", "val", "test")
CATEGORIES = (*LABELS, "vague")
TARGET_SHARE = {"val": 0.10, "test": 0.20}
# Minimum postings per category in a pool. Each is at least what label_tool's
# SAMPLE_PLAN takes from that pool (a test checks this), so the hand-label sample
# can always be drawn. Validation needs 25+ clear Data titles (decision 2026-12-13).
MINIMUMS = {
    "val": {"AI/ML": 15, "Software": 30, "Data": 30, "Other": 30, "vague": 60},
    "test": {"AI/ML": 30, "Software": 60, "Data": 30, "Other": 60, "vague": 150},
}
MIN_COMPANIES = {"val": 4, "test": 6}
SEED = 13
TRIALS = 20_000


def normalise(text: str) -> str:
    """Lowercase and collapse whitespace, so formatting differences don't hide duplicates."""
    return " ".join(text.lower().split())


@dataclass
class Group:
    """One unique posting and the duplicates merged into it."""

    keep: dict
    duplicates: list[dict] = field(default_factory=list)

    @property
    def titles(self) -> list[str]:
        return [self.keep["title"]] + [d["title"] for d in self.duplicates]


def dedup(rows: list[dict]) -> list[Group]:
    """Group postings by (company, normalised description); keep the smallest posting_id."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["company"], normalise(row["description"]))].append(row)
    result = []
    for members in groups.values():
        members.sort(key=lambda r: r["posting_id"])
        result.append(Group(keep=members[0], duplicates=members[1:]))
    result.sort(key=lambda g: g.keep["posting_id"])
    return result


def group_label(group: Group) -> tuple[str | None, str | None]:
    """Weak label and vague reason for a merged posting.

    All titles must agree on one label; if they don't, the posting is vague.
    """
    labels = {weak_label(t) for t in group.titles}
    if len(labels) == 1:
        label = labels.pop()
        return label, (None if label else vague_reason(group.keep["title"]))
    return None, "merged_titles_disagree"


def category(label: str | None) -> str:
    return label or "vague"


def company_counts(records: list[dict]) -> dict[str, Counter]:
    """Postings per category for each company."""
    counts: dict[str, Counter] = defaultdict(Counter)
    for rec in records:
        counts[rec["company"]][category(rec["weak_label"])] += 1
    return counts


def pool_counts(assignment: dict[str, str], counts: dict[str, Counter]) -> dict[str, Counter]:
    pools = {s: Counter() for s in SPLITS}
    for company, split in assignment.items():
        pools[split].update(counts[company])
    return pools


def meets_minimums(assignment: dict[str, str], pools: dict[str, Counter]) -> bool:
    for split, mins in MINIMUMS.items():
        if any(pools[split][cat] < n for cat, n in mins.items()):
            return False
        if sum(1 for s in assignment.values() if s == split) < MIN_COMPANIES[split]:
            return False
    return True


def score(pools: dict[str, Counter], totals: Counter) -> float:
    """Squared distance of each pool's share of each category from its target. Lower is better."""
    loss = 0.0
    for split, target in TARGET_SHARE.items():
        for cat in CATEGORIES:
            if totals[cat]:
                loss += (pools[split][cat] / totals[cat] - target) ** 2
    return loss


def assign_companies(
    counts: dict[str, Counter], seed: int = SEED, trials: int = TRIALS
) -> dict[str, str]:
    """Seeded random search for the company assignment with the best score that meets the minimums."""
    rng = random.Random(seed)
    companies = sorted(counts)
    totals = sum(counts.values(), Counter())
    best, best_score = None, float("inf")
    weights = [1 - sum(TARGET_SHARE.values()), TARGET_SHARE["val"], TARGET_SHARE["test"]]
    for _ in range(trials):
        assignment = {c: rng.choices(SPLITS, weights=weights)[0] for c in companies}
        pools = pool_counts(assignment, counts)
        if not meets_minimums(assignment, pools):
            continue
        s = score(pools, totals)
        if s < best_score:
            best, best_score = assignment, s
    if best is None:
        raise RuntimeError("no company assignment met the minimums; lower MINIMUMS or add boards")
    return best


def id_hash(ids: list[str]) -> str:
    """SHA-256 of sorted posting IDs: proves later that a split's membership didn't change."""
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


def build(rows: list[dict], seed: int = SEED, trials: int = TRIALS) -> tuple[list[dict], list[tuple], dict]:
    """Return (records with split and weak label, duplicate pairs, company assignment)."""
    groups = dedup(rows)
    records, duplicate_pairs = [], []
    for group in groups:
        label, reason = group_label(group)
        records.append(
            {**group.keep, "weak_label": label, "vague_reason": reason, "n_duplicates": len(group.duplicates)}
        )
        duplicate_pairs += [(d["posting_id"], group.keep["posting_id"]) for d in group.duplicates]
    assignment = assign_companies(company_counts(records), seed, trials)
    for rec in records:
        rec["split"] = assignment[rec["company"]]
    return records, duplicate_pairs, assignment


def summarise(rows: list[dict], records: list[dict], assignment: dict[str, str]) -> dict:
    pools = pool_counts(assignment, company_counts(records))
    return {
        "exported_postings": len(rows),
        "unique_postings": len(records),
        "duplicates_merged": len(rows) - len(records),
        "seed": SEED,
        "companies": {s: sorted(c for c, a in assignment.items() if a == s) for s in SPLITS},
        "counts": {s: {cat: pools[s][cat] for cat in CATEGORIES} for s in SPLITS},
        "posting_id_sha256": {
            s: id_hash([r["posting_id"] for r in records if r["split"] == s]) for s in SPLITS
        },
    }


def write_outputs(rows, records, duplicate_pairs, assignment) -> dict:
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    with FROZEN.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    SPLITS_DIR.mkdir(exist_ok=True)
    with (SPLITS_DIR / "postings.csv").open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["posting_id", "company", "split", "weak_label", "vague_reason", "n_duplicates"])
        for r in records:
            writer.writerow(
                [r["posting_id"], r["company"], r["split"], r["weak_label"] or "", r["vague_reason"] or "", r["n_duplicates"]]
            )
    with (SPLITS_DIR / "duplicates.csv").open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["posting_id", "duplicate_of"])
        writer.writerows(duplicate_pairs)
    (SPLITS_DIR / "company_split.json").write_text(json.dumps(dict(sorted(assignment.items())), indent=2) + "\n")

    summary = summarise(rows, records, assignment)
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Dedup postings and split by company.")
    parser.add_argument("--postings", type=Path, default=DEFAULT_POSTINGS)
    parser.add_argument("--force", action="store_true", help="overwrite an existing split")
    args = parser.parse_args(argv)

    if (SPLITS_DIR / "postings.csv").exists() and not args.force:
        raise SystemExit("A split already exists. The test set is frozen; pass --force only if you mean it.")

    rows = [json.loads(line) for line in args.postings.open(encoding="utf-8")]
    records, duplicate_pairs, assignment = build(rows)
    summary = write_outputs(rows, records, duplicate_pairs, assignment)
    print(json.dumps({k: summary[k] for k in ("exported_postings", "unique_postings", "companies", "counts")}, indent=2))


if __name__ == "__main__":
    main()
