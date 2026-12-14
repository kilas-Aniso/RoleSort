"""Export job postings, with full descriptions, from the boards InternshipWatch watches.

Also reads ``boards_extra.yaml`` (RoleSort-only extra boards, same format) unless
``--no-extra-boards`` is given.

Reuses InternshipWatch's code instead of rewriting it:
- its ``config.yaml`` board list,
- ``monitor.detector.get_scraper`` to build the right scraper for each board URL,
- each scraper's ``get_jobs()`` for IDs, titles, locations, URLs and dates,
- its HTTP and error handling (``_get_json``, ``ScraperError``).

InternshipWatch drops descriptions (its ``Job`` has no such field), so this module
captures the raw API response the scraper already fetched and joins each ``Job``
with the description from its raw item. Greenhouse only includes descriptions
when asked with ``?content=true``, so that flag is added to its API URL.

Workday boards are skipped: their descriptions need one browser page visit per
posting, which is too slow for a few thousand postings.

Output is ``data/postings.jsonl`` (gitignored: scraped text never goes in git) and
``reports/export_summary.json`` (counts only, safe to commit).

Usage:
    python -m rolesort.export_postings [--internshipwatch-dir PATH]
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml
from bs4 import BeautifulSoup

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IW_DIR = REPO_ROOT.parent / "internshipwatch"
DEFAULT_OUT = REPO_ROOT / "data" / "postings.jsonl"
DEFAULT_SUMMARY = REPO_ROOT / "reports" / "export_summary.json"
DEFAULT_EXTRA_BOARDS = REPO_ROOT / "boards_extra.yaml"

API_SOURCES = ("greenhouse", "lever", "ashby")


@dataclass
class Posting:
    """One exported posting. ``description`` is plain text with the HTML removed."""

    posting_id: str  # "<source>:<board>:<raw id>", stable and safe to commit
    source: str
    board: str  # Greenhouse token, Lever slug or Ashby org
    company: str
    title: str
    location: str
    url: str
    posted_at: str | None
    description: str
    fetched_at: str
    department: str = ""  # board's department, as a path for Greenhouse ("Engineering > ML")
    team: str = ""  # Ashby/Lever team, if given


# ---------------------------------------------------------------- text helpers


def html_to_text(markup: str) -> str:
    """Turn posting HTML into plain text, one block element per line.

    Greenhouse returns its HTML entity-escaped (``&lt;p&gt;``), so it is
    unescaped first; unescaping normal HTML changes nothing that matters.
    """
    if not markup:
        return ""
    soup = BeautifulSoup(html.unescape(markup), "html.parser")
    text = soup.get_text(separator="\n")
    return normalise_whitespace(text)


def normalise_whitespace(text: str) -> str:
    """Collapse runs of spaces within lines and drop blank lines."""
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def extract_description(source: str, item: dict[str, Any]) -> str:
    """Return the plain-text description from one raw API item, or "" if it has none."""
    if source == "greenhouse":
        return html_to_text(item.get("content") or "")

    if source == "lever":
        # Lever splits a posting into an intro, titled lists (responsibilities,
        # requirements, ...) and a closing section. Keep them all, in order.
        parts = [item.get("descriptionPlain") or ""]
        for section in item.get("lists") or []:
            if isinstance(section, dict):
                parts.append(section.get("text") or "")
                parts.append(html_to_text(section.get("content") or ""))
        parts.append(item.get("additionalPlain") or "")
        return normalise_whitespace("\n".join(parts))

    if source == "ashby":
        plain = item.get("descriptionPlain")
        if plain:
            return normalise_whitespace(plain)
        return html_to_text(item.get("descriptionHtml") or "")

    raise ValueError(f"unsupported source: {source}")


def greenhouse_department_paths(tree: object) -> dict[int, str]:
    """Map Greenhouse department id to its full path, e.g. "Engineering > Machine Learning".

    ``tree`` is the payload of ``/v1/boards/<token>/departments``: a flat list of
    departments, each with ``id``, ``name`` and ``parent_id``.
    """
    items = (tree or {}).get("departments", []) if isinstance(tree, dict) else []
    by_id = {d["id"]: d for d in items if isinstance(d, dict) and "id" in d}
    paths: dict[int, str] = {}
    for dep_id in by_id:
        names, seen, current = [], set(), by_id.get(dep_id)
        while current and current["id"] not in seen:  # guard against cycles
            seen.add(current["id"])
            names.append((current.get("name") or "").strip())
            current = by_id.get(current.get("parent_id"))
        paths[dep_id] = " > ".join(n for n in reversed(names) if n)
    return paths


def extract_department(source: str, item: dict[str, Any], gh_paths: dict[int, str] | None = None) -> tuple[str, str]:
    """Return (department, team) from one raw API item; "" when the board gives none."""
    if source == "greenhouse":
        deps = [d for d in item.get("departments") or [] if isinstance(d, dict)]
        names = [(gh_paths or {}).get(d.get("id")) or (d.get("name") or "").strip() for d in deps]
        return " | ".join(n for n in names if n), ""
    if source == "lever":
        cats = item.get("categories") if isinstance(item.get("categories"), dict) else {}
        return (cats.get("department") or "").strip(), (cats.get("team") or "").strip()
    if source == "ashby":
        return (item.get("department") or "").strip(), (item.get("team") or "").strip()
    raise ValueError(f"unsupported source: {source}")


# ------------------------------------------------------------ board handling


def board_key(scraper: Any) -> str:
    """Return the board identifier InternshipWatch's scraper parsed from the URL."""
    for attr in ("token", "slug", "org"):  # Greenhouse, Lever, Ashby
        value = getattr(scraper, attr, None)
        if value:
            return value
    raise ValueError(f"cannot find board key on {scraper!r}")


