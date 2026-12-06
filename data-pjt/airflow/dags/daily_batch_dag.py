from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from datetime import datetime, timedelta
from dotenv import load_dotenv  # ⬅️ .env 로드를 위한 패키지 임포트 추가
import json
import os
import time
import requests

# KIS 업종코드 마스터(idxcode.mst, KRX 표준 업종분류) 중 실제 업종 대분류만 정적으로 추출.
# (volume-rank API의 FID_INPUT_ISCD에 "0000"(전체) 대신 이 코드를 넣으면
#  해당 업종 내부의 거래대금 순위를 받을 수 있음 - 크기/지수 그룹 코드는 제외)
KIS_SECTOR_CODES = [
    # --- 코스피(KOSPI) 업종 대분류 ---
    ("0005", "음식료·담배", "KOSPI"),
    ("0006", "섬유·의류", "KOSPI"),
    ("0007", "종이·목재", "KOSPI"),
    ("0008", "화학", "KOSPI"),
    ("0009", "제약", "KOSPI"),
    ("0010", "비금속", "KOSPI"),
    ("0011", "금속", "KOSPI"),
    ("0012", "기계·장비", "KOSPI"),
    ("0013", "전기·전자", "KOSPI"),
    ("0014", "의료·정밀기기", "KOSPI"),
    ("0015", "운송장비·부품", "KOSPI"),
    ("0016", "유통", "KOSPI"),
    ("0017", "전기·가스", "KOSPI"),
    ("0018", "건설", "KOSPI"),
    ("0019", "운송·창고", "KOSPI"),
    ("0020", "통신", "KOSPI"),
    ("0021", "금융", "KOSPI"),
    ("0024", "증권", "KOSPI"),
    ("0025", "보험", "KOSPI"),
    ("0026", "일반서비스", "KOSPI"),
    ("0027", "제조", "KOSPI"),
    ("0028", "부동산", "KOSPI"),
    ("0029", "IT 서비스", "KOSPI"),
    ("0030", "오락·문화", "KOSPI"),
    # --- 코스닥(KOSDAQ) 업종 대분류 ---
    ("1006", "일반서비스", "KOSDAQ"),
    ("1009", "제조", "KOSDAQ"),
    ("1010", "건설", "KOSDAQ"),
    ("1011", "유통", "KOSDAQ"),
    ("1013", "운송·창고", "KOSDAQ"),
    ("1014", "금융", "KOSDAQ"),
    ("1015", "오락·문화", "KOSDAQ"),
    ("1019", "음식료·담배", "KOSDAQ"),
    ("1020", "섬유·의류", "KOSDAQ"),
    ("1021", "종이·목재", "KOSDAQ"),
    ("1022", "출판·매체복제", "KOSDAQ"),
    ("1023", "화학", "KOSDAQ"),
    ("1024", "제약", "KOSDAQ"),
    ("1025", "비금속", "KOSDAQ"),
    ("1026", "금속", "KOSDAQ"),
    ("1027", "기계·장비", "KOSDAQ"),
    ("1028", "전기·전자", "KOSDAQ"),
    ("1029", "의료·정밀기기", "KOSDAQ"),
    ("1030", "운송장비·부품", "KOSDAQ"),
    ("1031", "기타제조", "KOSDAQ"),
    ("1032", "통신", "KOSDAQ"),
    ("1033", "IT 서비스", "KOSDAQ"),
]

# 업종별로 상위 몇 개 종목까지 모멘텀 산출에 사용할지.
# 원래 10이었던 이유는 모멘텀 노이즈 억제였지만, 특허 출원인-종목 매칭 후보군이
# 너무 좁아서(상장사인데도 그날 업종 10위 밖이면 매칭 불가) 30으로 늘림(2026-06-24).
TOP_N_PER_SECTOR = 30

