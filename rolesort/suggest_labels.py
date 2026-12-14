"""Suggested labels for the 300 validation and test postings, plus the 40 hand checks.

Replaces full hand-labeling (decision 2026-12-13, PLAN.md). Steps:

    python -m rolesort.suggest_labels departments   # Other from clearly-Other departments
    python -m rolesort.suggest_labels llm           # Claude labels the rest (needs ANTHROPIC_API_KEY)
    python -m rolesort.suggest_labels pick-checks   # choose the 40 postings Aniso checks by hand
    python -m rolesort.label_tool label --checks    # Aniso's hand checks (suggestion shown after)
    python -m rolesort.suggest_labels agreement     # how often Aniso agrees with each source

Only the department rule for Other is used (95% agreement with title labels on
train companies; the other classes' department rules agreed 49-84%, see
reports/department_mapping_review.md).

Claude sees exactly what Aniso sees in the label tool: company, location and
description, never the title. Its instructions are LABELING_GUIDE.md, unchanged.

Files:
    labels/suggested_labels.csv   posting_id, split, label, source, model (committed)
    data/labels/reasons.jsonl     Claude's one-line reasons (local: they can quote posting text)
    labels/checks.csv             the 40 postings to check by hand (committed)
    labels/check_labels.csv       Aniso's hand-check labels (committed)
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from rolesort.department_labels import department_label, load_departments
from rolesort.label_tool import read_csv, write_csv
from rolesort.weak_labels import LABELS

REPO_ROOT = Path(__file__).resolve().parent.parent
FROZEN = REPO_ROOT / "data" / "frozen" / "postings.jsonl"
TO_LABEL = REPO_ROOT / "labels" / "to_label.csv"
SPLITS_CSV = REPO_ROOT / "splits" / "postings.csv"
GUIDE = REPO_ROOT / "LABELING_GUIDE.md"
SUGGESTED = REPO_ROOT / "labels" / "suggested_labels.csv"
REASONS = REPO_ROOT / "data" / "labels" / "reasons.jsonl"
CHECKS = REPO_ROOT / "labels" / "checks.csv"
CHECK_LABELS = REPO_ROOT / "labels" / "check_labels.csv"
AGREEMENT_REPORT = REPO_ROOT / "reports" / "label_agreement.md"

SUGGESTED_FIELDS = ["posting_id", "split", "label", "source", "model"]
MODEL = "claude-opus-5-5"
SEED = 13
CHECK_PLAN = {"llm_per_class": 8, "department_other": 8, "min_vague": 10}

SYSTEM_PREAMBLE = """You label job postings for a dataset. For each posting, choose exactly one of
these classes: AI/ML, Software, Data, Other.

Follow the labeling guide below. It was written for a person using a keyboard
labeling tool, so ignore anything about keys, the tool, or editing the guide.
You see the same view the person sees: company, location and description. The
job title is hidden on purpose; judge from the responsibilities and requirements.

Return the class and a one-line reason (at most 25 words) naming the main work
that decided it.

