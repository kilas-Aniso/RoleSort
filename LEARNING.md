# Learning log

One entry per task: what was built, the key concept in plain words, and interview questions with short answers.

## Week 1, task 1: repo, tests, CI and data safety (2026-12-13)

**What we built.** The repo skeleton: a `pyproject.toml` that makes `rolesort` an installable package, a Python 3.11 virtual environment, a `.gitignore` that blocks `data/` and `.env` from the first commit, pytest tests that check those rules hold, and a GitHub Actions workflow that runs the tests on every push.

**Key concept: put data rules in tests.** A rule like "scraped text never goes in git" is easy to break by accident, for example by renaming a folder or editing `.gitignore`. Writing it as a test (`git check-ignore data/...` must succeed, `git ls-files data` must be empty) means CI fails the moment the rule breaks, instead of relying on memory. CI runs the same tests on a clean machine, which also catches "works on my laptop" problems like a missing dependency.

**Interview questions**
- *Why Python 3.11 and not the newest version?* TensorFlow often lags behind new Python releases. 3.11 is supported by both PyTorch and TensorFlow, and a virtual environment pins it per project.
- *Why keep scraped postings out of a public repo?* The text belongs to the companies that posted it, and it can't be redistributed. The repo keeps posting IDs and labels, so anyone can re-fetch the text and reproduce the results.
- *What does CI give you on a solo project?* A clean-machine check on every push: the install works from `pyproject.toml` alone, and the tests, including the data-safety guards, pass outside your own environment.
