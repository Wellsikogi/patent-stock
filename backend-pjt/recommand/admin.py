from django.contrib import admin

from .models import Patent, SectorHotScore, SectorTopStock


@admin.register(SectorHotScore)
class SectorHotScoreAdmin(admin.ModelAdmin):
    list_display = ('date', 'sector_name', 'hot_score', 'patent_count', 'final_hot_score')
    list_filter = ('date', 'sector_name')


@admin.register(SectorTopStock)
class SectorTopStockAdmin(admin.ModelAdmin):
    list_display = ('date', 'sector_name', 'stock_code', 'stock_name', 'trade_value')
    list_filter = ('date', 'sector_name')


@admin.register(Patent)
class PatentAdmin(admin.ModelAdmin):
    list_display = (
        'invention_title', 'applicant_name', 'register_date',
        'sector_name', 'matched_stock_name',
    )
    list_filter = ('sector_name', 'register_status')
    search_fields = ('invention_title', 'applicant_name', 'application_number')
