"""Tests for the proposed department mapping (real department paths from the export)."""

import pytest

from rolesort.department_labels import department_label, department_text


@pytest.mark.parametrize("department, expected", [
    ("Sales > Enterprise Sales", "Other"),
    ("Product > Product Management", "Other"),
    ("Engineering > Software Engineering", "Software"),
    ("Engineering > Engineering - Backend", "Software"),
    ("Data Science & Analytics > Data Science", "Data"),
    ("AI Research & Engineering", "AI/ML"),
    ("Engineering > Machine Learning", "AI/ML"),
])
def test_clear_departments(department, expected):
    assert department_label(department) == expected


@pytest.mark.parametrize("department", [
    "Engineering",                        # could be any technical class
    "Applied AI",                         # product engineering as well as ML
    "Security",
    "Sales > Sales Engineering",          # technical role inside a business org
    "Field Engineering > Delivery Solutions Architects",
    "Product",
    "",
])
def test_unclear_or_missing_departments_get_no_label(department):
    assert department_label(department) is None


def test_team_is_used_when_it_adds_information():
    assert department_text("Engineering", "Engineering") == "Engineering"
    assert department_text("Engineering", "Data Science") == "Engineering > Data Science"
    assert department_label("Engineering", "Data Science") == "Data"


def test_two_classes_is_unclear():
    assert department_label("Machine Learning > Data Science") is None
