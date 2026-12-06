import os
import requests
from dotenv import load_dotenv

load_dotenv()

'''
한국 투자 증권의 API 인증 토큰을 받아오는 소스 코드입니다.
'''
class KISAuth:
    # .env에서 가져오기
    def __init__(self):
        self.app_key = os.getenv("KIS_APP_KEY")
        self.app_secret = os.getenv("KIS_APP_SECRET")
        self.base_url = os.getenv("KIS_URL")
        self._token = None

    ## token 발급용, REST API 용 승인 토큰
    def get_access_token(self):
        """access token 발급 (유효기간 24시간)"""
        url = f"{self.base_url}/oauth2/tokenP"
        payload = {
            "grant_type": "client_credentials",
            "appkey": self.app_key,
            "appsecret": self.app_secret
        }

        # 토큰 요청 request
        response = requests.post(url, json=payload)

        # 토큰 발급 여부 확인
        if response.status_code == 200:
            self._token = response.json()["access_token"]
            print("Token issuance succeed")
            return self._token
        else:
            print(f"Token issuance failed: {response.text}")

    # websocke 승인 키 발급용    
    def get_approval_key(self):
        url = f"{self.base_url}/oauth2/Approval"
        payload = {
            "grant_type": "client_credentials",
            "appkey": self.app_key,
            "secretkey": self.app_secret
        }

        response = requests.post(url, json=payload)

        if response.status_code == 200:
            websocket_app_key = response.json()["approval_key"]
            print("WSSAppKey issuance succeed")
        else:
            print(f"WSSAppKey issuance faild: {response.text}")
        return websocket_app_key
    

# test 코드
if __name__ == "__main__":
    auth = KISAuth()
    print(f"Token: {auth.get_approval_key()}")