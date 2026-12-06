# 신규 PC 최초 환경 설정 가이드

`de_pjt`는 `data-pjt`(데이터 파이프라인: Kafka/Flink/Spark/Airflow)와 `backend-pjt`(Django API)
두 개의 독립된 서브프로젝트로 구성됩니다. 새 PC에서 처음 셋업할 때는 아래 순서대로 진행하세요.

## 0. 사전 준비물

- Docker Desktop (WSL2 통합 켜기)
- Python 3.10+
- 프로젝트 위치: WSL2 home directory 권장

## 0-1. VSCode Workspace 설정 (선택, 권장)

`*.code-workspace` 파일은 개인 설정이라 git에 커밋되지 않습니다(`.gitignore` 처리됨). `data-pjt`와
`backend-pjt`를 한 창에서 같이 보고 싶다면 새 PC마다 아래 내용으로 직접 생성하세요.

`de_pjt/de_pjt.code-workspace`:

```json
{
  "folders": [
    { "name": "data-pjt", "path": "data-pjt" },
    { "name": "backend-pjt", "path": "backend-pjt" }
  ],
  "settings": {}
}
```

VSCode에서 이 파일을 더블클릭(또는 `File > Open Workspace from File...`)으로 열면 됩니다.

**주의:** workspace로 묶어도 Python venv가 자동으로 activate되지는 않습니다. 아래 두 가지 중 하나가 필요합니다.

- 터미널에서 직접 `source venv/bin/activate` 실행, 또는
- VSCode Python 확장에서 `Ctrl+Shift+P → Python: Select Interpreter`로 각 폴더(`data-pjt/venv`,
  `backend-pjt/venv`)의 venv를 지정 — 이후 통합 터미널을 새로 열면 자동 activate됨

## 1. 외부 Docker 네트워크 생성 (최초 1회)

`data-pjt`의 두 compose 파일(`docker-compose.yml`, `docker-compose-airflow-spark.yml`)이 공통으로
`de_net`이라는 external 네트워크를 사용합니다. 컨테이너를 띄우기 전에 반드시 먼저 만들어야 합니다.

```bash
docker network create de_net
docker network ls   # de_net 생성 확인
```

## 2. data-pjt 환경변수 설정

`data-pjt/.env` 파일을 생성합니다 (git에 커밋하지 않는 파일이므로 새 PC마다 직접 작성).

```bash
# data-pjt/.env

# --- Airflow (docker-compose-airflow-spark.yml 에서 사용) ---
# 반드시 현재 호스트 계정의 UID로 설정 (`id -u` 결과 그대로 사용)
# 값이 안 맞으면 airflow/logs 등에 권한 문제(PermissionError)로
# webserver/scheduler가 무한 재시작에 빠질 수 있음
AIRFLOW_UID=50000

# --- collector/, batch/ 스크립트에서 사용 (python-dotenv로 로드) ---
KIS_APP_KEY=
KIS_APP_SECRET=
KIS_URL=
KIPRIS_OPEN_API_URL=
KIPRIS_ACCESS_KEY=
```

## 3. data-pjt 메인 스택 실행 (Kafka, Zookeeper, Postgres, Flink)

```bash
cd de_pjt/data-pjt
docker compose up -d --build
```

- 최초 실행 시 `--build`로 `Dockerfile.flink` 등을 빌드합니다. 이후 실행부터는 `--build` 생략 가능합니다.
- 컨테이너 확인: `zookeeper`, `kafka`, `postgres`, `flink-jobmanager`, `flink-taskmanager`

postgres 초기화(`init.sql`)는 볼륨 마운트로 컨테이너 시작 시 자동 실행됩니다. `companies` 테이블이
보이지 않으면:

```bash
docker compose down -v   # 주의: DB 데이터 전체 삭제 후 재초기화
docker compose up -d --build
```

### Kafka 토픽 생성 (최초 1회)

```bash
docker exec -it kafka kafka-topics --create --bootstrap-server localhost:9092 \
  --replication-factor 1 --partitions 1 --topic test-topic
```

## 4. data-pjt Airflow & Spark 스택 실행

```bash
cd de_pjt/data-pjt
docker compose -f docker-compose-airflow-spark.yml up -d --build
```

- 최초 실행 시 `Dockerfile.airflow`(`requirements/airflow.txt` 적재), `Dockerfile.spark`를 빌드합니다.
- 컨테이너 확인: `airflow-postgres`, `redis`, `airflow-webserver`, `airflow-scheduler`,
  `airflow-worker`, `airflow-triggerer`, `spark-master`, `spark-worker`