# --- Airflow 도커 내부에서 로컬 프로젝트 루트의 .env 파일을 절대 경로로 명시적 로드 ---
# 프로젝트 루트가 컨테이너 내부의 /opt/data-pjt 로 연결되어 있으므로 해당 경로를 지정합니다.
env_path = os.path.join('/opt/data-pjt', '.env')
if os.path.exists(env_path):
    load_dotenv(dotenv_path=env_path)
    print(f"✅ 프로젝트 루트의 .env 파일 절대경로 로드 성공: {env_path}")
else:
    print(f"🚨 .env 파일을 찾을 수 없습니다. 경로 확인 필요: {env_path}")

# --- [내부 함수] .env에서 키를 가져와 KIS API 토큰 발급 ---
def get_kis_access_token():
    # Airflow 도커 컨테이너가 로드한 환경 변수에서 키를 읽어옵니다.
    app_key = os.getenv("KIS_APP_KEY")
    app_secret = os.getenv("KIS_APP_SECRET")
    
    if not app_key or not app_secret:
        raise ValueError("🚨 Airflow 환경 변수(.env)에서 KIS_APP_KEY 또는 KIS_APP_SECRET을 찾을 수 없습니다!")

    url = "https://openapi.koreainvestment.com:9443/oauth2/tokenP"
    headers = {"content-type": "application/json"}
    body = {
        "grant_type": "client_credentials",
        "appkey": app_key,
        "appsecret": app_secret
    }
    
    res = requests.post(url, headers=headers, data=json.dumps(body))
    res_data = res.json()
    
    if "access_token" not in res_data:
        raise RuntimeError(f"🚨 토큰 발급 실패: {res_data.get('error_description', '알 수 없는 오류')}")
        
    return res_data.get("access_token")

# --- [Task 1] 업종별 거래대금 상위 종목 API 수집 ---
# 거래대금 전체 랭킹(FID_INPUT_ISCD="0000")은 상위 30개로 고정되어 있고
# 대형 업종(반도체 등)에 쏠려 다른 업종이 통째로 누락됨.
# -> 업종코드를 넣어 "업종 내부" 거래대금 랭킹을 업종별로 모두 수집해서
#    어떤 업종이 지금 핫한지 비교 가능하게 만든다.
def fetch_kis_stock_data(**kwargs):
    target_date = kwargs['ds']
    raw_dir = f'/opt/data-pjt/data/raw/stock/{target_date}'
    os.makedirs(raw_dir, exist_ok=True)

    # 1. 환경 변수를 이용해 보안 토큰 및 인증키 획득
    token = get_kis_access_token()
    app_key = os.getenv("KIS_APP_KEY")
    app_secret = os.getenv("KIS_APP_SECRET")

    # 2. 거래량순위 엔드포인트 세팅 (FID_BLNG_CLS_CODE=3 으로 거래대금순 정렬)
    base_url = os.getenv("KIS_URL")
    url = f"{base_url}/uapi/domestic-stock/v1/quotations/volume-rank"
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {token}",
        "appkey": app_key,
        "appsecret": app_secret,
        "tr_id": "FHPST01710000",  # 거래량순위 조회를 위한 고유 Transaction ID
        "custtype": "P"            # 개인 고객 조건
    }

    real_stock_data = []

    for sector_code, sector_name, market in KIS_SECTOR_CODES:
        params = {
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_COND_SCR_DIV_CODE": "20171",
            "FID_INPUT_ISCD": sector_code,  # "0000"(전체) 대신 업종코드를 넣어 업종 내부 랭킹 조회
            "FID_DIV_CLS_CODE": "0",
            "FID_BLNG_CLS_CODE": "3",   # 3: 거래금액(거래대금)순 정렬
            "FID_TRGT_CLS_CODE": "111111111",
            "FID_TRGT_EXLS_CLS_CODE": "0000000000",
            "FID_INPUT_PRICE_1": "",
            "FID_INPUT_PRICE_2": "",
            "FID_VOL_CNT": "",
            "FID_INPUT_DATE_1": ""
        }

        print(f"📡 [{market} {sector_name}({sector_code})] 업종 내 거래대금 상위 조회 중... (기준일: {target_date})")
        response = requests.get(url, headers=headers, params=params)

        if response.status_code != 200:
            print(f"⚠️ [{market} {sector_name}] API 비정상 응답(상태코드 {response.status_code}) -> 이 업종은 건너뜀")
            print(response.text)
            time.sleep(0.3)
            continue

        data = response.json()

        if "output" in data and data["output"]:
            for item in data["output"][:TOP_N_PER_SECTOR]:
                real_stock_data.append({
                    "stock_code": item.get("mksc_shrn_iscd"),     # 종목코드
                    "stock_name": item.get("hts_kor_isnm"),       # 종목명
                    "trade_value": item.get("acml_tr_pbmn"),      # 누적 거래대금 (모멘텀 점수용)
                    "sector_code": sector_code,                   # KIS/KRX 업종코드
                    "sector_name": sector_name,                   # 업종명
                    "market": market                              # KOSPI/KOSDAQ
                })
        else:
            print(f"⚠️ [{market} {sector_name}] output 데이터가 비어있습니다. 응답: {data}")

        time.sleep(0.3)  # KIS Open API 초당 호출 제한 대비

    # 3. 공유 저장소(data/raw)에 원본 데이터 유실 없이 보관
    file_path = f'{raw_dir}/trade_ranking.json'
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(real_stock_data, f, ensure_ascii=False, indent=4)

    print(f"✅ 업종 {len(KIS_SECTOR_CODES)}개 / 종목 {len(real_stock_data)}개 수집 완료 -> {file_path} 저장 완료")

