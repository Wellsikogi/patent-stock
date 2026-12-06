"""관심분야 점수 계산: 명시적으로 선택한 관심분야 + 클릭 로그(UserClickLog)를 합쳐
분야별 가중치를 낸다. 대시보드 "맞춤 종목 추천"이 분야 간 추천 비중을 정할 때 사용한다.

클릭 수는 그대로 더하면 많이 누른 분야가 무한정 커지므로(스팸성 클릭에 취약),
프로젝트에서 hot_score 등에 이미 쓰던 log-scale 방식을 그대로 적용한다.
"""
import math

# 명시적으로 "관심분야"로 선택한 것에 주는 기본 가중치.
# 클릭은 log1p라 click_count가 아주 커져도 보통 두 자릿수 초반에 머무르므로,
# "선택"이 "클릭 몇 번"보다는 항상 우선하도록 충분히 크게 잡았다.
SELECTED_BONUS = 10.0
CLICK_WEIGHT = 1.0


def compute_interest_scores(user):
    """선택한 관심분야 + 클릭 로그를 합쳐 분야별 점수를 낸다.
    반환: [{theme_name, score, selected, click_count}, ...] (score 내림차순)
    선택하지도 않고 클릭한 적도 없는 분야는 포함하지 않는다.
    """
    selected = set(user.interests.values_list('theme_name', flat=True))
    click_counts = dict(user.click_logs.values_list('theme_name', 'click_count'))

    theme_names = selected | set(click_counts.keys())
    scores = []
    for theme_name in theme_names:
        click_count = click_counts.get(theme_name, 0)
        is_selected = theme_name in selected
        score = (SELECTED_BONUS if is_selected else 0.0) + CLICK_WEIGHT * math.log1p(click_count)
        scores.append({
            'theme_name': theme_name,
            'score': round(score, 2),
            'selected': is_selected,
            'click_count': click_count,
        })

    scores.sort(key=lambda x: x['score'], reverse=True)
    return scores
