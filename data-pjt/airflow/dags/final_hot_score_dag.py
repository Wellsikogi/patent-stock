from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator


def build_data_pjt_root() -> Path:
    root = os.getenv("DATA_PJT_ROOT", "")
    if root:
        return Path(root)
    return Path(__file__).resolve().parents[2]


def build_python_bin() -> str:
    return os.getenv("BATCH_PYTHON_BIN", "python")


data_pjt_root = build_data_pjt_root()
python_bin = build_python_bin()
combine_script = data_pjt_root / "scripts" / "combine_hot_score.py"
upload_to_hdfs_script = data_pjt_root / "batch" / "upload_to_hdfs.py"
load_sector_hot_scores_script = data_pjt_root / "batch" / "load_sector_hot_scores_to_postgres.py"

default_args = {
    "owner": "data_team",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=3),
}

# 주식 분야 점수(daily_hot_stock_pipeline, 01:00) / 특허 집계(patent_daily_batch, 01:00)가
# 끝났을 시점을 기다려 02:00에 실행. 두 DAG에 대한 직접 의존성(ExternalTaskSensor)은 아니고
# 시간차로만 순서를 보장하는 임시 방편이므로, 둘 중 하나가 늦게 끝나면 실패할 수 있음.
with DAG(
    dag_id="final_hot_score_pipeline",
    default_args=default_args,
    description="주식 분야 모멘텀 + 특허 등록 건수를 합쳐 최종 hot score 산출",
    start_date=datetime(2026, 6, 20),
    schedule_interval="0 2 * * *",
    catchup=False,
) as dag:
    combine_hot_score = BashOperator(
        task_id="combine_hot_score",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {combine_script} --target-date '{{{{ ds }}}}'"
        ),
    )

    upload_to_hdfs = BashOperator(
        task_id="upload_to_hdfs",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {upload_to_hdfs_script} "
            f"--target-date '{{{{ ds_nodash }}}}' "
            f"--hdfs-source final_hot_sectors "
            f"--source-file {data_pjt_root}/data/processed/final_hot_sectors/"
            f"'{{{{ ds }}}}'/final_hot_sectors.json"
        ),
    )

    load_sector_hot_scores_to_postgres = BashOperator(
        task_id="load_sector_hot_scores_to_postgres",
        bash_command=(
            f"cd {data_pjt_root} && "
            f"{python_bin} {load_sector_hot_scores_script} --target-date '{{{{ ds }}}}'"
        ),
    )

    combine_hot_score >> upload_to_hdfs >> load_sector_hot_scores_to_postgres
