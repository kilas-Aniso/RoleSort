# RoleSort project plan

Dec 13, 2026 · Aniso

> Transcribed from "RoleSort project plan.pdf". The PDF is the source; changes to the plan are recorded at the bottom under "Plan changes".

## Goal

RoleSort is a text classifier that labels a job posting's role type from its description, built for postings whose titles are too vague to tell, like "Summer Student, Technology". It takes about 53 hours over 3.5 weeks at 15 hours a week.

It turns thin resume skills into skills a project proves:

| Skill | Postings asking (of 31 AI/ML) | How RoleSort shows it |
|---|---|---|
| PyTorch | 10 | Text classifier and training loop written in PyTorch |
| Evaluation | 10 | Hand-labeled test set with a vague-title slice, confidence intervals, label agreement, error analysis |
| Deep learning | 8 | A 1D CNN trained from scratch, compared against a pretrained transformer embedding model |
| AI agents | 8 | An agent that reads error reports and plans experiments through an LLM API with tools |
| TensorFlow | 6 | The same CNN rebuilt in Keras and compared against PyTorch |
| Hugging Face, embeddings | 3 each | Frozen sentence embeddings from a small Hugging Face model as a baseline |

The finished model runs inside InternshipWatch, so the project ends with a measured change to a tool you already use.

## Scope

The model predicts one of four role types from the description alone. The "not a fit" check stays a separate yes/no flag, because one posting can be AI/ML and also require a PhD.

| Label | Means | Example titles |
|---|---|---|
| AI/ML | Builds or applies models, LLMs, ML pipelines | ML Engineer Intern, Applied AI Co-op |
| Software | General software, web, backend, mobile, platform | Software Developer Intern, Full Stack Co-op |
| Data | Analytics, data engineering, BI | Data Analyst Intern, Data Engineering Co-op |
| Other | Everything non-technical | Marketing Intern, Finance Co-op |

The real job is vague titles. A clear title already tells you the role, so the number that matters is how well the model does on postings whose titles don't.

**In scope**
- Exporting postings with InternshipWatch's scrapers
- Weak labels from clear titles, plus 300 postings you label by hand, with vague titles sampled on purpose
- A label agreement check: relabel 50 postings a week later
- Three baselines: keyword rules, TF-IDF + logistic regression, frozen Hugging Face sentence embeddings + logistic regression
- A 1D CNN in PyTorch, then the same model in Keras
- Bootstrap confidence intervals on every reported score
- The fit flag (PhD, US-only, C/C++ must-have) as rules, scored on the same test set
- An experiment agent that reads error reports, with a 12-config budget, compared against random search three times
- Running the model inside InternshipWatch on vague-title postings
- A README with results, charts and an error analysis

**Out of scope**
- Fine-tuning a transformer (that belongs to the LLM project)
- A web app or API for the model
- Learning the fit flag with a model (stretch goal: a second output head)

## Data plan

Training uses every posting on the boards InternshipWatch watches, not just internships, which should give a few thousand examples. Clear titles provide free training labels; vague titles are what the model is judged on.

**Sources**
- Greenhouse, Lever and Ashby boards: the REST APIs return the full description for every open job, so `export_postings.py` reuses your InternshipWatch scrapers to save title, company, location and description.
- Workday postings through the Playwright scraper, if it captures descriptions.
- Open question: check whether InternshipWatch's SQLite already stores descriptions. If it does, export from there.
- Scraped text stays on your machine. The public repo holds code, posting IDs and labels only, never descriptions.

**Labels**
1. Weak labels for training: a small rule file maps clear title keywords to a label ("machine learning", "ML", "AI" go to AI/ML; "data analyst", "data engineer" go to Data; and so on). Titles that match nothing or match two labels are vague, so they never enter training.
2. Hand labels for judging: you label 300 postings by reading the description, using a one-page labeling guide written first. 100 become the validation set and 200 the test set.
3. At least 60 of the 200 test postings have vague titles, so that slice can be scored on its own.
4. A week later, relabel 50 test postings without looking at your first answers. The share you agree with yourself shows how fuzzy the classes are, especially AI/ML vs Data.
5. Long descriptions take about 1.5 minutes each, so plan about 8 hours for labeling plus 1 hour for the relabel check. A small script that shows one posting and takes a key press keeps it fast.

