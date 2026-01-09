import os
import httpx
import asyncio
from dotenv import load_dotenv
from app import get_access_token, get_base_url, APP_KEY, APP_SECRET

# .env 로드
load_dotenv()

async def check_data_range():
    token = await get_access_token()
    url = f"{get_base_url()}/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice"
    
    query_time = "153000"
    
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {token}",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET,
        "tr_id": "FHKST03010200",
    }
    
    params = {
        "FID_COND_MRKT_DIV_CODE": "J",
        "FID_INPUT_ISCD": "005930",
        "FID_INPUT_HOUR_1": query_time,
        "FID_PW_DATA_INCU_YN": "Y",
        "FID_ETC_CLS_CODE": ""
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=headers, params=params)
        data = response.json()
        
        output2 = data.get("output2", [])
        print(f"Total records: {len(output2)}")
        
        if output2:
            print(f"Latest time: {output2[0].get('stck_cntg_hour')}")
            print(f"Oldest time: {output2[-1].get('stck_cntg_hour')}")
            
            # Print first 5 and last 5 to see structure
            print("First 3:", output2[:3])
            print("Last 3:", output2[-3:])

if __name__ == "__main__":
    asyncio.run(check_data_range())
