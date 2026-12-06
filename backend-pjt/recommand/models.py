from django.db import models


# data-pjt의 combine_hot_score.py가 만드는 분야별(final_hot_sectors.json) 최종 점수.
# sector_code/market은 KOSPI/KOSDAQ을 합쳐서 집계되는 단계에서 사라지므로 저장하지 않음.
class SectorHotScore(models.Model):
    date = models.DateField()
    sector_name = models.CharField(max_length=50)
    sector_trade_value = models.BigIntegerField()  # 분야 내 상위 종목 거래대금 합산
    top_stock_name = models.CharField(max_length=100)
    top_stock_trade_value = models.BigIntegerField()
    hot_score = models.FloatField()  # 거래대금 기반 모멘텀 원점수
    patent_count = models.PositiveIntegerField(default=0)
    momentum_norm = models.FloatField()  # hot_score를 0~100으로 정규화
    patent_norm = models.FloatField()  # patent_count를 0~100으로 정규화
    final_hot_score = models.FloatField()  # momentum_norm*0.7 + patent_norm*0.3

    class Meta:
        unique_together = ('date', 'sector_name')
        ordering = ['-date', '-final_hot_score']

    def __str__(self):
        return f"{self.date} {self.sector_name} ({self.final_hot_score})"


# data-pjt의 trade_ranking.json(업종별 거래대금 상위 종목, KIS API 원본)을 그대로 적재.
# sector_code는 KOSPI/KOSDAQ 구분이 남아있는 원본 단위라 SectorHotScore보다 한 단계 더 세분화됨.
class SectorTopStock(models.Model):
    date = models.DateField()
    sector_code = models.CharField(max_length=10)
    sector_name = models.CharField(max_length=50)
    market = models.CharField(max_length=10)  # KOSPI / KOSDAQ
    stock_code = models.CharField(max_length=10)
    stock_name = models.CharField(max_length=100)
    trade_value = models.BigIntegerField()

    class Meta:
        unique_together = ('date', 'sector_code', 'stock_code')
        ordering = ['-date', '-trade_value']

    def __str__(self):
        return f"{self.date} {self.sector_name} {self.stock_name}"


# data-pjt가 KIPRIS에서 수집한 특허 원본(realtime/long_term_archive의 patent_*.json)을 적재.
# sector_name/matched_stock_*는 적재 시점에 그날의 trade_ranking.json과
# 출원인명-종목명 매칭(combine_hot_score.py와 동일 로직)을 한 결과이며, 매칭 실패 시 null.
class Patent(models.Model):
    application_number = models.CharField(max_length=30, unique=True)
    application_date = models.DateField(null=True)
    register_number = models.CharField(max_length=30, blank=True)
    register_date = models.DateField(null=True)
    register_status = models.CharField(max_length=20, blank=True)
    open_number = models.CharField(max_length=30, blank=True)
    open_date = models.DateField(null=True)
    publication_number = models.CharField(max_length=30, blank=True, null=True)
    publication_date = models.DateField(null=True)
    applicant_name = models.CharField(max_length=200)
    invention_title = models.CharField(max_length=300)
    abstract = models.TextField(blank=True)
    ipc_number = models.CharField(max_length=500, blank=True)  # "|"로 구분된 다중 IPC 코드 원본
    drawing_url = models.URLField(max_length=500, blank=True)
    big_drawing_url = models.URLField(max_length=500, blank=True)

    # 출원인명 -> 종목명 매칭 결과 (분야별 특허 분석 탭, 종목 상세의 "공시 이후 주가" 기능에서 사용)
    sector_name = models.CharField(max_length=50, null=True, blank=True)
    matched_stock_code = models.CharField(max_length=10, null=True, blank=True)
    matched_stock_name = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        ordering = ['-register_date']

    def __str__(self):
        return f"{self.invention_title} ({self.applicant_name})"


# 아래 두 모델은 Django가 만든 테이블이 아니라(DART 적재 스크립트 / Flink가 직접
# DDL로 만든 테이블), managed=False로 매핑만 하고 마이그레이션 대상에서 제외한다.
# 종목코드(ticker) <-> company_id 매핑 + 실시간 1분봉 가격 조회용.
class Company(models.Model):
    company_id = models.IntegerField(primary_key=True)
    company_name = models.CharField(max_length=255)
    corp_code = models.CharField(max_length=20)
    ticker = models.CharField(max_length=20)
    market_type = models.CharField(max_length=50)

    class Meta:
        managed = False
        db_table = 'companies'

    def __str__(self):
        return f"{self.company_name} ({self.ticker})"


class StockOhlcv1Min(models.Model):
    id = models.IntegerField(primary_key=True)
    company_id = models.IntegerField()
    window_start = models.DateTimeField()
    mean = models.DecimalField(max_digits=20, decimal_places=2)
    volume = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'stock_ohlcv_1min'
        ordering = ['-window_start']

    def __str__(self):
        return f"company={self.company_id} {self.window_start} {self.mean}"


# data-pjt/batch/fetch_patent_price_history.py가 KIS 일자별 시세로 채우는 테이블.
# 특허 공시일 전후 가격 변동 그래프용(특허 상세 화면)으로 쓰인다.
class StockPriceDaily(models.Model):
    price_id = models.IntegerField(primary_key=True)
    company_id = models.IntegerField()
    trade_date = models.DateField()
    open = models.DecimalField(max_digits=20, decimal_places=2, null=True)
    close = models.DecimalField(max_digits=20, decimal_places=2, null=True)
    high = models.DecimalField(max_digits=20, decimal_places=2, null=True)
    low = models.DecimalField(max_digits=20, decimal_places=2, null=True)
    volume = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'stock_price_daily'
        ordering = ['trade_date']

    def __str__(self):
        return f"company={self.company_id} {self.trade_date} close={self.close}"
