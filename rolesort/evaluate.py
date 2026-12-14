"""One evaluation harness for every model: per-class scores, macro F1, the
vague-title slice and bootstrap confidence intervals.

Two parts:
- METRICS (top): Aniso's code. The functions are skeletons with TODOs.
- PLUMBING (bottom): loads hand labels, checks predictions, runs the metrics on
  the full set and the vague-title slice, and prints or saves a results table.

The test set is refused unless ``allow_test=True``, which only the week 4
final-test task may pass.

Usage (once metrics are written and labels exist):
    python -m rolesort.evaluate --predictions experiments/preds/<model>.csv --name <model>
where the CSV has columns posting_id,label.
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

LABELS: tuple[str, ...] = ("AI/ML", "Software", "Data", "Other")

# =========================================================================
# METRICS: Aniso writes these. Don't import sklearn here: the point is to
# implement them yourself. tests/test_evaluate_metrics.py compares your
# results against sklearn.
# =========================================================================


def confusion_matrix(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str] = LABELS
) -> list[list[int]]:
    """Count how often each true class was predicted as each class.

    Returns a len(labels) x len(labels) list of lists. Row i is the true class
    labels[i], column j is the predicted class labels[j]. So cm[i][j] counts
    postings that are really labels[i] but were predicted as labels[j], and
    the diagonal holds the correct predictions.
    """
    # TODO(Aniso): check y_true and y_pred have the same length.
    # TODO(Aniso): map each label to its row/column index.
    # TODO(Aniso): count every (true, predicted) pair.
    raise NotImplementedError


def per_class_scores(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str] = LABELS
) -> dict[str, dict[str, float]]:
    """Precision, recall, F1 and support for each class.

    Returns {label: {"precision": p, "recall": r, "f1": f, "support": n}}.

    For class c:
      true positives  TP = predicted c and really c
      false positives FP = predicted c but really something else
      false negatives FN = really c but predicted something else
      precision = TP / (TP + FP)   "when the model says c, how often is it right?"
      recall    = TP / (TP + FN)   "of the real c postings, how many did it find?"
      f1        = 2 * p * r / (p + r)
      support   = number of postings really in class c

    When a denominator is 0 (no predictions of c, or no real c), use 0.0. That
    matches sklearn's zero_division=0, so the tests can compare against it.
    """
    # TODO(Aniso): build this from confusion_matrix(). Where are TP, FP and FN
    #   in the matrix for class i? (Hint: one cell, a column sum, a row sum.)
    # TODO(Aniso): handle the 0/0 cases as described above.
    raise NotImplementedError


def macro_f1(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str] = LABELS
) -> float:
    """Unweighted mean of the per-class F1 scores over ``labels``."""
    # TODO(Aniso): average F1 over every label in `labels`, each class counting
    #   equally, however many postings it has.
    # Question to answer in a comment: if a class has no real postings in
    # y_true, what does including it do to the average? (Keep sklearn's
    # behaviour, i.e. f1_score(..., labels=labels, average="macro",
    # zero_division=0), so the tests compare like with like.)
    raise NotImplementedError


def bootstrap_ci(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    metric: Callable[[Sequence[str], Sequence[str]], float] = macro_f1,
    n_boot: int = 1000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Point estimate and a (1 - alpha) percentile bootstrap interval for ``metric``.

    Returns (point, low, high), where point is the metric on the real data.
    """
    # TODO(Aniso): compute the point estimate on the full data.
    # TODO(Aniso): with a seeded random generator, repeat n_boot times:
    #   draw len(y_true) indices WITH replacement, and compute the metric on
    #   y_true and y_pred at those indices. Why must y_true and y_pred use the
    #   same indices?
    # TODO(Aniso): low and high are the alpha/2 and 1 - alpha/2 percentiles of
    #   the bootstrap scores (2.5% and 97.5% for alpha = 0.05).
    raise NotImplementedError


# =========================================================================
# PLUMBING: written by Claude.
# =========================================================================

REPO_ROOT = Path(__file__).resolve().parent.parent
HAND_LABELS = REPO_ROOT / "labels" / "hand_labels.csv"
TO_LABEL = REPO_ROOT / "labels" / "to_label.csv"
SPLITS_CSV = REPO_ROOT / "splits" / "postings.csv"
RESULTS_DIR = REPO_ROOT / "reports" / "results"


class TestSetLocked(RuntimeError):
    """Raised when code asks for the test set before the week 4 final test."""


