from typing import cast

from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .kafka_producer import send_to_kafka
from .models import UserClickLog, UserInterest
from .serializers import (
    ClickEventSerializer,
    InterestUpdateSerializer,
    ProfileSerializer,
    RegisterSerializer,
)


# 회원가입 구현용
# 특이사항: AllowAny → 인증 없이 접근 가능 (settings.py 기본값이 IsAuthenticated라 명시 필요)
class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        # cast(User, ...): Pylance 타입 경고 방지용 (런타임 동작과 무관)
        user = cast(User, serializer.save())

        # 가입 즉시 토큰 발급 → 프론트에서 바로 로그인 상태로 만들기 위함
        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),   # API 요청 시 헤더에 담는 토큰 (1시간 유효)
            'refresh': str(refresh),               # access 만료 시 재발급용 토큰 (7일 유효)
        }, status=status.HTTP_201_CREATED)


# 프로필 조회 / 관심분야 수정 구현용
class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    # 프로필 조회용
    # 특이사항: request.user → JWT 토큰을 분석해서 Django가 자동으로 넣어주는 현재 유저
    def get(self, request):
        serializer = ProfileSerializer(request.user)
        return Response(serializer.data)

    # 관심분야 수정용
    # 특이사항: 기존 관심분야 전체 삭제 후 새 목록으로 교체 (부분 수정 아님)
    #           회원가입 또는 프로필 수정 시에만 변경 가능
    def put(self, request):
        serializer = InterestUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        UserInterest.objects.filter(user=request.user).delete()
        for theme_name in serializer.validated_data['interests']:  # type: ignore
            UserInterest.objects.create(user=request.user, theme_name=theme_name)

        return Response({'message': '관심분야가 수정되었습니다.'})


# 클릭 이벤트 수신 → Kafka 전송 구현용
# 특이사항: DB에 직접 저장하지 않고 Kafka로 전송
#           Kafka 컨슈머(consume_clicks)가 비동기로 받아서 UserClickLog에 저장
class ClickEventView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ClickEventSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        send_to_kafka('user-click-events', {
            'user_id': request.user.id,
            'theme_name': serializer.validated_data['theme_name'],  # type: ignore
        })

        # 202 Accepted: DB에 바로 저장된 게 아니라 Kafka 전달 완료를 의미
        return Response({'message': '이벤트가 기록되었습니다.'}, status=status.HTTP_202_ACCEPTED)


# 내 클릭 로그 조회 구현용
class ClickLogView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 클릭 수 내림차순 → 많이 클릭한 분야부터 반환
        logs = UserClickLog.objects.filter(user=request.user).order_by('-click_count')
        data = [{'theme_name': log.theme_name, 'click_count': log.click_count} for log in logs]
        return Response(data)
