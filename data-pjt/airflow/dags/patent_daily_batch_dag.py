from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator
import pendulum


DEFAULT_ARGS = {
    "owner": "data-pjt",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


def build_data_pjt_root() -> Path:
    """환경변수 또는 현재 파일 위치를 기준으로 data-pjt 루트 경로를 결정한다."""
    root = os.getenv("DATA_PJT_ROOT", "")
    if root:
        return Path(root)
    return Path(__file__).resolve().parents[2]


def build_python_bin() -> str:
    """배치 작업에서 사용할 Python 실행 파일 경로를 반환한다."""
    return os.getenv("BATCH_PYTHON_BIN", "python")


def build_spark_submit_bin() -> str:
    """Spark 작업에서 사용할 spark-submit 실행 파일 경로를 반환한다."""
    return os.getenv("SPARK_SUBMIT_BIN", "spark-submit")


data_pjt_root = build_data_pjt_root()
python_bin = build_python_bin()
spark_submit_bin = build_spark_submit_bin()

fetch_script = data_pjt_root / "batch" / "fetch_patent_kipris.py"
aggregate_script = data_pjt_root / "spark" / "jobs" / "patent_daily_aggregate.py"
archive_script = data_pjt_root / "batch" / "archive_raw_files.py"
upload_to_hdfs_script = data_pjt_root / "batch" / "upload_to_hdfs.py"
index_es_script = data_pjt_root / "batch" / "index_patents_to_es.py"
load_patents_script = data_pjt_root / "batch" / "load_patents_to_postgres.py"


with DAG(
    dag_id="patent_daily_batch",
    default_args=DEFAULT_ARGS,
    description="Daily patent pipeline: fetch -> spark aggregate(JSON) -> archive",
    schedule_interval="0 1 * * *",
    start_date=pendulum.datetime(2026, 6, 20, tz="Asia/Seoul"),
    catchup=False,
    max_active_runs=1,
    tags=["patent", "daily", "spark"],
) as dag:
    fetch_patent = BashOperator(
        task_id="fetch_patent",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {fetch_script} --target-date '{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}'"
        ),
    )

    spark_aggregate = BashOperator(
        task_id="spark_aggregate",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{spark_submit_bin} {aggregate_script} --target-date '{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}'"
        ),
    )

    archive_raw = BashOperator(
        task_id="archive_raw",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {archive_script} --target-date '{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}'"
        ),
    )

    upload_to_hdfs = BashOperator(
        task_id="upload_to_hdfs",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {upload_to_hdfs_script} "
            f"--target-date '{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}' "
            f"--hdfs-source patent "
            f"--source-file {data_pjt_root}/long_term_archive/"
            f"patent_'{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}'.json"
        ),
    )


    index_to_es = BashOperator(
        task_id="index_to_es",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {index_es_script} "
            f"--target-date '{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}'"
        ),
    )

    load_patents_to_postgres = BashOperator(
        task_id="load_patents_to_postgres",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {load_patents_script} "
            f"--target-date '{{{{ data_interval_start.in_timezone(\"Asia/Seoul\").strftime(\"%Y%m%d\") }}}}'"
        ),
    )


    fetch_patent >> spark_aggregate >> archive_raw >> [upload_to_hdfs, index_to_es] >> load_patents_to_postgres

