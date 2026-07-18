# CaseCaster — Predictive Case Valuation Platform

CaseCaster is a predictive analytics platform for personal injury law firms. It ingests case history from a firm's case management system and generates settlement range predictions, timeline estimates, and recovery multiples at intake — replacing gut-feel estimates with a consistent, data-driven framework for accept/decline decisions.

> Built and deployed for a production personal injury law firm client. This repo showcases the architecture and core prediction logic using sample data; client-identifying details, credentials, and proprietary datasets have been removed or replaced.

![CaseCaster demo](docs/screenshot-1.png)
*Replace with a real screenshot or GIF of the app in action.*

## What it does

- Pulls case history (case type, injury severity, liability posture, resolution data) from the firm's case management system into a cloud data warehouse
- Runs statistical models that forecast settlement ranges, timelines, and recovery multiples based on historical outcomes
- Surfaces predictions through an interactive dashboard so intake attorneys can quickly evaluate incoming cases
- Falls back gracefully when data is sparse, using a tiered confidence model (see below)

## Architecture

```
Case Mgmt System (e.g. FileVine) → Cloud Storage (S3) → Snowflake
                                                            │
                                        Stored Procedures (weekly refresh)
                                                            │
                                              Prediction Engine
                                                            │
                                                  Streamlit Dashboard
```

- **Data warehouse:** Snowflake — raw case tables synced weekly from the source system
- **Transformation:** Stored procedures rebuild a clean, denormalized "fact" table and a pre-aggregated prediction table on a schedule
- **Prediction engine:** A tiered fallback model (see below) that returns the most specific prediction the data supports, and backs off to broader case categories when a specific combination doesn't have enough historical volume
- **Frontend:** Streamlit, deployed to query the prediction table directly
- **Cost control:** Warehouse auto-suspend and a monthly credit cap, since this runs on a small dataset and doesn't need to stay warm

## The prediction engine

Predictions are generated using a four-tier fallback structure, from most to least specific:

1. **Specific combination** — exact match on case type, severity, and liability posture
2. **Type + severity + liability** — broader match dropping one dimension
3. **Type + severity** — broader still
4. **Case type only** — the most general fallback, used when historical volume is too thin for anything narrower

Each prediction carries a confidence score based on how many historical cases support that tier and how consistent their outcomes were. This means the app never returns a "no data" result — it always gives the best-supported estimate available, and is transparent about how specific that estimate is.

## Tech stack

| Layer | Tool |
|---|---|
| Data warehouse | Snowflake |
| ETL / transformation | SQL stored procedures |
| Data source integration | REST API → S3 → Snowflake ingestion |
| Prediction logic | SQL-based tiered statistical model |
| Frontend | Streamlit |
| Visualization | Streamlit charts / Tableau (reporting) |

## Repo structure

```
/sql/                          Schema + stored procedures (sanitized)
  schema.sql                     FACT_CASES / CASE_PREDICTIONS table definitions
  procedures.sql                 REBUILD_FACT_CASES() / REBUILD_CASE_PREDICTIONS()
/app/
  casecaster_app.py              Streamlit dashboard
/data/
  fact_cases.csv                 Synthetic case-level data (generated)
  case_predictions.csv           Synthetic tiered predictions (generated)
/docs/                          Architecture diagram, screenshots
.streamlit/secrets.toml.example  Template for optional live-Snowflake mode
generate_synthetic_data.py      Synthetic dataset generator
requirements.txt
README.md
```

## Quickstart (runs locally, no Snowflake account needed)

```bash
git clone <this-repo>
cd casecaster
pip install -r requirements.txt

# Generate a fresh synthetic dataset into /data
python generate_synthetic_data.py

# Launch the dashboard
streamlit run app/casecaster_app.py
```

That's it — the app reads directly from the generated CSVs, so there's nothing else to configure. Pick a case type, severity, liability stance, and plaintiff type, and it returns a predicted settlement range using the same four-tier fallback logic described above.

## Running against real Snowflake (optional)

The `/sql` scripts are written for Snowflake and reflect the production schema and refresh logic. To run the full pipeline for real:

1. Create the tables and procedures: `sql/schema.sql`, then `sql/procedures.sql`
2. Load `/data` (or your own case data) into a raw source table and call `REBUILD_FACT_CASES()`, then `REBUILD_CASE_PREDICTIONS()`
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, fill in your account details (never commit this file — it's already in `.gitignore`)
4. Swap the CSV loaders in `casecaster_app.py` for a Snowflake connector query using `st.secrets["snowflake"]`

## Sample data

The dataset in `/data` is synthetically generated to match the schema and rough statistical shape of the production data, using `generate_synthetic_data.py`. No real client or case data is included in this repository.

## Status

Actively used in production by a beta law firm client; this repo reflects the v1 architecture and is being extended toward multi-firm support.
