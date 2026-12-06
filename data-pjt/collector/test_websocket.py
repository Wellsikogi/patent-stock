import json
import threading

import websocket
from auth import KISAuth
from dynamic_targets import get_target_stock_codes
from kafka_producer import send_to_kafka, flush_producer

# 인증 instance 생성, 승인키 가져오기
auth = KISAuth()
APPROVAL_KEY = auth.get_approval_key()

# 실시간 체결가 base_url
WSS_URL = "ws://ops.koreainvestment.com:21000"

# 실시간 데이터 중복 방지용 메모리 캐시
last_processed_time = {}

# 구독 종목은 더 이상 하드코딩하지 않고, 6개 주요 분야 x 분야당 상위 N개로 항상 전부
# 구독해둔다(dynamic_targets.get_target_stock_codes). 분야가 6개뿐이라 어떤 유저가 어느
# 분야를 고르든 이미 다 구독돼 있어서, 관심분야를 바꾼 즉시 실시간 가격을 받을 수 있다.
# REFRESH_INTERVAL_SEC마다 다시 계산하는 건 trade_ranking 자체가 날짜별로 갱신될 때
# 종목 구성이 바뀔 수 있어서이고, 변경분만 구독/해지한다.
REFRESH_INTERVAL_SEC = 600
current_targets: set[str] = set()


def build_subscribe_message(ticker: str, tr_type: str) -> str:
    return json.dumps({
        "header": {
            "approval_key": APPROVAL_KEY,
            "custtype": "P",
            "tr_type": tr_type,  # "1": 구독 등록, "2": 구독 해지
            "content-type": "utf-8"
        },
        "body": {
            "input": {
                "tr_id": "H0STCNT0",
                "tr_key": ticker
            }
        }
    })


def refresh_subscriptions(ws):
    """구독 대상(6개 분야 x 분야당 상위 N개)을 다시 계산해서, 변경분만 구독/해지한다."""
    global current_targets
    try:
        new_targets = set(get_target_stock_codes())
    except Exception as e:
        print(f"[구독 갱신 실패] {e} -> 기존 구독 유지")
        return

    added = new_targets - current_targets
    removed = current_targets - new_targets

    for ticker in added:
        ws.send(build_subscribe_message(ticker, tr_type="1"))
        print(f"[구독 추가] {ticker}")

    for ticker in removed:
        ws.send(build_subscribe_message(ticker, tr_type="2"))
        print(f"[구독 해지] {ticker}")

    current_targets = new_targets
    print(f"[구독 갱신 완료] 현재 {len(current_targets)}개: {sorted(current_targets)}")


def schedule_refresh(ws):
    """REFRESH_INTERVAL_SEC마다 refresh_subscriptions를 반복 실행하는 백그라운드 타이머."""
    refresh_subscriptions(ws)
    timer = threading.Timer(REFRESH_INTERVAL_SEC, schedule_refresh, args=(ws,))
    timer.daemon = True
    timer.start()


def on_message(ws, message):
    global last_processed_time

    # print(f"📥 Received Raw Message: {message[:50]}...")

    # 첫 응답 : 구독 성공 메세지, 이 후 실시간 데이터
    if message[0] in ['0', '1']: # 데이터 구분 값
        msg_list = message.split('|')

        data_body = msg_list[3].split('^')

        ticker = data_body[0]           # 종목 코드
        trade_time = data_body[1]       # 체결 시각 (HHMMSS)
        current_price = data_body[2]    # 현재 체결가
        change = data_body[4]           # 전일 대비 가격
        volume = data_body[12]          # 누적 거래량

    # 중복 방지
        if ticker in last_processed_time and last_processed_time[ticker] == trade_time:
            print(f"[중복 필터링] 종목: {ticker} | 시간: {trade_time} -> 전송 스킵")
            return

        last_processed_time[ticker] = trade_time

        # 데이터를 JSON 구조로 변환
        payload = {
            "ticker": ticker,
            "price": int(current_price),
            "change": int(change),
            "volume": int(volume),
            "trade_time": trade_time
        }

        # kafka producer를 통해 카프카로 전송
        print(f"[Websocket 수집] {payload}")
        send_to_kafka("test-topic", payload)

    else:
        print(f"System Message: {message}")

# 웹소켓 구독 요청 (최초 연결 시 동적 목록으로 구독 + 이후 주기적 갱신 타이머 시작)
def on_connect(ws):
    print("websocket connect succeed")
    schedule_refresh(ws)

if __name__ == "__main__":
    if not APPROVAL_KEY:
        print("승인키 발급 실패.")
        exit()

    ws = websocket.WebSocketApp(WSS_URL, on_message=on_message, on_open=on_connect)
    try:
        ws.run_forever()
    except KeyboardInterrupt:
        print("\n 프로그램 종료 요청")
    finally:
        flush_producer() # 카프카 버퍼 비우고 종료
        print("버퍼 비우고 종료")