**Leakage rules**
- The title is removed from the model input. Otherwise the model just relearns the keyword rules.
- Split by company. One company's postings share template text, so all of a company's postings go into train or test, never both.
- Duplicate postings found on several boards are merged before splitting.
- The test set is used once, at the very end. The agent only ever sees validation scores.

## Tech stack and repo layout

Everything runs on a laptop CPU; training one model should take minutes, not hours.

| Part | Tool |
|---|---|
| Language | Python 3.11 (TensorFlow does not always support the newest Python) |
| Data | pandas, SQLite, your InternshipWatch scrapers |
| Baselines and metrics | scikit-learn (TF-IDF, logistic regression, F1, confusion matrix, bootstrap resampling) |
| Pretrained baseline | Hugging Face sentence-transformers, a small model such as all-MiniLM-L6-v2, frozen |
| Model 1 | PyTorch: word vocabulary, embedding layer, 1D CNN with kernel sizes 3, 4 and 5, max pooling, dropout |
| Model 2 | TensorFlow / Keras: TextVectorization, Embedding, Conv1D, same settings |
| Agent | Anthropic Python SDK with tool use (Claude) |
| Charts | matplotlib |
| Tests and CI | pytest, GitHub Actions |

```
rolesort/
  data/              local only, in .gitignore (postings, labels)
  rolesort/
    export_postings.py
    weak_labels.py     clear title rules to labels
    label_tool.py      hand labeling, one key per posting
    split.py           company split, dedup
    baselines.py       keyword rules, TF-IDF + logistic regression
    embed_baseline.py  sentence embeddings + logistic regression
    torch_model.py
    keras_model.py
    evaluate.py        one harness: metrics, slices, bootstrap intervals
    fit_flag.py        PhD, US-only, C/C++ rules
    agent.py           experiment agent
    random_search.py   same budget, no agent
  experiments/       runs.jsonl, agent_log.jsonl
  reports/           confusion matrices, results table
  tests/
  README.md
```

## Schedule

About 53 hours: three weeks of 15 hours plus a half week of 8. Each week ends with something you can show, so you can stop after any week and still have a result.

### Week 1: data and labels (15 h)
Done when: postings are exported, split by company and 300 are hand-labeled.
- [ ] Create the repo, pytest, a GitHub Actions workflow and the .gitignore for data (1 h)
- [ ] Write `export_postings.py` and pull postings from all boards (3 h)
- [ ] Write the labeling guide and `weak_labels.py` (2 h)
- [ ] Hand-label 300 postings, with at least 60 vague titles in the test set (8 h)
- [ ] Dedup and split by company (1 h)

### Week 2: baselines and models (15 h)
Done when: all three baselines and both CNNs have validation scores with confidence intervals.
- [ ] Build `evaluate.py` with per-class scores, the vague-title slice and bootstrap intervals (2 h)
- [ ] Keyword and TF-IDF baselines (2 h)
- [ ] Sentence embedding baseline (2 h)
- [ ] Tokenizer, vocabulary and PyTorch Dataset / DataLoader (2 h)
- [ ] PyTorch CNN, training loop and early stopping (4 h)
- [ ] Same model in Keras (3 h)

### Week 3: comparison and agent (15 h)
Done when: the agent and random search have each run three times, and the best config is chosen on validation.
- [ ] Run 3 seeds per framework and write short PyTorch vs Keras notes: code length, speed, debugging (2 h)
- [ ] Tests for shapes, the tokenizer and one training step (2 h)
- [ ] Build the agent tools, including the error report, and the loop (5 h)
- [ ] Run agent and random search three times each with the same budget (3 h)
- [ ] Relabel 50 test postings and compute your agreement (1 h)
- [ ] Buffer for anything that ran long (2 h)

