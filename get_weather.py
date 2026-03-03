import argparse
import os
import sys
from datetime import datetime

import httpx
from dotenv import load_dotenv

# 載入環境變數
load_dotenv()

OPENWEATHERMAP_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY")

if not OPENWEATHERMAP_API_KEY:
    print("❌ 錯誤: 請在 .env 檔案中設定 OPENWEATHERMAP_API_KEY", file=sys.stderr)
    sys.exit(1)

# 常見地名對應的經緯度 (latitude, longitude)
CITY_COORDINATES = {
    "礁溪": (24.8228, 121.7719),
    "台東": (22.7565, 121.1444),
    "台北": (25.0330, 121.5654),
    "台中": (24.1477, 120.6736),
    "高雄": (22.6273, 120.3014),
    "屏東": (22.6685, 120.4856),
    "宜蘭": (24.7570, 121.7530),
    "花蓮": (23.9770, 121.6068),
}


def get_coordinates(city_name: str) -> tuple[float, float] | None:
    """取得城市的經緯度"""
    # 支援別名比對 (例如: "臺東" -> "台東")
    city_name_normalized = city_name.replace("臺", "台")
    for key, coords in CITY_COORDINATES.items():
        if key in city_name_normalized:
            return coords
    return None


import requests

def get_weather_forecast(lat: float, lon: float) -> dict | None:
    """使用 OpenWeatherMap 5 day / 3 hour forecast API 取得預測資料"""
    url = "https://api.openweathermap.org/data/2.5/forecast"
    params = {
        "lat": lat,
        "lon": lon,
        "appid": OPENWEATHERMAP_API_KEY,
        "units": "metric",  # 使用攝氏溫度
        "lang": "zh_tw",    # 繁體中文
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"❌ API 請求失敗: {e}", file=sys.stderr, flush=True)
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="取得目標地點的 5 天天氣預測。")
    parser.add_argument("location", type=str, help="地點名稱 (例如：礁溪、台東)")
    parser.add_argument(
        "time", 
        type=str, 
        nargs="?", 
        help="指定時間 (預設顯示未來幾天的概況)，格式可自訂但目前尚未實作精確篩選"
    )

    args = parser.parse_args()

    location = args.location
    target_time = args.time

    coords = get_coordinates(location)
    if not coords:
        print(f"❌ 錯誤: 找不到地點 '{location}' 的經緯度資訊。目前支援的地點有: {', '.join(CITY_COORDINATES.keys())}")
        sys.exit(1)

    lat, lon = coords
    print(f"📍 正在查詢 {location} (緯度: {lat}, 經度: {lon}) 的天氣預測...\n", flush=True)

    forecast_data = get_weather_forecast(lat, lon)
    
    if not forecast_data:
        sys.exit(1)

    print("=== 天氣預測 ===", flush=True)
    
    # 取前 40 筆 (5天 * 8筆)
    forecast_list = forecast_data.get("list", [])
    
    # 用來記錄已經輸出過的日期
    shown_dates = set()
    
    for item in forecast_list:
        dt_txt = item.get("dt_txt", "")
        # 解析出日期和時間
        dt = datetime.strptime(dt_txt, "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%Y-%m-%d")
        
        # 我們只挑選中午 12:00 或 15:00 左右的預測作為當天的代表
        if date_str not in shown_dates and dt.hour >= 9:
            temp = item["main"]["temp"]
            weather_desc = item["weather"][0]["description"]
            
            print(f"🕒 {date_str} ({dt.strftime('%H:%M')}): {weather_desc}, 氣溫 {temp:.1f}°C", flush=True)
            shown_dates.add(date_str)
            
    if target_time:
        print(f"\n[提示] 您指定了時間 '{target_time}'，但目前腳本預設顯示未來 5 天概況。")


if __name__ == "__main__":
    main()
