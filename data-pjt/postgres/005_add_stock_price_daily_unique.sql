-- stock_ohlcv_1min 테이블 생성 + stock_price_daily.(company_id, trade_date)에 UNIQUE 제약 추가.
-- stock_ohlcv_1min은 init.sql에 정의돼 있지만, init.sql은 fresh volume에만 자동 실행되므로
-- 이미 떠 있던 DB에는 누락될 수 있어 여기서도 IF NOT EXISTS로 한 번 더 보장한다.
-- UNIQUE 제약은 batch/fetch_patent_price_history.py의
-- ON CONFLICT (company_id, trade_date) upsert에 필요.
CREATE TABLE IF NOT EXISTS stock_ohlcv_1min (
  id SERIAL PRIMARY KEY,
  company_id INT NOT NULL,
  window_start TIMESTAMP NOT NULL,
  mean NUMERIC(20, 2) NOT NULL,
  volume BIGINT NOT NULL,
  CONSTRAINT uq_ohlcv_1min_company_window UNIQUE (company_id, window_start),
  CONSTRAINT fk_ohlcv_1min_company FOREIGN KEY (company_id) REFERENCES companies(company_id)
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'uq_stock_price_daily_company_date'
    ) THEN
        ALTER TABLE stock_price_daily
        ADD CONSTRAINT uq_stock_price_daily_company_date UNIQUE (company_id, trade_date);
    END IF;
END
$$;
