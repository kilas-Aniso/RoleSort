"""Guards for the project's data rules: scraped text must never be committable."""

import subprocess
from pathlib import Path

import rolesort

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_package_imports():
    assert rolesort.__version__


def test_data_dir_is_gitignored():
    # git check-ignore exits 0 when the path is ignored.
    result = subprocess.run(
        ["git", "check-ignore", "-q", "data/postings.jsonl"],
        cwd=REPO_ROOT,
    )
    assert result.returncode == 0, "data/ must be in .gitignore"


def test_env_file_is_gitignored():
    result = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=REPO_ROOT)
    assert result.returncode == 0, ".env must be in .gitignore"


def test_no_data_files_tracked():
    tracked = subprocess.run(
        ["git", "ls-files", "data"], cwd=REPO_ROOT, capture_output=True, text=True
    ).stdout.strip()
    assert tracked == "", f"files under data/ are tracked: {tracked}"
