"""실시간 체결(tick) 웹소켓 브로드캐스트 서버.

Kafka(test-topic, KIS 웹소켓 체결가 -> collector가 적재)를 stock-consumer(Flink)와는
별도의 컨슈머 그룹으로 동시에 구독해서, 종목코드별로 접속한 웹소켓 클라이언트에게
실시간 체결 정보를 그대로 중계한다. Django 요청/응답 사이클과 무관하므로 manage.py가
아니라 독립 프로세스로 실행한다.

실행: python3 -m recommand.ws_tick_server  (backend-pjt 디렉터리에서, venv 활성화 후)
클라이언트 접속: ws://<host>:8001/ws/ticks/<stock_code>
"""

import asyncio
import json
import os

from confluent_kafka import Consumer
import websockets

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")
KAFKA_TICK_TOPIC = os.getenv("KAFKA_TICK_TOPIC", "test-topic")
WS_HOST = os.getenv("WS_TICK_HOST", "0.0.0.0")
WS_PORT = int(os.getenv("WS_TICK_PORT", "8001"))

# stock_code -> 그 종목을 구독 중인 websocket 연결 집합
subscribers: dict[str, set] = {}


async def handler(websocket):
    stock_code = websocket.path.rstrip("/").split("/")[-1]
    subscribers.setdefault(stock_code, set()).add(websocket)
    print(f"[ws_tick_server] 구독 시작: {stock_code} (현재 {len(subscribers[stock_code])}명)")
    try:
        async for _ in websocket:
            pass  # 클라이언트 -> 서버 방향 메시지는 사용하지 않음
    finally:
        subscribers[stock_code].discard(websocket)
        print(f"[ws_tick_server] 구독 해제: {stock_code}")


async def broadcast(stock_code: str, payload: dict):
    clients = subscribers.get(stock_code)
    if not clients:
        return
    message = json.dumps(payload, ensure_ascii=False)
    dead = []
    for ws in clients:
        try:
            await ws.send(message)
        except websockets.ConnectionClosed:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


def consume_loop(loop: asyncio.AbstractEventLoop):
    # Flink(stock-consumer)의 group.id와 절대 겹치면 안 된다 -> 같은 토픽을 중복 구독하면서
    # 서로의 파티션 오프셋에 영향을 주지 않도록 별도 컨슈머 그룹을 쓴다.
    consumer = Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
        "group.id": "ws-tick-broadcaster",
        "auto.offset.reset": "latest",
    })
    consumer.subscribe([KAFKA_TICK_TOPIC])
    print(f"[ws_tick_server] Kafka 구독 시작: {KAFKA_TICK_TOPIC} @ {KAFKA_BOOTSTRAP_SERVERS}")
    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None or msg.error():
                continue
            try:
                payload = json.loads(msg.value())
            except (json.JSONDecodeError, TypeError):
                continue

            ticker = str(payload.get("ticker", "")).strip()
            if not ticker:
                continue

            tick = {
                "stock_code": ticker,
                "price": payload.get("price"),
                "change": payload.get("change"),
                "volume": payload.get("volume"),
                "trade_time": payload.get("trade_time"),
            }
            asyncio.run_coroutine_threadsafe(broadcast(ticker, tick), loop)
    finally:
        consumer.close()


async def run():
    loop = asyncio.get_event_loop()
    consumer_task = loop.run_in_executor(None, consume_loop, loop)
    async with websockets.serve(handler, WS_HOST, WS_PORT):
        print(f"[ws_tick_server] 웹소켓 서버 시작: ws://{WS_HOST}:{WS_PORT}/ws/ticks/<stock_code>")
        await consumer_task


if __name__ == "__main__":
    asyncio.run(run())
