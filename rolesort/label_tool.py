"""Hand-labeling tool: choose which postings to label, then label them one key at a time.

    python -m rolesort.label_tool sample            # once: pick the 300 postings
    python -m rolesort.label_tool label --set validation   # the 100 validation postings first
    python -m rolesort.label_tool label --set test         # the 200 test postings later
    python -m rolesort.label_tool label             # all 300 (resumes where you stopped)
    python -m rolesort.label_tool label --checks    # the 40 hand checks of suggested labels
    python -m rolesort.label_tool status            # progress counts

In --checks mode you choose your label first; only then the tool shows the
suggested label and where it came from (department or llm). Press any key to go on.

Keys: 1 AI/ML, 2 Software, 3 Data, 4 Other, s skip, b back one, q save and quit.

Sampling (seeded, from the frozen split):
- validation: 100 postings from validation companies: 40 with vague titles,
  25 Data, 12 AI/ML, 12 Software and 11 Other by weak label
- test: 200 postings from test companies: 80 with vague titles and 30 of each
  weak-label class
Weak labels are used only to make sure every class shows up. They are never
shown while labeling, and neither is the posting title, and your label follows the description, not the weak label.
The two splits are shuffled together, so any drift in how you label as you go
affects both the same way.

Files (in labels/, committed: posting IDs and labels only, no text):
    to_label.csv      the 300 postings, in labeling order
    hand_labels.csv   hand labels (if any)
    checks.csv        the 40 postings to check (picked by suggest_labels)
    check_labels.csv  your hand-check labels
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import shutil
import sys
import textwrap
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from rolesort.weak_labels import LABELS

REPO_ROOT = Path(__file__).resolve().parent.parent
FROZEN = REPO_ROOT / "data" / "frozen" / "postings.jsonl"
LABELS_DIR = REPO_ROOT / "labels"
TO_LABEL = LABELS_DIR / "to_label.csv"
HAND_LABELS = LABELS_DIR / "hand_labels.csv"
CHECKS = LABELS_DIR / "checks.csv"
CHECK_LABELS = LABELS_DIR / "check_labels.csv"
SUGGESTED = LABELS_DIR / "suggested_labels.csv"

SEED = 13
# Postings to hand-label per split and category (weak label, or "vague" title).
SAMPLE_PLAN = {
    "val": {"vague": 40, "AI/ML": 12, "Software": 12, "Data": 25, "Other": 11},
    "test": {"vague": 80, "AI/ML": 30, "Software": 30, "Data": 30, "Other": 30},
}

KEYMAP = {"1": "AI/ML", "2": "Software", "3": "Data", "4": "Other", "s": "SKIP"}
FIELDS = ["posting_id", "label", "labeled_at"]


# ---------------------------------------------------------------- sampling


def sample_for_labeling(records: list[dict], seed: int = SEED) -> list[dict]:
    """Choose the postings to hand-label. Returns rows of {posting_id, split}, shuffled."""
    rng = random.Random(seed)
    chosen = []
    for split, plan in SAMPLE_PLAN.items():
        pool = sorted((r for r in records if r["split"] == split), key=lambda r: r["posting_id"])
        groups = {cat: [r for r in pool if (r["weak_label"] or "vague") == cat] for cat in (*LABELS, "vague")}
        for cat, n in plan.items():
            if len(groups[cat]) < n:
                raise ValueError(f"{split}: only {len(groups[cat])} {cat} postings, need {n}")
            chosen += [{"posting_id": r["posting_id"], "split": split} for r in rng.sample(groups[cat], n)]
    rng.shuffle(chosen)
    return chosen


# ------------------------------------------------------------- label state


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def remaining(queue: list[dict], labels: list[dict]) -> list[dict]:
    """Postings in the queue that have no label yet, in queue order."""
    done = {r["posting_id"] for r in labels}
    return [r for r in queue if r["posting_id"] not in done]


def apply_key(key: str, posting_id: str, labels: list[dict], now: str) -> tuple[list[dict], str]:
    """Return (new labels, action) for one key press. action is label, undo, quit or ignore."""
    key = key.lower()
    if key in KEYMAP:
        return labels + [{"posting_id": posting_id, "label": KEYMAP[key], "labeled_at": now}], "label"
    if key == "b":
        return labels[:-1], "undo"
    if key == "q":
        return labels, "quit"
    return labels, "ignore"


# ---------------------------------------------------------------- terminal


def read_key() -> str:
    """Read one key press without Enter (falls back to a line of input)."""
    if not sys.stdin.isatty():
        return (sys.stdin.readline().strip() or "q")[0]
    import termios  # noqa: PLC0415  (Unix only)
    import tty  # noqa: PLC0415

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        return sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def render(posting: dict, done: int, total: int) -> str:
    """The labeling screen: company, location and description. The title is hidden
    on purpose, so you label from the description, the same input the model gets."""
    width = min(shutil.get_terminal_size().columns, 100)
    body = "\n".join(
        textwrap.fill(line, width) if line.strip() else "" for line in posting["description"].splitlines()
    )
    rule = "─" * width
    keys = "  ".join(f"[{k}] {v}" for k, v in KEYMAP.items()) + "  [b] back  [q] quit"
    return (
        f"{rule}\n{done + 1}/{total}   {posting['company']}   {posting.get('location', '')}\n"
        f"{rule}\n{body}\n{rule}\n{keys}\n> "
    )


def reveal(choice: str, suggestion: dict | None) -> str:
    """Shown in --checks mode after you choose: your label next to the suggestion."""
    if suggestion is None:
        return f"\nYou: {choice}. (No suggestion found.)  Press any key."
    mark = "same" if choice == suggestion["label"] else "DIFFERENT"
    return (f"\nYou: {choice}   Suggested: {suggestion['label']} (from {suggestion['source']})   "
            f"[{mark}]  Press any key.")


SETS = {"validation": "val", "test": "test"}


def filter_queue(queue: list[dict], set_name: str) -> list[dict]:
    """Keep only the postings of one set ("validation" or "test"); "all" keeps everything."""
    if set_name == "all":
        return queue
    return [r for r in queue if r["split"] == SETS[set_name]]


def run_labeling(set_name: str = "all", checks: bool = False) -> None:
    postings = {r["posting_id"]: r for r in map(json.loads, FROZEN.open(encoding="utf-8"))}
    if checks:
        queue = read_csv(CHECKS)
        if not queue:
            raise SystemExit("No labels/checks.csv yet. Run: python -m rolesort.suggest_labels pick-checks")
        path = CHECK_LABELS
        suggestions = {r["posting_id"]: r for r in read_csv(SUGGESTED)}
    else:
        to_label = read_csv(TO_LABEL)
        if not to_label:
            raise SystemExit("No labels/to_label.csv yet. Run: python -m rolesort.label_tool sample")
        queue = filter_queue(to_label, set_name)
        path = HAND_LABELS
    labels = read_csv(path)
    while True:
        todo = remaining(queue, labels)
        if not todo:
            print(f"\nAll {len(queue)} postings labeled. Saved to {path}.")
            return
        current = todo[0]
        os.system("clear")
        print(render(postings[current["posting_id"]], len(queue) - len(todo), len(queue)), end="", flush=True)
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        # "b" removes the most recent label, so that posting comes back next.
        labels, action = apply_key(read_key(), current["posting_id"], labels, now)
        if action == "quit":
            print(f"\nSaved. {len(queue) - len(remaining(queue, labels))}/{len(queue)} done.")
            return
        write_csv(path, labels, FIELDS)  # save after every key, so nothing is lost
        if checks and action == "label":  # suggestion only after your choice is saved
            print(reveal(labels[-1]["label"], suggestions.get(current["posting_id"])), end="", flush=True)
            read_key()


def status() -> None:
    to_label = read_csv(TO_LABEL)
    split_of = {r["posting_id"]: r["split"] for r in to_label}
    for name, path in (("hand labels", HAND_LABELS), ("hand checks", CHECK_LABELS)):
        labels = read_csv(path)
        per_split = Counter(split_of.get(r["posting_id"], "?") for r in labels)
        print(f"{name}: {len(labels)} labeled ({dict(per_split)}), "
              f"{sum(r['label'] == 'SKIP' for r in labels)} skipped")
    if read_csv(CHECKS):
        print(f"checks to do: {len(read_csv(CHECKS))}")
    print(f"to label: {len(to_label)} ({dict(Counter(r['split'] for r in to_label))})")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Hand-labeling tool.")
    sub = parser.add_subparsers(dest="command", required=True)
    sample = sub.add_parser("sample", help="choose the postings to label (once)")
    sample.add_argument("--force", action="store_true")
    label = sub.add_parser("label", help="label postings one key at a time")
    label.add_argument("--set", choices=("all", *SETS), default="all",
                       help="label only the validation or test postings")
    label.add_argument("--checks", action="store_true",
                       help="hand-check the 40 suggested labels (suggestion shown after you choose)")
    sub.add_parser("status", help="show progress")
    args = parser.parse_args(argv)

    if args.command == "sample":
        if TO_LABEL.exists() and not args.force:
            raise SystemExit("labels/to_label.csv already exists; pass --force to resample.")
        records = [json.loads(line) for line in FROZEN.open(encoding="utf-8")]
        rows = sample_for_labeling(records)
        write_csv(TO_LABEL, rows, ["posting_id", "split"])
        print(f"Wrote {len(rows)} postings to {TO_LABEL}: {dict(Counter(r['split'] for r in rows))}")
    elif args.command == "label":
        run_labeling(args.set, args.checks)
    else:
        status()


if __name__ == "__main__":
    main()
