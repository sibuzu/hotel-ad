"""
suggest_hotel.py - 依天氣條件推薦飯店並生成 FB 廣告文案

用法:
    python suggest_hotel.py <地區>
    python suggest_hotel.py -w "下大雨、氣溫 18 度" 宜蘭
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv
from openai import OpenAI

# 載入環境變數
load_dotenv()

OPENWEATHERMAP_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not OPENWEATHERMAP_API_KEY:
    print("❌ 錯誤: 請在 .env 中設定 OPENWEATHERMAP_API_KEY", file=sys.stderr)
    sys.exit(1)

if not OPENROUTER_API_KEY:
    print("❌ 錯誤: 請在 .env 中設定 OPENROUTER_API_KEY", file=sys.stderr)
    sys.exit(1)

# OpenRouter client (相容 OpenAI SDK)
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)

DATA_DIR = Path(__file__).parent / "data" / "regions"

MAX_HOTELS_TO_LLM = 50  # 避免 token 超限，最多傳 50 間


def load_region_data(region: str) -> dict:
    """讀取指定地區的飯店資料"""
    filepath = DATA_DIR / f"{region}.json"
    if not filepath.exists():
        available = [p.stem for p in DATA_DIR.glob("*.json")]
        print(
            f"❌ 找不到地區 '{region}' 的資料。\n可用地區: {', '.join(sorted(available))}",
            file=sys.stderr,
        )
        sys.exit(1)

    return json.loads(filepath.read_text(encoding="utf-8"))


def get_weather_from_api(lat: float, lng: float) -> str:
    """透過 OpenWeatherMap API 取得未來 5 天早上 10:00 的天氣摘要（共 5 筆）"""
    url = "https://api.openweathermap.org/data/2.5/forecast"
    params = {
        "lat": lat,
        "lon": lng,
        "appid": OPENWEATHERMAP_API_KEY,
        "units": "metric",
        "lang": "zh_tw",
        # 不限 cnt，取完整 5 天 40 筆資料
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
    except Exception as e:
        print(f"❌ 天氣 API 請求失敗: {e}", file=sys.stderr)
        sys.exit(1)

    items = data.get("list", [])

    # 找出每天最接近 10:00 的一筆（API 時間為 UTC，加 8 小時轉台灣時間）
    from collections import defaultdict
    day_candidates: dict[str, list] = defaultdict(list)
    for item in items:
        # dt_txt 是 UTC 時間，加 8 小時換算為台灣時間
        dt_utc = datetime.strptime(item["dt_txt"], "%Y-%m-%d %H:%M:%S")
        dt_tw = dt_utc.replace(hour=(dt_utc.hour + 8) % 24)
        date_str = dt_utc.strftime("%Y-%m-%d")  # 用 UTC date 作為 key 避免跨日混亂
        day_candidates[date_str].append((dt_tw.hour, item))

    # 從每天的資料中取最接近 10:00 的一筆，最多 5 天
    result_lines: list[str] = []
    for date_str in sorted(day_candidates.keys())[:5]:
        candidates = day_candidates[date_str]
        # 選最接近 10:00 的一筆
        _, best_item = min(candidates, key=lambda x: abs(x[0] - 10))
        desc = best_item["weather"][0]["description"]
        temp = best_item["main"]["temp"]
        result_lines.append(f"{date_str} 10:00 {desc}、氣溫 {temp:.0f}°C")

    if result_lines:
        return "\n".join(result_lines)

    return "天氣良好"


def build_hotel_summary(hotel: dict) -> dict:
    """精簡飯店資料，只保留 LLM 需要的欄位"""
    return {
        "hotel_id": hotel.get("hotel_id", ""),
        "name": hotel.get("name", ""),
        "url": hotel.get("url", ""),
        "score": hotel.get("score", 0),
        "description": hotel.get("description", "")[:300],  # 限制描述長度
        "amenities": hotel.get("amenities", [])[:20],  # 最多 20 個設施
    }


def select_hotels_and_generate_ad(
    region: str, weather_description: str, hotels: list[dict]
) -> list[dict]:
    """
    呼叫 OpenRouter API:
    1. 選出最適合天氣的 5 間飯店
    2. 每間飯店各自生成一則 FB 廣告文案
    返回: selected_hotels (每筆含 hotel_id, name, url, fb_ad)
    """
    # 限制傳入 LLM 的飯店數量，依評分排序取 Top N
    sorted_hotels = sorted(hotels, key=lambda h: h.get("score", 0), reverse=True)
    candidate_hotels = sorted_hotels[:MAX_HOTELS_TO_LLM]

    hotel_list_json = json.dumps(
        [build_hotel_summary(h) for h in candidate_hotels],
        ensure_ascii=False,
        indent=2,
    )

    system_prompt = "你是一位台灣旅遊達人，擅長根據天氣推薦合適的住宿，並撰寫吸引人的 Facebook 廣告文案。請以繁體中文回答。"

    user_prompt = f"""
