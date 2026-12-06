# 외부 코드와 자료 출처

이 저장소에는 외부 소스코드를 복사해 넣은 파일이 없습니다. 아래 라이브러리, 이미지, API는 설치하거나 호출해서 쓰며, 각각의 라이선스와 이용 조건을 따릅니다.

## 외부 API와 데이터

| 이름 | 사용 위치 | 비고 |
| --- | --- | --- |
| 한국투자증권 Open API (`openapi.koreainvestment.com`) | `data-pjt/collector/`, `data-pjt/batch/kis_auth.py`, `fetch_patent_price_history.py`, `daily_batch_dag.py` | 실시간 체결가, 일별 시세. 앱 키는 `.env`에서 읽음 |
| DART Open API (`opendart.fss.or.kr`) | `data-pjt/batch/fetch_dart_companies.py` | 상장사 목록. 키는 `.env`에서 읽음 |
| KIPRIS Open API | `data-pjt/batch/fetch_patent_kipris.py` | 특허 데이터. 주소와 키 모두 `.env`에서 읽음 |
| OpenAI 호환 LLM API | `backend-pjt/chatbot/views.py` | 주소와 키는 `.env`에서 읽음 |

수집한 원본 데이터는 저장소에 넣지 않았습니다.

## 라이브러리

버전은 아래 파일을 따릅니다.

- Python 백엔드: `backend-pjt/requirements.txt` (Django, Django REST framework, SimpleJWT, psycopg2, confluent-kafka, kafka-python, openai, elasticsearch, websockets 등)
- Python 데이터: `data-pjt/requirements/*.txt`, `data-pjt/requirements.txt` (PySpark, Airflow Spark provider, apache-flink, hdfs, xmltodict, pydantic 등)
- 프론트엔드: `frontend-pjt/package.json` (Vue, Vue Router, Pinia, Chart.js, Lucide, Vite, Tailwind CSS)
- Flink Kafka 커넥터 jar 3개는 저장소에 넣지 않았습니다. 받는 방법은 README에 있습니다.

## Docker 이미지

`data-pjt/docker-compose*.yml`, `data-pjt/Dockerfile.*`에서 아래 공개 이미지를 씁니다.

`apache/airflow:2.10.5-python3.10`, `apache/spark:3.5.4-java17-python3`, `flink:1.20.0-scala_2.12`, `elasticsearch:8.13.0`, `python:3.10-slim`, `confluentinc/cp-kafka:7.5.0`, `confluentinc/cp-zookeeper:7.5.0`, `bde2020/hadoop-namenode:2.0.0-hadoop3.2.1-java8`, `bde2020/hadoop-datanode:2.0.0-hadoop3.2.1-java8`, `postgres:13`, `pgvector/pgvector:pg16`, `redis:7.2-bookworm`

## 그 밖의 파일

- `frontend-pjt/public/favicon.ico`, `frontend-pjt/README.md`: Vue 프로젝트 생성 템플릿(create-vue)에 들어 있던 기본 파일
- `data-pjt/docker-compose-airflow-spark.yml`: Apache Airflow 공식 docker-compose 예제(Apache License 2.0)를 바탕으로 수정했고, 파일 앞의 라이선스 고지를 그대로 두었습니다.
