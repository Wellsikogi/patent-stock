from datetime import timedelta

from rest_framework import serializers

from .models import Company, Patent, SectorHotScore, SectorTopStock, StockPriceDaily


class SectorHotScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = SectorHotScore
        fields = [
            'date', 'sector_name', 'sector_trade_value', 'top_stock_name',
            'top_stock_trade_value', 'hot_score', 'patent_count',
            'momentum_norm', 'patent_norm', 'final_hot_score',
        ]


class SectorTopStockSerializer(serializers.ModelSerializer):
    class Meta:
        model = SectorTopStock
        fields = ['date', 'sector_code', 'sector_name', 'market', 'stock_code', 'stock_name', 'trade_value']


# 목록 화면(분야별 특허 분석 탭)용 — 카드 하나에 다 보여줄 필요 없는 긴 필드(초록, 도면 URL)는 뺀다
class PatentListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patent
        fields = [
            'id', 'application_number', 'invention_title', 'applicant_name', 'register_date',
            'sector_name', 'matched_stock_code', 'matched_stock_name',
        ]


# 상세 화면용 — 전체 필드 + (매칭된 종목이 있으면) 공시일 이후 가격 변동 그래프 데이터
class PatentDetailSerializer(serializers.ModelSerializer):
    price_history = serializers.SerializerMethodField()

    class Meta:
        model = Patent
        fields = '__all__'

    def get_price_history(self, obj):
        if not obj.matched_stock_code or not obj.register_date:
            return None

        company = Company.objects.filter(ticker=obj.matched_stock_code).first()
        if company is None:
            return None

        # fetch_patent_price_history.py가 등록일부터 +7일(거래일 기준 3일 정도 확보용
        # 버퍼)까지만 받아오므로, 조회도 같은 범위로 제한해야 한다. 상한이 없으면 같은
        # 종목의 다른 특허 때문에 쌓인, 이 공시와 무관한 날짜까지 다 섞여 나온다.
        rows = StockPriceDaily.objects.filter(
            company_id=company.company_id,
            trade_date__gte=obj.register_date,
            trade_date__lte=obj.register_date + timedelta(days=7),
        ).order_by('trade_date')
        if not rows:
            return None

        base_close = rows[0].close
        return [
            {
                'trade_date': row.trade_date,
                'open': row.open,
                'close': row.close,
                'high': row.high,
                'low': row.low,
                'volume': row.volume,
                # 공시일(첫 거래일) 종가 대비 등락률(%) — 그래프에서 바로 쓰기 좋게 미리 계산
                'change_pct_from_disclosure': (
                    round(float((row.close - base_close) / base_close * 100), 2) if base_close else None
                ),
            }
            for row in rows
        ]
