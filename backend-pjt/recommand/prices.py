from .models import Company, StockOhlcv1Min


# Kafka(KIS 웹소켓 체결가) -> Flink(1분 텀블링 윈도우 평균) -> stock_ohlcv_1min 파이프라인에서
# "현재가"에 가장 가까운 값을 가져온다. 종목코드(ticker) 단위로 한 번에 조회해서 N+1을 피한다.
def get_latest_prices(stock_codes: list[str]) -> dict[str, dict]:
    """종목코드 리스트 -> {stock_code: {price, volume, as_of}} 매핑.
    해당 종목의 1분봉이 아직 하나도 없으면(실시간 파이프라인이 그 종목을 안 다뤘으면) 키 자체가 없음.
    """
    if not stock_codes:
        return {}

    companies = list(Company.objects.filter(ticker__in=stock_codes))
    company_id_to_ticker = {c.company_id: c.ticker for c in companies}
    if not company_id_to_ticker:
        return {}

    # company_id로 정렬 후 window_start 내림차순으로 가져와서, company_id가 바뀌는 첫 지점이
    # 곧 "그 종목의 가장 최근 1분봉"이 되도록 한다 (회사당 latest 1개씩, N+1 없이 한 번에).
    rows = (
        StockOhlcv1Min.objects.filter(company_id__in=company_id_to_ticker.keys())
        .order_by('company_id', '-window_start')
    )

    latest_by_company: dict[int, StockOhlcv1Min] = {}
    for row in rows:
        if row.company_id not in latest_by_company:
            latest_by_company[row.company_id] = row

    result = {}
    for company_id, row in latest_by_company.items():
        ticker = company_id_to_ticker[company_id]
        result[ticker] = {
            'price': row.mean,
            'volume': row.volume,
            'as_of': row.window_start,
        }
    return result
