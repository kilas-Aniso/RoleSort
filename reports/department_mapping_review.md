# Department mapping review (proposal)

Rules are in `rolesort/department_labels.py`. Nothing is labeled until Aniso approves them.

## Coverage on the 300 postings to label

| Set | n | AI/ML | Software | Data | Other | Unclear | No department |
|---|---|---|---|---|---|---|---|
| Validation | 100 | 0 | 3 | 8 | 36 | 52 | 1 |
| Test | 200 | 4 | 4 | 14 | 86 | 90 | 2 |

## Check against title labels (train companies only)

For train postings whose title has a weak label: how often the department label agrees.
Validation and test postings are not used to judge the rules.

| Department label | Train postings | With title label | Agree with title |
|---|---|---|---|
| AI/ML | 116 | 53 | 26 (49%); title says Software 19, Other 7, Data 1 |
| Software | 407 | 350 | 293 (84%); title says AI/ML 48, Other 6, Data 3 |
| Data | 69 | 47 | 31 (66%); title says Software 13, Other 2, AI/ML 1 |
| Other | 3066 | 2339 | 2218 (95%); title says Software 76, Data 23, AI/ML 22 |

## Departments mapped to AI/ML (top 25 by postings)

- 75 · AI Research & Engineering
- 17 · Engineering > Machine Learning
- 16 · AI Research & Systems
- 10 · Engineering and Product > ML & Search
- 6 · Machine Learning
- 3 · AI + Machine Learning Engineering
- 2 · Tech > Data & AI (Planning Org) > ML (Planning Group) > 8212 ML Foundations
- 2 · AI & Emerging Products > Voyage AI Research
- 1 · Engineering and Product > ML Foundations
- (9 distinct departments in total)

## Departments mapped to Software (top 25 by postings)

- 145 · Engineering > Software Engineering
- 57 · R&D > SW Eng - Applications
- 34 · Software Engineering > CSI (7LV)
- 34 · Affirm > Engineering > Infrastructure Platform Eng
- 32 · Software Engineering - Infrastructure
- 24 · Engineering > Engineering - Backend
- 23 · Software Engineering > Simulation (7XW)
- 23 · R&D > SW Eng - Infrastructure
- 20 · Software Engineering > Driver Intelligence (7LT)
- 17 · R&D > SW Eng - Core Identity
- 16 · Software Engineering > Driver Refinement + Validation (7LU)
- 11 · Technology > Site Reliability Engineering
- 9 · Engineering > Backend
- 8 · Software Engineering > AI Foundations (7SJ)
- 8 · Engineering > Engineering - Frontend
- 6 · Engineering > Back-end Engineering
- 3 · Tech > Developer Productivity (Planning Org) > Developer Productivity (Planning Group) > 8126 Developer Infrastructure
- 3 · Engineering > Engineering - Mobile
- 2 · Software Engineering > O-MOps-Corp (7GC)
- 2 · Mobile
- 2 · Engineering > Mobile
- 2 · Engineering > Frontend
- 1 · Technical Program Management > SRE & Program Mgmt
- 1 · Software Engineering > Labeling (SQA)
- 1 · Engineering > Software Engineering - Industry
- (26 distinct departments in total)

## Departments mapped to Data (top 25 by postings)

- 31 · Data Science
- 9 · Data Science & Analytics > Data Science
- 8 · Tech > Data & AI (Planning Org) > Data Science (Planning Group) > 7112 Data Science
- 7 · 1. Technical > Data Science
- 6 · Tech > Security (Planning Org) > Security Infrastructure (Planning Group) > 8611 Security Analytics
- 6 · Affirm > Risk & Analytics > Point of Sale Analytics
- 4 · Tech > Data Engineering
- 4 · Non-Tech > Data Analytics
- 4 · Engineering > Data Engineering
- 3 · Product > Data > Data Analytics
- 2 · Product > Monetization & Analytics
- 2 · Internal Operations Division > Analytics Department
- 2 · Global Client Services > Analytics & Insights
- 2 · Engineering and Product Division > Business Intelligence Department
- 2 · ENG Data Science
- 2 · Data & Analytics > Data Analytics & Insights
- 2 · Affirm > Risk & Analytics > Consumer Analytics
- 1 · Engineering > Data Science + Analytics
- 1 · Engineering > Data Science
- 1 · Data Quality (Contract) > Code Annotation - Data Science
- 1 · Data & Engineering > Data Science
- (21 distinct departments in total)

## Departments mapped to Other (top 25 by postings)

- 438 · Sales
- 160 · Sales > Enterprise Sales
- 116 · Marketing
- 116 · Finance
- 92 · People
- 90 · Go To Market > Technical Success
- 86 · Legal
- 58 · Go to Market > Go-to-Market
- 57 · Design
- 51 · Customer Experience
- 49 · Sales > Sales Development
- 48 · Go To Market > Sales
- 44 · Product > Product Management
- 40 · GTM > Global Sales & Business Ops (Planning Org) > GEO Sales (EMEA) (Planning Group) > 1185 Account Executives (EMEA)
- 35 · Go-To-Market Division > Sales Department
- 35 · Business & Operations (minus People) > GPS Offices/Labs/Mfg (69Z)
- 34 · Sales > Customer Success
- 33 · Sales > Solutions Consultant
- 29 · Product Management
- 28 · Marketing & Communications
- 27 · Marketing & Brand
- 27 · Customer Success
- 25 · Sales > Field AE
- 25 · GTM > Global Sales & Business Ops (Planning Org) > GEO Sales (APAC) (Planning Group) > 1195 Account Executives (APAC)
- 25 · 2. Business > Sales & Partnerships > Geos
- (704 distinct departments in total)

## Most common unclear departments (go to the LLM)

- 262 · Engineering
- 118 · Security
- 98 · Field Engineering > Field Engineering - Other
- 91 · Applied AI
- 83 · Engineering - Pipeline
- 75 · Professional Services > Professional Services Operations
- 73 · Applied AI > Applied AI Engineering
- 71 · Product
- 58 · Engineering & Design - Product
- 50 · 1. Technical > Engineering & Technology > Engineering
- 49 · Sales > Sales Engineering
- 48 · Engineering and Product Division > Engineering Department
- 45 · Pipeline (N/A)
- 40 · Forward Deployed Engineering
- 39 · Safeguards (Trust & Safety)
- 35 · Technical Program Management
- 33 · Scaling > Hardware
- 32 · Scaling > Compute
- 32 · R&D > Engineering
- 31 · Technical Solutions > Enterprise Sales Engineering
- 31 · Affirm > Engineering > Checkout
- 29 · Engineering and Product > Ads Product & Engineering
- 27 · Field Engineering > Field Engineering - FE Direct Regulated
- 26 · Field Engineering > Delivery Solutions Architects
- 26 · Engineering Department
- 25 · Compute
- 25 · Affirm > Engineering > Financial Platforms - Engineering
- 24 · Field Engineering > Field Engineering - FE Direct Enterprise
- 24 · Applied AI > Applied AI Infrastructure
- 23 · Executive Engineering - Pipeline
- 23 · Engineering > Support
- 23 · Engineering > Platform Engineering
- 23 · Engineering > Platform
- 22 · Affirm > Engineering > Consumer Engineering
- 21 · R&D/Technology Group > Software > Nuro Driver Group > Autonomy
- 21 · Engineering > Product Engineering
- 21 · 2. Business > Operations & Support > Business Operations
- 20 · Safety & Support > Safety Operations (Non-Tech)
- 20 · IT
- 20 · Engineering > Dev Eng