def raw_id_for(source: str, job_id: str) -> str:
    """Map a scraper's ``Job.job_id`` back to the raw API item id.

    Greenhouse and Lever use the raw id; Ashby's scraper prefixes it as
    ``ashby:<org>:<id>``.
    """
    if source == "ashby":
        return job_id.split(":", 2)[2]
    return job_id


def raw_items(source: str, payload: Any) -> list[dict[str, Any]]:
    """Return the list of raw job items from a board's API payload."""
    items = payload if source == "lever" else (payload or {}).get("jobs", [])
    return [item for item in items if isinstance(item, dict)]


def fetch_board(scraper: Any, fetched_at: str) -> list[Posting]:
    """Run one InternshipWatch scraper and return its postings with descriptions.

    The scraper's ``_get_json`` is wrapped so the raw payload it fetches is kept;
    ``get_jobs()`` then parses it exactly as InternshipWatch does, and each job is
    joined with the description from its raw item. Raises the scraper's own
    errors (``ScraperError``) on failure.
    """
    source = scraper.source
    if source == "greenhouse" and "content=true" not in scraper.api_url:
        sep = "&" if "?" in scraper.api_url else "?"
        scraper.api_url = f"{scraper.api_url}{sep}content=true"

    captured: dict[str, Any] = {}
    original_get_json = scraper._get_json

    def capturing_get_json(url: str) -> Any:
        data = original_get_json(url)
        captured["payload"] = data
        return data

    scraper._get_json = capturing_get_json
    jobs = scraper.get_jobs()

    by_id = {str(item.get("id")): item for item in raw_items(source, captured.get("payload"))}
    board = board_key(scraper)
    gh_paths = None
    if source == "greenhouse":  # department names come with parents only via a second endpoint
        try:
            gh_paths = greenhouse_department_paths(
                original_get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/departments")
            )
        except Exception:  # departments are optional; leaf names are still kept
            gh_paths = None
    postings = []
    for job in jobs:
        raw_id = raw_id_for(source, job.job_id)
        item = by_id.get(raw_id, {})
        postings.append(
            Posting(
                posting_id=f"{source}:{board}:{raw_id}",
                source=source,
                board=board,
                company=job.company,
                title=job.title,
                location=job.location,
                url=job.url,
                posted_at=job.posted_at,
                description=extract_description(source, item),
                fetched_at=fetched_at,
                department=extract_department(source, item, gh_paths)[0],
                team=extract_department(source, item, gh_paths)[1],
            )
        )
    return postings


