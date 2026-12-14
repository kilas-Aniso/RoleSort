# Labeling guide

**Draft written by Claude for Aniso to edit before labeling starts.** The hard-case rules below are decisions only you can make. Change any you disagree with *before* you label, then keep them fixed. Changing rules halfway makes the first labels inconsistent with the rest.

## The question you answer

> **What does the person in this job spend most of their working time doing?**

Read the responsibilities and requirements sections. The labeling tool hides the title, so you judge from the same text the model sees. Pick the one class that covers the most of the day-to-day work. If the work is truly split, pick the class of the work the role is *judged* on, which is usually what "What you'll do" lists first.

## The four classes

| Key | Class | The main work is… | Examples |
|---|---|---|---|
| `1` | **AI/ML** | Building, training, evaluating or deploying models: ML, LLMs, recommendation and ranking systems, ML platforms and pipelines, ML research | ML Engineer, Applied Scientist, Research Scientist (ML), ML Platform Engineer |
| `2` | **Software** | Writing production software: backend, frontend, mobile, infrastructure, security, reliability, developer tools | Backend Engineer, iOS Engineer, SRE, Security Engineer |
| `3` | **Data** | Working with data for insight or delivery: analytics, metrics, experiments, dashboards, BI, data pipelines, warehouses | Data Analyst, Analytics Engineer, Data Engineer, Product Analyst |
| `4` | **Other** | Everything else, including technical-adjacent work that is not mainly building software, data or models | Sales, recruiting, legal, finance, marketing, design, product management, support, hardware |

Other keys: `s` skip (not English, description missing or unreadable), `b` go back one, `q` save and quit.

## Hard cases

1. **AI/ML vs Data.** Data Scientist roles count as Data unless the posting is mainly about building ML models, then AI/ML. Ask whether the output is a *model in production* or an *insight/dataset*. "Build and deploy fraud models" is AI/ML. "Run A/B tests, define metrics, build dashboards" is Data, even when the title says Data Scientist or the posting mentions Python and statistics. Using ML occasionally for analysis is still Data.
2. **AI/ML vs Software.** A software engineer on an "AI team" who builds the product, the APIs or the UI around a model is **Software**. Label AI/ML only when the person trains, evaluates or tunes models, or builds ML-specific infrastructure (training pipelines, feature stores, model serving).
3. **Data vs Software.** Data pipelines, warehouses, ETL and analytics engineering are **Data**. General backend services that happen to store data (databases as a product feature) are **Software**. Engineers building a database *product* (for example, a query engine) are **Software**.
4. **Customer-facing technical roles** (Solutions Architect, Sales Engineer, Forward Deployed Engineer, Technical Account Manager, Support Engineer). If the main work is selling, advising, onboarding or supporting customers, label **Other**. If they mainly write production code or build systems for customers (many Forward Deployed Engineer roles), label by what they build: Software, Data or AI/ML.
5. **Product managers, designers, program managers** are **Other**, even on AI or data teams. They don't mainly build the software, data or models.
6. **Engineering managers** are labeled by the team's work: the manager of an ML team is AI/ML, and of a backend team is Software.
7. **Research.** ML or AI research is **AI/ML**. User research and market research are **Other**.
8. **Hardware, robotics hardware, mechanical and electrical** engineering is **Other**. It is technical, but it is none of the three software classes, and it never appears in the alerts RoleSort is meant to sort.
9. **Seniority doesn't matter.** An intern and a principal doing the same kind of work get the same label.
10. **Ignore the company.** Many descriptions start with "About <company>". Skip that part and the benefits section; read the role section.

## Examples

| Title (vague) | What the description says the job does | Label |
|---|---|---|
| Member of Technical Staff | Trains and evaluates large language models | AI/ML |
| Member of Technical Staff | Builds the inference API and its autoscaling | Software |
| Data Scientist | Defines product metrics, runs experiments, builds dashboards | Data |
| Data Scientist | Builds and ships fraud detection models | AI/ML |
| Solutions Architect | Runs technical pre-sales demos, advises customers on architecture | Other |
| Forward Deployed Engineer | Writes production integrations and pipelines inside customer systems | Software or Data, by what is built |
| Summer Student, Technology | Builds internal web tools | Software |

## Ground rules

- Label each posting on its own. Don't look at weak labels, model predictions or your earlier answers.
- When unsure between two classes after reading the role section, pick the one rule 1 to 8 points to, and move on. Don't spend more than about 2 minutes per posting.
- Your relabel round in week 3 uses this same guide. Don't change it after labeling starts. If you must, write the change and the date at the bottom.

## Changes

- 2026-12-13 (before labeling started): Aniso's rules added. Read the responsibilities and requirements sections. Data Scientist roles count as Data unless the posting is mainly about building ML models, then AI/ML. The labeling tool hides titles.
