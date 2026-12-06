# 데이터 파이프라인 아키텍처 결정 사항 (2026-06-22)

## 1. HDFS / Elasticsearch 역할 분리

- **HDFS**: 로컬에 수집된 JSON 원본(특허, 주가 등)을 적재하는 raw landing zone.
  - 현재 `docker-compose*.yml`에는 HDFS 서비스가 없음 — namenode/datanode 컨테이너를 `de_net`에 추가해서 구성할 예정.
  - 적재는 Airflow에서 `hdfs` 라이브러리(WebHDFS REST)로 수행 (CLI `hdfs dfs -put` exec 방식 대신).
  - 경로는 날짜 파티션 구조 사용: `/raw/{source}/dt=YYYY-MM-DD/`.
- **Elasticsearch**: 챗봇(RAG)의 검색 백엔드 전용으로만 사용.
  - 별도의 사용자 노출용 "특허 검색" UI는 만들지 않음 — 현재 화면 설계(분야 탭 필터링)로 충분하고, 세부 키워드/회사명 검색 수요는 챗봇 자연어 질의로 흡수.
  - pgvector(종목 추천, 벡터 유사도)와 역할이 겹치지 않도록 ES는 전문검색/RAG retrieval에만 사용.

## 2. 테마(분야) 카테고리

### 선정된 6개 테마
1. 반도체/HBM
2. 2차전지/배터리
3. AI/소프트웨어
4. 자율주행/모빌리티
5. 바이오/제약
6. 디스플레이/전자부품

(로봇/자동화, 방산/우주항공은 추후 7~8번째 확장 후보로 보류)

### 왜 KRX 공식 업종 분류로는 부족한가
`airflow/dags/daily_batch_dag.py`의 `KIS_SECTOR_CODES`는 KRX 공식 대분류 28개(코스피+코스닥)를 모두 수집하고 있어 **API 수집 단계 자체는 추가 작업이 필요 없음**. 문제는 분류 단위가 너무 거칠다는 것 — 예를 들어 반도체와 2차전지 대표 종목이 둘 다 "전기·전자" 대분류에 묶이는 경우가 많아, 위 6개 테마를 구분하는 데 그대로 쓸 수 없음.

### 테마 종목 풀 설계
- 테마당 좁은 화이트리스트(3~5개)가 아니라, **테마별 ETF(예: TIGER/KODEX 반도체·2차전지·AI 등)의 전체 구성종목(약 15~20개)을 후보 풀로 사용**.
- 정적 매핑은 `theme`(id, name) + `theme_stock`(theme_id, company_id) 다대다 테이블로 관리 (한 종목이 여러 테마에 속할 수 있음).
- "오늘 추천 종목"으로 노출되는 건 이 풀 안에서 `daily_batch_dag.py` / `combine_hot_score.py`가 매일 산출하는 거래대금/모멘텀 핫스코어로 동적으로 결정 — 정적 풀(넓게) + 동적 핫필터링(매일 좁게) 조합.
- 순수 동적 분류(테마 매핑 없이 즉석 분류)는 채택하지 않음 — 테마 소속 자체를 실시간으로 판별할 근거 데이터가 없기 때문.

## 3. 작업 순서

1. HDFS 적재 파이프라인 구현 (현재 단계)
2. `theme` / `theme_stock` 매핑 테이블 및 핫필터링 로직 구현
3. 백엔드(`backend-pjt`)에서 `UserInterest.theme_name`을 freeform → `Theme` FK로 전환
4. `final_hot_sectors.json` 결과를 Postgres 테이블로 적재하는 ingestion 로직 추가
