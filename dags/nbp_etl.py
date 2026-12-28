"""NBP ETL: zastępuje crona - bronze (main.py), potem dbt build (silver, gold)."""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

# venv z obrazu (Dockerfile) + kod zamontowany z ../nbp_etl
PY = "$NBP_VENV/bin/python"
DBT = "$NBP_VENV/bin/dbt"

with DAG(
    dag_id="nbp_etl",
    description="Kursy walut NBP -> Oracle (bronze -> dbt silver/gold)",
    # tabela A publikowana w dni robocze ok. 12:15
    schedule="0 13 * * 1-5",
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Warsaw"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["nbp", "oracle", "dbt"],
) as dag:
    load_bronze = BashOperator(
        task_id="load_bronze",
        bash_command=f"cd $NBP_ETL_HOME && {PY} main.py --days 7",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd $NBP_ETL_HOME/dbt_nbp && {DBT} build",
    )

    load_bronze >> dbt_build
