# Learning log

One entry per task: what was built, the key concept in plain words, and interview questions with short answers.

## Week 1, task 1: repo, tests, CI and data safety (2026-12-13)

**What we built.** The repo skeleton: a `pyproject.toml` that makes `rolesort` an installable package, a Python 3.11 virtual environment, a `.gitignore` that blocks `data/` and `.env` from the first commit, pytest tests that check those rules hold, and a GitHub Actions workflow that runs the tests on every push.

**Key concept: put data rules in tests.** A rule like "scraped text never goes in git" is easy to break by accident, for example by renaming a folder or editing `.gitignore`. Writing it as a test (`git check-ignore data/...` must succeed, `git ls-files data` must be empty) means CI fails the moment the rule breaks, instead of relying on memory. CI runs the same tests on a clean machine, which also catches "works on my laptop" problems like a missing dependency.

**Interview questions**
- *Why Python 3.11 and not the newest version?* TensorFlow often lags behind new Python releases. 3.11 is supported by both PyTorch and TensorFlow, and a virtual environment pins it per project.
- *Why keep scraped postings out of a public repo?* The text belongs to the companies that posted it, and it can't be redistributed. The repo keeps posting IDs and labels, so anyone can re-fetch the text and reproduce the results.
- *What does CI give you on a solo project?* A clean-machine check on every push: the install works from `pyproject.toml` alone, and the tests, including the data-safety guards, pass outside your own environment.

## Week 1, task 2: export postings with descriptions (2026-12-13)

**What we built.** `rolesort/export_postings.py` fetches every posting from the 17 Greenhouse and Ashby boards in InternshipWatch's config, keeping the full description. It reuses InternshipWatch's scraper factory and `get_jobs()` parsing, and only adds the part InternshipWatch throws away. It wraps the scraper's `_get_json` to keep the raw API response, then joins each job with its description by ID. Text goes to `data/postings.jsonl` (gitignored); counts go to `reports/export_summary.json`. First run: 3,328 postings, median 793 words per description, no empty descriptions, no failed boards.

**Key concept: the data you train on decides what the model can learn.** The scrapers were built for alerts, so they kept titles and dropped descriptions. For RoleSort the description is the whole input. Two things in this data already matter later. First, descriptions open with company boilerplate ("About Stripe..."), so a model could learn "Stripe means Software" instead of reading the role. Splitting by company is what stops that from inflating scores. Second, three companies are 60% of the postings, so the split has to be checked per class, not just per posting.

**Interview questions**
- *Why not just add a description field to InternshipWatch?* That would change a deployed tool for a feature it doesn't need, and grow its database. Wrapping the scraper reuses all its parsing and error handling without touching it, and a local-only test fails if InternshipWatch's scraper interface changes.
- *Why are the tests offline?* CI can't depend on 17 live job boards or on another repo being present. The tests feed canned API payloads to a fake scraper, so they check the parsing logic every time and never flake on the network.
- *Why is the scraped text not in the repo?* It belongs to the companies that posted it. The repo stores posting IDs (`source:board:id`), which are enough to look a posting up again.
