-- companies.ticker에 UNIQUE 제약 추가
-- fetch_dart_companies.py의 ON CONFLICT (ticker) upsert에 필요
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'uq_companies_ticker'
    ) THEN
        ALTER TABLE companies ADD CONSTRAINT uq_companies_ticker UNIQUE (ticker);
    END IF;
END
$$;
