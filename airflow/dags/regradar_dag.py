from datetime import datetime
from airflow.sdk import DAG, TaskGroup
from airflow.providers.standard.operators.empty import EmptyOperator

with DAG(
    dag_id="regradar_daily",
    start_date=datetime(2026, 11, 1),
    schedule=None,
    catchup=False,
    tags=["regradar"],
) as dag:
    stages = []
    for name in ["daily_fetch", "state_reference_sync", "bronze_load",
                 "dbt_build_test", "enrichment"]:
        with TaskGroup(name) as group:
            EmptyOperator(task_id="placeholder")
        stages.append(group)

    for first, second in zip(stages, stages[1:]):
        first >> second