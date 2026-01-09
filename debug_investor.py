import os
import httpx
import asyncio
from dotenv import load_dotenv
from app import get_access_token, get_base_url, APP_KEY, APP_SECRET

# .env 로드
load_dotenv()

async def check_investor_data():
    token = await get_access_token()
    # API: 종목별 외인기관 추정가집계
    # Path: /uapi/domestic-stock/v1/quotations/investor-trend-estimate
    url = f"{get_base_url()}/uapi/domestic-stock/v1/quotations/investor-trend-estimate"
    
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {token}",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET,
        "tr_id": "FHKST03010900", # TR ID for investor trend estimate (Check if correct, commonly FHKST03010900 or similar)
        # Note: I need to verify TR ID. Usually for this API it is FHKST03010900.
        # Let's try to verify via previous tool output if possible, but tool didn't give TR ID.
        # I will assume FHKST03010900 (common for this specific API).
    }
    
    # Params from tool definition: mksc_shrn_iscd
    params = {
        "FID_COND_MRKT_DIV_CODE": "J", # Sometimes required
        "FID_INPUT_ISCD": "005930",
    }
    
    # Correction: The tool said param is `mksc_shrn_iscd`?
    # KIS API typical param naming: FID_INPUT_ISCD.
    # Let's try standard params first.
    
    async with httpx.AsyncClient() as client:
        print(f"Requesting to {url}")
        response = await client.get(url, headers=headers, params=params)
        print(f"Status: {response.status_code}")
        try:
            data = response.json()
            # rt_cd check
            if data.get("rt_cd") != "0":
                print("Error:", data.get("msg1"))
            
            print("Output keys:", data.keys())
            # Check output2 or output for time-based data
            if "output2" in data:
                print("Output2 (Time-based?):", data["output2"][:3])
            if "output" in data:
                 print("Output (Summary?):", data["output"])
                 
        except Exception as e:
            print("JSON Decode Error or other:", e)
            print("Raw text:", response.text[:500])

if __name__ == "__main__":
    asyncio.run(check_investor_data())
