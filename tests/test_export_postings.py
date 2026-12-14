"""Tests for export_postings. No network: scrapers are faked with canned API payloads."""

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from rolesort import export_postings as ep

FETCHED = "2026-12-13T00:00:00+00:00"


@dataclass
class FakeJob:
    job_id: str
    title: str
    company: str = "Acme"
    location: str = "Toronto"
    url: str = "https://example.com/job"
    posted_at: str | None = None


class FakeScraper:
    """Mimics an InternshipWatch scraper: get_jobs() calls _get_json(api_url) once."""

    def __init__(self, source, payload, jobs, **board):
        self.source = source
        self.company = "Acme"
        self.api_url = "https://api.example.com/jobs"
        self.requested_urls = []
        self._payload = payload
        self._jobs = jobs
        for key, value in board.items():  # token / slug / org
            setattr(self, key, value)

    def _get_json(self, url):
        self.requested_urls.append(url)
        return self._payload

    def get_jobs(self):
        self._get_json(self.api_url)
        return self._jobs


# ------------------------------------------------------------------ text


def test_html_to_text_unescapes_greenhouse_entities():
    escaped = "&lt;p&gt;Build &amp;amp; ship&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;/ul&gt;"
    assert ep.html_to_text(escaped) == "Build & ship\nPython"


def test_html_to_text_handles_plain_html_and_empty():
    assert ep.html_to_text("<div>Hello   <b>world</b></div><p>Next</p>") == "Hello\nworld\nNext"
    assert ep.html_to_text("") == ""


def test_lever_description_keeps_lists_and_closing_section():
    item = {
        "descriptionPlain": "About the role",
        "lists": [{"text": "Requirements", "content": "<li>SQL</li><li>Python</li>"}],
        "additionalPlain": "Benefits",
    }
    assert ep.extract_description("lever", item) == "About the role\nRequirements\nSQL\nPython\nBenefits"


def test_ashby_prefers_plain_then_falls_back_to_html():
    assert ep.extract_description("ashby", {"descriptionPlain": "Plain  text"}) == "Plain text"
    assert ep.extract_description("ashby", {"descriptionHtml": "<p>From html</p>"}) == "From html"


def test_missing_description_is_empty_not_an_error():
    for source in ep.API_SOURCES:
        assert ep.extract_description(source, {}) == ""


def test_unknown_source_raises():
    with pytest.raises(ValueError):
        ep.extract_description("workday", {})


# ---------------------------------------------------------------- boards


def test_raw_id_for_strips_ashby_prefix_only():
    assert ep.raw_id_for("ashby", "ashby:cohere:abc-123") == "abc-123"
    assert ep.raw_id_for("greenhouse", "4567") == "4567"


def test_fetch_board_greenhouse_adds_content_flag_and_joins_descriptions():
    payload = {"jobs": [{"id": 1, "content": "&lt;p&gt;Train models&lt;/p&gt;"}, {"id": 2}]}
    scraper = FakeScraper(
        "greenhouse", payload, [FakeJob("1", "ML Intern"), FakeJob("2", "Recruiter")], token="acme"
    )

    postings = ep.fetch_board(scraper, FETCHED)

    assert scraper.requested_urls[0] == "https://api.example.com/jobs?content=true"
    assert scraper.requested_urls[1].endswith("/boards/acme/departments")
    assert [p.posting_id for p in postings] == ["greenhouse:acme:1", "greenhouse:acme:2"]
    assert postings[0].description == "Train models"
    assert postings[0].title == "ML Intern"
    assert postings[1].description == ""  # job with no content still exported


def test_fetch_board_lever_payload_is_a_list():
    payload = [{"id": "x1", "descriptionPlain": "Analytics role"}]
    scraper = FakeScraper("lever", payload, [FakeJob("x1", "Data Analyst")], slug="acme")

    [posting] = ep.fetch_board(scraper, FETCHED)

    assert posting.posting_id == "lever:acme:x1"
    assert posting.description == "Analytics role"
    assert scraper.requested_urls == ["https://api.example.com/jobs"]  # no content flag


def test_fetch_board_ashby_maps_prefixed_ids():
    payload = {"jobs": [{"id": "abc", "descriptionPlain": "Backend work"}]}
    scraper = FakeScraper("ashby", payload, [FakeJob("ashby:acme:abc", "Engineer")], org="acme")

    [posting] = ep.fetch_board(scraper, FETCHED)

    assert posting.posting_id == "ashby:acme:abc"
    assert posting.description == "Backend work"


