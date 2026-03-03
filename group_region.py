import json
from pathlib import Path

# 定義目標分區與基礎關鍵字
REGIONS = [
    "基隆", "台北", "新北", "桃園", "新竹", "苗栗",
    "台中", "彰化", "南投", "雲林", "嘉義", "台南", "高雄",
    "屏東", "宜蘭", "花蓮", "台東", "澎湖", "金門", "馬祖", "連江"
]

# 各地區的中心經緯度
REGION_COORDS = {
    "基隆": (25.1276, 121.7392),
    "台北": (25.0330, 121.5654),
    "新北": (25.0113, 121.4618),
    "桃園": (24.9936, 121.3010),
    "新竹": (24.8138, 120.9675),
    "苗栗": (24.5602, 120.8214),
    "台中": (24.1477, 120.6736),
    "彰化": (24.0518, 120.5393),
    "南投": (23.9113, 120.6869),
    "雲林": (23.7093, 120.4313),
    "嘉義": (23.4801, 120.4491),
    "台南": (22.9997, 120.2270),
    "高雄": (22.6273, 120.3014),
    "屏東": (22.6685, 120.4856),
    "宜蘭": (24.7570, 121.7530),
    "花蓮": (23.9770, 121.6068),
    "台東": (22.7565, 121.1444),
    "澎湖": (23.5684, 119.5663),
    "金門": (24.4327, 118.3376),
    "馬祖": (26.1517, 119.9328),
    "連江": (26.1517, 119.9328),
}

def get_region(hotel: dict) -> str:
    """根據地址資訊找出飯店所屬的縣市地區"""
    addr = hotel.get("address", {})
    text = f"{addr.get('region', '')} {addr.get('locality', '')} {addr.get('street', '')}"
    
    # 正規劃台灣相關地名 (例如 臺北 -> 台北)
    text = text.replace("臺", "台")
    
    for r in REGIONS:
        if r in text:
            return r
            
    # 若地址未包含明確縣市，透過名稱或知名景點來推斷
    name = hotel.get("name", "").replace("臺", "台")
    fallback_text = text + " " + name
    
    mapping = {
        "小琉球": "屏東",
        "墾丁": "屏東",
        "恆春": "屏東",
        "綠島": "台東",
        "蘭嶼": "台東",
        "九份": "新北",
        "瑞芳": "新北",
        "日月潭": "南投",
        "埔里": "南投",
        "清境": "南投",
        "阿里山": "嘉義",
        "礁溪": "宜蘭",
        "羅東": "宜蘭",
        "南竿": "馬祖",
        "北竿": "馬祖",
        "莒光": "馬祖",
        "東引": "馬祖"
    }
    
    for key, val in mapping.items():
        if key in fallback_text:
            return val
            
    # 最後嘗試在飯店名稱中找尋縣市 (這可能會有一些誤判但也許能撈回一些)
    for r in REGIONS:
        if r in name:
            return r

    return "其他"

def main():
    base_dir = Path(__file__).parent / "data"
    desc_dir = base_dir / "desc"
    out_dir = base_dir / "regions"
    
    # 確保輸出目錄存在
    out_dir.mkdir(parents=True, exist_ok=True)
    
    hotels = []
    
    # 支援讀取 data/desc/hotels.json (如果存在)，否則讀取 data/desc/*.json
    hotels_json_path = desc_dir / "hotels.json"
    if hotels_json_path.exists():
        print(f"📄 發現 {hotels_json_path}，使用此檔案作為資料來源...")
        try:
            hotels = json.loads(hotels_json_path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"❌ 讀取 {hotels_json_path} 失敗: {e}")
            return
    else:
        print(f"📄 尚未發現 hotels.json，改為從 {desc_dir} 中讀取所有的 .json 檔案...")
        for p in desc_dir.glob("*.json"):
            try:
                hotel_data = json.loads(p.read_text(encoding="utf-8"))
                # 有些單一檔案可能就是一個 dict
                if isinstance(hotel_data, dict):
                    hotels.append(hotel_data)
                elif isinstance(hotel_data, list):
                    hotels.extend(hotel_data)
            except Exception:
                pass

    if not hotels:
        print("⚠️ 找不到任何飯店資料！")
        return
        
    print(f"✅ 總共讀取了 {len(hotels)} 筆飯店資料，開始分類...")
    
    # 將飯店分組
    grouped = {}
    for h in hotels:
        r = get_region(h)
        if r not in grouped:
            grouped[r] = []
        grouped[r].append(h)
        
    # 寫入分類後的結果
    for r, h_list in grouped.items():
        coords = REGION_COORDS.get(r, (0.0, 0.0))
        out_data = {
            "region": r,
            "lat": coords[0],
            "lng": coords[1],
            "hotels": h_list
        }
        
        out_path = out_dir / f"{r}.json"
        out_path.write_text(
            json.dumps(out_data, ensure_ascii=False, indent=2) + "\n", 
            encoding="utf-8"
        )
        print(f"   📂 產生分類: {r} (包含 {len(h_list)} 間飯店) -> {out_path.name}")
        
    print("🎉 分類完成！")

if __name__ == "__main__":
    main()
