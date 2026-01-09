"""
KIS Open API 주식 시세 조회 백엔드 서버
- FastAPI 기반
- 삼성전자(005930) 30분봉 데이터 조회 및 제공

실행 방법:
    pip install -r requirements.txt
    uvicorn app:app --reload --port 8000
"""

import os
import httpx
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

# 환경변수 로드
load_dotenv()

# FastAPI 앱 초기화
app = FastAPI(
    title="KIS 주식 시세 조회",
    description="한국투자증권 Open API를 활용한 삼성전자 30분봉 시세 조회"
)

# 정적 파일 및 템플릿 설정
# 정적 파일 및 템플릿 설정 (절대 경로 사용)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# ============================================================
# 설정 상수
# ============================================================
KIS_BASE_URL = "https://openapi.koreainvestment.com:9443"
KIS_DEMO_URL = "https://openapivts.koreainvestment.com:29443"

SAMSUNG_STOCK_CODE = "005930"  # 기본 종목 (삼성전자)

# 지원 종목 목록
STOCKS = {
    "005930": "삼성전자",
    "005935": "삼성전자우",
    "000660": "SK하이닉스",
    "035420": "NAVER"
}

# 환경변수에서 인증 정보 로드
APP_KEY = os.getenv("APP_KEY", "")
APP_SECRET = os.getenv("APP_SECRET", "")
ENV_DV = os.getenv("ENV_DV", "real")  # real: 실전, demo: 모의

# 토큰 캐시
_token_cache: Dict[str, Any] = {
    "access_token": None,
    "expires_at": None
}


def get_base_url() -> str:
    """환경에 따른 Base URL 반환"""
    return KIS_DEMO_URL if ENV_DV == "demo" else KIS_BASE_URL


# ============================================================
# 인증 토큰 발급
# ============================================================
async def get_access_token() -> str:
    """
    KIS Open API Access Token 발급
    - 토큰은 24시간 유효
    - 캐싱하여 불필요한 재발급 방지
    """
    global _token_cache
    
    # 캐시된 토큰이 유효하면 재사용
    if _token_cache["access_token"] and _token_cache["expires_at"]:
        if datetime.now() < _token_cache["expires_at"]:
            return _token_cache["access_token"]
    
    # 새 토큰 발급
    url = f"{get_base_url()}/oauth2/tokenP"
    
    payload = {
        "grant_type": "client_credentials",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            access_token = data.get("access_token")
            if not access_token:
                raise HTTPException(status_code=500, detail="토큰 발급 실패: access_token 없음")
            
            # 토큰 캐싱 (만료 시간 1시간 전으로 설정하여 안전 마진 확보)
            _token_cache["access_token"] = access_token
            _token_cache["expires_at"] = datetime.now() + timedelta(hours=23)
            
            return access_token
            
        except httpx.HTTPStatusError as e:
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"토큰 발급 API 오류: {e.response.text}"
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"토큰 발급 실패: {str(e)}")