def test_load_boards_skips_disabled_and_urlless(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "companies:\n"
        "  - {name: A, url: https://boards.greenhouse.io/a}\n"
        "  - {name: B, url: https://jobs.lever.co/b, enabled: false}\n"
        "  - {name: C}\n"
    )
    assert ep.load_boards(config) == [("A", "https://boards.greenhouse.io/a")]


# ----------------------------------------------------------------- output


def test_write_jsonl_round_trips_and_summary_has_no_text(tmp_path):
    posting = ep.Posting(
        "lever:acme:x1", "lever", "acme", "Acme", "Data Analyst", "", "u", None, "secret text", FETCHED
    )
    out = tmp_path / "postings.jsonl"
    ep.write_jsonl([posting], out)

    assert json.loads(out.read_text())["description"] == "secret text"
    summary = ep.summarise([posting], {}, [])
    assert summary["total_postings"] == 1
    assert "secret text" not in json.dumps(summary)


def test_default_output_is_inside_gitignored_data_dir():
    assert ep.DEFAULT_OUT.parent.name == "data"


# ------------------------------------------ real InternshipWatch (local only)


@pytest.mark.skipif(not (ep.DEFAULT_IW_DIR / "monitor").is_dir(), reason="InternshipWatch not present")
def test_internshipwatch_scrapers_still_have_what_we_rely_on():
    detector = ep.import_internshipwatch(ep.DEFAULT_IW_DIR)
    examples = {
        "greenhouse": "https://boards.greenhouse.io/acme",
        "lever": "https://jobs.lever.co/acme",
        "ashby": "https://jobs.ashbyhq.com/acme",
    }
    for source, url in examples.items():
        scraper = detector.get_scraper("Acme", url)
        assert scraper.source == source
        assert ep.board_key(scraper) == "acme"
        assert hasattr(scraper, "api_url") and hasattr(scraper, "_get_json")


def test_all_boards_merges_configs_and_drops_repeated_urls(tmp_path):
    first = tmp_path / "a.yaml"
    first.write_text("companies:\n  - {name: A, url: https://boards.greenhouse.io/a}\n")
    second = tmp_path / "b.yaml"
    second.write_text(
        "companies:\n"
        "  - {name: A again, url: https://boards.greenhouse.io/A/}\n"
        "  - {name: B, url: https://jobs.ashbyhq.com/b}\n"
    )
    missing = tmp_path / "missing.yaml"
    assert ep.all_boards([first, second, missing]) == [
        ("A", "https://boards.greenhouse.io/a"),
        ("B", "https://jobs.ashbyhq.com/b"),
    ]


def test_extra_boards_file_is_valid():
    boards = ep.load_boards(ep.DEFAULT_EXTRA_BOARDS)
    assert boards and all(url.startswith("https://") for _, url in boards)


def test_greenhouse_department_paths_follow_parents():
    tree = {"departments": [
        {"id": 1, "name": "Engineering", "parent_id": None},
        {"id": 2, "name": "Machine Learning", "parent_id": 1},
        {"id": 3, "name": "Loop", "parent_id": 4}, {"id": 4, "name": "Cycle", "parent_id": 3},
    ]}
    paths = ep.greenhouse_department_paths(tree)
    assert paths[2] == "Engineering > Machine Learning"
    assert paths[1] == "Engineering"
    assert paths[3] == "Cycle > Loop"  # a cycle stops instead of looping forever
    assert ep.greenhouse_department_paths(None) == {}


def test_extract_department_per_source():
    gh_item = {"departments": [{"id": 2, "name": "Machine Learning"}]}
    assert ep.extract_department("greenhouse", gh_item, {2: "Engineering > Machine Learning"}) == (
        "Engineering > Machine Learning", "")
    assert ep.extract_department("greenhouse", gh_item) == ("Machine Learning", "")  # no tree: leaf name
    assert ep.extract_department("ashby", {"department": "Research ", "team": "Pretraining"}) == (
        "Research", "Pretraining")
    assert ep.extract_department("lever", {"categories": {"department": "Data", "team": "BI"}}) == ("Data", "BI")
    assert ep.extract_department("ashby", {}) == ("", "")