- Airflow 웹 UI: http://localhost:8080 (초기 계정 `airflow` / `airflow`)
- Spark 웹 UI: http://localhost:8083 (master), http://localhost:8084 (worker)
- Flink 웹 UI: http://localhost:8081

### 접속이 안 되고 webserver가 계속 재시작될 때

`airflow/logs`, `airflow/plugins`, `airflow/config`가 root 소유로 생성되면 컨테이너 안의
airflow 유저(AIRFLOW_UID)가 로그를 못 써서 webserver/scheduler가 무한 재시작에 빠집니다.
이 저장소는 해당 디렉토리를 `.gitkeep`으로 미리 커밋해두어 git clone 시점에 호스트 계정
소유로 생성되도록 해서 이 문제를 예방하지만, 혹시 다시 root 소유로 바뀌는 경우:

```bash
docker run --rm -v "$(pwd)/airflow:/sources" alpine \
  chown -R "$(id -u)":0 /sources/logs /sources/plugins /sources/config
docker compose -f docker-compose-airflow-spark.yml restart \
  airflow-webserver airflow-scheduler airflow-worker airflow-triggerer
```

### Spark Connection 등록 (최초 1회, 필수)

`SparkSubmitOperator`가 쓰는 `spark_default` 커넥션을 등록하지 않으면 기본값인 `yarn`으로
제출을 시도하다가 `HADOOP_CONF_DIR or YARN_CONF_DIR must be set` 에러로 실패합니다. 이
프로젝트는 YARN이 아니라 `spark-master` standalone 클러스터를 쓰므로 아래처럼 직접 등록해야
합니다.

1. http://localhost:8080 접속 → 로그인 (`airflow` / `airflow`)
2. 상단 메뉴 **Admin → Connections**
3. 우측 상단 **+ (Add a new record)**
4. 아래 값 입력 후 **Save**

   | 필드 | 값 |
   |---|---|
   | Connection Id | `spark_default` |
   | Connection Type | `Spark` |
   | Host | `spark://spark-master` |
   | Port | `7077` |
   | Extra | `{"deploy-mode": "client", "queue": "default"}` |

   이미 `spark_default`가 yarn으로 등록되어 있다면 그 항목을 열어 Host/Port만 위 값으로
   수정하면 됩니다.

## 5. collector / batch 로컬 실행 환경 (venv)

`collector/`, `batch/`는 컨테이너화되어 있지 않으므로 호스트에 가상환경을 만들어 실행합니다.
의존성이 가벼워 충돌이 없으므로 venv 하나를 같이 써도 됩니다.

```bash
cd de_pjt/data-pjt
python3 -m venv venv
source venv/bin/activate
pip install -r requirements/collector.txt -r requirements/batch.txt
```

실행 예시:

```bash
# 콜렉터: 실시간 websocket -> kafka
cd collector
python test_websocket.py

# 배치: KIPRIS 특허 수집
cd ../batch
python fetch_patent_kipris.py
```

flink 컨슈머(`flink/job_stock_consumer.py`)는 `flink-jobmanager`/`flink-taskmanager` 컨테이너
내부에서 실행되는 게 기본이지만, 로컬에서 직접 테스트하려면 `requirements/flink.txt`를 같은
방식으로 venv에 설치 후 실행할 수 있습니다.

## 6. backend-pjt (Django) 환경 설정

### .env 생성 (최초 1회, 필수)

`SECRET_KEY`는 코드에 하드코딩하지 않고 `.env`에서 읽도록 되어 있습니다. `backend-pjt/.env`가
없으면 `manage.py`가 바로 에러를 내며 멈추니, 먼저 만들어야 합니다 (git에 커밋되지 않는
파일이라 새 PC/팀원마다 직접 생성).

```bash
cd de_pjt/backend-pjt
python3 -c "
import secrets, string
chars = string.ascii_letters + string.digits + '!@#%^&*(-_=+)'
print('DJANGO_SECRET_KEY=' + ''.join(secrets.choice(chars) for _ in range(50)))
" > .env
```

- 각자 **자기만의 키를 새로 생성**하면 됩니다. 팀원들끼리 같은 키를 공유하거나 슬랙 등으로
  전달할 필요 없습니다 — 로컬 개발 환경에서만 의미 있는 값입니다.

### venv 설치 + 실행