### Week 4, half: final test and shipping (8 h)
Done when: the README shows final test results and the model runs inside InternshipWatch.
- [ ] Run the chosen model on the test set, once (1 h)
- [ ] Error analysis on 20 or more wrong predictions (2 h)
- [ ] Hook the model into InternshipWatch for vague-title postings and count how many alerts it would have changed over the last two weeks of postings (2 h)
- [ ] README with results table, confusion matrix and what you learned (2 h)
- [ ] Write resume bullets from the real numbers (1 h)

## Evaluation plan

The main score is macro F1 on the vague-title slice of the test set, with the full test set reported beside it. Macro F1 treats the four classes equally, so a weak class cannot hide behind a strong one.

| Measure | Why |
|---|---|
| Macro F1 on vague titles (main score) | The case the model exists for |
| Macro F1 on the full test set | Overall quality, including easy postings |
| 95% bootstrap interval on every score | With about 50 postings per class, small gaps are noise. A model only "wins" when its interval does not overlap the other's |
| Precision, recall and F1 per class | Shows which class the model struggles with |
| Confusion matrix | Shows which classes get mixed up, such as Data vs AI/ML |
| Your relabel agreement | The ceiling: no model should be expected to agree with you more than you agree with yourself |
| Weak label agreement | How often title rules match your hand labels, which tells you how noisy training data is |
| Mean and spread over 3 seeds | Shows whether a gain is real or a lucky run |
| Fit flag precision and recall | How often the rules wrongly skip a good posting, or miss a bad one |

**Models compared**
1. Keyword rules on the description
2. TF-IDF + logistic regression
3. Frozen sentence embeddings + logistic regression
4. PyTorch CNN
5. Keras CNN
6. Best CNN found by the agent, and best found by random search

The embedding baseline may beat the CNN, since it starts from a model pretrained on huge amounts of text. If it does, report it and explain why. Knowing when a pretrained model beats one trained from scratch is exactly what interviewers probe.

**Error analysis**: read at least 20 wrong test predictions and sort them into causes, such as a wrong hand label, a mixed role, a very short description or a weak label that taught the wrong thing. Put the counts and three real examples in the README.

## Experiment agent

The agent is a loop you write in `agent.py`: Claude reads the run history and the latest error report, then picks the next config to train, until 12 configs are spent. It works like a person debugging a model, looking at which classes fail and changing things to fix them, not guessing numbers.

```mermaid
flowchart LR
  A["Agent (Claude)<br/>reads error report"] --> B["Config check<br/>ranges and budget"]
  B --> C["Train and score<br/>3 seeds, mean val F1"]
  C --> D["Log the run<br/>config, score, reason"]
  D -- "next round, up to 12 configs" --> A
  A -- finish --> E["Best config<br/>highest val F1"]
  E --> F["Test set run<br/>once, by you"]
```

The agent tunes on validation scores and never sees the test set.

Every config is checked before training, so the agent cannot ask for a model too big for a laptop or go over budget. Each config trains with 3 seeds and is scored by its mean validation macro F1, so one lucky run cannot fool the agent.

**Tools the agent can call**

| Tool | Input | Returns |
|---|---|---|
| `run_experiment` | framework, learning rate, embedding size, filters, dropout, epochs, max length, class weights | Mean and spread of validation macro F1 over 3 seeds, per-class F1, training time |
| `get_error_report` | a run ID | Confusion matrix and 5 short examples of wrong validation predictions |
| `get_history` | none | Every past run with its config, score and stated reason |
| `finish` | the chosen config and a short reason | Ends the loop |

**Rules**
- Each call must include a one-line reason, saved to `agent_log.jsonl`. A reason like "Data is confused with AI/ML, so raise the Data class weight" is what you show in interviews.
- Allowed ranges live in code, not in the prompt. Anything outside them is refused and costs a config.
- The agent never gets the test set or its scores.
- Random search gets the same 12 configs and the same ranges. Agent and random search each run three times, and the agent only counts as better if it wins clearly across all three.
- If the agent ties random search, say so. The logged reasoning is still the deliverable.

