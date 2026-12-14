"""Tests for the labeling tool's sampling and key handling (no terminal needed)."""

from collections import Counter

import pytest

from rolesort import label_tool as lt
from rolesort.weak_labels import LABELS

NOW = "2026-12-13T00:00:00+00:00"


def make_records():
    records = []
    for split in ("train", "val", "test"):
        for cat in (*LABELS, None):
            for i in range(100):
                records.append({"posting_id": f"{split}-{cat}-{i}", "split": split, "weak_label": cat})
    return records


def test_sample_sizes_and_strata():
    rows = lt.sample_for_labeling(make_records())
    by_split = Counter(r["split"] for r in rows)
    assert by_split == {"val": 100, "test": 200}
    test_ids = [r["posting_id"] for r in rows if r["split"] == "test"]
    assert sum("-None-" in pid for pid in test_ids) == 80  # vague titles
    for label in LABELS:
        assert sum(f"-{label}-" in pid for pid in test_ids) == 30
    val_ids = [r["posting_id"] for r in rows if r["split"] == "val"]
    assert sum("-Data-" in pid for pid in val_ids) == 25


def test_sample_never_uses_train_and_has_no_repeats():
    rows = lt.sample_for_labeling(make_records())
    assert not any(r["posting_id"].startswith("train") for r in rows)
    assert len({r["posting_id"] for r in rows}) == len(rows)


def test_sample_is_seeded_and_mixes_splits():
    first = lt.sample_for_labeling(make_records())
    assert lt.sample_for_labeling(make_records()) == first
    assert {r["split"] for r in first[:20]} == {"val", "test"}  # shuffled together


def test_sample_rows_carry_no_weak_label():
    rows = lt.sample_for_labeling(make_records())
    assert set(rows[0]) == {"posting_id", "split"}


def test_sample_fails_loudly_when_a_pool_is_too_small():
    records = [r for r in make_records() if not (r["split"] == "val" and r["weak_label"] == "Data")]
    with pytest.raises(ValueError, match="val"):
        lt.sample_for_labeling(records)


def test_keys_label_skip_undo_quit():
    labels, action = lt.apply_key("3", "p1", [], NOW)
    assert action == "label" and labels == [{"posting_id": "p1", "label": "Data", "labeled_at": NOW}]
    labels, action = lt.apply_key("S", "p2", labels, NOW)
    assert labels[-1]["label"] == "SKIP"
    labels, action = lt.apply_key("b", "p3", labels, NOW)
    assert action == "undo" and [r["posting_id"] for r in labels] == ["p1"]
    assert lt.apply_key("q", "p3", labels, NOW) == (labels, "quit")
    assert lt.apply_key("x", "p3", labels, NOW) == (labels, "ignore")


def test_undo_brings_the_posting_back_next():
    queue = [{"posting_id": p} for p in ("a", "b", "c")]
    labels, _ = lt.apply_key("1", "a", [], NOW)
    labels, _ = lt.apply_key("2", "b", labels, NOW)
    labels, _ = lt.apply_key("b", "c", labels, NOW)
    assert lt.remaining(queue, labels)[0]["posting_id"] == "b"


def test_csv_round_trip(tmp_path):
    path = tmp_path / "labels.csv"
    rows = [{"posting_id": "p1", "label": "AI/ML", "labeled_at": NOW}]
    lt.write_csv(path, rows, lt.FIELDS)
    assert lt.read_csv(path) == rows
    assert lt.read_csv(tmp_path / "missing.csv") == []


def test_relabel_picks_only_labeled_test_postings():
    to_label = [{"posting_id": f"t{i}", "split": "test"} for i in range(80)] + [
        {"posting_id": "v1", "split": "val"}
    ]
    labeled = [{"posting_id": f"t{i}", "label": "Other"} for i in range(60)]
    labeled += [{"posting_id": "t60", "label": "SKIP"}, {"posting_id": "v1", "label": "Data"}]
    picked = lt.sample_relabel(labeled, to_label)
    ids = {r["posting_id"] for r in picked}
    assert len(ids) == 50 and "v1" not in ids and "t60" not in ids
    with pytest.raises(ValueError):
        lt.sample_relabel(labeled[:10], to_label)


def test_render_shows_company_location_description_only():
    posting = {"company": "Acme", "title": "Summer Student, Technology", "location": "Remote",
               "description": "Build things", "weak_label": "Software"}
    screen = lt.render(posting, 0, 300)
    assert "1/300" in screen and "Acme" in screen and "Remote" in screen and "Build things" in screen
    assert "Summer Student" not in screen and "title" not in screen.lower()
    assert "weak" not in screen.lower()


def test_filter_queue_by_set():
    queue = [{"posting_id": "a", "split": "val"}, {"posting_id": "b", "split": "test"}]
    assert [r["posting_id"] for r in lt.filter_queue(queue, "validation")] == ["a"]
    assert [r["posting_id"] for r in lt.filter_queue(queue, "test")] == ["b"]
    assert lt.filter_queue(queue, "all") == queue


def test_validation_sample_has_25_data_and_100_total():
    plan = lt.SAMPLE_PLAN["val"]
    assert plan["Data"] >= 25 and sum(plan.values()) == 100
    assert sum(lt.SAMPLE_PLAN["test"].values()) == 200 and lt.SAMPLE_PLAN["test"]["vague"] >= 60


def test_split_minimums_cover_the_sample_plan():
    # The company split must leave enough of each category to draw the sample.
    from rolesort import split as sp

    for split_name, plan in lt.SAMPLE_PLAN.items():
        for cat, n in plan.items():
            assert sp.MINIMUMS[split_name][cat] >= n, (split_name, cat)
