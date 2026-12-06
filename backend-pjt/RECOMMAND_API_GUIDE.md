# recommand 앱 — 프론트 연동 가이드

`users` 앱(회원가입/로그인/관심분야/클릭로그)은 기존 `README.md`를 참고하세요. 이 문서는 추가로 구현된 **`recommand` 앱**(분야 랭킹, 추천 종목, 특허 정보, 실시간/과거 가격)을 프론트에 연동하기 위한 가이드입니다.

---

## 1. 무엇이 구현됐는지

### 데이터 흐름 (참고용, 프론트가 직접 다룰 부분은 아님)

data-pjt(Airflow/Spark/Kafka/Flink)가 매일 배치 + 실시간으로 아래 테이블들을 Postgres(`stock` DB)에 채워 넣고, Django는 이 테이블들을 **읽기만** 합니다.

| 테이블 | 내용 | 채우는 주체 |
|---|---|---|
| `recommand_sectorhotscore` | 날짜별 분야(6개) hot score 랭킹 | data-pjt Airflow |
| `recommand_sectortopstock` | 날짜별 분야별 상위 거래대금 종목 | data-pjt Airflow |
| `recommand_patent` | 특허 원본 + 분야/종목 매칭 결과 | data-pjt Airflow |
| `companies` / `stock_ohlcv_1min` | 종목 마스터 + 실시간 1분봉 가격 | data-pjt Flink |
| `stock_price_daily` | 특허 공시 전후 과거 일별 시세 | data-pjt 배치 스크립트 |

### 6개 주요 분야 (고정값, 이 문자열 그대로 사용)

```
전기·전자, 화학, 제약, 운송장비·부품, 기계·장비, IT 서비스
```

특허는 이 6개 중 하나로 매칭되거나, 상장사이긴 한데 이 6개 밖 업종이면 `"기타"`로 분류됩니다 (상장 자체가 안 된 회사/개인 출원이면 분야가 `null`).

---

## 2. 환경 설정 (프론트 개발 시)

### 필요한 것
1. **Postgres가 떠 있고 데이터가 이미 적재돼 있어야 함** (data-pjt 쪽 배치가 이미 돌았다는 가정)
   ```bash
   cd data-pjt
   docker compose up -d postgres
   ```
2. **Django 서버**
   ```bash
   cd backend-pjt
   python manage.py migrate   # 처음 한 번
   python manage.py runserver
   ```
3. 프론트(`frontend-pjt`)는 `vite.config.js`에 이미 `/api` → `http://127.0.0.1:8000` 프록시가 설정돼 있어서, **Django를 8000번 포트로 띄우기만 하면** 프론트에서 `fetch('/api/recommand/...')`로 바로 호출 가능합니다. CORS 설정 따로 필요 없음(dev 환경 한정, 둘 다 Vite가 같은 origin으로 보여줌).

### 데이터가 비어 보일 때
- "오늘" 데이터가 없으면 `recommand/sectors/hot/`, `.../stocks/`는 **DB에 있는 가장 최신 날짜** 기준으로 응답합니다(매일 자정 기준 "진짜 오늘"이 아님). 빈 배열이 오면 data-pjt 배치가 아직 한 번도 안 돈 상태일 수 있습니다.

---

## 3. 인증

`users` 앱과 동일하게 JWT(`Authorization: Bearer <access_token>`)를 그대로 씁니다. **모든 `recommand` 엔드포인트는 로그인 필요(`IsAuthenticated`)**.

> 추가된 제약: 관심분야(`interests`)는 **최대 3개**까지만 선택 가능합니다(회원가입 시, 프로필 수정 시 둘 다). 4개 이상 보내면 400 에러:
> ```json
> {"interests": ["관심분야는 최대 3개까지 선택할 수 있습니다."]}
> ```

---

## 4. API 엔드포인트

### 4-1. 오늘 hot 분야 랭킹

```
GET /api/recommand/sectors/hot/
```

6개 분야가 `final_hot_score` 내림차순으로 옵니다(항상 6개 고정, "기타" 없음).

```json
[
  {
    "date": "2026-06-23",
    "sector_name": "전기·전자",
    "sector_trade_value": 9584695603860,
    "top_stock_name": "SK하이닉스",
    "top_stock_trade_value": 4272600331000,
    "hot_score": 9.58,
    "patent_count": 9,
    "momentum_norm": 100.0,
    "patent_norm": 100.0,
    "final_hot_score": 100.0
  },
  ...
]
```

### 4-2. 분야별 추천 종목 (+ 실시간 가격)

```
GET /api/recommand/sectors/{sector_name}/stocks/
```

