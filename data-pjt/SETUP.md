# 새 PC 환경 세팅 가이드 (Airflow + Spark + PostgreSQL 배치 파이프라인)

이 문서는 `daily_hot_stock_db_pipeline` (Airflow DAG → Spark 가공 → PostgreSQL 적재) 을
**새 PC에서 git clone 이후 처음부터 동작시키기 위한 세팅**을 정리한 것입니다.
`.env`, Airflow Connection, DB 데이터처럼 **git에 올라가지 않는 것들**을 누락하면 똑같은 코드인데도
동작하지 않으니 순서대로 따라하세요.

## 0. 사전 준비물

- Docker Desktop (WSL2 통합 활성화)
- git
- (Windows라면) WSL2, 프로젝트는 WSL2 홈 디렉토리 안에 두기

## 1. 저장소 클론

```bash
git clone <repo-url>
cd de_pjt/data-pjt
```

## 2. 외부 docker 네트워크 생성 (최초 1회)

`docker-compose.yml`, `docker-compose-airflow-spark.yml` 두 compose 파일이 같은 네트워크(`de_net`)를
공유해야 컨테이너 이름(`postgres`, `spark-master` 등)으로 서로 통신할 수 있습니다.

```bash
docker network create de_net
docker network ls   # de_net 생성 확인
```

## 3. `.env` 파일 생성 (git에 없음 — 직접 만들어야 함)

`.env`는 `.gitignore`에 의해 저장소에 올라가지 않습니다. `data-pjt/` 디렉토리에 아래 내용으로
새로 만드세요 (실제 키 값은 팀원에게 별도로 전달받기 — Slack/노션 등 git 이외의 경로로 공유).

```env
AIRFLOW_UID=1000
AIRFLOW_GID=0
KIS_APP_KEY=<한국투자증권 앱키>
KIS_APP_SECRET=<한국투자증권 앱시크릿>
KIS_URL=https://openapi.koreainvestment.com:9443
```

- `AIRFLOW_UID`는 호스트 사용자 uid로 맞추는 게 원칙이지만(`id -u`로 확인), 이미
  `spark.hadoop.fs.permissions.umask-mode=000` 설정으로 Airflow(드라이버)와 Spark(executor) 간
  uid가 달라도 출력 디렉토리 쓰기 권한 문제가 나지 않도록 처리되어 있습니다. 굳이 호스트 uid와
  안 맞아도 동작은 하지만, 가능하면 `id -u` 값으로 맞춰주는 것을 권장합니다.

## 4. 기본 스택(Kafka/Zookeeper/Postgres/Flink) 실행

`daily_top_stocks`가 저장되는 `postgres` 컨테이너가 여기 포함되어 있습니다.

```bash
docker compose -f docker-compose.yml up -d --build
```

## 5. Airflow + Spark 스택 실행

최초 실행 시 `airflow-init`이 먼저 끝나야 합니다 (DB 마이그레이션 + 관리자 계정 생성).

```bash
docker compose -f docker-compose-airflow-spark.yml up airflow-init
docker compose -f docker-compose-airflow-spark.yml up -d --build
```

전체 컨테이너가 healthy 상태가 될 때까지 1~2분 정도 기다린 뒤 확인합니다.

```bash
docker compose -f docker-compose-airflow-spark.yml ps
```

## 6. Airflow 웹 UI 접속

- URL: http://localhost:8080
- 기본 계정: `airflow` / `airflow` (`.env`에서 `_AIRFLOW_WWW_USER_*`로 변경 가능)

## 7. Spark Connection 등록 (★ git에 없음 — 매 신규 환경마다 수동 설정 필요)

Airflow의 Connection 정보는 `airflow-postgres` 볼륨(메타데이터 DB)에 저장되며 git으로 옮겨지지
않습니다. 새 환경에서는 `spark_default` connection이 기본값(`yarn`)으로 되어 있어 DAG가
`run_spark_job` 단계에서 실패합니다. 아래처럼 직접 등록/수정하세요.

**Airflow UI에서: Admin → Connections → `spark_default` 편집(또는 새로 추가)**

| 필드 | 값 |
|---|---|
| Connection Id | `spark_default` |
| Connection Type | `Spark` |
| Host | `spark://spark-master` |
| Port | `7077` |
| Extra | `{"deploy-mode": "client", "spark-binary": "spark-submit"}` |

또는 CLI로 한 번에:

```bash
docker exec data-pjt-airflow-worker-1 airflow connections add 'spark_default' \
  --conn-type 'spark' \
  --conn-host 'spark://spark-master' \
  --conn-port 7077 \
  --conn-extra '{"deploy-mode": "client", "spark-binary": "spark-submit"}'
```

(이미 기본 connection이 존재하면 `connections add` 대신 UI에서 수정하거나
`airflow connections delete spark_default` 후 위 명령으로 다시 추가)

## 8. DAG 활성화 및 실행

1. Airflow UI에서 `daily_hot_stock_db_pipeline` DAG의 Pause 토글을 꺼서 활성화
2. 우측 ▶ 버튼으로 수동 트리거 (또는 새벽 1시 스케줄 대기)
3. Graph 뷰에서 `fetch_kis_stock_data → run_spark_job → load_top_stocks_to_db` 가 모두
   초록색(success)인지 확인

## 9. 적재 결과 확인

VSCode PostgreSQL 확장 또는 CLI로 확인합니다.

- Host: `localhost` / Port: `5432` / Database: `stock` / User: `ssafyuser` / Password: `ssafy`

```bash
docker exec postgres psql -U ssafyuser -d stock -c "SELECT * FROM daily_top_stocks ORDER BY target_date DESC, hot_score DESC LIMIT 10;"
```

## 10. 자주 막히는 부분 (Troubleshooting)

- **`docker compose up`이 네트워크 에러로 실패** → 2번 단계(`docker network create de_net`)를
  빠뜨린 경우입니다.
- **`fetch_kis_stock_data` 태스크가 `KIS_APP_KEY` 관련 에러로 실패** → `.env` 파일이 없거나
  키 값이 비어있는 경우입니다. `.env`는 git에 없으므로 새 환경마다 직접 만들어야 합니다.
- **`run_spark_job`이 `Cannot execute: spark-submit --master spark://spark-master:7077 ...`로
  실패, 로그에 master가 `yarn`으로 나옴** → 7번 단계(Spark Connection 등록)를 빠뜨린 경우입니다.
- **`run_spark_job`이 `Mkdirs failed to create file:/opt/data-pjt/data/processed/...`로 실패** →
  Airflow(uid 1000대) 컨테이너와 Spark(uid 185, `spark` 유저) 컨테이너의 uid가 달라 생기는
  문제로, 이미 DAG의 `run_spark_job` 태스크에 `spark.hadoop.fs.permissions.umask-mode=000`
  설정을 추가해 해결되어 있습니다. 그래도 같은 에러가 나면 `data/processed/top_stocks/<날짜>`
  폴더를 지우고 재시도하세요.
- **`load_top_stocks_to_db`가 성공으로 뜨는데 테이블에 데이터가 없음** → 콘솔 로그에
  `🚨 Spark 가공 데이터를 찾지 못해 DB 적재를 건너뜁니다.`가 찍히는지 확인. 이 경로가
  `/opt/data-pjt/data/processed/top_stocks/...`를 가리키는지 (과거 `/opt/airflow/data/...`로
  잘못되어 있던 버그는 수정됨) 확인하세요.

## 11. (선택) Kafka/Flink 실시간 파이프라인

이 문서는 배치 파이프라인(Airflow+Spark+Postgres) 기준입니다. Kafka/Flink 실시간 수집 테스트는
`README.md`의 "Kafka test 실행 순서" / "Flink test" 섹션을 참고하세요.

## 12. 데이터베이스 companies 적재

`companies` 테이블에 상장 기업 목록을 채워야 Flink의 ticker→company_id 매핑이 동작합니다.
DART Open API에서 기업 고유번호 ZIP을 받아 자동으로 적재합니다.

### 사전 준비: `.env`에 DART_API_KEY 및 DB 연결 정보 확인

3번 단계에서 만든 `.env`에 아래 항목이 있는지 확인하세요.

```env
DART_API_KEY=<DART Open API 키>

PG_HOST=localhost
PG_PORT=5432
PG_DB=stock
PG_USER=ssafyuser
PG_PASSWORD=ssafy
```

### 1단계: UNIQUE 제약 마이그레이션 적용

```bash
docker exec -i postgres psql -U ssafyuser -d stock < postgres/004_add_ticker_unique.sql
```

### 2단계: 기업 데이터 수집 및 적재

```bash
cd de_pjt/data-pjt
python batch/fetch_dart_companies.py
```

### 3단계: 적재 결과 확인

```bash
docker exec postgres psql -U ssafyuser -d stock -c "SELECT count(*) FROM companies;"
```

상장 기업 약 2,500~3,000개 row가 적재되면 정상입니다.


