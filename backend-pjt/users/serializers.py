from django.contrib.auth.models import User
from rest_framework import serializers
from .models import UserInterest
from .scoring import compute_interest_scores

# 관심분야를 너무 많이(예: 6개 다) 고르면 "관심분야를 고른 의미"가 없어지고,
# 실시간 시세 구독 대상도 같이 넓어져서 KIS 웹소켓 구독 제한에 영향을 준다.
MAX_INTERESTS = 3

# 회원 가입용 serializer
class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True)
    # 회원가입 시 관심 분야 목록을 함께 받는다. 입력할지 여부는 선택
    interests = serializers.ListField(
        child = serializers.CharField(max_length=50),
        required = False,
        write_only = True
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'password2', 'interests')

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({'password': '비밀번호가 일치하지 않습니다.'})
        if len(attrs.get('interests', [])) > MAX_INTERESTS:
            raise serializers.ValidationError({'interests': f'관심분야는 최대 {MAX_INTERESTS}개까지 선택할 수 있습니다.'})
        return attrs

    def create(self, validated_data):
        interests = validated_data.pop('interests', [])
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        for theme_name in interests:
            UserInterest.objects.create(user=user, theme_name=theme_name)
        return user

# 프로필용 serializer
class ProfileSerializer(serializers.ModelSerializer):
    interests = serializers.SerializerMethodField()
    # 명시적 관심분야 선택 + 클릭 로그를 합친 분야별 가중치 점수.
    # 대시보드 "맞춤 종목 추천"이 분야별로 몇 개씩 보여줄지 정하는 데 쓴다.
    interest_scores = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'interests', 'interest_scores')
        read_only_fields = ('id', )

    def get_interests(self, obj):
        return list(obj.interests.values_list('theme_name', flat=True))

    def get_interest_scores(self, obj):
        return compute_interest_scores(obj)

# 관심 분야 serializer
class InterestUpdateSerializer(serializers.Serializer):
    # 관심분야 변경 시 사용. 새 목록 전체를 받아서 교체
    interests = serializers.ListField(
        child=serializers.CharField(max_length=50)
    )

    def validate_interests(self, value):
        if len(value) > MAX_INTERESTS:
            raise serializers.ValidationError(f'관심분야는 최대 {MAX_INTERESTS}개까지 선택할 수 있습니다.')
        return value

# 클릭 이벤트 serializer
class ClickEventSerializer(serializers.Serializer):
    # 클릭 이벤트 수신용. DB 저장 안 하고 Kafka 전송만 하므로 Serializer 사용
    theme_name = serializers.CharField(max_length=50)