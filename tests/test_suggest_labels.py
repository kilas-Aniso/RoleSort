"""Tests for suggested labels. The Anthropic client is faked: no API calls in tests."""

import json
from types import SimpleNamespace

import pytest

from rolesort import suggest_labels as sl
from rolesort.weak_labels import LABELS

POSTING = {"posting_id": "p1", "company": "Acme", "location": "Toronto",
           "title": "Summer Student, Technology", "description": "Train and ship ranking models."}


class FakeMessages:
    def __init__(self, reply, stop_reason="end_turn", model="claude-opus-5-5"):
        self.reply, self.stop_reason, self.model = reply, stop_reason, model
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            stop_reason=self.stop_reason, model=self.model,
            content=[SimpleNamespace(type="thinking", thinking=""),
                     SimpleNamespace(type="text", text=self.reply)],
        )


def fake_client(reply, **kw):
    messages = FakeMessages(reply, **kw)
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def test_posting_view_hides_the_title():
    view = sl.posting_view(POSTING)
    assert "Acme" in view and "Toronto" in view and "ranking models" in view
    assert "Summer Student" not in view


def test_system_prompt_contains_the_guide():
    prompt = sl.system_prompt("GUIDE TEXT")
    assert "GUIDE TEXT" in prompt and "title is hidden" in prompt


def test_llm_label_parses_json_and_sends_view_and_schema():
    client, messages = fake_client(json.dumps({"label": "AI/ML", "reason": "Trains  ranking models."}))
    result = sl.llm_label(client, POSTING, "SYSTEM")
    assert result == {"label": "AI/ML", "reason": "Trains ranking models.", "model": "claude-opus-5-5"}
    call = messages.calls[0]
    assert call["model"] == sl.MODEL and call["system"] == "SYSTEM"
    assert "Summer Student" not in call["messages"][0]["content"]
    assert call["output_config"]["format"]["schema"]["properties"]["label"]["enum"] == list(LABELS)


def test_llm_label_records_the_model_that_answered():
    client, _ = fake_client(json.dumps({"label": "Data", "reason": "r"}), model="claude-opus-4-8")
    assert sl.llm_label(client, POSTING, "S")["model"] == "claude-opus-4-8"  # fallback ran


@pytest.mark.parametrize("reply, stop", [
    (json.dumps({"label": "Robotics", "reason": "r"}), "end_turn"),
    ("{}", "refusal"),
    ("{", "max_tokens"),
])
def test_llm_label_rejects_bad_answers(reply, stop):
    client, _ = fake_client(reply, stop_reason=stop)
    with pytest.raises(sl.LabelingError):
        sl.llm_label(client, POSTING, "S")


def test_department_suggestions_only_use_other():
    to_label = [{"posting_id": p, "split": "val"} for p in ("a", "b", "c", "d")]
    departments = {
        "a": ("Sales > Enterprise Sales", ""),             # Other
        "b": ("Engineering > Software Engineering", ""),  # clear Software, but not used
        "c": ("Engineering", ""),                          # unclear
    }                                                      # d: no department
    rows = sl.department_suggestions(to_label, departments)
    assert rows == [{"posting_id": "a", "split": "val", "label": "Other", "source": "department", "model": ""}]


def make_suggested():
    rows = []
    for split in ("val", "test"):
        for label in LABELS:
            for i in range(10):
                rows.append({"posting_id": f"{split}-llm-{label}-{i}", "split": split, "label": label, "source": "llm"})
        for i in range(10):
            rows.append({"posting_id": f"{split}-dep-{i}", "split": split, "label": "Other", "source": "department"})
    return rows


def test_pick_checks_counts_and_prefers_validation():
    suggested = make_suggested()
    vague = {r["posting_id"] for r in suggested if r["posting_id"].endswith(("-0", "-1", "-2"))}
    checks = sl.pick_checks(suggested, vague)
    by_id = {r["posting_id"]: r for r in suggested}
    picked = [by_id[c["posting_id"]] for c in checks]
    assert len(checks) == 40
    assert sum(r["source"] == "department" for r in picked) == 8
    for label in LABELS:
        assert sum(r["source"] == "llm" and r["label"] == label for r in picked) == 8
    assert all(r["split"] == "val" for r in picked)  # validation had enough
    assert sum(c["posting_id"] in vague for c in checks) >= 10


def test_pick_checks_fills_from_test_when_validation_runs_short():
    suggested = [r for r in make_suggested() if not (r["split"] == "val" and r["label"] == "Data")]
    vague = {r["posting_id"] for r in suggested}
    checks = sl.pick_checks(suggested, vague)
    data = [c for c in checks if "-Data-" in c["posting_id"]]
    assert len(data) == 8 and all(c["split"] == "test" for c in data)


def test_pick_checks_fails_when_a_group_is_too_small():
    suggested = [r for r in make_suggested() if r["label"] != "Data"]
    with pytest.raises(ValueError, match="Data"):
        sl.pick_checks(suggested, set())


def test_agreement_by_source_and_suggestion():
    suggested = [
        {"posting_id": "a", "label": "Data", "source": "llm"},
        {"posting_id": "b", "label": "AI/ML", "source": "llm"},
        {"posting_id": "c", "label": "Other", "source": "department"},
        {"posting_id": "d", "label": "Other", "source": "department"},
    ]
    checks = [
        {"posting_id": "a", "label": "Data"}, {"posting_id": "b", "label": "Software"},
        {"posting_id": "c", "label": "Other"}, {"posting_id": "d", "label": "SKIP"},
    ]
    result = sl.agreement(checks, suggested)
    assert result["by_source"]["llm"] == {"n": 2, "agree": 1}
    assert result["by_source"]["department"] == {"n": 1, "agree": 1}  # SKIP left out
    assert result["by_suggestion"]["llm:AI/ML"]["you said Software"] == 1
    report = sl.agreement_report(result)
    assert "| llm | 2 | 1 | 50% |" in report and "| all | 3 | 2 | 67% |" in report
