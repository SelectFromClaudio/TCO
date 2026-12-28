# Company car TCO

[Versione italiana](README.md)

What does a company car really cost, for the company and for its driver? This project builds the answer **on public data only**, with a modern ELT pipeline: Python, DuckDB, dbt, Airflow.

**[Open the web page](https://selectfromclaudio.github.io/TCO/)**: today's prices, a cost calculator and ready-made queries, nothing to install.

[![Fuel prices by region on the web page](docs/immagini/pagina.png)](https://selectfromclaudio.github.io/TCO/)

## Status

| Component | Status |
|---|---|
| Fuel prices (Italian Ministry of Enterprises, MIMIT) | Source to mart, on real data |
| Company car benefit taxation | 2026 rules in seeds with cited sources, 18 verified cases |
| Car consumption and CO₂ | 2,319 versions from the MIMIT CO₂ guide, 2025 edition. Used while the EEA source is offline ([ADR-012](docs/decisions/ADR-012-guida-co2-come-riserva.md)) |
| EEA vehicles | Code ready, tested on a synthetic sample. **No real data** ([ADR-004](docs/decisions/ADR-004-eea-offline.md)) |
| Web page | Prices, calculator and queries in the browser, in Italian and English, updated daily ([ADR-013](docs/decisions/ADR-013-pagina-web-pubblica.md)) |
| Daily job on AWS | Scheduled Lambda function, data on S3, released from GitHub without stored keys ([ADR-014](docs/decisions/ADR-014-job-giornaliero-su-lambda.md)) |
| Chat about the data | Active on the page; 86% correct answers in tests ([ADR-015](docs/decisions/ADR-015-chat-della-pagina.md)) |
| TCO by scenario | Yearly cost for company and employee, tax year 2026, leased or rented cars |

## Architecture

```mermaid
flowchart LR
    M[MIMIT<br/>prices and stations] --> P[Python<br/>tco-ingest]
    E[EEA<br/>vehicles] -.offline.-> P
    P --> L0[L0 raw<br/>Parquet, local or S3]
    L0 --> L1[L1 staging<br/>types, SCD2]
    L1 --> L2[L2 intermediate<br/>quality checks]
    L2 --> SC[Quarantine SC_]
    S[RF_ seeds<br/>tax rules, ACI costs, cars] --> L2
    L2 --> L3[L3 marts]
    L3 --> W[Web page<br/>GitHub Pages]
    L3 --> AI[Chat<br/>free questions]
```

Table and column names are in Italian by design: see [standard_naming.md](standard_naming.md).

## What runs where

The same code runs in two independent places: in the cloud, for the public page, and on the computer of anyone who installs it.

```mermaid
flowchart TB
    M[MIMIT<br/>prices and stations]
    subgraph AWS[AWS: collection and computation]
        SC[Scheduler<br/>daily at 10:15] --> LA[Lambda<br/>tco-ingest and dbt]
        LA --> RAW[(S3 raw/<br/>original files)]
        LA --> RIS[(S3 pagina/<br/>results)]
        RIS --> CH[Chat<br/>API, Lambda and AI model]
    end
    subgraph GH[GitHub: code, tests and publication]
        R[Repository] -->|on every PR| CI[CI<br/>tests]
        R -->|on every merge| J[Pagina job<br/>daily from 9:37 UTC]
        J --> GP[GitHub Pages]
    end
    subgraph PC[Your computer: personal use]
        AF[Airflow or commands<br/>tco-ingest and dbt] --> DB[(Local<br/>DuckDB)]
        CSV[Your scenarios] --> AF
        DB --> U[Queries, TCO and page<br/>on your computer]
    end
    M --> LA
    M --> AF
    J -->|updates and starts| LA
    RIS -->|ready data| J
    R -->|git clone| AF
    GP --> B[Visitor's browser]
    B -.->|free question| CH
```

| Where | What it does | When |
|---|---|---|
| **AWS** | Downloads prices from MIMIT, keeps the original files on S3, runs dbt with its tests, stores the results | Daily at 10:15 Italian time, or when GitHub asks |
| **GitHub** | Holds and tests the code (CI). Updates Lambda, checks that no day disappears, tests the page in a browser and publishes it | CI on every PR and merge; publication daily and on every merge |
| **Visitor's browser** | Runs the calculator and the queries with DuckDB. Values typed in the calculator never leave the browser | On use |
| **Your computer** | The whole pipeline with your own scenarios, no AWS or GitHub account needed | Whenever you like, or daily with Airflow |

If AWS is unavailable, the Pagina job can compute everything on GitHub: start it by hand with `origine: github`.

### What you can do on your computer

| What | Command | Also needed |
|---|---|---|
| Download today's prices or a whole quarter | `uv run tco-ingest …` | |
| Build the database and run the data tests | `./scripts/build.sh` | |
| Compute your own scenarios, with real pay and lease figures | `uv run tco-ingest scenari …` | |
| Explore every table, writing your own SQL | `./scripts/vista.sh` | |
| Open the page with your data, never your scenarios | `./scripts/pagina.sh` | |
| Automate the collection | `./scripts/airflow.sh` | Computer switched on |
| Keep raw data on S3 | `./scripts/con_aws.sh …` | An AWS account |

- Data stays in the git-ignored `data/` folder. Unless `TCO_DATI` points to S3 nothing reaches AWS, and nothing ever reaches the public page.
- The local database and the public page are not synchronised: they may hold different days.
- Scenarios are saved and computed in bulk only on your computer. The page has a calculator, which saves nothing.

## Run it

Linux or macOS; Windows needs WSL2. You need git and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/SelectFromClaudio/TCO.git
```

```bash
cd TCO
```

```bash
uv sync
uv run tco-ingest mimit-daily
./scripts/build.sh
```

The database is a plain DuckDB file with table and column comments; see the [query guide](docs/guida-query.md) (Italian). Tax rules and other reference tables are versioned seeds, updated by hand: see [how](docs/aggiornamento-rf.md) (Italian).

To compute your own scenarios, copy [esempi/scenari.csv](esempi/scenari.csv) (**invented** values) into the git-ignored `data/` folder, edit it, then:

```bash
uv run tco-ingest scenari --file data/scenari.csv
./scripts/build.sh
```

`l3.MT_TCO_SCENARIO` shows the yearly cost for the company and for the employee: net pay lost, plus private fuel when they pay for it. The ACI cost per km can be typed in, or looked up by writing the ACI model code in `EK_ACI_MODELLO` (ACI open data, CC BY 4.0). In the same way, a vehicle code in `CD_VEICOLO` fills in fuel, consumption and CO₂ (MIMIT CO₂ guide, CC BY 3.0).

The [Italian README](README.md) also covers history backfill, S3 and environment variables.

`./scripts/airflow.sh` starts Airflow locally with four DAGs: the daily extraction (retried when the source is late), the quarterly archive, the manual EEA load, and the build. The build starts when raw data changes and runs one task per layer, each with its own tests.

**Turn the chat off.** On GitHub: *Actions* → *Chat* → *Run workflow* → `spegni` (off); `accendi` turns it on again. The page stays online. An email warns when more than 100 requests arrive in 5 minutes.

## Data quality

- 8,663,908 real prices loaded; 0.7% are quarantined with a reason.
- Cost scenarios: an independent Python script recomputes 21 invented cases (294 values) and matches to the cent in CI.
- CO₂ guide: 2,347 cars read from the PDF, 28 quarantined because of errors in the source or unsupported fuels.
- Every build checks that input rows equal valid rows plus quarantined rows, and fails when a day exceeds 2% rejects.
- Regional averages match the ones published by the Ministry within 0.4 euro cents for petrol and diesel, and 1.4 for natural gas (74 values compared).

## Known limits

- Web page: the calculator and the queries download about 10 MB and need a recent browser. Tested with Chromium, not yet with Safari and Firefox.
- Fuel consumption is the declared one, usually lower than on the road. Real-world data will be added when the EEA download is back online ([ADR-016](docs/decisions/ADR-016-consumi-reali.md)).
- Price history has a gap from October to 21 December 2026: the fourth quarter archive is not published yet.
- MotherDuck is untested. Airflow has been run on Linux and on an Intel Mac with local data, with S3 on Linux only; it only runs while the computer is on.
- Lambda: a full recomputation with a quarter uses almost all the available memory (3 GB). If it were not enough, `origine: github` remains.
- Provinces follow the codes used by the Ministry, which predate the 2026 reform in Sardinia: regional results are correct, provincial ones there do not match current borders.
- Consumption and CO₂ are type-approval values, usually lower than real ones.
- Cost scenarios cover full-year leased or rented cars, tax year 2026 and taxable income above €15,000; local surcharges, IRAP and family allowances are excluded. Not tax advice.
- Out of scope by choice: residual values, lease price estimates, purchase rankings.

Decisions are in [docs/decisions](docs/decisions), sources and licences in [docs/sources.md](docs/sources.md) (Italian).