`{sector_name}`은 URL 인코딩 필요(한글 + `·`). `fetch`/`axios`는 자동으로 인코딩해주니 그냥 `` `/api/recommand/sectors/${encodeURIComponent('전기·전자')}/stocks/` `` 처럼 쓰면 됩니다.

```json
[
  {
    "date": "2026-06-23",
    "sector_code": "0013",
    "sector_name": "전기·전자",
    "market": "KOSPI",
    "stock_code": "005930",
    "stock_name": "삼성전자",
    "trade_value": 3032070598000,
    "current_price": {
      "price": 78600.0,
      "volume": 500,
      "as_of": "2026-06-24T05:10:00"
    }
  },
  ...
]
```

**`current_price`는 `null`일 수 있습니다** — 그 종목이 아직 실시간 구독 대상이 아니었거나(드묶), 데이터가 막 갱신되기 전인 경우. UI에서 null 처리 필요 (예: "가격 정보 없음" 또는 스켈레톤).

`current_price`는 1분마다만 값이 바뀝니다(Flink가 1분 단위로 집계). **화면에서 실시간처럼 보이게 하려면 프론트에서 60초 간격으로 이 엔드포인트를 다시 호출(polling)하면 됩니다** — 백엔드가 push 해주는 구조가 아닙니다.

**장마감 후에도 `current_price`는 null이 되지 않습니다** — "그 종목의 가장 최근 1분봉"을 가져오는 구조라서, 장마감 후 새 틱이 안 들어와도 마지막 체결가를 계속 그대로 반환합니다(실제 증권 앱이 장마감 후 "종가"를 보여주는 것과 같은 원리). 그래서 프론트에서 `as_of`(마지막 갱신 시각)와 현재 시각을 비교해서, 너무 오래됐으면(예: 장중이 아닌데 `as_of`가 그날 15:30 근처) "장마감 — `as_of` 기준" 같은 라벨로 구분해서 보여주는 걸 추천합니다 — 안 그러면 유저가 멈춰있는 가격을 실시간으로 오해할 수 있습니다.

### 4-3. 종목 단일 현재가

```
GET /api/recommand/stocks/{stock_code}/price/
```

```json
{ "stock_code": "005930", "price": 78600.0, "volume": 500, "as_of": "2026-06-24T05:10:00" }
```

데이터 없으면 `404 {"detail": "실시간 가격 데이터가 없는 종목입니다."}`.

### 4-4. 분야별 특허 목록 (탭용)

```
GET /api/recommand/sectors/{sector_name}/patents/
```

`{sector_name}`에 6개 분야 문자열 그대로, 또는 `"기타"`도 가능 (인코딩해서 호출).

```json
[
  {
    "id": 25,
    "invention_title": "디스플레이 장치 및 그 제어 방법",
    "applicant_name": "삼성전자주식회사",
    "register_date": "2026-06-01",
    "sector_name": "전기·전자",
    "matched_stock_code": "005930",
    "matched_stock_name": "삼성전자"
  },
  ...
]
```

`register_date` 내림차순(최신 먼저). `matched_stock_code`가 `null`이면 종목 연결이 안 된 특허(상세 화면에서 "공시 이후 주가" 섹션을 숨겨야 함).

### 4-5. 특허 상세 (+ 공시 이후 가격 변동)

```
GET /api/recommand/patents/{id}/
```

목록 API에서 받은 `id`로 호출합니다.

```json
{
  "id": 25,
  "application_number": "1020240110781",
  "application_date": "2024-08-19",
  "register_date": "2026-06-01",
  "register_status": "등록",
  "applicant_name": "삼성전자주식회사",
  "invention_title": "디스플레이 장치 및 그 제어 방법",
  "abstract": "...",
  "ipc_number": "G06F 3/14",
  "drawing_url": "http://plus.kipris.or.kr/...",
  "big_drawing_url": "http://plus.kipris.or.kr/...",
  "sector_name": "전기·전자",
  "matched_stock_code": "005930",
  "matched_stock_name": "삼성전자",
  "price_history": [
    {
      "trade_date": "2026-06-01",
      "open": 319500.0, "close": 349000.0, "high": 354500.0, "low": 319500.0,
      "volume": 45052488,
      "change_pct_from_disclosure": 0.0
    },
    {
      "trade_date": "2026-06-02",
      "open": 360500.0, "close": 360500.0, "high": 370000.0, "low": 342000.0,
      "volume": 44720282,
      "change_pct_from_disclosure": 3.3
    }
  ]
}
```

