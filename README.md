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

## Pipeline so far

```bash
python -m rolesort.export_postings      # fetch postings with descriptions -> data/postings.jsonl
python -m rolesort.weak_labels          # title rules -> reports/weak_labels_summary.json
python -m rolesort.split                # dedup + company split (frozen) -> splits/, data/frozen/
python -m rolesort.label_tool sample    # choose 300 postings to hand-label (done once)
python -m rolesort.label_tool label     # label them: 1 AI/ML, 2 Software, 3 Data, 4 Other, s skip, b back, q quit
python -m rolesort.label_tool status    # labeling progress
```

Hand-labeling follows [LABELING_GUIDE.md](LABELING_GUIDE.md).