<labeling_guide>
{guide}
</labeling_guide>"""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "enum": list(LABELS)},
        "reason": {"type": "string"},
    },
    "required": ["label", "reason"],
    "additionalProperties": False,
}


# ------------------------------------------------------------------- inputs


def load_frozen() -> dict[str, dict]:
    return {r["posting_id"]: r for r in map(json.loads, FROZEN.open(encoding="utf-8"))}


def posting_view(posting: dict) -> str:
    """What the labeler sees: company, location and description. Never the title."""
    return (
        f"Company: {posting['company']}\n"
        f"Location: {posting.get('location', '')}\n\n"
        f"Description:\n{posting['description']}"
    )


def system_prompt(guide_text: str) -> str:
    return SYSTEM_PREAMBLE.format(guide=guide_text.strip())


# ------------------------------------------------------------- departments


def department_suggestions(to_label: list[dict], departments: dict[str, tuple[str, str]]) -> list[dict]:
    """Rows for postings whose department clearly means Other. Other classes are not used."""
    rows = []
    for r in to_label:
        dep, team = departments.get(r["posting_id"], ("", ""))
        if department_label(dep, team) == "Other":
            rows.append({"posting_id": r["posting_id"], "split": r["split"], "label": "Other",
                         "source": "department", "model": ""})
    return rows


# --------------------------------------------------------------------- LLM


class LabelingError(RuntimeError):
    pass


def llm_label(client: Any, posting: dict, system: str, model: str = MODEL) -> dict:
    """Ask Claude for {label, reason}. Returns also the model that actually answered."""
    response = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # on a refusal, the API retries on a fallback model
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
        system=system,
        messages=[{"role": "user", "content": posting_view(posting)}],
    )
    if response.stop_reason == "refusal":
        raise LabelingError(f"{posting['posting_id']}: refused")
    if response.stop_reason == "max_tokens":
        raise LabelingError(f"{posting['posting_id']}: hit max_tokens")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise LabelingError(f"{posting['posting_id']}: no text in response")
    data = json.loads(text)
    if data.get("label") not in LABELS:
        raise LabelingError(f"{posting['posting_id']}: invalid label {data.get('label')!r}")
    return {"label": data["label"], "reason": " ".join(str(data.get("reason", "")).split()), "model": response.model}


def run_llm(client: Any, workers: int = 4, model: str = MODEL) -> tuple[int, list[str]]:
    """Label every sampled posting that has no suggestion yet. Saves after each one."""
    frozen = load_frozen()
    to_label = read_csv(TO_LABEL)
    rows = read_csv(SUGGESTED)
    done = {r["posting_id"] for r in rows}
    todo = [r for r in to_label if r["posting_id"] not in done]
    system = system_prompt(GUIDE.read_text())
    REASONS.parent.mkdir(parents=True, exist_ok=True)

    def work(item):
        try:
            return item, llm_label(client, frozen[item["posting_id"]], system, model), None
        except Exception as exc:  # record and continue; failures are re-tried on the next run
            return item, None, f"{type(exc).__name__}: {exc}"

    errors = []
    with ThreadPoolExecutor(max_workers=workers) as pool, REASONS.open("a", encoding="utf-8") as reasons:
        for i, (item, result, error) in enumerate(pool.map(work, todo), 1):
            if error:
                errors.append(f"{item['posting_id']}: {error}")
                continue
            rows.append({"posting_id": item["posting_id"], "split": item["split"], "label": result["label"],
                         "source": "llm", "model": result["model"]})
            reasons.write(json.dumps({"posting_id": item["posting_id"], "reason": result["reason"]}) + "\n")
            reasons.flush()
            write_csv(SUGGESTED, rows, SUGGESTED_FIELDS)
            print(f"{i}/{len(todo)} {item['split']:<4} {result['label']}")
    return len(todo) - len(errors), errors


# ------------------------------------------------------------------ checks


def pick_checks(suggested: list[dict], vague_ids: set[str], seed: int = SEED, plan: dict = CHECK_PLAN) -> list[dict]:
    """Choose postings for hand checks: 8 LLM labels per class and 8 department Other labels.

    Validation postings are preferred, so prompt fixes prompted by the checks are
    not shaped by test postings; test postings fill a group only when validation
    runs short. Within a group, vague-title postings come first until at least
    ``min_vague`` vague postings are chosen overall.
    """
    rng = random.Random(seed)
    groups = [("llm", label, plan["llm_per_class"]) for label in LABELS]
    groups.append(("department", "Other", plan["department_other"]))
    chosen: list[dict] = []
    vague_needed = plan["min_vague"]
    for source, label, n in groups:
        pool = sorted((r for r in suggested if r["source"] == source and r["label"] == label),
                      key=lambda r: r["posting_id"])
        rng.shuffle(pool)
        # order: validation vague, validation clear, test vague, test clear
        pool.sort(key=lambda r: (r["split"] != "val", r["posting_id"] not in vague_ids))
        picked = pool[:n]
        if len(picked) < n:
            raise ValueError(f"only {len(picked)} {source} {label} suggestions, need {n}")
        chosen += picked
    if sum(r["posting_id"] in vague_ids for r in chosen) < vague_needed:
        raise ValueError(f"fewer than {vague_needed} vague-title postings among the checks")
    rng.shuffle(chosen)
    return [{"posting_id": r["posting_id"], "split": r["split"]} for r in chosen]


# --------------------------------------------------------------- agreement


def agreement(check_labels: list[dict], suggested: list[dict]) -> dict:
    """How often Aniso's hand labels match each source's suggestion. Skips are left out."""
    by_id = {r["posting_id"]: r for r in suggested}
    stats: dict[str, Counter] = {}
    per_class: dict[str, Counter] = {}
    for r in check_labels:
        if r["label"] == "SKIP" or r["posting_id"] not in by_id:
            continue
        s = by_id[r["posting_id"]]
        stats.setdefault(s["source"], Counter())["n"] += 1
        stats[s["source"]]["agree"] += r["label"] == s["label"]
        key = f"{s['source']}:{s['label']}"
        per_class.setdefault(key, Counter())["n"] += 1
        per_class[key]["agree"] += r["label"] == s["label"]
        if r["label"] != s["label"]:
            per_class[key][f"you said {r['label']}"] += 1
    return {"by_source": stats, "by_suggestion": per_class}


def agreement_report(result: dict) -> str:
    lines = ["# Label agreement: hand checks vs suggested labels", "",
             "| Source | Checked | You agreed | Agreement |", "|---|---|---|---|"]
    total = Counter()
    for source, c in sorted(result["by_source"].items()):
        lines.append(f"| {source} | {c['n']} | {c['agree']} | {c['agree'] / c['n']:.0%} |")
        total.update(c)
    if total["n"]:
        lines.append(f"| all | {total['n']} | {total['agree']} | {total['agree'] / total['n']:.0%} |")
    lines += ["", "| Suggested | Checked | Agreed | Your label when you disagreed |", "|---|---|---|---|"]
    for key, c in sorted(result["by_suggestion"].items()):
        diffs = ", ".join(f"{k.removeprefix('you said ')} {v}" for k, v in c.items() if k.startswith("you said"))
        lines.append(f"| {key} | {c['n']} | {c['agree']} | {diffs} |")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Suggested labels and hand checks.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("departments", help="label clearly-Other departments")
    llm = sub.add_parser("llm", help="label the rest with Claude (resumable)")
    llm.add_argument("--workers", type=int, default=4)
    llm.add_argument("--model", default=MODEL)
    checks = sub.add_parser("pick-checks", help="choose the 40 hand checks")
    checks.add_argument("--force", action="store_true")
    sub.add_parser("agreement", help="compare hand checks with suggestions")
    sub.add_parser("status", help="counts by split, source and label")
    args = parser.parse_args(argv)

    if args.command == "departments":
        existing = read_csv(SUGGESTED)
        if existing:
            raise SystemExit(f"{SUGGESTED} already has {len(existing)} rows; department step runs first, once.")
        rows = department_suggestions(read_csv(TO_LABEL), load_departments())
        write_csv(SUGGESTED, rows, SUGGESTED_FIELDS)
        print(f"{len(rows)} postings labeled Other from their department: "
              f"{dict(Counter(r['split'] for r in rows))}")
    elif args.command == "llm":
        import anthropic  # noqa: PLC0415  (only this step needs the SDK)

        client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        n, errors = run_llm(client, args.workers, args.model)
        print(f"Labeled {n}; {len(errors)} failed (re-run to retry).")
        for e in errors[:10]:
            print("  ", e)
    elif args.command == "pick-checks":
        if CHECKS.exists() and not args.force:
            raise SystemExit(f"{CHECKS} already exists; pass --force to re-pick.")
        vague = {r["posting_id"] for r in read_csv(SPLITS_CSV) if not r["weak_label"]}
        rows = pick_checks(read_csv(SUGGESTED), vague)
        write_csv(CHECKS, rows, ["posting_id", "split"])
        print(f"Wrote {len(rows)} checks to {CHECKS}: {dict(Counter(r['split'] for r in rows))}, "
              f"{sum(r['posting_id'] in vague for r in rows)} vague titles")
    elif args.command == "agreement":
        text = agreement_report(agreement(read_csv(CHECK_LABELS), read_csv(SUGGESTED)))
        AGREEMENT_REPORT.write_text(text)
        print(text)
    else:
        rows = read_csv(SUGGESTED)
        print(f"{len(rows)}/{len(read_csv(TO_LABEL))} suggested")
        for key, n in sorted(Counter((r["split"], r["source"], r["label"]) for r in rows).items()):
            print(f"  {key[0]:<4} {key[1]:<10} {key[2]:<8} {n}")


if __name__ == "__main__":
    main()