# ============================================================
# 분봉 데이터 조회
# ============================================================
async def get_minute_chart_data(stock_code: str) -> List[Dict]:
    """
    주식 당일 분봉 데이터 조회 (장 시작 09:00까지 반복 조회)
    - KIS API: /uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice
    """
    access_token = await get_access_token()
    url = f"{get_base_url()}/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice"
    
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {access_token}",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET,
        "tr_id": "FHKST03010200",  # 분봉 조회 TR ID
    }

    all_data = []
    # 현재 시간 기준으로 조회 (장 마감 시간인 15:30으로 시작)
    query_time = "153000"
    target_date = None  # 첫 응답의 날짜를 기준으로 필터링

    max_loops = 20  # 안전장치: 최대 반복 횟수
    
    async with httpx.AsyncClient() as client:
        for _ in range(max_loops):
            params = {
                "FID_COND_MRKT_DIV_CODE": "J",  # J: KRX 시장
                "FID_INPUT_ISCD": stock_code,    # 종목 코드
                "FID_INPUT_HOUR_1": query_time,  # 조회 시간
                "FID_PW_DATA_INCU_YN": "Y",      # 과거 데이터 포함
                "FID_ETC_CLS_CODE": ""           # 기타 구분 코드 (빈값)
            }
            
            try:
                response = await client.get(url, headers=headers, params=params)
                response.raise_for_status()
                data = response.json()
                
                if data.get("rt_cd") != "0":
                    break # 오류 발생 시 중단 (기존 데이터만 반환)
                
                output2 = data.get("output2", [])
                if not output2:
                    break
                
                # 첫 데이터의 날짜를 기준 날짜로 설정
                if target_date is None:
                    target_date = output2[0].get("stck_bsop_date")
                
                # 날짜 필터링 및 데이터 추가
                current_batch = []
                for item in output2:
                    # 기준 날짜와 다르거나, 이미 09:00 이전이면 스킵/중단
                    if item.get("stck_bsop_date") != target_date:
                        continue
                    current_batch.append(item)
                
                if not current_batch:
                    break
                    
                all_data.extend(current_batch)
                
                # 가장 과거 시간 확인
                last_time = current_batch[-1].get("stck_cntg_hour")
                
                # 090000 이전이거나 같으면 종료
                if last_time <= "090000":
                    break
                    
                # 다음 조회를 위해 시간 업데이트 (1분 전으로 설정하여 중복 방지 필요하지만, API가 포함 여부에 따라 다르므로 그대로 사용하되 중복 제거 로직 추가 가능. 
                # 하지만 이 API는 입력 시간 '이전' 데이터를 주는 것이 일반적이므로, 마지막 시간을 그대로 다음 쿼리에 사용하거나 1초/1분을 뺍니다.
                # KIS API 특성상 입력한 시간 포함/미포함 확인이 필요하나, 보통 입력 시간 기준으로 과거 N개를 줌.
                # 다음 쿼리 시간은 마지막 데이터의 시간으로 설정합니다.
                query_time = last_time
                
            except Exception as e:
                print(f"Error fetching data: {e}")
                break
    
    # 중복 제거 (시간 기준)
    unique_data = {item['stck_cntg_hour']: item for item in all_data}
    sorted_result = sorted(unique_data.values(), key=lambda x: x['stck_cntg_hour'], reverse=True)
    
    return sorted_result


def aggregate_30min_candles(minute_data: List[Dict]) -> List[Dict]:
    """
    분봉 데이터를 30분봉으로 집계
    
    Args:
        minute_data: KIS API에서 받은 분봉 데이터 리스트
        
    Returns:
        30분봉으로 집계된 데이터 리스트
    """
    if not minute_data:
        return []
    
    # 데이터를 시간순으로 정렬 (오래된 것이 먼저)
    sorted_data = sorted(minute_data, key=lambda x: x.get("stck_cntg_hour", ""))
    
    # 30분 단위로 그룹화
    candles_30min = []
    current_group = []
    current_30min_slot = None
    
    for item in sorted_data:
        time_str = item.get("stck_cntg_hour", "")  # 체결시간 (HHMMSS)
        if not time_str or len(time_str) < 4:
            continue
            
        # 30분 슬롯 계산 (예: 093000, 100000, 103000, ...)
        hour = int(time_str[:2])
        minute = int(time_str[2:4])
        slot_minute = 0 if minute < 30 else 30
        slot_key = f"{hour:02d}{slot_minute:02d}00"
        
        if current_30min_slot is None:
            current_30min_slot = slot_key
            
        if slot_key != current_30min_slot:
            # 이전 그룹 집계
            if current_group:
                candle = _aggregate_group(current_group, current_30min_slot)
                candles_30min.append(candle)
            
            # 새 그룹 시작
            current_group = [item]
            current_30min_slot = slot_key
        else:
            current_group.append(item)
    
    # 마지막 그룹 처리
    if current_group:
        candle = _aggregate_group(current_group, current_30min_slot)
        candles_30min.append(candle)
    
    return candles_30min


