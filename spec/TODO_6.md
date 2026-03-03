1. write suggest_hotel.py [-w <weather_description>] <region> 
2. 根據 region 讀取 data/regions/<region>.json
3. 若是沒有 -w 參數，則依 region 的 lat, lng ，用 openweathermap API 取得天氣預測，若有則直接使用其 weather_description
4. 使用 openroute API (OPENROUTER_API_KEY in .env) 的 "openai/gpt-4o-mini" model，找出依其天氣，從<region>.json中挑選出最適合的 5 個 hotels，並根據飯店的特色，寫一則吸引人的 FB 廣告文案。 
5. output json 格式如下：
{
    "region": "<region>",
    "weather_description": "<weather_description>",
    "hotels": [
        {
            "hotel_id": "<hotel_id>",
            "name": "<hotel_name>",
            "url": "<url>",
            "fb_ad": "<fb_ad>"
        }
    ]
}