目前地區：{region}
天氣狀況：{weather_description}

任務：從以上飯店中，挑選出**最適合在「{weather_description}」天氣下入住**的 5 間飯店。
考量天氣因素（例如下雨時室內設施重要、晴天時適合海景等），選出最有特色的飯店。
并且為每間飯店**各別**撰寫一則吸引人的廣告文案。

每則 ad 文案需要：
- 繁體中文
- 帶有溫度與情緒的描述，突顯該飯店在此天氣下的優勢
- 使用 Emoji 增加視覺效果
- 字數約 150～250 字

回傳的 JSON 格式如下（嚴格按照此格式，不要縮排外的多餘文字）：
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

    hotel_prompt = f"以下是 {region} 地區部分飯店的資料：\n{hotel_list_json}"

    print("🤖 正在呼叫 AI 模型選出推薦飯店並生成廣告文案...", flush=True)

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
        print(f"❌ OpenRouter API 呼叫失敗: {e}", file=sys.stderr)
        sys.exit(1)

    raw_content = response.choices[0].message.content.strip()

    # 嘗試解析 JSON（有時 LLM 會包 ```json ... ``` 的 code block）
    if raw_content.startswith("```"):
        lines = raw_content.split("\n")
        raw_content = "\n".join(lines[1:-1])

    try:
        result = json.loads(raw_content)
    except json.JSONDecodeError as e:
        print(f"❌ 無法解析 LLM 回傳的 JSON: {e}", file=sys.stderr)
        print(f"原始回應:\n{raw_content}", file=sys.stderr)
        sys.exit(1)

    return result.get("hotels", [])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="依天氣條件推薦飯店，並生成廣告文案。"
    )
    parser.add_argument("region", type=str, help="地區名稱 (例如：宜蘭、台東、屏東)")
    parser.add_argument(
        "-w",
        "--weather",
        type=str,
        default=None,
        help="天氣描述 (例如：'下大雨、氣溫 18 度')，若省略則自動呼叫 OpenWeatherMap API 查詢",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="輸出 JSON 檔案路徑 (省略則印至 stdout)",
    )

    args = parser.parse_args()
    region = args.region.replace("臺", "台")

    # 1. 載入地區飯店資料
    print(f"📂 載入 {region} 的飯店資料...", flush=True)
    region_data = load_region_data(region)
    hotels = region_data.get("hotels", [])

    if not hotels:
        print(f"⚠️ {region} 沒有任何飯店資料。", file=sys.stderr)
        sys.exit(1)

    print(f"   共 {len(hotels)} 間飯店", flush=True)

    # 2. 取得天氣資訊
    if args.weather:
        weather_description = args.weather
        print(f"🌤  使用指定天氣：{weather_description}", flush=True)
    else:
        lat = region_data.get("lat", 0)
        lng = region_data.get("lng", 0)
        print(f"🌐 查詢 {region} (lat={lat}, lng={lng}) 的天氣...", flush=True)
        weather_description = get_weather_from_api(lat, lng)
        print(f"   天氣預測：{weather_description}", flush=True)

    # 3. 透過 LLM 選出飯店 + 生成各別廣告
    selected_hotels = select_hotels_and_generate_ad(
        region, weather_description, hotels
    )

    # 4. 組合輸出 JSON
    output_data = {
        "region": region,
        "weather_description": weather_description,
        "hotels": selected_hotels,
    }

    output_json = json.dumps(output_data, ensure_ascii=False, indent=2)

    if args.output:
        Path(args.output).write_text(output_json + "\n", encoding="utf-8")
        print(f"✅ 已輸出至 {args.output}", flush=True)
    else:
        print("\n" + "=" * 60, flush=True)
        print(output_json, flush=True)


if __name__ == "__main__":
    main()
