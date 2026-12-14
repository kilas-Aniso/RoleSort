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

## Week 1, task 3: labeling guide and weak labels (2026-12-13)

**What we built.** `LABELING_GUIDE.md` (a draft for you to edit): one question ("what does this person spend most of their time doing?"), the four classes, 10 hard-case rules and examples. `rolesort/weak_labels.py`: keyword rules that give a title a label only when exactly one class matches. Titles naming a description-dependent role (Solutions Architect, Forward Deployed Engineer, Member of Technical Staff) or matching two classes are *vague* and never used for training. Counts on 10,042 postings: AI/ML 383, Software 2,170, Data 168, Other 4,390, vague 2,931 (`reports/weak_labels_summary.json`).

**Key concept: weak supervision.** Hand-labeling 10,000 postings is impossible, but titles like "Data Analyst" already say the class. Cheap, noisy rules turn those into thousands of training labels. The trade-offs: (1) the labels are wrong sometimes (for example, "AI" in "AI Transformation Leader"), so we measure noise against hand labels later; (2) the rules only cover clear titles, so the model trains on a different kind of posting from the vague ones it's judged on; (3) class imbalance comes from the rules plus the data (Other is 26× Data), so training will need class weights. Removing the title from the model input is what forces the model to learn from the description instead of re-learning the rules.

Reviewing the rules' output by eye found real bugs, so the tests include those titles as regression cases.

**Interview questions**
- *What is weak supervision?* Training on labels from cheap, imperfect sources (rules, heuristics, other models) instead of hand labels. You trade label quality for quantity and then measure how noisy the labels are against a small hand-labeled set.
- *Why not train on hand labels only?* 300 hand labels is enough to evaluate on, not to train a neural network on. Weak labels give thousands of training examples; the hand labels judge whether training on them worked.
- *Why do two matching classes make a title vague instead of picking one?* A conflicting title ("Software Engineer, AI") is exactly the case the rules can't decide. Guessing would add wrong labels to training. Leaving it out keeps the training labels cleaner, and those postings become useful test cases.

## Week 1, task 5 (done before task 4): dedup and company split (2026-12-13)

**What we built.** `rolesort/split.py` merges duplicates and splits by company. It treats postings from one company with the same description as one posting (the same job listed in several cities), which took 10,042 postings to 9,485. It then tries 20,000 seeded random assignments of whole companies to train, validation and test. It keeps the one whose validation and test pools come closest to 10% and 20% of every category, while having enough of each to hand-label. Result: 34 train companies, 5 validation, 10 test. Training has 254 AI/ML, 1,426 Software, 118 Data and 2,938 Other weak-labeled postings, and the test pool has 551 vague-title postings to sample from. The split's posting IDs are committed in `splits/`, and their hashes are in `reports/split_summary.json`.

**Key concept: leakage.** Leakage is when information from the test set reaches training, so the score measures memory instead of skill. Here there are two routes. Duplicates: the same posting in train and test would be a free answer. Company templates: every Stripe posting starts with the same "About Stripe" text, so a random split lets the model learn "this company's postings are usually Software". Splitting by company means test scores show how the model does on companies it has never seen, which is the real use case.

The split only used weak labels and title vagueness, never hand labels or model scores. So choosing it can't tune anything to the test set.

**Interview questions**
- *Why split by company instead of randomly?* Postings from one company share boilerplate and team names. A random split puts near-identical text on both sides, so test scores go up without the model getting any better. A company split tests on unseen companies, like real use.
- *Why dedup before splitting?* A duplicate on both sides of a split is a test answer the model has already seen. Within training, duplicates also over-weight whichever jobs a company posts in many cities.
- *How do you prove the test set didn't change?* The split is seeded and its posting IDs are committed with a SHA-256 hash per split. The script refuses to overwrite an existing split without `--force`.

## Week 1, task 4 (tool part): labeling tool and sampling (2026-12-13)

**What we built.** `rolesort/label_tool.py` has three parts. `sample` picks the 300 postings once, with a fixed seed: 100 validation postings from validation companies (40 vague titles plus 15 per weak-label class) and 200 test postings from test companies (80 vague titles plus 30 per class), shuffled together. `label` shows one posting at a time and takes one key press, saving after every key so nothing is lost if you quit. It resumes where you stopped, and `b` undoes the last label. `label --round 2` is the week 3 blind relabel of 50 test postings. It never shows your first answers or any weak label.

**Key concept: stratified sampling for evaluation.** A random sample of 200 test postings would be mostly Other and Software, giving only a handful of Data postings. Any Data score from those would be noise. Sampling a fixed number per stratum guarantees enough of every class and enough vague titles to score that slice on its own. The strata are weak labels, because hand labels don't exist yet. Your label can still disagree with the weak label, which is exactly what the "weak label agreement" measure counts later.

The test set is still "used once at the end": labeling it creates the ground truth, but no model is ever scored on it until week 4.

**Interview questions**
- *Why stratify the evaluation sample?* So small classes and the vague-title slice have enough examples for a meaningful score and confidence interval. One trade-off: the test set's class mix no longer matches the real one, so per-class and macro scores make sense on it, but raw accuracy doesn't.
- *Why hide weak labels while labeling?* Anchoring: seeing a suggested label pulls your answer toward it, which would inflate weak-label agreement and copy rule mistakes into the ground truth.
- *Why shuffle validation and test postings together?* People label differently over time as they get tired or settle into habits. Mixing the splits means any drift affects both equally, instead of making the test set systematically different from validation.

## Week 1 follow-up: resplit, hidden titles, label by set (2026-12-13)

**What changed.** The company split was redone, before any labels existed, so validation has 30 clear Data postings to sample 25 from. The labeling tool hides titles and can label just the validation set (`label --set validation`). The guide has the rule for Data Scientist roles.

**Key concept: you can change the split only while nothing depends on it.** Redoing a split after labeling or training would throw away work and, worse, could be a way of picking the split that flatters the model. Done now, it only changes which companies are held out, and the choice used weak labels alone. The change is recorded with its reason and its cost (fewer Data and AI/ML training examples), so it's visible later.

**Why hide the title?** With the title visible, clear-title postings get labeled by reading the title, so your labels and the weak labels agree more than they really should. Without it, you label from the description, the same input the model gets. So your labels measure what the model is supposed to be able to do.

**Interview questions**
- *Why did you resplit, and why was it OK?* Validation had too few Data postings for a stable Data score. Nothing had been labeled or trained, the split only used title-based labels, and the change and its cost were recorded before any results existed.
- *Why label validation before test?* Week 2 needs validation labels to compare models, while test labels aren't needed until the final run. Labeling validation first unblocks the work without touching the test set.
