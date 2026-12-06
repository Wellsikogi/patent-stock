-- Idempotent constraint and helper function for tick-only streaming ingestion.
-- Assumption: companies table is populated separately, and stream messages contain company_id.

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'uq_stock_ticks_realtime_company_ts'
    ) THEN
        ALTER TABLE stock_ticks_realtime
            ADD CONSTRAINT uq_stock_ticks_realtime_company_ts
            UNIQUE (company_id, ts);
    END IF;
END
$$;

-- Upsert realtime tick.
-- Parameters:
--   p_company_id, p_ts, p_price, p_volume, p_bid_ask_price
CREATE OR REPLACE FUNCTION upsert_stock_tick(
    p_company_id INT,
    p_ts TIMESTAMP,
    p_price NUMERIC,
    p_volume BIGINT,
    p_bid_ask_price NUMERIC
) RETURNS VOID AS $$
BEGIN
    INSERT INTO stock_ticks_realtime (company_id, ts, price, volume, bid_ask_price)
    VALUES (p_company_id, p_ts, p_price, p_volume, p_bid_ask_price)
    ON CONFLICT (company_id, ts)
    DO UPDATE SET
        price = EXCLUDED.price,
        volume = EXCLUDED.volume,
        bid_ask_price = EXCLUDED.bid_ask_price;
END;
$$ LANGUAGE plpgsql;

-- 2026-06-04: stock_ohlcv_1min 스키마 변경 — OHLCV → mean
-- open/high/low/close 컬럼 제거 후 mean(평균 거래가) 컬럼 추가
ALTER TABLE stock_ohlcv_1min
    DROP COLUMN IF EXISTS open,
    DROP COLUMN IF EXISTS high,
    DROP COLUMN IF EXISTS low,
    DROP COLUMN IF EXISTS close,
    ADD COLUMN IF NOT EXISTS mean NUMERIC(20, 2) NOT NULL DEFAULT 0;
ALTER TABLE stock_ohlcv_1min ALTER COLUMN mean DROP DEFAULT;
