import json
from confluent_kafka import Producer
from django.conf import settings

_producer = Producer({
    'bootstrap.servers': settings.KAFKA_BOOTSTRAP_SERVERS,
    'client.id': 'django-backend-producer',
    'acks': '1'
})

def _ack_report(err, msg):
    if err is not None:
        print(f"Kafka send failed: {err}")

def send_to_kafka(topic, data_dict):
    try:
        payload = json.dumps(data_dict, ensure_ascii=False).encode('utf-8')
        _producer.produce(topic=topic, value=payload, callback=_ack_report)
        _producer.poll(0)
    except Exception as e:
        print(f"프로듀서 내부 에러: {e}")

def flush_producer():
    _producer.flush()