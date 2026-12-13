# RoleSort

Classifies a job posting's role type (AI/ML, Software, Data, Other) from its description, for postings whose titles are too vague to tell, like "Summer Student, Technology".

Work in progress. See [PLAN.md](PLAN.md) for the plan and [LEARNING.md](LEARNING.md) for notes from each step.

No scraped posting text is stored in this repo. `data/` is gitignored, and the repo holds code, posting IDs and labels only.

## Setup

Requires Python 3.11.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
