# Company car TCO

[Versione italiana](README.md)

What does a company car really cost, for the company and for its driver? This project builds the answer **on public data only**, with a modern ELT pipeline: Python, DuckDB, dbt, Airflow.

## Status

| Component | Status |
|---|---|
| Fuel prices (Italian Ministry of Enterprises, MIMIT) | Source to mart, on real data |
| Company car benefit taxation | 2026 rules in seeds with cited sources, 18 verified cases |
| EEA vehicles | Code ready, tested on a synthetic sample. **No real data**: the source is offline ([ADR-004](docs/decisions/ADR-004-eea-offline.md)) |
| Full TCO calculation | To do |

## Architecture

```mermaid
flowchart LR
    M[MIMIT<br/>prices and stations] --> P[Python<br/>tco-ingest]
    E[EEA<br/>vehicles] -.offline.-> P
    P --> L0[L0 raw<br/>Parquet, local or S3]
    L0 --> L1[L1 staging<br/>types, SCD2]
    L1 --> L2[L2 intermediate<br/>quality checks]
    L2 --> SC[Quarantine SC_]
    S[RF_ seeds<br/>tax rules, provinces] --> L2
    L2 --> L3[L3 marts]
    L3 -. "v1.5" .-> AI[AI bot]
    A[Airflow] --> P
    A --> L1
```

Table and column names are in Italian by design: see [standard_naming.md](standard_naming.md).

## Run it

You need [uv](https://docs.astral.sh/uv/).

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

`l3.MT_TCO_SCENARIO` shows the yearly cost for the company and for the employee: net pay lost, plus private fuel when they pay for it. The ACI cost per km can be typed in, or looked up by writing the ACI model code in `EK_ACI_MODELLO` (ACI open data, CC BY 4.0).

The [Italian README](README.md) also covers history backfill, S3 and environment variables.

`./scripts/airflow.sh` starts Airflow locally with four DAGs: the daily extraction (retried when the source is late), the quarterly archive, the manual EEA load, and the build. The build starts when raw data changes and runs one task per layer, each with its own tests.

`./scripts/vista.sh` opens a copy of the results in the DuckDB web UI.

## Data quality

- 8,663,908 real prices loaded; 0.7% are quarantined with a reason.
- Cost scenarios: an independent Python script recomputes 16 invented cases (224 values) and matches to the cent in CI.
- Every build checks that input rows equal valid rows plus quarantined rows, and fails when a day exceeds 2% rejects.
- Regional averages match the ones published by the Ministry within 0.4 euro cents for petrol and diesel, and 1.4 for natural gas (74 values compared).

## Known limits

- Price history has a gap from October to 21 December 2026: the fourth quarter archive is not published yet.
- MotherDuck is untested. Airflow has been run on Linux and on an Intel Mac with local data, with S3 on Linux only; it only runs while the computer is on.
- Provinces follow the codes used by the Ministry, which predate the 2026 reform in Sardinia: regional results are correct, provincial ones there do not match current borders.
- Cost scenarios cover full-year leased or rented cars, tax year 2026 and taxable income above €15,000; local surcharges, IRAP and family allowances are excluded. Not tax advice.
- Out of scope by choice: residual values, lease price estimates, purchase rankings.

Decisions are in [docs/decisions](docs/decisions), sources and licences in [docs/sources.md](docs/sources.md) (Italian).
