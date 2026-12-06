from django.contrib import admin
from django.urls import include, path

# 전체 프로젝트 URL 라우팅 구현용
urlpatterns = [
    path('admin/', admin.site.urls),

    # users 앱의 모든 URL을 /api/users/ 아래에 연결
    # 특이사항: include() → users/urls.py의 urlpatterns를 가져와서 prefix만 붙임
    # 예: users/urls.py의 'register/' → 최종 경로 /api/users/register/
    path('api/users/', include('users.urls')),
    path('api/', include('chatbot.urls')),
    # recommand 앱의 모든 URL을 /api/recommand/ 아래에 연결
    path('api/recommand/', include('recommand.urls')),
]
