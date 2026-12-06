import json
import time
import random
from datetime import datetime
from kafka import KafkaProducer

# 1. 카프카 프로듀서 설정 (환경에 맞게 수정하세요)
KAFKA_BOOTSTRAP_SERVERS = 'localhost:29092' # 카프카 브로커 주소
KAFKA_TOPIC = 'test-topic'                 # Flink가 구독 중인 토픽 이름

def create_producer():
    try:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
            value_serializer=lambda v: json.dumps(v).encode('utf-8')
        )
        print(f"✅ 카프카 연결 성공: {KAFKA_BOOTSTRAP_SERVERS}")
        return producer
    except Exception as e:
        print(f"❌ 카프카 연결 실패: {e}")
        return None

def generate_dummy_tick():
    """팀원 A의 웹소켓 파싱 Payload와 동일한 구조의 가짜 데이터를 생성합니다."""
    # 삼성전자("005930")와 SK하이닉스("000660") 번갈아가며 생성
    ticker = random.choice(["005930", "000660"])
    
    # 기준가 설정 및 약간의 변동(랜덤) 주기
    base_price = 80000 if ticker == "005930" else 150000
    price = base_price + random.randint(-500, 500)
    change = price - base_price
    volume = random.randint(10, 500)
    
    # 현재 시간을 HHMMSS 포맷으로 생성
    trade_time = datetime.now().strftime("%H%M%S")

    # 웹소켓에서 파싱했던 구조와 동일한 Payload
    payload = {
        "ticker": ticker,
        "price": price,
        "change": change,
        "volume": volume,
        "trade_time": trade_time
    }
    
    return payload

def main():
    producer = create_producer()
    if not producer:
        return

    print(f"🚀 가짜 실시간 데이터 전송을 시작합니다. (토픽: {KAFKA_TOPIC})")
    print("중지하려면 Ctrl+C를 누르세요.\n")

    try:
        while True:
            # 1. 가짜 데이터 생성
            dummy_data = generate_dummy_tick()
            
            # 2. 카프카로 전송
            producer.send(KAFKA_TOPIC, dummy_data)
            
            # 3. 터미널 출력
            print(f"[Dummy 전송] {dummy_data}")
            
            # 1초 대기 (1초마다 1건씩 전송)
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n🛑 테스트 전송을 종료합니다.")
    finally:
        producer.flush()
        producer.close()
        print("버퍼를 비우고 프로듀서를 종료했습니다.")

if __name__ == "__main__":
    main()