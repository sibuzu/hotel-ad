"""
web/routers/suggest.py - 飯店推薦 API
"""
import json
import os
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# 讓 web 子模組能找到專案根目錄下的模組
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import requests as req_lib
from suggest_hotel import (
    DATA_DIR,
    MAX_HOTELS_TO_LLM,
    build_hotel_summary,
    client,
    get_weather_from_api,
    load_region_data,
)

router = APIRouter(prefix="/api", tags=["suggest"])

REGIONS = [
    "基隆", "台北", "新北", "桃園", "新竹", "苗栗",
    "台中", "彰化", "南投", "雲林", "嘉義", "台南", "高雄",
    "屏東", "宜蘭", "花蓮", "台東", "澎湖", "金門", "馬祖",
]


@router.get("/regions")
def list_regions():
    """回傳可用的地區清單"""
    available = {p.stem for p in DATA_DIR.glob("*.json")}
    return {"regions": [r for r in REGIONS if r in available]}


@router.get("/weather/{region}")
def get_weather(region: str):
    """取得指定地區的 5 天天氣預測"""
    region = region.replace("臺", "台")
    region_data = load_region_data(region)
    lat = region_data.get("lat", 0)
    lng = region_data.get("lng", 0)
    try:
        weather = get_weather_from_api(lat, lng)
    except SystemExit:
        raise HTTPException(status_code=503, detail="無法取得天氣資料")
    return {"weather": weather}


class SuggestRequest(BaseModel):
    region: str
    weather: str  # 天氣描述（可已含多行）


@router.post("/suggest")
def suggest(req: SuggestRequest):
    """取得推薦飯店與廣告文案"""
    region = req.region.replace("臺", "台")
    region_data = load_region_data(region)
    hotels = region_data.get("hotels", [])

    if not hotels:
        raise HTTPException(status_code=404, detail=f"{region} 沒有飯店資料")

    # 依評分排序，取 Top N 傳給 LLM
    sorted_hotels = sorted(hotels, key=lambda h: h.get("score", 0), reverse=True)
    candidate_hotels = sorted_hotels[:MAX_HOTELS_TO_LLM]
    hotel_list_json = json.dumps(
        [build_hotel_summary(h) for h in candidate_hotels],
        ensure_ascii=False,
        indent=2,
    )

    weather_description = req.weather
    system_prompt = "你是一位台灣旅遊達人，擅長根據天氣推薦合適的住宿，並撰寫吸引人的廣告文案。請以繁體中文回答。"
    hotel_prompt = f"以下是 {region} 地區部分飯店的資料：\n{hotel_list_json}"
    user_prompt = f"""
目前地區：{region}
天氣狀況：{weather_description}

任務：從以上飯店中，挑選出**最適合在此天氣下入住**的 5 間飯店。
考量天氣因素（例如下雨時室內設施重要、晴天時適合海景等），選出最有特色的飯店。
並且為每間飯店**各別**撰寫一則吸引人的廣告文案。

每則 ad 文案需要：
- 繁體中文
- 帶有溫度與情緒的描述，突顯該飯店在此天氣下的優勢
- 使用 Emoji 增加視覺效果
- 字數約 150～250 字

回傳的 JSON 格式如下（嚴格按照此格式，不要有其他文字）：
{{
  "hotels": [
    {{"hotel_id": "...", "name": "...", "url": "...", "ad": "..."}},
    {{"hotel_id": "...", "name": "...", "url": "...", "ad": "..."}},
    {{"hotel_id": "...", "name": "...", "url": "...", "ad": "..."}},
    {{"hotel_id": "...", "name": "...", "url": "...", "ad": "..."}},
    {{"hotel_id": "...", "name": "...", "url": "...", "ad": "..."}}
  ]
}}
"""

    try:
        response = client.chat.completions.create(
            model="openai/gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": hotel_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"LLM 呼叫失敗: {e}")

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = "\n".join(raw.split("\n")[1:-1])

    try:
        result = json.loads(raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM 回傳 JSON 解析失敗: {e}\n{raw}")

    return {
        "region": region,
        "weather_description": weather_description,
        "hotels": result.get("hotels", []),
    }
