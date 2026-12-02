<!-- Paste this into the main README.md under a "Data pipeline" heading.
     Lines marked TODO get filled in once Snowflake is back. -->

## Data pipeline

RegRadar pulls 13 public sources into Snowflake every day and shapes them into a star schema the
app and the agents query.

### Layers

| Layer | Schema | What it holds | Built by |
|---|---|---|---|
| Raw files | `data/` (not in Git) | API responses as JSON/CSV | `ingestion/01–15_*.py` |
| Bronze | `BRONZE` | 14 raw tables: `PAYLOAD` (VARIANT) + `SOURCE_FILE` + `LOADED_AT` | `ingestion/30_load_bronze.py` |
| Silver | `SILVER` | 20 typed, deduplicated tables; ID crosswalk; every location mapped to a Boston neighborhood | dbt (`dbt/models/silver`) |
| Gold | `GOLD` | Kimball star: 6 facts, 10 dimensions, 4 bridges | dbt (`dbt/models/gold`) |
| AI | `AI` | Embeddings, rule summaries, comment themes, bill diffs | AI jobs + `15_bill_diffs.py` |
| App | `APP` | User profiles, saved rules, chat log | The app |

### Orchestration: Apache Airflow

The `regradar_daily` DAG (`airflow/dags/regradar_dag.py`) runs every day at 06:00:

1. **Daily fetch**: sources that change every day (rules, bills, comments).
2. **State & reference sync**: slow-changing reference and location data.
3. **Bronze load**: `30_load_bronze.py`, then `validate_bronze`, which **stops the run** if any bronze table is empty.
4. **dbt build & test**: builds silver and gold and runs all 22 data-quality tests; a failing test stops the run.
5. **Enrichment**: Regulations.gov comments, Congress bill text versions, bill diffs.

Every task retries twice, five minutes apart. A task that still fails writes an alert to the task log and to
`data/pipeline_alerts.log`.

### Transformation: dbt

Each silver and gold table is one SQL file. dbt works out the build order from `source()` and `ref()`
(bronze → silver → dimensions → bridges → facts).

The 22 checks from `sql/06_data_quality_checks.sql` run on every build:

| Kind | Count | Where |
|---|---|---|
| Primary keys unique | 4 | `models/gold/schema.yml` |
| Foreign keys point to real rows | 7 | `models/gold/schema.yml` |
| Reconciliation (no rows lost between layers) | 8 | `tests/` |
| SCD Type 2 history valid | 2 | `tests/` |
| Bronze structure | 1 | `tests/` |

The six informational findings (malformed RINs, match rates, and so on) are in `analyses/source_findings.sql`.

### Governance

- Roles: `REGRADAR_DEV`, `LOADER`, `TRANSFORMER`, `APP`, `ANALYST`. TODO: confirm names on the new account.
- Masking policy hides business addresses from the APP and ANALYST roles. TODO: add policy name and screenshot.
- Two demo logins (owner view, analyst view) show the same screen with different data.
- Time Travel and Fail-safe stay on: dbt tables are created as permanent, not transient.

### Setup: run the pipeline on your laptop

**You need:** Docker Desktop (Windows: WSL 2 enabled), Python 3.11+, Git, and a free api.data.gov key.

1. Clone the repo and create a Python environment:
   ```
   git clone <repo-url>
   cd regradar
   python -m venv .venv
   .venv\Scripts\activate          # Mac: source .venv/bin/activate
   pip install -r requirements.txt dbt-snowflake
   ```
2. Copy `.env.example` to `.env` and fill in your Snowflake login and API keys. Never commit `.env`.
3. Start Airflow:
   ```
   cd airflow
   docker compose up airflow-init     # first time only, wait for "exited with code 0"
   docker compose up -d
   ```
   Open http://localhost:8080 (login `airflow` / `airflow`), switch on `regradar_daily`, and press Trigger.
4. Run dbt by hand (optional):
   ```
   cd dbt
   dbt build --profiles-dir .            # dev: builds into DBT_<you>_SILVER / _GOLD
   dbt build --target prod --profiles-dir .   # real SILVER / GOLD; only once dev passes
   ```
5. Stop Airflow with `docker compose down`. Do not add `-v`; it deletes the run history.

### Troubleshooting

| Problem | Fix |
|---|---|
| Airflow page does not open | Wait 2–3 minutes; check Docker Desktop → Containers that all are running |
| Containers keep restarting | Give Docker more memory (Windows: `memory=6GB` in `%UserProfile%\.wslconfig`) |
| `running scripts is disabled` on Windows | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| dbt cannot log in | Check `.env`; if Snowflake asks for MFA, switch the user to key-pair authentication |
