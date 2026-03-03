1. write group_region.py
2. read data/desc/hotels.json
3. group by region (台北, 新北, 台中, 台南, 高雄, 屏東, 宜蘭, 花蓮, 台東, ...)
4. output data/regions/台北.json, data/regions/新北.json, ...
5. output json format
{
    "region": "台北",
    "lat": 25.0330,
    "lng": 121.5654,
    "hotels": [
      {  
        "hotel_id": "11049977",
        "name": "2B1bLDK Zhongxiao Dunhua, Ultra Center City • 2房1衛 客廳廚房 忠孝敦化 黃金地段市中心",
        "url": "https://www.booking.com/hotel/tw/2b1bldk-zhongxiao-dunhua-ultra-center-city-2fang-1wei-ke-ting-chu-fang-zhong-xia.zh-tw.html",
        "lang": "zh-tw",
        "address": {
          "street": "台北大安區Lane 177, Section 1, Dunhua South Road37",
          "locality": "37 Lane 177, Section 1, Dunhua South Road",
          "region": "台北地區",
          "country": "臺灣",
          "postal_code": "106"
        },
        "latitude": 25.0431584,
        "longitude": 121.5513837,
        "score": 9.0,
        "review_count": 1,
        "description": "2B1bLDK Zhongxiao Dunhua, Ultra Center City • 2房1衛客廳廚房忠孝敦化黃金地段市中心地理位置很好，位於台北中心，設有陽台。住宿距離台北小巨蛋 1.1 公里，設有全館 WiFi（免費）。 這間空調公寓有 2 間臥室、起居室，廚房設備齊全且附冰箱，以及 1 間附沖洗座和免費盥洗用品的衛浴。這間公寓提供毛巾和寢具。 2B1bLDK Zhongxiao Dunhua, Ultra Center City • 2房1衛客廳廚房忠孝敦化黃金地段市中心距離遼寧夜市 1.6 公里，距離通化夜市 1.7 公里。台北松山機場距離住宿 2 公里。",
        "amenities": [
          "免費無線網路",
          "禁菸客房",
          "電梯",
          "行李寄存",
          "私人衛浴",
          "陽台",
          "空調",
          "洗衣機",
          "平面電視",
          "廚房",
          "浴缸或淋浴",
          "餐桌",
          "清潔用品",
          "爐台",
          "烤箱",
          "烘衣機",
          "廚房用具",
          "微波爐",
          "冰箱",
          "床單",
          "衣櫃或衣櫥",
          "衛生紙",
          "毛巾",
          "沖洗座",
          "拖鞋",
          "廁所",
          "免費盥洗用品",
          "吹風機",
          "用餐區",
          "沙發",
          "休息區",
          "書桌",
          "有線頻道",
          "電視",
          "床邊插座",
          "暖氣",
          "燙衣設備",
          "熨斗",
          "建築物中的獨立公寓",
          "全面禁菸",
          "滅火器",
          "偵煙探測器",
          "英語",
          "中文"
        ]
      }, ...
    ]
}