## Risks

| Risk | Fallback |
|---|---|
| InternshipWatch does not keep descriptions | Pull them fresh from the board REST APIs in week 1 |
| Too few vague-title postings | Sample them from more boards, or count titles like "Analyst Intern" as vague too |
| Too few Data or AI/ML postings | Add more company boards, or merge Data into Software and run three classes |
| Weak labels too noisy | Measure agreement with hand labels and drop the worst rules |
| Low relabel agreement | Tighten the labeling guide, relabel, and report the agreement honestly as the ceiling |
| TensorFlow will not install on your Python version | Use Python 3.11 in a virtual environment |
| The agent burns API credit | Hard cap of 12 configs and a small model; total cost should be cents |
| Time runs out | The agent and the InternshipWatch hookup come last on purpose. Weeks 1 and 2 alone already prove evaluation, PyTorch, TensorFlow, deep learning and embeddings |

## What you get at the end

- A public GitHub repo with a README, results table and confusion matrix, holding no scraped posting text
- A new project on your resume. Bullets get written from real numbers only, in this shape:
  - Trained text classifiers in PyTorch and Keras on [N] job postings, reaching [X] macro F1 on vague-title postings vs [Y] for a Hugging Face embedding baseline, with bootstrap intervals on a 200-posting hand-labeled test set.
  - Built an LLM experiment agent with tool calls that read error reports to tune the model, compared against random search over three repeated trials.
  - Shipped the model into InternshipWatch, changing [Z] alerts on vague-title postings over two weeks.
- A LinkedIn project entry, the same way InternshipWatch was added

## Interview questions this prepares you for

- Why not just read the title?
- Why macro F1 and not accuracy?
- Why split by company instead of randomly?
- What is weak supervision, and how did you check how noisy your labels were?
- How much did you agree with yourself when relabeling, and what does that mean for your scores?
- Was the gap between your best two models real? How do you know?
- Why did the pretrained embeddings beat (or lose to) your CNN?
- PyTorch vs TensorFlow: what was actually different when you built the same model twice?
- How did you stop the agent from overfitting to your test set?
- Did the agent beat random search? If not, why build it?

## Plan changes

