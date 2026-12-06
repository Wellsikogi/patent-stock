## 환경 설정 가이드
- 기준 환경 : wsl2, docker desktop
- docker desktop : wsl integration on
- 프로젝트 위치 : wsl2 home directory
- 현재 container : kafka, zookeeper, postgres, flink-jobmanager, flink-taskmanager
### 네트워크 생성 
- 최초 1회 네트워크 생성 필요
```bash
docker network create de_net
```
- 네트워크 생성 확인
```bash
docker network ls
```
### docker-compose 실행
- docker-compose.yml 파일이 위치한 디렉토리에서 실행
- 최초 실행 시 빌드 후 실행
```bash
docker compose up -d --build
```
- 이후 실행 시 빌드 없이 실행
```bash
docker compose up -d
```
### postgreSQL vscode에서 확인
- vscode에서 postgreSQL extension or SQLTools 설치 후 연결
  - 초기 연결은 SQLToos가 편리, 하지만 연결시마다 비밀번호 입력 필요
- 연결 정보
  - host : localhost
  - port : 5432
  - username : ssafyuser
  - password : ssafy
  - database : stock
### postgreSQL 초기화
- 초기화 스크립트는 init.sql 파일에 작성되어 있습니다.
- docker-compose.yml에서 postgres 서비스의 volumes 항목에 init.sql 파일이 매핑되어 있으므로, 컨테이너가 시작될 때 init.sql 파일이 자동으로 실행되어 초기화가 진행됩니다.
- 초기화 과정에서는 companies 테이블이 생성되고, corp_code, ticker, market_type 컬럼에 대한 default 값이 설정됩니다.
- table이 생성되지 않은 경우 
```bash
docker compose down -v
```
- 해당 명령어로 볼륨을 제거한 후 다시 docker compose up -d --build 명령어로 컨테이너를 재시작하여 초기화 과정을 다시 진행할 수 있습니다.
  - 해당 명령어는 내부 데이터베이스를 전부 제거하므로 주의
  - 데이터베이스 초기화가 불가능한 상황이라면 init.sql 파일의 코드를 복사하여 sample.sql에서 실행하여 초기화 진행 가능 
### postgreSQL sample.sql 실행
- init에서 default 값 설정 코드를 sample.sql로 이동하였으므로 default값을 공백으로 설정하고 샘플 데이터만 받을 생각이라면 sample.sql 파일을 실행하여 데이터 입력

## Kafka test 실행 순서
1. docker compose up : 이를 통해, zookeepr와 카프카 브로커를 실행 시킨다.
2. de_pjt dir이나 data_pjt dir로 이동해서, 아래의 Kafka test-topic 생성으로 test-topic을 생성한다.(최초 생성으로 알고 있습니다.)
3. Kafka test용 임시 Consumer 생성을 보고 test용 consumer를 생성합니다.
4. test_websocket.py를 실행시킵니다.(코드 실행과 동시에 auth.py(승인용 코드), kafka_producer(공통 프로듀서 생성용)을 실행시킵니다.)
5. 주식 장이 열려 있을때에만 테스팅이 가능하니 참고하시면 좋을 것 같습니다.

### Kafka test-topic 생성
```bash
docker exec -it kafka kafka-topics --create --bootstrap-server localhost:9092 --replication-factor 1 --partitions 1 --topic test-topic
```
- 해당 명령어를 통해 카프카 test-topic을 생성할 수 있습니다.
- 나중 플링크와 카프카 연동을 위해 테스트 하실 때 이 명령어를 통해 토픽을 local에서 실행하여서 진행해주세요.

### Kafka test용 임시 consumer 생성
```bash
docker exec -it kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic test-topic --from-beginning
```
- 해당 명령어를 새 터미널에서 de_pjt나 data_pjt dir로 이동해서 실행시키면 컨슈머가 실행됩니다.
- 여기서 test_websocket.py와 같이 데이터를 제공하는 소스코드를 통해 producer를 실행하지 않으면 아무 데이터도 안오니 처음에 실행 후 반응이 없어도 정상입니다.

## Flink test
- 해당 테스트는 카프카가 받아온 데이터를 플링크가 받아서 DB에 저장하는 과정이 정상적으로 이루어지는지 테스트합니다.
- 테스트를 위해 도커 환경이 정상적으로 실행되고 있어야 하며, 카프카와 플링크가 연동되어 있어야 합니다.
1. de-pjt/data-pjt/flink로 이동
2. python job_stock_consumer.py 실행하여 플링크 작업을 시작합니다
3. test_websocket.py 실행하여 카프카에 데이터를 전송합니다.
  - test_websocket.py가 주식 장 종료로 인해 데이터를 받지 못할 경우 flink 폴더의 dummy_producer.py를 실행하여 카프카에 삼성, 하이닉스의 더미 데이터를 전송할 수 있습니다.
4. postgreSQL에 접속하여 stock_ticks_realtime 테이블에 데이터가 정상적으로 저장되는지 확인합니다.
- 추가
  - 해당 테스트는 데이터를 저장할 때 companies 테이블에 존재하는 ticker만 저장되므로, companies 테이블에 해당 ticker가 존재하지 않으면 데이터가 저장되지 않습니다.
  - 이후 주식 종목별로 데이터를 companies에 추가할 것

## Spark & Airflow 환경 설정
### .env 
- 기본 airflow UID는 50000으로 지정합니다
- 권한 문제로 파일 쓰기가 불가능할 경우 wsl 터미널에서 id -u를 실행해 나오는 UID를 입력합니다.