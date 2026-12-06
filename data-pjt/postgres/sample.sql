-- 샘플 데이터 입력용 SQL 파일입니다.
-- 실제 데이터는 애플리케이션 코드나 다른 SQL 파일에서 삽입할 예정입니다.
-- init.sql에 있는 기본 테이블 설정이 초기 빌드 후에는 실행되지 않아 sample.sql로 이동하였습니다. 
-- 초기 빌드 후에 sample.sql을 실행하여 기본 데이터와 함께 default 값 설정도 적용할 수 있습니다.
-- 초기 빌드로 table이 생성되었어도 if not exists구문이 있어 그대로 실행해도 무방합니다.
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
CREATE TABLE IF NOT EXISTS stock_ohlcv_1min (
  id SERIAL PRIMARY KEY,
  company_id INT NOT NULL,
  window_start TIMESTAMP NOT NULL,
  open NUMERIC(20, 2) NOT NULL,
  high NUMERIC(20, 2) NOT NULL,
  low NUMERIC(20, 2) NOT NULL,
  close NUMERIC(20, 2) NOT NULL,
  volume BIGINT NOT NULL,
  CONSTRAINT uq_ohlcv_1min_company_window UNIQUE (company_id, window_start),
  CONSTRAINT fk_ohlcv_1min_company FOREIGN KEY (company_id) REFERENCES companies(company_id)
);
-- 1. 기업 정보 default 데이터 설정
ALTER TABLE companies
ALTER COLUMN corp_code
SET DEFAULT '00000000';
ALTER TABLE companies
ALTER COLUMN ticker
SET DEFAULT 'NONE';
ALTER TABLE companies
ALTER COLUMN market_type
SET DEFAULT 'NONE';