def load_boards(config_path: Path) -> list[tuple[str, str]]:
    """Return ``(company, url)`` for every enabled board in InternshipWatch's config."""
    config = yaml.safe_load(config_path.read_text()) or {}
    boards = []
    for company in config.get("companies") or []:
        if not isinstance(company, dict) or not company.get("url"):
            continue
        if company.get("enabled", True) is False:
            continue
        boards.append((company.get("name") or company["url"], company["url"].strip()))
    return boards


def import_internshipwatch(iw_dir: Path):
    """Make InternshipWatch importable and return its ``detector`` module."""
    if not (iw_dir / "monitor" / "detector.py").is_file():
        raise SystemExit(f"InternshipWatch not found at {iw_dir} (use --internshipwatch-dir)")
    sys.path.insert(0, str(iw_dir))
    from monitor import detector  # noqa: PLC0415  (import depends on the path above)

    return detector


# ------------------------------------------------------------------- export


def summarise(postings: Iterable[Posting], failures: dict[str, str], skipped: list[str]) -> dict:
    """Counts for the committed summary. Contains no posting text."""
    postings = list(postings)
    return {
        "fetched_at": postings[0].fetched_at if postings else None,
        "total_postings": len(postings),
        "empty_descriptions": sum(1 for p in postings if not p.description),
        "by_source": dict(Counter(p.source for p in postings)),
        "by_company": dict(Counter(p.company for p in postings).most_common()),
        "failed_boards": failures,
        "skipped_boards": skipped,
    }


def write_jsonl(postings: Iterable[Posting], path: Path) -> None:
    """Write postings as JSON lines, replacing the file only once writing succeeds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for posting in postings:
            fh.write(json.dumps(asdict(posting), ensure_ascii=False) + "\n")
    tmp.replace(path)


def all_boards(config_paths: Iterable[Path]) -> list[tuple[str, str]]:
    """Boards from several config files, in order, with repeated URLs dropped."""
    seen, boards = set(), []
    for path in config_paths:
        if not path.is_file():
            continue
        for company, url in load_boards(path):
            key = url.rstrip("/").lower()
            if key not in seen:
                seen.add(key)
                boards.append((company, url))
    return boards


def export(
    iw_dir: Path,
    out: Path,
    summary_path: Path,
    extra_boards: Path | None = DEFAULT_EXTRA_BOARDS,
    workers: int = 8,
) -> dict:
    """Fetch every enabled API board in parallel; one board failing never stops the rest."""
    detector = import_internshipwatch(iw_dir)
    fetched_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    scrapers, skipped = [], []
    configs = [iw_dir / "config.yaml"] + ([extra_boards] if extra_boards else [])
    for company, url in all_boards(configs):
        platform = detector.detect_platform(url)
        if platform not in API_SOURCES:
            skipped.append(f"{company} ({platform})")
            continue
        scrapers.append(detector.get_scraper(company, url))

    def run(scraper):
        try:
            return scraper.company, fetch_board(scraper, fetched_at), None
        except Exception as exc:  # one bad board must not stop the export
            return scraper.company, [], f"{type(exc).__name__}: {exc}"

    postings: list[Posting] = []
    failures: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for company, board_postings, error in pool.map(run, scrapers):
            if error:
                failures[company] = error
            postings.extend(board_postings)
            print(f"{company:<20} {len(board_postings):>5}" + (f"  FAILED {error}" if error else ""))

    write_jsonl(postings, out)
    summary = summarise(postings, failures, skipped)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--internshipwatch-dir", type=Path, default=DEFAULT_IW_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--extra-boards", type=Path, default=DEFAULT_EXTRA_BOARDS)
    parser.add_argument("--no-extra-boards", action="store_true", help="InternshipWatch boards only")
    args = parser.parse_args(argv)

    extra = None if args.no_extra_boards else args.extra_boards
    summary = export(args.internshipwatch_dir.resolve(), args.out, args.summary, extra)
    print(
        f"\n{summary['total_postings']} postings from {len(summary['by_company'])} companies; "
        f"{summary['empty_descriptions']} with no description; "
        f"{len(summary['failed_boards'])} boards failed; "
        f"{len(summary['skipped_boards'])} skipped (not an API board)."
    )
    print(f"Wrote {args.out} and {args.summary}")


if __name__ == "__main__":
    main()
