import json
import os

from confluent_kafka import Producer

# 호스트에서 직접 실행할 땐 도커 호스트 포트 29092(localhost), 컨테이너 안에서 실행할 땐
# 같은 de_net 안의 kafka:9092를 써야 해서 환경변수로 분기한다.
kafka_config = {
    'bootstrap.servers': os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:29092'),
    'client.id': 'kis-realtime-producer',
    'acks': '1' # ack 신호 확인까지 waiting 용
}

# 프로듀서 인스턴스 생성 (단 한 번만)
_producer = Producer(kafka_config) # 카프카 프로듀서 싱글톤 인스턴스 생성

def ack_report(err, msg):
    """ㅋ카프카 브로커 전송 결과 확인"""
    if err is not None:
        print(f"Kafka send failed: {err}")
    else:
        print(f"[Kafka ACK] Topic: {msg.topic()} | Partition: {msg.partition()} | Offset: {msg.offset()}")

def send_to_kafka(topic, data_dict):
    """dict 데이터를 JSON으로 변환하여 topic으로 송신"""
    try:
        payload = json.dumps(data_dict, ensure_ascii=False).encode('utf-8') # JSON으로 직렬화
        _producer.produce(topic=topic, value=payload, callback=ack_report) # 비동기 버퍼링(병목 현상 방지용)
        _producer.poll(0) # 비동기 전송 트리거 (확인 후 waiting 없이 바로 다음 코드 실행)
    except Exception as e:
        print(f"프로듀서 내부 에러: {e}")

# 버퍼 큐에 있지만 토픽에는 전송되지 않은 잔여 데이터 처리용
def flush_producer():
    """종료시 버퍼 비우기"""
    print("kafka producer 버퍼 비우는 중")
    _producer.flush()