# --- Airflow DAG 환경 구성 정의 ---
default_args = {
    'owner': 'data_team',
    'depends_on_past': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=3),
}

with DAG('daily_hot_stock_pipeline',
         default_args=default_args,
         start_date=datetime(2026, 6, 20),
         schedule_interval='0 1 * * *', # 장 마감 완전 마감 후 새벽 1시 자동 배치
         catchup=False) as dag:

    t1 = PythonOperator(task_id='fetch_kis_stock_data', python_callable=fetch_kis_stock_data)

    t2 = BashOperator(
        task_id='run_spark_job',
        bash_command=(
            "spark-submit --master spark://spark-master:7077 "
            "--conf spark.hadoop.fs.permissions.umask-mode=000 "
            "/opt/data-pjt/scripts/spark_job.py {{ ds }}"
        ),
    )

    upload_stock_raw_to_hdfs = BashOperator(
        task_id='upload_stock_raw_to_hdfs',
        bash_command=(
            "cd /opt/data-pjt && "
            "python batch/upload_to_hdfs.py --target-date '{{ ds_nodash }}' "
            "--hdfs-source stock_raw "
            "--source-file /opt/data-pjt/data/raw/stock/{{ ds }}/trade_ranking.json"
        ),
    )

    upload_top_sectors_to_hdfs = BashOperator(
        task_id='upload_top_sectors_to_hdfs',
        bash_command=(
            "cd /opt/data-pjt && "
            "python batch/upload_to_hdfs.py --target-date '{{ ds_nodash }}' "
            "--hdfs-source stock_top_sectors "
            "--source-file /opt/data-pjt/data/processed/top_sectors/{{ ds }}"
        ),
    )

    load_sector_top_stocks_to_postgres = BashOperator(
        task_id='load_sector_top_stocks_to_postgres',
        bash_command=(
            "cd /opt/data-pjt && "
            "python batch/load_sector_top_stocks_to_postgres.py --target-date '{{ ds }}'"
        ),
    )

    t1 >> t2 >> upload_stock_raw_to_hdfs >> upload_top_sectors_to_hdfs >> load_sector_top_stocks_to_postgres