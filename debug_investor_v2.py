import os
import httpx
import asyncio
from dotenv import load_dotenv
from app import get_access_token, get_base_url, APP_KEY, APP_SECRET

# .env 로드
load_dotenv()

async def check_inquire_investor():
    token = await get_access_token()
    # API: 주식현재가 투자자
    url = f"{get_base_url()}/uapi/domestic-stock/v1/quotations/inquire-investor"
    
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {token}",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET,
        "tr_id": "FHKST01010900", # TR ID for inquire investor
    }
    
    params = {
        "FID_COND_MRKT_DIV_CODE": "J",
        "FID_INPUT_ISCD": "005930",
    }
    
    async with httpx.AsyncClient() as client:
        print(f"Requesting to {url}")
        response = await client.get(url, headers=headers, params=params)
        print(f"Status: {response.status_code}")
        try:
            data = response.json()
            if data.get("rt_cd") != "0":
                print("Error:", data.get("msg1"))
            
            print("Output keys:", data.keys())
            if "output" in data:
                print("Output (Data):", data["output"])
                
        except Exception as e:
            print("Error:", e)
            print("Raw:", response.text)

if __name__ == "__main__":
    asyncio.run(check_inquire_investor())