- 2026-12-13: Open question answered. InternshipWatch's SQLite does **not** store descriptions (`jobs` table: source, company, job_id, title, location, url, first_seen, fingerprint), and its scrapers drop them. Fallback applies: `export_postings.py` pulls descriptions fresh from the board APIs.
- 2026-12-13: Decisions. Workday is left out of the export (descriptions need one browser visit per posting). The company split happens **before** hand-labeling, so labeled validation and test postings come only from companies held out of training. The fit flag (`fit_flag.py` and its precision and recall) goes in the week 3 buffer.
- 2026-12-13: First export: 3,328 postings from 17 companies, all with descriptions (see `reports/export_summary.json`). Three companies (Databricks, Stripe, MongoDB) are 60% of postings, which matters for the company split.
- 2026-12-13: **More boards.** InternshipWatch's 17 boards gave only 70 AI/ML and 30 Data weak-labeled titles, the plan's "Too few Data or AI/ML postings" risk. Fallback applied: `boards_extra.yaml` adds 32 Greenhouse and Ashby boards for RoleSort only (InternshipWatch's config is unchanged). Export is now 10,042 postings from 49 companies.
- 2026-12-13: **Weak-label decision (for Aniso to review):** titles saying "Data Scientist" get the weak label Data, unless the title also names AI/ML (then they are vague). Without this, Data had 79 training titles; with it, 168. Hand labels still follow the description (LABELING_GUIDE.md hard case 1).
- 2026-12-13: **Split frozen** (`python -m rolesort.split`, seed 13). 10,042 exported postings became 9,485 after merging same-company, same-description duplicates. Companies: 34 train, 5 validation (Airbnb, Asana, Nuro, Ramp, Samsara), 10 test (Anthropic, Chime, Clearco, Datadog, Duolingo, Instacart, Khan Academy, Modal, Okta, Roblox). Counts and SHA-256 hashes of each split's posting IDs are in `reports/split_summary.json`. Downstream code reads the snapshot in `data/frozen/postings.jsonl`, so re-exporting can't change the split.
- 2026-12-13: **Postings to hand-label chosen** (`labels/to_label.csv`, seed 13): 100 validation (40 vague titles + 15 per weak-label class) and 200 test (80 vague + 30 per class), shuffled together. Labeling itself is Aniso's.
- 2026-12-13: **Split redone before any labeling** (`split.py --force`, same seed 13), at Aniso's request, so validation has more clear Data titles. Validation minimum for Data raised from 10 to 30, and the test minimum for Data from 20 to 30 (it was below the 30 the test sample takes; a test now checks every minimum covers the sample). New companies: validation Airbnb, Duolingo, Fivetran, Lightspeed, MongoDB, Pinterest; test Coinbase, Figma, Float, Gusto, Harvey, Instacart, Khan Academy, Nuro, OpenAI, Robinhood, Wealthsimple; 32 train. Pools: validation 30 Data / 303 vague; test 33 Data / 586 vague. Cost: training has 225 AI/ML and 102 Data weak-labeled postings (was 254 and 118).
- 2026-12-13: **Hand-label sample redrawn.** Validation 100: 40 vague, 25 Data, 12 AI/ML, 12 Software, 11 Other by weak label. Test 200 unchanged in shape: 80 vague, 30 per class.
- 2026-12-13: **Labeling tool hides the title** (shows company, location and description), and `label --set validation` labels the 100 validation postings first. Test postings are labeled later. Guide updated with Aniso's Data Scientist rule.
- 2026-12-13: **Labeling approach changed (Aniso's decision).** Hand-labeling 300 long postings was too slow. New approach for the 300 validation and test postings: (1) label from the board's department field where it clearly fits one class, (2) label the rest with Claude through the Anthropic API, using LABELING_GUIDE.md as the instructions, saving the label, its source (department or llm) and a one-line reason, (3) Aniso hand-checks 40 of them (10 per class, mix of sources) in the label tool, seeing the suggested label only after choosing, and (4) we report how often Aniso agrees with each source. This replaces "Aniso hand-labels all 300". The test set is not used to tune the mapping or the prompt.
- 2026-12-13: Export now keeps each posting's `department` (full path for Greenhouse) and `team` (Ashby). 297 of the 300 sampled postings have one; 3 have since closed. Proposed department rules are in `rolesort/department_labels.py`, judged against title labels on train companies only (`reports/department_mapping_review.md`). Awaiting Aniso's review; nothing is labeled yet.
- 2026-12-13: **Week 3 relabel check dropped** (Aniso's decision). The 40 hand checks replace it as the label quality measure. The relabel mode was removed from the label tool.
- 2026-12-13: **Department mapping approved for Other only.** 122 of the 300 postings (36 validation, 86 test) are labeled Other from a clearly-Other department. Software, Data and AI/ML department rules are not used (49-84% agreement with title labels).
- 2026-12-13: **Claude labels the other 178** (`suggest_labels llm`, model `claude-opus-5-5`, effort medium, with the API's default refusal fallback), from company, location and description only (no title), with LABELING_GUIDE.md unchanged as instructions. Labels and sources go to `labels/suggested_labels.csv`; one-line reasons stay local in `data/labels/` because they can quote posting text.
- 2026-12-13: **Hand checks:** 40 postings, 8 Claude labels per class plus 8 department-Other labels, at least 10 with vague titles, chosen from validation first and from test only when validation runs short. In the label tool (`label --checks`) Aniso chooses first, then sees the suggestion. Agreement per source goes to `reports/label_agreement.md`.