```bash
cd de_pjt/backend-pjt
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py runserver
```

- DB 접속 정보는 `config/settings.py`의 `DATABASES`를 참고 (host: localhost, port: 5432,
  db: stock, user: ssafyuser) — 3단계에서 띄운 `postgres` 컨테이너를 그대로 사용합니다.

### 실시간 체결(Tick) 웹소켓 서버 (선택, 종목 상세 화면용)

종목 상세 화면의 "실시간 체결(Tick)" 패널은 `manage.py runserver`(REST API)와 별도로,
Kafka(`test-topic`)를 직접 구독해서 웹소켓으로 중계하는 독립 프로세스가 필요합니다
(Django 요청/응답 사이클과 무관해서 별도 프로세스로 분리). `requirements.txt`에
`websockets`가 추가되었으니 새로 `pip install -r requirements.txt`를 받은 뒤 실행하세요.

```bash
cd de_pjt/backend-pjt
source venv/bin/activate
python3 -m recommand.ws_tick_server
```

- 기본적으로 `ws://localhost:8001/ws/ticks/<종목코드>`로 뜹니다. 프론트엔드(`vite.config.js`)에서
  `/ws` 경로를 이 포트로 프록시하도록 이미 설정되어 있어서, 별도 설정 없이 같은 화면에서 바로
  연결됩니다.
- `stock-consumer`(Flink)와 같은 `test-topic`을 구독하지만 컨슈머 그룹(`ws-tick-broadcaster`)이
  달라서 서로의 오프셋에 영향을 주지 않습니다.
- 장이 닫혀 있어 실제 체결 데이터가 없을 때는 `flink/dummy_producer.py`로 더미 틱을 흘려서
  테스트할 수 있습니다(5번 섹션 참고).

### 클릭 기반 관심분야 점수 집계 (선택, 맞춤 종목 추천 가중치용)

대시보드 "실시간 핫 테마 랭킹" 카드, "분야별 특허 분석" 탭을 클릭하면 프론트가
`POST /api/users/clicks/`로 이벤트를 보내고, Kafka(`user-click-events`)를 거쳐
아래 컨슈머가 `UserClickLog`에 집계합니다. 이 점수(관심분야 선택 + 클릭 수)가
`/api/users/profile/`의 `interest_scores`로 나가서 대시보드 추천 종목의 분야별
비중을 정합니다. 이 컨슈머가 안 떠 있으면 클릭은 전송되지만 점수에 반영되지 않습니다.

```bash
cd de_pjt/backend-pjt
source venv/bin/activate
python manage.py consume_clicks
```

## 7. 동작 확인 순서 (선택, Flink/Kafka 연동 테스트)

1. `docker exec -it kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic test-topic --from-beginning` 로 새 터미널에서 임시 컨슈머 실행
2. `collector/test_websocket.py` 실행 → kafka로 데이터 전송 확인
   - 주식 장이 닫혀 있으면 `flink/dummy_producer.py`로 더미 데이터 전송 가능
3. PostgreSQL에 접속해 `stock_ticks_realtime` 테이블에 데이터가 쌓이는지 확인
   - 단, `companies` 테이블에 해당 ticker가 미리 존재해야 저장됨

## 참고: 실행 순서 요약

```bash
# 1. 네트워크 (최초 1회)
docker network create de_net

# 2. data-pjt .env 작성 (AIRFLOW_UID, KIS/KIPRIS 키) 후

# 3. 메인 스택: kafka/zookeeper/postgres/flink
cd de_pjt/data-pjt
docker compose up -d --build

# 4. Airflow/Spark 스택
docker compose -f docker-compose-airflow-spark.yml up -d --build

# 5. collector/batch venv
cd de_pjt/data-pjt
python3 -m venv venv
source venv/bin/activate
pip install -r requirements/collector.txt -r requirements/batch.txt
deactivate

# 6. backend-pjt(Django) .env 생성 + venv + migrate
cd de_pjt/backend-pjt
python3 -c "
import secrets, string
chars = string.ascii_letters + string.digits + '!@#%^&*(-_=+)'
print('DJANGO_SECRET_KEY=' + ''.join(secrets.choice(chars) for _ in range(50)))
" > .env
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# (선택) 실시간 체결 웹소켓 서버 — 별도 터미널에서
python3 -m recommand.ws_tick_server

# (선택) 클릭 기반 관심분야 점수 집계 — 별도 터미널에서
python manage.py consume_clicks
```
