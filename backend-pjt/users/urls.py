from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import ClickEventView, ClickLogView, ProfileView, RegisterView

# users 앱 URL 라우팅 구현용
urlpatterns = [
    # 회원가입: POST /api/users/register/
    path('register/', RegisterView.as_view(), name='register'),

    # 로그인: POST /api/users/login/
    # 특이사항: SimpleJWT 내장 뷰 사용 → username + password 받아서 access/refresh 토큰 반환
    path('login/', TokenObtainPairView.as_view(), name='login'),

    # 토큰 갱신: POST /api/users/token/refresh/
    # 특이사항: access 토큰 만료 시 refresh 토큰으로 새 access 토큰 재발급
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # 프로필 조회/관심분야 수정: GET|PUT /api/users/profile/
    path('profile/', ProfileView.as_view(), name='profile'),

    # 클릭 이벤트 전송: POST /api/users/clicks/
    path('clicks/', ClickEventView.as_view(), name='click_event'),

    # 클릭 로그 조회: GET /api/users/clicks/logs/
    path('clicks/logs/', ClickLogView.as_view(), name='click_logs'),
]