- `price_history`는 `matched_stock_code`가 있을 때만 값이 있고, **없으면 `null`** (특허 출원사가 비상장/외국기업/개인인 경우 — 흔합니다).
- 배열의 **첫 row가 공시일(등록일) 자체**이고(`change_pct_from_disclosure: 0.0`), 그 뒤로 공시일 + 최대 7일(주말/공휴일 제외하면 실제로 3~5거래일 정도)까지 들어있습니다. 그래프는 이 배열을 그대로 x축(날짜)/y축(종가 또는 등락률)으로 그리면 됩니다.
- `전문 및 청구항 보기` 같은 KIPRIS 공식 외부 링크는 **의도적으로 안 넣었습니다** — KIPRIS가 특허 하나만 가리키는 안정적인 공개 URL을 제공하지 않아서, 실제로 여러 패턴을 테스트해봤지만 다 실패했습니다(404/페이지 없음). 자체 보유 필드(`abstract`, `ipc_number` 등)로만 상세를 구성해주세요.

---

## 5. 프론트 코드에서 바꿔야 할 부분

지금 아래 4개 화면이 **실제 API 대신 mock JSON을 보고 있습니다**:

```
src/views/DashboardView.vue        → @/data/themes.json, stocks.json
src/views/PatentAnalysisView.vue   → @/data/patents.json
src/views/PatentDetailView.vue     → @/data/patents.json
src/views/StockDetailView.vue      → @/data/stocks.json
```

이 import들을 위 4-1~4-5 API 호출로 교체하면 됩니다. (`LoginView.vue`/`SignupView.vue`는 이미 실제 `/api/users/...`를 쓰고 있어서 손댈 필요 없음.)

---

## 6. 환경을 새로 구성할 때 반드시 해야 하는 작업 (재빌드/재설치 체크리스트)

이 기능들을 만드는 과정에서 `docker-compose`, `requirements`, DB 스키마를 여러 군데 고쳤습니다. **지금 떠 있는 컨테이너/venv에는 이미 다 적용돼 있지만, 환경을 새로 만들거나(다른 PC, 컨테이너 재생성 등) 깨끗한 DB 볼륨으로 다시 시작하면 아래를 순서대로 다시 해줘야 합니다.**

### 6-1. Docker 이미지 재빌드가 필요한 것

- **`data-pjt/requirements/flink.txt`**: `psycopg` → `psycopg[binary]`로 변경됨 (바이너리 wheel 없이는 Flink 컨테이너에서 `no pq wrapper available` 에러 발생).
  ```bash
  cd data-pjt
  docker compose build flink-jobmanager flink-taskmanager
  docker compose up -d flink-jobmanager flink-taskmanager
  ```
- **`stock-consumer`, `stock-collector`(신규 서비스)**: `Dockerfile.flink`(재사용)/`Dockerfile.collector`(신규)로 처음 빌드해야 함.
  ```bash
  cd data-pjt
  docker compose build stock-consumer stock-collector
  docker compose up -d stock-consumer stock-collector
  ```

### 6-2. 컨테이너 재생성만 필요한 것 (이미지 재빌드 불필요)

- **`data-pjt/docker-compose-airflow-spark.yml`**: airflow 공용 환경변수에 `STOCK_DB_HOST/PORT/NAME/USER/PASSWORD` 추가됨 (Postgres `stock` DB 접속용). 컨테이너를 재생성해야 새 환경변수가 반영됩니다.
  ```bash
  cd data-pjt
  docker compose -f docker-compose-airflow-spark.yml up -d
  ```
- **`data-pjt/docker-compose.yml`**: `namenode`, `datanode`(HDFS) 서비스 추가됨. 커스텀 이미지가 아니라 그냥 pull만 하면 됨.
  ```bash
  docker compose pull namenode datanode
  docker compose up -d namenode datanode
  ```
  > **주의**: `datanode`가 재생성될 때마다, `namenode`도 같이 재시작해야 합니다(`docker restart namenode datanode`). 안 그러면 namenode가 datanode의 옛 식별자를 캐싱하고 있어서 `-cat`/WebHDFS 읽기가 `UnresolvedAddressException`으로 실패합니다(`-ls`는 멀쩡해서 한참 헷갈릴 수 있음).

### 6-3. pip 설치/requirements 갱신이 필요한 것

- **`data-pjt/requirements.txt`**: `psycopg2-binary` 추가됨 (collector/batch 스크립트들이 직접 Postgres에 붙는 용도). venv를 새로 만들 때:
  ```bash
  cd data-pjt && python -m venv venv && venv/bin/pip install -r requirements.txt
  ```
- **`data-pjt/.env`**: `DART_API_KEY` 추가 필요 (opendart.fss.or.kr 무료 가입 후 발급). 없으면 `fetch_dart_companies.py`가 바로 에러를 냅니다.
- backend-pjt venv는 `requirements.txt`에 이미 있던 `python-dotenv`가 실제로는 설치 안 돼 있던 적이 있었습니다 — venv를 새로 만들 때는 `pip install -r requirements.txt`로 한 번에 동기화하세요.

