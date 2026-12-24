# Soi Tin Tuyển Dụng: Vietnam's data and AI job market, 2022–2026

[Tiếng Việt](README.md)

For students and newcomers aiming at data and AI jobs: which skill to learn next, which role to target, and which market figures can be trusted. Data: 606,878 job postings, 554,663 after removing reposts.

**Web app:** not online yet; run it locally with the two commands under [Run it locally](#run-it-locally). <!-- LIVE_URL -->

## Three findings

1. **Data/AI postings grew 3.8 times? Within a single source it is only 1.7 times.** Per 10,000 postings, 2022 to 2025: all sources pooled went from 6.3 to 23.6 (n = 103,948 and 145,278 postings). Source A alone went from 6.3 to 10.9 (n = 83,841 and 141,908). The rise within source A is 4.6 (95% confidence interval: 0.8–8.9), with a lower bound close to 0. [Details (Vietnamese)](reports/source_shift.md)
2. **Not enough evidence that any skill goes with higher pay.** In a raw comparison, 30 of 40 skills show a clear salary gap (28 higher, 2 lower). Comparing like with like (role, experience, location, year, source, length of the skill list) leaves 2. Accounting for testing 40 skills at once leaves 0. Sample: 420 Data/AI postings from 285 companies, 2025–2026. This is not evidence that skills are unrelated to pay. [Details (Vietnamese)](reports/results/c5_notes.md)
3. **Advertised pay rose 8.0%, purchasing power barely moved.** The median went from 10.95 to 11.83 million VND a month (2022 to 2025). After inflation the change is −2.3% (interval −6.8% to +1.1%); another measure gives +0.8%. Scope: all industries, source A, n = 83,606 and 138,564 postings. [Details (Vietnamese)](reports/results/notes_market.md)

<img src="docs/images/lo-trinh.png" width="560" alt="The My roadmap page (in Vietnamese): with Excel and SQL, aiming at Data Analyst. It suggests Power BI, Tableau, then Python; matched postings go from 16 to 100 out of 244.">

## How well the postings are read

Scored **once** on a held-out test set, after rules and thresholds were fixed.

| Task (sample size) | Metric | Result | 95% interval | Threshold | Passed |
|---|---|---:|---|---:|---|
| Skills (100 postings) | Precision | 0.991 | 0.981–0.998 | ≥ 0.90 | Yes |
| Skills (100 postings) | Recall | 0.966 | 0.950–0.980 | ≥ 0.80 | Yes |
| Data/AI role (150 titles) | Precision | 0.962 | 0.893–0.987 | ≥ 0.90 | Yes |
| Data/AI role (150 titles) | Recall | 0.915 | 0.834–0.958 | ≥ 0.85 | Yes |
| Salary (100 strings) | Exact match | 0.970 | 0.915–0.990 | ≥ 0.98 | **No** |
| Province (100 addresses) | Exact match | 0.960 | 0.902–0.984 | ≥ 0.95 | Yes |

Read these together with two facts:

- **Weighted role recall is only 0.634**, below the threshold. 7 of the 8 role errors are on items where the reviewer changed the draft label. The [evaluation report (Vietnamese)](reports/evaluation.md) explains why this figure is uncertain.
- Labels were proposed by a language model and only partly confirmed by a person. See [how the labels were made](#how-the-evaluation-labels-were-made).

## The web app

Six pages: My roadmap, Salary estimate, Market overview, Data/AI roles, Skills, Can these numbers be trusted. The interface is in Vietnamese. Choices are kept in the URL, so a view can be shared.

<img src="docs/images/xu-huong.png" width="560" alt="The trust page (in Vietnamese): pooling all sources, Data/AI postings per 10,000 go from 6.3 to 23.6 (3.8 times); within source A from 6.3 to 10.9 (1.7 times).">

<img src="docs/images/luong-thuc.png" width="560" alt="The market overview page (in Vietnamese): the median advertised salary goes from 11.0 to 11.8 million VND a month over 2022–2025, and to 10.7 after inflation.">

## Architecture

```mermaid
flowchart LR
    T[Job postings<br/>Hugging Face] --> RAW[data/raw]
    V[VietJobs<br/>benchmark] --> RAW
    W[World Bank<br/>inflation] --> RAW
    RAW --> STG[dbt staging<br/>source groups, reposts]
    STG --> ENR[Python<br/>salary, province, experience,<br/>role, skills]
    ENR --> MART[dbt marts<br/>star schema]
    MART --> ANA[Analyses<br/>reports/results]
    MART --> ML[Salary model]
    ANA --> PUB[data/published]
    ML --> PUB
    PUB --> APP[Streamlit app]
    RAW --> BENCH[VietJobs benchmark]
```

| Part | Tools |
|---|---|
| Warehouse and transformations | DuckDB, dbt (tests and lineage) |
| Reading Vietnamese postings | Python, YAML dictionaries and regex; no language model is called at run time |
| Statistics and modelling | Company-level bootstrap, statsmodels, scikit-learn |
| Web | Streamlit, Plotly |
| CI | GitHub Actions: ruff, pytest (coverage of at least 85%), dbt build on made-up data |

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Python 3.12. The app reads the aggregates already in `data/published/`, so nothing is downloaded apart from the libraries:

```bash
uv sync
uv run streamlit run app/Home.py --server.port 8502 --server.address localhost
```

Open <http://localhost:8502>.

Rebuild from the source data (download, transform, check the control numbers, train, export):

```bash
uv run vnjobs all
```

- Downloads about 380 MB into `data/raw/`; the DuckDB warehouse is about 150 MB.
- DuckDB is limited to 2 GB of RAM. One run on a busy machine took about 21 minutes.
- It rewrites some files in `reports/results/` and `data/published/`; check `git status` afterwards.
- It does not rerun the analyses. Each one is a script in `analysis/`, for example `uv run python -m analysis.a_source_shift`.

Checks (the tests use made-up data; the dbt command needs `vnjobs all` to have run):

```bash
uv run ruff check .
uv run pytest
uv run dbt build --project-dir dbt --profiles-dir dbt
```

## How the evaluation labels were made

Draft labels for all four tasks were proposed by **a language model** reading each item, without using the extractors' output. What a person reviewed:

| Test set | What the reviewer did | Final labels differing from the draft |
|---|---|---:|
| Roles, 150 titles | The project owner chose while the draft was hidden, then saw it. The first choice differed from the draft on 36 items | 7 |
| Skills, 100 postings | The project owner confirmed all 100, with the draft **shown up front**; the median time between two saves was 1 second | 0 |
| Salary, 100 strings | Not reviewed item by item | not applicable |
| Province, 100 addresses | Not reviewed item by item | not applicable |

So the skill figures mostly measure **agreement with model-proposed labels**, and may lean towards them. Salary and province also measure agreement with the model's labels. The development set was not reviewed by a person. There is no agreement measure between two annotators. [Labelling guide (Vietnamese)](docs/LABELING_GUIDE.md)

## Salary model

Returns a salary **range** from role, experience, province and skills.

- On 1,691 held-out tech postings: mean absolute error (MAE) 6.02 million VND a month, against 6.88 for a simple baseline. A 12.4% reduction (interval 8.6–16.3%).
- The "80%" range covers 80.5% (interval 78.0–83.0%).
- The condition set in advance for showing it on the web (at least 10% reduction, coverage of 75–85%) is **met, but close to the line**. Retraining with separately written code on 5 other splits gave reductions of 8.9–13.2%, so some splits would fail.
- For Data/AI postings alone (n = 134), **there is not enough evidence** that it beats the baseline (reduction from −1.2% to 28.7%).

The [model card (Vietnamese)](docs/MODEL_CARD.md) lists errors by group and where the model should not be used.

A side check on VietJobs: with the same model, a random train/test split gives an MAE of 3.46 million, while keeping similar postings on the same side gives 4.15. A random split makes the model look better. [Details (Vietnamese)](reports/vietjobs_benchmark.md)

## Limitations

- Job postings are not all jobs, and they say nothing about the chance of being hired. Salaries are the advertised ones.
- The data comes from an aggregated dataset that does not say which site a posting came from. The "source groups" A, B and C are **inferred** from how salaries are written.
- Most postings fall in one group: A holds 541,677 of the 606,878 raw postings; C holds 845 of the 1,013 Data/AI postings of 2025–2026. Do not compare 2026 with earlier years.
- Of those 1,013 Data/AI postings, only 503 have a comparable salary.
- The extractors make mistakes (table above). The number of Data/AI postings may be an undercount.
- The roadmap is a simulation on job postings, **not a probability of being hired**. For Data Engineer and Data Scientist, its first three skills do no better than "learn the most mentioned skills". The rule for picking a skill was set after seeing results. [Details (Vietnamese)](reports/results/roadmap_notes.md)
- Every relationship here is an association, not a cause.

## Data sources and licences

| Source | Licence | Used for |
|---|---|---|
| [tinixai/vietnamese-job-descriptions](https://huggingface.co/datasets/tinixai/vietnamese-job-descriptions) | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) | Main data |
| [dinhieufam/VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs) | None stated on the dataset page; the [project repository](https://github.com/VinNLP/VietJobs) says MIT | Local benchmark only; only evaluation metrics are published |
| [World Bank, FP.CPI.TOTL.ZG](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG) (original data from the IMF) | [CC BY 4.0](https://datacatalog.worldbank.org/public-licenses) | Real salaries |
| [thanglequoc/vietnamese-provinces-database](https://github.com/thanglequoc/vietnamese-provinces-database) | MIT | District table |

- Source code: [MIT](LICENSE). This licence does not cover the data.
- The data in `data/published/` is **for non-commercial use only** and must be attributed. [Terms (Vietnamese)](data/published/LICENSE.md)
- The repository holds no posting text, company names or phone numbers.

## Further reading (Vietnamese)

- [What to do to land a first Data Analyst job](reports/fresher_data_2026.md)
- [Did data and AI hiring really grow?](reports/source_shift.md)
- [Recount of the published figures](reports/number_audit.md): what matches, what differs and what was not checked
- [System design](docs/SYSTEM_DESIGN.md)
