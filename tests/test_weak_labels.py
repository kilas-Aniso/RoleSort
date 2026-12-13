"""Tests for the title rules. Each case is a real title shape seen in the export."""

import pytest

from rolesort.weak_labels import LABELS, RULES, summarise, vague_reason, weak_label


@pytest.mark.parametrize(
    "title, expected",
    [
        # clear titles
        ("Machine Learning Engineer, Radar", "AI/ML"),
        ("PhD Machine Learning Internship 2027 (USA)", "AI/ML"),
        ("Senior Research Scientist, Model Evaluation", "AI/ML"),
        ("Backend Engineer, Internationalisation", "Software"),
        ("Full-Stack Software Engineer, Communication Tools", "Software"),
        ("Data Analyst, Intern", "Data"),
        ("Senior Analytics Engineer", "Data"),
        ("Data Scientist", "Data"),
        ("Enterprise Account Executive - Hunter (New Logo)", "Other"),
        ("Technical Recruiter (Fixed Term Contract)", "Other"),
        ("Senior Product Designer - Cards & Credit", "Other"),
        ("Staff Product Manager, Stripe Tax", "Other"),
        # an engineer title naming no class falls back to Software
        ("Staff Engineer, Query Execution", "Software"),
        ("Principal Rendering Engineer", "Software"),
    ],
)
def test_clear_titles(title, expected):
    assert weak_label(title) == expected


@pytest.mark.parametrize(
    "title, reason",
    [
        ("Solutions Architect", "pattern"),
        ("Forward Deployed Engineer (FDE)", "pattern"),
        ("Member of Technical Staff, Modeling", "pattern"),
        ("Summer Student, Technology", "pattern"),
        ("Senior Software Engineer - AI Experiences", "conflict"),  # Software + AI/ML
        ("Account Executive, AI Sales", "conflict"),  # Other + AI/ML
        ("Data Scientist, Machine Learning", "conflict"),  # Data + AI/ML
        ("Associate", "no_match"),
    ],
)
def test_vague_titles_get_no_label(title, reason):
    assert weak_label(title) is None
    assert vague_reason(title) == reason


@pytest.mark.parametrize(
    "title",
    [
        "AI Transformation Leader",
        "Government Relations Manager, AI",
        "Policy Lead, AI Infrastructure",
        "Senior Hardware Engineer - GPU & AI Infrastructure",
        "Manager, Product - AI Builder Experience",
    ],
)
def test_ai_in_non_ml_titles_is_not_labeled_ai(title):
    # Regressions found while reviewing the first export: "AI" alone isn't enough.
    assert weak_label(title) != "AI/ML"


def test_word_boundaries():
    assert weak_label("Email Marketing Manager") == "Other"  # "ai" inside "Email" is not AI
    assert weak_label("Retail Sales Lead") == "Other"


def test_clear_titles_have_no_vague_reason():
    assert vague_reason("Backend Engineer") is None


def test_rules_cover_every_label():
    assert set(RULES) == set(LABELS)


def test_summary_counts_and_no_titles():
    summary = summarise(["Data Analyst", "Solutions Architect", "Backend Engineer"])
    assert summary["total"] == 3
    assert summary["by_weak_label"]["Data"] == 1
    assert summary["by_weak_label"]["vague"] == 1
    assert "Data Analyst" not in str(summary)
