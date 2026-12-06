import sys
import os
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, round, sum as spark_sum, expr

def run_spark_job(target_date):
    # Spark 세션 시작
    spark = SparkSession.builder.appName("HotSectorAnalysis").getOrCreate()

    # 1. 스크립트 파일 위치를 기준으로 프로젝트 루트 동적 계산
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)

    # 주식 데이터 경로만 설정
    stock_path = "file://" + os.path.join(project_root, "data", "raw", "stock", target_date, "trade_ranking.json")

    # JSON 파일 로드 (Airflow가 업종별로 수집해 둔 종목 리스트)
    df_stock = spark.read.option("multiline", "true").json(stock_path)

    # 데이터 타입 캐스팅 (문자열일 경우를 대비해 숫자로 변환)
    df_stock = df_stock.withColumn("trade_value", col("trade_value").cast("long"))

    # 2. 분야별로 묶어서 모멘텀 점수 산출 (KOSPI/KOSDAQ 구분 없이 같은 분야명이면 합산)
    # - sector_trade_value: 분야 내 상위 종목들의 거래대금 합산 (분야 전체 모멘텀)
    # - top_stock_name: 해당 분야에서 거래대금이 가장 큰 대표 종목 (리포트용)
    df_sector = df_stock.groupBy("sector_name").agg(
        spark_sum("trade_value").alias("sector_trade_value"),
        expr("max_by(stock_name, trade_value)").alias("top_stock_name"),
        expr("max(trade_value)").alias("top_stock_trade_value")
    )

    df_scored = df_sector.withColumn(
        "hot_score", round((col("sector_trade_value") / 1000000000000), 2)
    )

    # 분야 단위라 데이터 양이 적으므로(최대 분야 개수) 따로 limit은 두지 않음
    df_final = df_scored.select(
        "sector_name",
        "sector_trade_value", "top_stock_name", "top_stock_trade_value", "hot_score"
    ).orderBy(col("hot_score").desc())

    # --- [결과물 A] 업종별 가공 데이터 동적 경로 저장 ---
    processed_dir = os.path.join(project_root, "data", "processed", "top_sectors", target_date)
    df_final.write.mode("overwrite").format("json").save(processed_dir)
    print(f"✅ 업종별 가공 데이터 저장 완료: {processed_dir}")

    # --- [결과물 B] 파일 보관용 '데일리 리포트' 동적 경로 저장 ---
    top_1_row = df_final.first()

    if top_1_row:
        report_content = f"""
        [ {target_date} 일일 핫 분야 리포트 ]
        - 오늘의 주도 분야: {top_1_row['sector_name']} (점수: {top_1_row['hot_score']}점)
        - 분야 합산 거래대금: {top_1_row['sector_trade_value']:,} 원
        - 분야 대표 종목: {top_1_row['top_stock_name']} (거래대금: {top_1_row['top_stock_trade_value']:,} 원)

        * 본 리포트는 분야 내 상위 종목들의 거래대금 합산만을 기준으로 단독 산출되었습니다.
        """
    else:
        report_content = f"[ {target_date} 일일 핫 분야 리포트 ]\n- 당일 수집된 분야 데이터가 없습니다."

    report_dir = os.path.join(project_root, "data", "report", target_date)
    os.makedirs(report_dir, exist_ok=True)
    with open(os.path.join(report_dir, "daily_summary.txt"), "w", encoding="utf-8") as f:
        f.write(report_content)

    print(f"✅ 로컬 보관용 리포트 텍스트 생성 완료: {report_dir}")

    spark.stop()

if __name__ == "__main__":
    target_date = sys.argv[1] if len(sys.argv) > 1 else "2026-06-21"
    run_spark_job(target_date)
