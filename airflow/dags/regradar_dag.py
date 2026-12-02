"""
RegRadar daily pipeline
Daily Fetch -> State & Reference Sync -> Bronze Load (+ validate) -> dbt Build & Test -> Enrichment

- Runs every day at 06:00, two retries per task, five minutes apart.
- validate_federal_register checks the downloaded files before they are loaded.
- validate_bronze stops the whole run if any bronze table is empty.
- dbt build runs every model AND every test; a failing test stops the run before bad data spreads.
- notify_failure writes an alert line when a task has failed for good (after its retries).
"""
import os
from datetime import datetime, timedelta, timezone

from airflow.sdk import DAG, TaskGroup
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.providers.standard.operators.python import PythonOperator

PROJECT = "/opt/airflow"                      # the repo folders are mounted here by docker-compose.yaml
DBT_TARGET = os.getenv("DBT_TARGET", "dev")   # dev = DBT_DARSHAN_* schemas; set DBT_TARGET=prod when ready

# Sources that change often (new rules, bills, versions every day)
DAILY_SOURCES = [
    "01_fetch_federal_register.py",
    "02_fetch_ecfr.py",
    "03_fetch_regulations_gov.py",
    "04_fetch_congress.py",
    "07_fetch_ma_bills.py",
]

# Sources that change rarely (reference and location data)
REFERENCE_SOURCES = [
    "05_load_naics.py",
    "06_extract_ma_regulations.py",
    "08_fetch_colleges.py",
    "09_fetch_census_acs.py",
    "10_fetch_business_patterns.py",
    "11_fetch_mbta_stations.py",
    "12_fetch_analyze_boston.py",
]

BRONZE_TABLES = [
    "RAW_FEDERAL_REGISTER", "RAW_REGULATIONS_GOV", "RAW_ECFR_VERSIONS", "RAW_ECFR", "RAW_CONGRESS",
    "RAW_MA_BILLS", "RAW_MA_REGULATIONS", "RAW_NAICS", "RAW_BOSTON_NEIGHBORHOODS", "RAW_CENSUS_ACS",
    "RAW_COLLEGES", "RAW_MBTA_STATIONS", "RAW_BUSINESS_PATTERNS", "RAW_BOSTON_FOOD_LICENSES",
]


def run_script(name):
    return f"cd {PROJECT} && python ingestion/{name}"


def task_name(script):
    return script.removesuffix(".py")


def validate_bronze():
    """Fail the run if any bronze table is empty, so nothing downstream is built from bad data."""
    import snowflake.connector
    con = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"], database=os.environ["SNOWFLAKE_DATABASE"],
    )
    try:
        empty = []
        for table in BRONZE_TABLES:
            count = con.cursor().execute(f"SELECT COUNT(*) FROM BRONZE.{table}").fetchone()[0]
            print(f"BRONZE.{table}: {count} rows")
            if count == 0:
                empty.append(table)
        if empty:
            raise ValueError(f"Empty bronze tables, stopping the run: {empty}")
    finally:
        con.close()


def notify_failure(context):
    """Called once a task has failed for good. Writes to the task log and to data/pipeline_alerts.log."""
    ti = context["task_instance"]
    line = (f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC  ALERT  "
            f"{ti.dag_id}.{ti.task_id} failed (try {ti.try_number})\n")
    print(line)
    with open(f"{PROJECT}/data/pipeline_alerts.log", "a") as fh:
        fh.write(line)


default_args = {
    "owner": "darshan",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": notify_failure,
}

with DAG(
    dag_id="regradar_daily",
    description="RegRadar: fetch -> bronze -> dbt (silver, gold, tests) -> enrichment",
    start_date=datetime(2026, 11, 1),
    schedule="0 6 * * *",          # every day at 06:00
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["regradar"],
) as dag:

    with TaskGroup("daily_fetch") as daily_fetch:
        for script in DAILY_SOURCES:
            BashOperator(task_id=task_name(script), bash_command=run_script(script))
        if not DAILY_SOURCES:
            EmptyOperator(task_id="no_scripts_listed_yet")

    with TaskGroup("state_reference_sync") as reference_sync:
        for script in REFERENCE_SOURCES:
            BashOperator(task_id=task_name(script), bash_command=run_script(script))
        if not REFERENCE_SOURCES:
            EmptyOperator(task_id="no_scripts_listed_yet")

    with TaskGroup("bronze_load") as bronze_load:
        validate_files = BashOperator(task_id="validate_federal_register",
                                      bash_command=run_script("20_validate_federal_register.py"))
        load = BashOperator(task_id="load_bronze", bash_command=run_script("30_load_bronze.py"))
        check = PythonOperator(task_id="validate_bronze", python_callable=validate_bronze)
        validate_files >> load >> check

    with TaskGroup("dbt_build_test") as dbt_build_test:
        BashOperator(
            task_id="dbt_build",
            bash_command=f"cd {PROJECT}/dbt && dbt build --target {DBT_TARGET} --profiles-dir .",
        )

    with TaskGroup("enrichment") as enrichment:
        comments = BashOperator(task_id="fetch_comments", bash_command=run_script("13_regs_comments.py"),
                                execution_timeout=timedelta(hours=12))
        bill_text = BashOperator(task_id="fetch_bill_text", bash_command=run_script("14_congress_bill_text.py"),
                                 execution_timeout=timedelta(hours=12))
        bill_diffs = BashOperator(task_id="bill_diffs", bash_command=run_script("15_bill_diffs.py"))
        bill_text >> bill_diffs

    daily_fetch >> reference_sync >> bronze_load >> dbt_build_test >> enrichment