def _aggregate_group(group: List[Dict], slot_time: str) -> Dict:
    """
    분봉 그룹을 하나의 캔들로 집계
    
    - 시가: 그룹 첫 번째 봉의 시가
    - 고가: 그룹 내 최고가
    - 저가: 그룹 내 최저가
    - 종가: 그룹 마지막 봉의 종가
    - 거래량: 그룹 전체 거래량 합계
    """
    if not group:
        return {}
    
    # 숫자 변환 헬퍼
    def to_float(val):
        try:
            return float(val) if val else 0.0
        except:
            return 0.0
    
    def to_int(val):
        try:
            return int(val) if val else 0
        except:
            return 0
    
    # 시간 포맷팅 (HHMMSS -> HH:MM)
    formatted_time = f"{slot_time[:2]}:{slot_time[2:4]}"
    
    # 집계
    open_price = to_float(group[0].get("stck_oprc", group[0].get("stck_prpr", 0)))
    high_price = max(to_float(item.get("stck_hgpr", 0)) for item in group)
    low_price = min(to_float(item.get("stck_lwpr", float('inf'))) for item in group)
    close_price = to_float(group[-1].get("stck_prpr", 0))
    volume = sum(to_int(item.get("cntg_vol", 0)) for item in group)
    
    # 저가가 inf인 경우 처리
    if low_price == float('inf'):
        low_price = 0
    
    return {
        "time": formatted_time,
        "open": open_price,
        "high": high_price,
        "low": low_price,
        "close": close_price,
        "volume": volume
    }


# ============================================================
# API 엔드포인트
# ============================================================

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """메인 페이지 렌더링"""
    # 기본 종목: 삼성전자
    default_code = SAMSUNG_STOCK_CODE
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "stock_name": STOCKS[default_code],
        "stock_code": default_code,
        "stocks": STOCKS  # 템플릿에 종목 목록 전달
    })


# ============================================================
# 투자자 동향 데이터 조회
# ============================================================
async def get_investor_data(stock_code: str) -> Dict:
    """
    당일 투자자(외국인/기관) 매매 동향 조회
    - KIS API: /uapi/domestic-stock/v1/quotations/inquire-investor
    """
    try:
        access_token = await get_access_token()
        url = f"{get_base_url()}/uapi/domestic-stock/v1/quotations/inquire-investor"
        
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "authorization": f"Bearer {access_token}",
            "appkey": APP_KEY,
            "appsecret": APP_SECRET,
            "tr_id": "FHKST01010900",  # 주식현재가 투자자 조회
        }
        
        params = {
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_INPUT_ISCD": stock_code,
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            if data.get("rt_cd") != "0":
                print(f"투자자 데이터 조회 실패: {data.get('msg1')}")
                return {"foreigner": 0, "institution": 0}
            
            output = data.get("output", [])
            if not output:
                return {"foreigner": 0, "institution": 0}
            
            # 당일 데이터 (첫 번째 항목)
            today_data = output[0]
            
            # 외국인 순매수량 (frgn_ntby_qty) - API 값은 문자열
            frgn_net_buy = int(today_data.get("frgn_ntby_qty", 0))
            
            # 기관 순매수량 (orgn_ntby_qty)
            orgn_net_buy = int(today_data.get("orgn_ntby_qty", 0))
            
            return {
                "foreigner": frgn_net_buy,
                "institution": orgn_net_buy
            }
            
    except Exception as e:
        print(f"투자자 데이터 조회 중 오류 발생: {e}")
        return {"foreigner": 0, "institution": 0}


@app.get("/api/stock-data")
async def get_stock_data(code: str = SAMSUNG_STOCK_CODE):
    """
    주식 30분봉 데이터 및 투자자 동향 API
    """
    try:
        if code not in STOCKS:
            raise HTTPException(status_code=400, detail="지원하지 않는 종목 코드입니다.")
            
        stock_name = STOCKS[code]
        
        # 분봉 데이터 조회 및 투자자 데이터 조회
        minute_data = await get_minute_chart_data(code)
        investor_data = await get_investor_data(code)
        
        # 30분봉으로 집계
        candles_30min = aggregate_30min_candles(minute_data)
        
        return {
            "stock_code": code,
            "stock_name": stock_name,
            "data": candles_30min,
            "investor": investor_data,
            "updated_at": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health")
async def health_check():
    """서버 상태 확인"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "api_configured": bool(APP_KEY and APP_SECRET)
    }


# ============================================================
# 앱 실행 (개발 모드)
# ============================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