@dataclass
class EvalSet:
    """Hand-labeled postings of one split, in a fixed order."""

    split: str
    posting_ids: list[str]
    y_true: list[str]
    vague: list[bool]  # True when the title has no weak label

    def subset(self, keep: Sequence[bool]) -> "EvalSet":
        rows = [i for i, k in enumerate(keep) if k]
        return EvalSet(
            self.split,
            [self.posting_ids[i] for i in rows],
            [self.y_true[i] for i in rows],
            [self.vague[i] for i in rows],
        )


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def load_eval_set(
    split: str = "val",
    allow_test: bool = False,
    hand_labels: Path = HAND_LABELS,
    to_label: Path = TO_LABEL,
    splits_csv: Path = SPLITS_CSV,
) -> EvalSet:
    """Load round-1 hand labels for one split. Skipped postings are left out."""
    if split == "test" and not allow_test:
        raise TestSetLocked("The test set is used once, in week 4. Evaluate on 'val'.")
    if split not in ("val", "test"):
        raise ValueError(f"split must be 'val' or 'test', not {split!r}")
    if not hand_labels.exists():
        raise FileNotFoundError(f"No hand labels at {hand_labels}. Label with: label_tool label --set validation")

    in_split = {r["posting_id"] for r in _read_csv(to_label) if r["split"] == split}
    weak = {r["posting_id"]: r["weak_label"] for r in _read_csv(splits_csv)}
    rows = sorted(
        (r for r in _read_csv(hand_labels) if r["posting_id"] in in_split and r["label"] != "SKIP"),
        key=lambda r: r["posting_id"],
    )
    unknown = {r["label"] for r in rows} - set(LABELS)
    if unknown:
        raise ValueError(f"unknown labels in {hand_labels}: {unknown}")
    return EvalSet(
        split=split,
        posting_ids=[r["posting_id"] for r in rows],
        y_true=[r["label"] for r in rows],
        vague=[not weak[r["posting_id"]] for r in rows],
    )


def align_predictions(eval_set: EvalSet, predictions: dict[str, str]) -> list[str]:
    """Predictions in eval-set order. Every posting needs a valid prediction."""
    missing = [pid for pid in eval_set.posting_ids if pid not in predictions]
    if missing:
        raise ValueError(f"{len(missing)} postings have no prediction, e.g. {missing[:3]}")
    y_pred = [predictions[pid] for pid in eval_set.posting_ids]
    bad = set(y_pred) - set(LABELS)
    if bad:
        raise ValueError(f"predictions use unknown labels: {bad}")
    return y_pred


def score_slice(y_true: list[str], y_pred: list[str], n_boot: int, seed: int) -> dict:
    point, low, high = bootstrap_ci(y_true, y_pred, macro_f1, n_boot=n_boot, seed=seed)
    return {
        "n": len(y_true),
        "macro_f1": point,
        "macro_f1_ci": [low, high],
        "per_class": per_class_scores(y_true, y_pred),
        "confusion_matrix": confusion_matrix(y_true, y_pred),
    }


def evaluate(
    name: str, eval_set: EvalSet, predictions: dict[str, str], n_boot: int = 1000, seed: int = 0
) -> dict:
    """Score one model's predictions on the full set and on the vague-title slice."""
    y_pred = align_predictions(eval_set, predictions)
    vague_idx = [i for i, v in enumerate(eval_set.vague) if v]
    return {
        "model": name,
        "split": eval_set.split,
        "labels": list(LABELS),
        "full": score_slice(eval_set.y_true, y_pred, n_boot, seed),
        "vague": score_slice(
            [eval_set.y_true[i] for i in vague_idx], [y_pred[i] for i in vague_idx], n_boot, seed
        ),
    }


def results_table(results: list[dict]) -> str:
    """Markdown table: one row per model, macro F1 with 95% intervals on both slices."""
    lines = [
        "| Model | Macro F1, vague titles (n) | Macro F1, all (n) | " + " | ".join(f"F1 {l}" for l in LABELS) + " |",
        "|---|---|---|" + "---|" * len(LABELS),
    ]
    for r in results:
        cells = [r["model"]]
        for part in ("vague", "full"):
            s = r[part]
            low, high = s["macro_f1_ci"]
            cells.append(f"{s['macro_f1']:.3f} [{low:.3f}, {high:.3f}] ({s['n']})")
        cells += [f"{r['full']['per_class'][l]['f1']:.3f}" for l in LABELS]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def save_result(result: dict, results_dir: Path = RESULTS_DIR) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    path = results_dir / f"{result['split']}_{result['model']}.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    return path


def read_predictions(path: Path) -> dict[str, str]:
    return {r["posting_id"]: r["label"] for r in _read_csv(path)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Score predictions on hand-labeled validation postings.")
    parser.add_argument("--predictions", type=Path, required=True, help="CSV with posting_id,label")
    parser.add_argument("--name", required=True, help="model name for the results table")
    args = parser.parse_args(argv)

    result = evaluate(args.name, load_eval_set("val"), read_predictions(args.predictions))
    print(results_table([result]))
    print(f"Saved {save_result(result)}")


if __name__ == "__main__":
    main()
