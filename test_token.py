import os
import httpx
import asyncio
from dotenv import load_dotenv

# .env 로드
load_dotenv()

APP_KEY = os.getenv("APP_KEY", "")
APP_SECRET = os.getenv("APP_SECRET", "")
ENV_DV = os.getenv("ENV_DV", "real")

print(f"Environment: {ENV_DV}")
print(f"App Key loaded: {'Yes' if APP_KEY else 'No'} (Length: {len(APP_KEY)})")
print(f"App Secret loaded: {'Yes' if APP_SECRET else 'No'} (Length: {len(APP_SECRET)})")

KIS_BASE_URL = "https://openapi.koreainvestment.com:9443"
KIS_DEMO_URL = "https://openapivts.koreainvestment.com:29443"

BASE_URL = KIS_DEMO_URL if ENV_DV == "demo" else KIS_BASE_URL

async def test_token():
    url = f"{BASE_URL}/oauth2/tokenP"
    
    payload = {
        "grant_type": "client_credentials",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET
    }
    
    print(f"\nRequesting token from: {url}")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload)
            print(f"Status Code: {response.status_code}")
            print(f"Response Body: {response.text}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_token())
