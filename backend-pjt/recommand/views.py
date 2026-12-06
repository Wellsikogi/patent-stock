from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Company, Patent, SectorHotScore, SectorTopStock, StockOhlcv1Min
from .prices import get_latest_prices
from .serializers import (
    PatentDetailSerializer,
    PatentListSerializer,
    SectorHotScoreSerializer,
    SectorTopStockSerializer,
)


# 오늘(있는 데이터 중 가장 최신 날짜) 분야 hot 랭킹 조회용
# 특이사항: "오늘"을 그냥 datetime.now()로 잡지 않고 DB에 실제로 있는 가장 최신 date를 쓴다.
#           배치가 아직 안 돈 날은 데이터가 없으므로, 있는 것 중 최신을 보여주는 게 맞음.
class SectorHotScoreListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        latest = SectorHotScore.objects.order_by('-date').values_list('date', flat=True).first()
        if latest is None:
            return Response([])

        queryset = SectorHotScore.objects.filter(date=latest).order_by('-final_hot_score')
        serializer = SectorHotScoreSerializer(queryset, many=True)
        return Response(serializer.data)


# 특정 분야의 추천 종목(그 분야 거래대금 상위 종목) 조회용
class SectorTopStockListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, sector_name):
        latest = (
            SectorTopStock.objects.filter(sector_name=sector_name)
            .order_by('-date')
            .values_list('date', flat=True)
            .first()
        )
        if latest is None:
            return Response([])

        queryset = SectorTopStock.objects.filter(sector_name=sector_name, date=latest).order_by('-trade_value')
        serializer = SectorTopStockSerializer(queryset, many=True)

        prices = get_latest_prices([row.stock_code for row in queryset])
        data = serializer.data
        for row in data:
            row['current_price'] = prices.get(row['stock_code'])
        return Response(data)


# 종목 단일 현재가 조회용 (분야 무관, 종목 상세 화면 등에서 재사용)
class StockPriceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, stock_code):
        prices = get_latest_prices([stock_code])
        price = prices.get(stock_code)
        if price is None:
            return Response({'detail': '실시간 가격 데이터가 없는 종목입니다.'}, status=404)
        return Response({'stock_code': stock_code, **price})


# 종목 상세 화면의 "실시간 거래가 그래프(당일)"용 — 1분봉(stock_ohlcv_1min)이 쌓여 있는
# 가장 최근 날짜(보통 오늘, 장 마감 후라면 마지막 거래일) 하루치를 시간순으로 반환한다.
class StockIntradayView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, stock_code):
        company = Company.objects.filter(ticker=stock_code).first()
        if company is None:
            return Response({'detail': '종목 정보를 찾을 수 없습니다.'}, status=404)

        latest_window = (
            StockOhlcv1Min.objects.filter(company_id=company.company_id)
            .order_by('-window_start')
            .values_list('window_start', flat=True)
            .first()
        )
        if latest_window is None:
            return Response([])

        rows = (
            StockOhlcv1Min.objects.filter(
                company_id=company.company_id,
                window_start__date=latest_window.date(),
            )
            .order_by('window_start')
        )
        return Response([
            {'window_start': row.window_start, 'price': row.mean, 'volume': row.volume}
            for row in rows
        ])


# 분야별 특허 분석 탭 목록용. sector_name="기타"도 그냥 일반 값으로 필터링됨
# (6개 주요 분야 + 기타가 전부 Patent.sector_name에 그대로 저장돼 있으므로 별도 분기 불필요)
class PatentListView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PatentListSerializer

    def get_queryset(self):
        sector_name = self.kwargs['sector_name']
        return Patent.objects.filter(sector_name=sector_name).order_by('-register_date')


# 특허 상세: application_number(출원번호)로 조회
class PatentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, application_number):
        try:
            patent = Patent.objects.get(application_number=application_number)
        except Patent.DoesNotExist:
            return Response({'detail': '특허를 찾을 수 없습니다.'}, status=404)
        serializer = PatentDetailSerializer(patent)
        return Response(serializer.data)
