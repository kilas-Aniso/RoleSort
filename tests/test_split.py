"""Tests for dedup and the company split, on small made-up postings."""

from collections import Counter

import pytest

from rolesort import split as sp


def posting(pid, company, title, description="desc"):
    return {"posting_id": pid, "company": company, "title": title, "description": description}


def test_dedup_merges_same_company_same_description_ignoring_whitespace_and_case():
    rows = [
        posting("b", "Acme", "Data Analyst", "Analyse  data\nDaily"),
        posting("a", "Acme", "Data Analyst, Toronto", "analyse data daily"),
        posting("c", "Other Co", "Data Analyst", "analyse data daily"),  # other company: kept
    ]
    groups = sp.dedup(rows)
    assert [g.keep["posting_id"] for g in groups] == ["a", "c"]  # smallest id kept
    assert [d["posting_id"] for d in groups[0].duplicates] == ["b"]


def test_group_label_requires_all_titles_to_agree():
    agree = sp.Group(posting("a", "X", "Data Analyst"), [posting("b", "X", "Senior Data Analyst")])
    disagree = sp.Group(posting("a", "X", "Data Analyst"), [posting("b", "X", "Backend Engineer")])
    assert sp.group_label(agree) == ("Data", None)
    assert sp.group_label(disagree) == (None, "merged_titles_disagree")
    assert sp.group_label(sp.Group(posting("a", "X", "Solutions Architect"))) == (None, "pattern")


@pytest.fixture
def small_minimums(monkeypatch):
    monkeypatch.setattr(sp, "MINIMUMS", {"val": {"Data": 1}, "test": {"Data": 1}})
    monkeypatch.setattr(sp, "MIN_COMPANIES", {"val": 1, "test": 1})


def make_rows(n_companies=12):
    rows = []
    for c in range(n_companies):
        for i, title in enumerate(["Data Analyst", "Backend Engineer", "Account Executive", "Solutions Architect"]):
            rows.append(posting(f"p{c}-{i}", f"Co{c}", title, f"company {c} role {i}"))
    return rows


def test_every_company_is_in_exactly_one_split(small_minimums):
    records, _, assignment = sp.build(make_rows(), trials=500)
    seen = {}
    for rec in records:
        assert seen.setdefault(rec["company"], rec["split"]) == rec["split"]
    assert set(assignment.values()) == set(sp.SPLITS)


def test_split_is_deterministic_for_a_seed(small_minimums):
    first = sp.build(make_rows(), seed=1, trials=500)[2]
    assert sp.build(make_rows(), seed=1, trials=500)[2] == first


def test_assignment_meets_minimums(small_minimums):
    records, _, assignment = sp.build(make_rows(), trials=500)
    pools = sp.pool_counts(assignment, sp.company_counts(records))
    assert pools["val"]["Data"] >= 1 and pools["test"]["Data"] >= 1


def test_impossible_minimums_raise(monkeypatch):
    monkeypatch.setattr(sp, "MINIMUMS", {"val": {"Data": 999}, "test": {}})
    counts = {"A": Counter(Data=1), "B": Counter(Data=1)}
    with pytest.raises(RuntimeError):
        sp.assign_companies(counts, trials=50)


def test_score_is_zero_at_target_shares():
    totals = Counter({cat: 100 for cat in sp.CATEGORIES})
    pools = {
        "train": Counter({cat: 70 for cat in sp.CATEGORIES}),
        "val": Counter({cat: 10 for cat in sp.CATEGORIES}),
        "test": Counter({cat: 20 for cat in sp.CATEGORIES}),
    }
    assert sp.score(pools, totals) == pytest.approx(0)


def test_id_hash_ignores_order():
    assert sp.id_hash(["b", "a"]) == sp.id_hash(["a", "b"]) != sp.id_hash(["a"])


def test_frozen_snapshot_is_inside_gitignored_data_dir():
    assert "data" in sp.FROZEN.relative_to(sp.REPO_ROOT).parts
