from django.urls import path

from .views import (
    PatentDetailView,
    PatentListView,
    SectorHotScoreListView,
    SectorTopStockListView,
    StockIntradayView,
    StockPriceView,
)

urlpatterns = [
    # 오늘 hot 분야 랭킹: GET /api/recommand/sectors/hot/
    path('sectors/hot/', SectorHotScoreListView.as_view(), name='sector_hot_scores'),

    # 분야별 추천 종목(+실시간 가격): GET /api/recommand/sectors/<sector_name>/stocks/
    path('sectors/<str:sector_name>/stocks/', SectorTopStockListView.as_view(), name='sector_top_stocks'),

    # 분야별 특허 목록: GET /api/recommand/sectors/<sector_name>/patents/
    path('sectors/<str:sector_name>/patents/', PatentListView.as_view(), name='sector_patents'),

    # 특허 상세: GET /api/recommand/patents/<application_number>/
    path('patents/<str:application_number>/', PatentDetailView.as_view(), name='patent_detail'),

    # 종목 현재가: GET /api/recommand/stocks/<stock_code>/price/
    path('stocks/<str:stock_code>/price/', StockPriceView.as_view(), name='stock_price'),

    # 종목 당일 1분봉 시계열(실시간 거래가 그래프용): GET /api/recommand/stocks/<stock_code>/intraday/
    path('stocks/<str:stock_code>/intraday/', StockIntradayView.as_view(), name='stock_intraday'),
]
