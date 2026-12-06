import json
import logging

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import F

logger = logging.getLogger(__name__)


# Kafka 컨슈머 구현용
# 특이사항: python manage.py consume_clicks 로 실행하는 별도 프로세스
#           Django 서버와 동시에 실행해야 클릭 로그가 DB에 저장됨
class Command(BaseCommand):
    help = 'Kafka user-click-events 토픽을 소비해 UserClickLog에 집계합니다.'

    def handle(self, *args, **options):
        from kafka import KafkaConsumer
        from users.models import UserClickLog

        self.stdout.write('Kafka consumer 시작...')

        consumer = KafkaConsumer(
            settings.KAFKA_CLICK_TOPIC,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            # earliest: 이 컨슈머가 처음 실행될 때 토픽의 가장 오래된 메시지부터 읽음
            auto_offset_reset='earliest',
            # 읽은 위치(offset)를 Kafka에 자동 저장 → 재시작 시 읽은 것부터 이어서 처리
            enable_auto_commit=True,
            # 같은 group_id끼리 파티션을 나눠서 처리 → 컨슈머를 여러 개 띄워도 중복 처리 없음
            group_id='click-aggregator',
            # Kafka 메시지(bytes)를 dict로 역직렬화
            value_deserializer=lambda v: json.loads(v.decode('utf-8')),
        )

        # Kafka 메시지가 올 때마다 실행 (무한 루프)
        for message in consumer:
            try:
                data = message.value  # {'user_id': 1, 'theme_name': 'IT/기술'}
                user_id = data['user_id']
                theme_name = data['theme_name']

                # (user_id, theme_name) 행이 없으면 click_count=1로 신규 생성
                obj, created = UserClickLog.objects.get_or_create(
                    user_id=user_id,
                    theme_name=theme_name,
                    defaults={'click_count': 1},
                )

                if not created:
                    # 특이사항: F() 표현식 필수
                    # obj.click_count += 1 → Python에서 읽고 저장 (동시 요청 시 값 유실 위험)
                    # F('click_count') + 1 → SQL UPDATE SET click_count = click_count + 1
                    #                        DB가 직접 증가 → 동시성 문제(race condition) 없음
                    UserClickLog.objects.filter(pk=obj.pk).update(
                        click_count=F('click_count') + 1
                    )

                self.stdout.write(f'[처리] user_id={user_id} theme={theme_name}')

            except Exception as e:
                # 메시지 하나가 실패해도 컨슈머 전체가 죽지 않도록 예외 처리
                logger.error(f'메시지 처리 실패: {e}')
