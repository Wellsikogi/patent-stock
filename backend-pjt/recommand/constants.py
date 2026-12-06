# KRX sector_name(26개, KOSPI/KOSDAQ 중복 제거 기준) 중 특허 등록이 활발한
# 기술 중심 업종만 UI 카테고리로 노출하고, 나머지는 "기타"로 묶는다.
# (2026-06-23 결정, data-pjt project_data_architecture 메모리 참고)
# 주의: data-pjt/batch/load_patents_to_postgres.py, data-pjt/scripts/combine_hot_score.py에도
# 동일한 리스트가 있음(종목 분야 중복 매칭 우선순위 + hot 분야 랭킹 필터링용) —
# 하나를 바꾸면 반드시 셋 다 같이 바꿀 것.
MAIN_SECTORS = [
    "전기·전자",
    "화학",
    "제약",
    "운송장비·부품",
    "기계·장비",
    "IT 서비스",
]

ETC_CATEGORY = "기타"


def to_category(sector_name: str) -> str:
    """sector_name을 UI 카테고리(6개 주요 분야 또는 '기타')로 매핑한다."""
    return sector_name if sector_name in MAIN_SECTORS else ETC_CATEGORY
