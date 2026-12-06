from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.utils.dates import days_ago


DEFAULT_ARGS = {
    "owner": "data-pjt",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=10),
}


def build_data_pjt_root() -> Path:
    root = os.getenv("DATA_PJT_ROOT", "")
    if root:
        return Path(root)
    return Path(__file__).resolve().parents[2]


def build_python_bin() -> str:
    return os.getenv("BATCH_PYTHON_BIN", "python")


data_pjt_root = build_data_pjt_root()
python_bin = build_python_bin()
fetch_script = data_pjt_root / "batch" / "fetch_dart_companies.py"

with DAG(
    dag_id="dart_companies_monthly",
    default_args=DEFAULT_ARGS,
    description="DART API에서 상장기업 목록을 수집해 companies 테이블을 갱신한다 (월 1회)",
    schedule_interval="0 2 1 * *",
    start_date=days_ago(1),
    catchup=False,
    max_active_runs=1,
    tags=["dart", "companies", "monthly"],
) as dag:
    fetch_dart_companies = BashOperator(
        task_id="fetch_dart_companies",
        bash_command=f"cd {data_pjt_root} && {python_bin} {fetch_script}",
    )
