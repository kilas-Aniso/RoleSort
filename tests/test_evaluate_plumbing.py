"""Tests for evaluate.py's plumbing (loading, checks, table). The metrics are
stubbed here, so these pass whatever state Aniso's metric code is in."""

import csv

import pytest

from rolesort import evaluate as ev


def write(path, fields, rows):
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def files(tmp_path):
    to_label = tmp_path / "to_label.csv"
    write(to_label, ["posting_id", "split"], [
        {"posting_id": "v1", "split": "val"}, {"posting_id": "v2", "split": "val"},
        {"posting_id": "v3", "split": "val"}, {"posting_id": "t1", "split": "test"},
    ])
    splits = tmp_path / "postings.csv"
    write(splits, ["posting_id", "weak_label"], [
        {"posting_id": "v1", "weak_label": "Data"}, {"posting_id": "v2", "weak_label": ""},
        {"posting_id": "v3", "weak_label": "Other"}, {"posting_id": "t1", "weak_label": ""},
    ])
    labels = tmp_path / "hand_labels.csv"
    write(labels, ["posting_id", "label", "labeled_at"], [
        {"posting_id": "v2", "label": "AI/ML", "labeled_at": ""},
        {"posting_id": "v1", "label": "Data", "labeled_at": ""},
        {"posting_id": "v3", "label": "SKIP", "labeled_at": ""},
        {"posting_id": "t1", "label": "Other", "labeled_at": ""},
    ])
    return {"hand_labels": labels, "to_label": to_label, "splits_csv": splits}


def test_test_set_is_locked(files):
    with pytest.raises(ev.TestSetLocked):
        ev.load_eval_set("test", **files)


def test_load_val_skips_skipped_and_marks_vague(files):
    es = ev.load_eval_set("val", **files)
    assert es.posting_ids == ["v1", "v2"]  # sorted, SKIP and test postings left out
    assert es.y_true == ["Data", "AI/ML"]
    assert es.vague == [False, True]


def test_missing_labels_file_has_a_clear_error(files, tmp_path):
    with pytest.raises(FileNotFoundError, match="label_tool"):
        ev.load_eval_set("val", **{**files, "hand_labels": tmp_path / "nope.csv"})


def test_predictions_must_cover_every_posting_and_use_known_labels(files):
    es = ev.load_eval_set("val", **files)
    with pytest.raises(ValueError, match="no prediction"):
        ev.align_predictions(es, {"v1": "Data"})
    with pytest.raises(ValueError, match="unknown labels"):
        ev.align_predictions(es, {"v1": "Data", "v2": "Robotics"})
    assert ev.align_predictions(es, {"v2": "Other", "v1": "Data", "extra": "Data"}) == ["Data", "Other"]


def test_evaluate_scores_full_set_and_vague_slice(files, monkeypatch):
    calls = []

    def fake_bootstrap(y_true, y_pred, metric, n_boot, seed):
        calls.append(list(y_true))
        return 0.5, 0.4, 0.6

    monkeypatch.setattr(ev, "bootstrap_ci", fake_bootstrap)
    monkeypatch.setattr(ev, "per_class_scores", lambda t, p: {l: {"f1": 0.5} for l in ev.LABELS})
    monkeypatch.setattr(ev, "confusion_matrix", lambda t, p: [[0]])

    result = ev.evaluate("m", ev.load_eval_set("val", **files), {"v1": "Data", "v2": "Data"})
    assert calls == [["Data", "AI/ML"], ["AI/ML"]]  # full set, then vague slice only
    assert result["full"]["n"] == 2 and result["vague"]["n"] == 1
    table = ev.results_table([result])
    assert "| m | 0.500 [0.400, 0.600] (1) | 0.500 [0.400, 0.600] (2) |" in table
