"""Aniso's tests for the metric functions in rolesort/evaluate.py.

Two kinds of test:
1. Hand-worked: a tiny made-up example (3 to 8 postings) whose answer you work
   out on paper first, then assert. Write the working in a comment so a reader
   can check it.
2. Against sklearn: the same inputs given to sklearn, which must agree.

Every test starts with pytest.skip so CI stays green. Remove the skip line when
you write the test. Use pytest.approx for floats.
"""

import pytest
from sklearn.metrics import classification_report, f1_score
from sklearn.metrics import confusion_matrix as sk_confusion_matrix

from rolesort.evaluate import LABELS, bootstrap_ci, confusion_matrix, macro_f1, per_class_scores

# ------------------------------------------------------------ hand-worked


def test_confusion_matrix_by_hand():
    pytest.skip("TODO(Aniso)")
    # TODO: pick ~6 (true, predicted) pairs, draw the 4x4 matrix on paper,
    #   and assert confusion_matrix() returns it. Include at least one mistake
    #   in each direction (e.g. a Data posting predicted AI/ML and the reverse).


def test_per_class_scores_by_hand():
    pytest.skip("TODO(Aniso)")
    # TODO: for one class, write TP, FP and FN from your example, then
    #   precision, recall and F1 as fractions, and assert them.


def test_class_never_predicted_scores_zero():
    pytest.skip("TODO(Aniso)")
    # TODO: an example where one class is never predicted. What should its
    #   precision be, and why? (Look at the docstring's 0/0 rule.)


def test_perfect_predictions():
    pytest.skip("TODO(Aniso)")
    # TODO: y_pred == y_true. What are macro F1 and the bootstrap interval?


def test_macro_f1_by_hand():
    pytest.skip("TODO(Aniso)")
    # TODO: an example where accuracy is high but macro F1 is low, so the test
    #   shows why we report macro F1 (one big class right, one small class wrong).


# ---------------------------------------------------------- against sklearn


def test_confusion_matrix_matches_sklearn():
    pytest.skip("TODO(Aniso)")
    # TODO: compare with sk_confusion_matrix(y_true, y_pred, labels=list(LABELS)).
    #   Note sklearn returns a numpy array; .tolist() it.


def test_per_class_scores_match_classification_report():
    pytest.skip("TODO(Aniso)")
    # TODO: classification_report(y_true, y_pred, labels=list(LABELS),
    #   output_dict=True, zero_division=0) gives {label: {"precision": ...,
    #   "recall": ..., "f1-score": ..., "support": ...}}. Compare every class.
    #   (Watch the key name: sklearn says "f1-score".)


def test_macro_f1_matches_sklearn_on_random_examples():
    pytest.skip("TODO(Aniso)")
    # TODO: with a seeded random generator, make several random (y_true, y_pred)
    #   pairs of different lengths, and compare macro_f1 with
    #   f1_score(..., labels=list(LABELS), average="macro", zero_division=0).
    #   Include a case where one class is missing from y_true.


# --------------------------------------------------------------- bootstrap


def test_bootstrap_interval_contains_point_and_is_ordered():
    pytest.skip("TODO(Aniso)")
    # TODO: assert low <= point <= high on a non-trivial example.
    #   (Is low <= point always guaranteed? Think about it, and say in a comment.)


def test_bootstrap_is_reproducible_with_a_seed():
    pytest.skip("TODO(Aniso)")
    # TODO: same seed gives the same interval; a different seed usually doesn't.


def test_bootstrap_interval_narrows_with_more_data():
    pytest.skip("TODO(Aniso)")
    # TODO: repeat a small example 10 times (same error rate, 10x the data).
    #   The interval should be narrower. Why?
