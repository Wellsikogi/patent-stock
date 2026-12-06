-- init.sql
-- PostgreSQL + pgvector 초기 설정
--
-- 목적:
--   1. pgvector 확장 활성화
--   2. ssafyuser가 public 스키마에서 실습에 필요한 작업을 수행할 수 있도록 권한 설정
--   3. news_article 테이블 생성
--
-- 주의:
--   이 파일은 PostgreSQL 데이터 볼륨이 처음 생성될 때 1회만 실행됨
-- 1. pgvector 확장 활성화
-- embedding VECTOR 타입을 사용하기 위해 필요
CREATE EXTENSION IF NOT EXISTS vector;
-- 2. public 스키마 권한 부여
-- ssafyuser가 public 스키마 안에서 객체를 조회하고 생성할 수 있도록 설정
GRANT USAGE ON SCHEMA public TO ssafyuser;
GRANT CREATE ON SCHEMA public TO ssafyuser;
-- 3. 앞으로 ssafyuser가 생성하는 객체에 대한 기본 권한 설정
-- ssafyuser가 새로 만드는 테이블, 시퀀스, 함수에 대해 자기 자신이 계속 사용할 수 있도록 명시
ALTER DEFAULT PRIVILEGES FOR ROLE ssafyuser IN SCHEMA public
GRANT ALL PRIVILEGES ON TABLES TO ssafyuser;
ALTER DEFAULT PRIVILEGES FOR ROLE ssafyuser IN SCHEMA public
GRANT ALL PRIVILEGES ON SEQUENCES TO ssafyuser;
ALTER DEFAULT PRIVILEGES FOR ROLE ssafyuser IN SCHEMA public
GRANT ALL PRIVILEGES ON FUNCTIONS TO ssafyuser;
-- 4. 앞으로 postgres 사용자가 생성하는 객체에 대한 기본 권한 설정
-- 나중에 postgres 계정으로 테이블을 만들더라도 ssafyuser가 접근할 수 있도록 설정
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT ALL PRIVILEGES ON TABLES TO ssafyuser;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT ALL PRIVILEGES ON SEQUENCES TO ssafyuser;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT ALL PRIVILEGES ON FUNCTIONS TO ssafyuser;
-- 5. 필요 테이블 생성 
-- 26.05.15 기준 필요한 주가 데이터용 테이블 생성
-- companies
-- stock_price_daily, stock_ticks_realtime
CREATE TABLE IF NOT EXISTS companies (
  company_id SERIAL PRIMARY KEY,
  company_name VARCHAR(255) NOT NULL,
  corp_code VARCHAR(20) NOT NULL,
  ticker VARCHAR(20) NOT NULL,
  market_type VARCHAR(50) NOT NULL
);
CREATE TABLE IF NOT EXISTS stock_price_daily (
  price_id SERIAL PRIMARY KEY,
  company_id INT NOT NULL,
  trade_date DATE NOT NULL,
  open NUMERIC(20, 2),
  close NUMERIC(20, 2),
  high NUMERIC(20, 2),
  low NUMERIC(20, 2),
  volume BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS stock_ticks_realtime (
  tick_id SERIAL PRIMARY KEY,
  company_id INT NOT NULL,
  ts TIMESTAMP NOT NULL,
  price NUMERIC(20, 2) NOT NULL,
  volume BIGINT NOT NULL,
  bid_ask_price NUMERIC(20, 2) NOT NULL
);
-- companies와 stock_price_daily, stock_ticks_realtime 간의 외래 키 설정
ALTER TABLE stock_price_daily
ADD CONSTRAINT fk_company_daily FOREIGN KEY (company_id) REFERENCES companies(company_id);
ALTER TABLE stock_ticks_realtime
ADD CONSTRAINT fk_company_realtime FOREIGN KEY (company_id) REFERENCES companies(company_id);
CREATE TABLE IF NOT EXISTS stock_ohlcv_1min (
  id SERIAL PRIMARY KEY,
  company_id INT NOT NULL,
  window_start TIMESTAMP NOT NULL,
  mean NUMERIC(20, 2) NOT NULL,
  volume BIGINT NOT NULL,
  CONSTRAINT uq_ohlcv_1min_company_window UNIQUE (company_id, window_start),
  CONSTRAINT fk_ohlcv_1min_company FOREIGN KEY (company_id) REFERENCES companies(company_id)
);
-- 참고: default 설정은 sample 에서 처리 예정. 
-- 이후 필요 데이터는 다른 SQL 파일이나 애플리케이션 코드에서 삽입할 예정
-- 6. 현재 존재하는 객체에 대한 권한 부여
-- 위에서 생성한 테이블과 관련 시퀀스에도 적용됨
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO ssafyuser;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO ssafyuser;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO ssafyuser;