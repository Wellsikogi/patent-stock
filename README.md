# 특허·주가 기반 종목 추천 서비스

특허 동향과 주가 데이터로 관심 분야의 종목을 추천하는 서비스입니다. 2명이 함께 만든 프로젝트(2026.06)의 소스입니다.

## 내 역할: 실시간 수집, 배치, Django API

- 한국투자증권 웹소켓으로 실시간 체결가를 받아 Kafka로 보내는 수집기와 Producer 구현 (`data-pjt/collector/`)
- Airflow와 Spark로 주가 일일 배치, 분야별 점수 계산 구현 (`data-pjt/airflow/dags/`, `data-pjt/scripts/`)
- 원본은 HDFS에 두고 조회용 데이터는 PostgreSQL에 적재하는 스크립트 구현 (`data-pjt/batch/upload_to_hdfs.py`, `load_*_to_postgres.py`)
- Django 회원, 클릭 로그(Kafka), 추천 API와 틱 WebSocket 서버 구현 (`backend-pjt/users/`, `backend-pjt/recommand/`)
- 아키텍처 결정 문서와 실행 순서 문서 작성 (`data-pjt/docs/architecture-decisions.md`, `SETUP.md`)

Flink 1분봉 집계(`data-pjt/flink/`), KIPRIS 특허 수집, DART 기업 목록 수집, 챗봇(`backend-pjt/chatbot/`)은 팀원이 만든 부분입니다.

## 구성

| 폴더 | 내용 |
| --- | --- |
| `data-pjt/` | 수집기, Kafka, Flink, Spark, Airflow, HDFS, PostgreSQL 구성 |
| `backend-pjt/` | Django API (회원, 추천, 챗봇) |
| `frontend-pjt/` | Vue 화면 |

처음 실행하는 순서는 [SETUP.md](SETUP.md), 추천 API 설명은 [backend-pjt/RECOMMAND_API_GUIDE.md](backend-pjt/RECOMMAND_API_GUIDE.md)에 있습니다.

## 포함하지 않은 것

- 실제 `.env`와 API 키 (KIS, DART, KIPRIS, LLM). 모두 환경변수로 읽도록 되어 있습니다.
- 수집한 특허 원본(`data-pjt/long_term_archive/`)과 Spark 결과 파일(`data-pjt/spark/output/`). 배치를 돌리면 다시 생깁니다.
- 교육 과정에서 받은 예시 API 명세서
- Flink Kafka 커넥터 jar. 아래 파일을 Maven Central에서 받아 `data-pjt/flink/jars/`에 넣거나 `FLINK_PIPELINE_JARS`로 경로를 지정해야 합니다.
  - `flink-connector-kafka-3.4.0-1.20.jar`
  - `kafka-clients-3.4.0.jar`
  - `guava-32.1.2-jre.jar`
- 원래 저장소의 Git 이력

`docker-compose`에 있는 DB 비밀번호는 로컬 개발용 기본값입니다.

## 출처와 이용 조건

교육 과정 운영 측의 반출 승인을 받은 범위만 올렸습니다. 외부 API, 라이브러리, Docker 이미지 출처는 [THIRD_PARTY_SOURCES.md](THIRD_PARTY_SOURCES.md)에 있습니다. 팀 공동 결과물이라 별도 오픈소스 라이선스는 붙이지 않았습니다.