### 6-4. DB 스키마 — 마이그레이션 파일로 안 남아있던 것 (SQL 직접 실행 필요)

`companies`, `stock_ohlcv_1min`, `stock_price_daily`는 Django가 관리하는 테이블이 아니라서(`managed=False`), `python manage.py migrate`로는 안 만들어집니다. **fresh Postgres 볼륨이면 아래를 순서대로 실행**:

```bash
cd data-pjt
docker exec -i postgres psql -U ssafyuser -d stock < postgres/init.sql
docker exec -i postgres psql -U ssafyuser -d stock < postgres/003_stock_upserts.sql
docker exec -i postgres psql -U ssafyuser -d stock < postgres/004_add_ticker_unique.sql
docker exec -i postgres psql -U ssafyuser -d stock < postgres/005_add_stock_price_daily_unique.sql   # 새로 추가됨

# companies 테이블 채우기 (DART_API_KEY 필요, 3971개 상장사)
venv/bin/python batch/fetch_dart_companies.py
```

### 6-6. 실시간 가격(`current_price`) 파이프라인 — docker-compose 서비스로 정식 등록됨

`SectorTopStock`/`StockPriceView`의 `current_price`는 두 개의 항상 켜져 있는 서비스가 채워줍니다. 둘 다 `data-pjt/docker-compose.yml`에 정식 서비스(`restart: unless-stopped`)로 등록돼 있어서, 컨테이너가 죽거나 재부팅돼도 자동으로 다시 뜹니다.

```bash
cd data-pjt
docker compose up -d stock-consumer stock-collector
```

- **`stock-consumer`**: Kafka(`test-topic`) 틱 → 1분봉 집계 → `stock_ohlcv_1min` 저장 (`flink/job_stock_consumer.py`, `Dockerfile.flink` 이미지 재사용). `flink run -py`는 PyFlink 1.20.0 CLI 자체 버그(`pipeline.jars` 설정이 깨진 문자열로 들어가는 문제)로 실패하므로, 컨테이너 `command`에서 `python3`으로 직접 실행하도록 해뒀습니다.
- **`stock-collector`**: KIS 웹소켓 실시간 체결가 구독 → Kafka로 전송 (`collector/test_websocket.py`, 전용 `Dockerfile.collector`). 장중(평일 09:00~15:30)에만 실제 체결 데이터가 들어옵니다. `KIS_APP_KEY`/`KIS_APP_SECRET`은 `data-pjt/.env`에서 그대로 읽어갑니다(`env_file: .env`).

상태 확인:
```bash
docker compose ps stock-consumer stock-collector
docker logs stock-collector --tail 20   # [구독 추가], [Websocket 수집] 로그가 보여야 함
docker exec postgres psql -U ssafyuser -d stock -c "SELECT max(window_start) FROM stock_ohlcv_1min;"   # 최근 1~2분 이내 시각이어야 함
```

이미 떠 있던 DB(볼륨이 살아있는 경우)는 `init.sql`이 재실행 안 되기 때문에, `stock_ohlcv_1min` 테이블이나 `stock_price_daily`의 UNIQUE 제약이 누락돼 있을 수 있습니다 — `005_add_stock_price_daily_unique.sql`은 `IF NOT EXISTS`로 작성해서 몇 번 실행해도 안전하니, 헷갈리면 그냥 한 번 더 실행하세요.

### 6-5. 그 다음에 데이터 적재

위 스키마가 다 갖춰진 다음에야 Airflow DAG들(`patent_daily_batch`, `daily_hot_stock_pipeline`, `final_hot_score_pipeline`)이 정상적으로 `recommand_*` 테이블을 채울 수 있습니다. Django `recommand` API는 이 데이터가 있어야 빈 배열이 아닌 실제 응답을 줍니다.

---

## 7. 빠른 동작 확인 (curl)

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/users/register/ -H "Content-Type: application/json" \
  -d '{"username":"demo","email":"demo@example.com","password":"testpass1234","password2":"testpass1234"}' \
  | python3 -c "import json,sys;print(json.load(sys.stdin)['access'])")

curl -s http://localhost:8000/api/recommand/sectors/hot/ -H "Authorization: Bearer $TOKEN"

SECTOR=$(python3 -c "import urllib.parse; print(urllib.parse.quote('전기·전자'))")
curl -s "http://localhost:8000/api/recommand/sectors/${SECTOR}/stocks/" -H "Authorization: Bearer $TOKEN"
curl -s "http://localhost:8000/api/recommand/sectors/${SECTOR}/patents/" -H "Authorization: Bearer $TOKEN"
```
