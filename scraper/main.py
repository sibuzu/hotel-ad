"""
hotel-ad 爬蟲 - booking.com 台灣飯店資料收集工具
===============================================
- 目標：Taiwan 評分 9+ 飯店
- 開發模式：只抓前 10 筆飯店
- 輸出：data/hotels.json
"""

import asyncio
import json
import random
import re
import time
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from playwright_stealth import Stealth

# ──────────────────────────────────────────────
# 設定
# ──────────────────────────────────────────────

# 開發模式：只抓前 10 筆
DEV_LIMIT = 10

# 輸出路徑
OUTPUT_PATH = Path(__file__).parent.parent / "data" / "hotels.json"

# Booking.com 台灣 + 評分 9+ 的搜尋路徑
# dest_id=206 = Taiwan（注意：218 是吐瓦魯 Tuvalu）
# 需要帶入日期才能顯示飯店列表
BOOKING_SEARCH_URL = (
    "https://www.booking.com/searchresults.zh-tw.html"
    "?dest_type=country&dest_id=206"
    "&checkin=2026-04-05&checkout=2026-04-07"
    "&group_adults=2&no_rooms=1&group_children=0"
    "&nflt=review_score%3D90"
    "&lang=zh-tw"
    "&selected_currency=TWD"
)

# User-Agent（模擬正常 Chrome）
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


# ──────────────────────────────────────────────
# 工具函式
# ──────────────────────────────────────────────

async def random_delay(min_sec: float = 2.0, max_sec: float = 5.0):
    """隨機等待，降低被封鎖風險"""
    delay = random.uniform(min_sec, max_sec)
    print(f"  ⏳ 等待 {delay:.1f} 秒...")
    await asyncio.sleep(delay)


def get_elevation(lat: float, lon: float) -> float | None:
    """透過 Open-Meteo Elevation API 取得海拔高度（公尺）"""
    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/elevation",
            params={"latitude": lat, "longitude": lon},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        elev = data.get("elevation")
        if isinstance(elev, list) and elev:
            return elev[0]
        return elev
    except Exception as e:
        print(f"  ⚠️  海拔查詢失敗: {e}")
        return None


# ──────────────────────────────────────────────
# 列表頁：取得飯店連結
# ──────────────────────────────────────────────

async def dismiss_popups(page):
    """嘗試關閉常見彈窗（Genius登入、Cookie同意、Newsletter等）"""
    # Cookie 同意
    for sel in ['button[id*="accept"]', 'button[data-testid="accept-cookie"]',
                '#onetrust-accept-btn-handler']:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await asyncio.sleep(1)
                print("  ✔ 關閉 Cookie 彈窗")
                break
        except Exception:
            pass

    # Genius / 登入 / Newsletter popup — 按 Escape 或點 X
    try:
        await page.keyboard.press("Escape")
        await asyncio.sleep(0.5)
    except Exception:
        pass

    # 嘗試點擊 close/dismiss 按鈕
    close_sels = [
        'button[aria-label="關閉"]',
        'button[aria-label="Close"]',
        'button[data-testid="header-close-button"]',
        '.modal-close',
        '[data-testid="dismiss-button"]',
    ]
    for sel in close_sels:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await asyncio.sleep(0.5)
                print(f"  ✔ 關閉彈窗: {sel}")
        except Exception:
            pass


async def get_hotel_links(page, limit: int = DEV_LIMIT) -> list[dict]:
    """爬取搜尋結果列表，取得前 limit 筆飯店的名稱與 URL"""
    print(f"\n📋 載入搜尋列表頁...")
    await page.goto(BOOKING_SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
    await random_delay(3, 5)

    # 關閉彈窗
    await dismiss_popups(page)

    # 等待飯店卡片出現（最多 30 秒）
    print("  ⌛ 等待飯店卡片載入...")
    try:
        await page.wait_for_selector('[data-testid="property-card"]', timeout=30000)
        print("  ✔ 飯店卡片已出現")
    except Exception:
        print("  ⚠️  等待逾時，嘗試繼續...")

    hotels = []
    seen_urls = set()
    scroll_attempts = 0

    while len(hotels) < limit and scroll_attempts < 20:
        await dismiss_popups(page)

        # 取得目前頁面上的飯店卡片
        cards = await page.query_selector_all('[data-testid="property-card"]')
        print(f"  📦 目前偵測到 {len(cards)} 張卡片")

        for card in cards:
            if len(hotels) >= limit:
                break

            # 取得連結
            link_el = await card.query_selector('[data-testid="title-link"]')
            if not link_el:
                link_el = await card.query_selector('a[href*="/hotel/"]')
            if not link_el:
                continue

            href = await link_el.get_attribute("href")
            if not href:
                continue

            # 正規化 URL
            if href.startswith("/"):
                href = "https://www.booking.com" + href
            # 移除 tracking 參數（保留乾淨 URL）
            clean_url = re.sub(r'\?.*$', '', href)
            if not clean_url or clean_url in seen_urls:
                continue
            seen_urls.add(clean_url)

            # 取得名稱
            title_el = await card.query_selector('[data-testid="title"]')
            name = (await title_el.inner_text()).strip() if title_el else "未知飯店"

            hotels.append({"name": name, "url": clean_url})
            print(f"  ✅ [{len(hotels):02d}] {name}")

        if len(hotels) >= limit:
            break

        # 滾動到底部載入更多
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await random_delay(2, 3)
        scroll_attempts += 1

    print(f"\n共找到 {len(hotels)} 間飯店（目標: {limit}）")
    return hotels[:limit]


# ──────────────────────────────────────────────
# 詳細頁：取得飯店完整資料
# ──────────────────────────────────────────────

def extract_lat_lon(html: str) -> tuple[float | None, float | None]:
    """從 HTML 提取經緯度（JSON-LD / meta / 內嵌 JS）"""
    # 方法 1: JSON-LD
    match = re.search(
        r'"latitude"\s*:\s*([-\d.]+).*?"longitude"\s*:\s*([-\d.]+)',
        html, re.DOTALL
    )
    if match:
        return float(match.group(1)), float(match.group(2))

    # 方法 2: b_lat / b_lon 變數（booking.com 內建 JS）
    match = re.search(r'b_lat\s*=\s*([-\d.]+)', html)
    lat = float(match.group(1)) if match else None
    match = re.search(r'b_lon\s*=\s*([-\d.]+)', html)
    lon = float(match.group(1)) if match else None
    if lat and lon:
        return lat, lon

    # 方法 3: data-coords
    match = re.search(r'data-coords\s*=\s*["\']?([-\d.]+),([-\d.]+)', html)
    if match:
        return float(match.group(1)), float(match.group(2))

    return None, None


async def scrape_hotel_detail(page, hotel: dict) -> dict:
    """爬取單一飯店詳細頁資料"""
    url = hotel["url"]
    print(f"\n🏨 爬取: {hotel['name']}")
    print(f"   URL: {url}")

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await random_delay(2, 4)

        html = await page.content()
        soup = BeautifulSoup(html, "lxml")

        # ── 名稱 ──
        name_el = soup.select_one('h2[class*="pp-header__title"]') or \
                  soup.select_one('h1[class*="hotel-name"]') or \
                  soup.select_one('[data-testid="property-title"]') or \
                  soup.select_one('h2.hp__hotel-name') or \
                  soup.select_one('h2.hotel_name_new')
        name = name_el.get_text(strip=True) if name_el else hotel["name"]

        # ── 城市/區域 ──
        location_el = soup.select_one('[data-testid="property-breadcrumb"]') or \
                      soup.select_one('.hp_address_subtitle') or \
                      soup.select_one('[class*="breadcrumb"]')
        location = ""
        if location_el:
            parts = [a.get_text(strip=True) for a in location_el.select("a, span, li")]
            # 取城市+區域（通常是後幾個節點，過濾掉國家名）
            parts = [p for p in parts if p and p not in ("台灣", "Taiwan", "首頁")]
            location = " / ".join(parts[-3:]) if parts else ""

        if not location:
            # fallback: 地址欄位
            addr_el = soup.select_one('.hp_address_subtitle') or \
                      soup.select_one('[data-testid="real-address"]')
            location = addr_el.get_text(strip=True) if addr_el else ""

        # ── 經緯度 ──
        lat, lon = extract_lat_lon(html)
        print(f"   📍 位置: {location}, lat={lat}, lon={lon}")

        # ── 海拔（呼叫 Open-Meteo） ──
        elevation = None
        if lat and lon:
            elevation = get_elevation(lat, lon)
            print(f"   🏔  海拔: {elevation} 公尺")

        # ── 描述 ──
        desc_el = soup.select_one('#property_description_content') or \
                  soup.select_one('[data-testid="property-description"]') or \
                  soup.select_one('.hp_desc_main_content') or \
                  soup.select_one('.hotel_description_wrapper_exp')
        description = ""
        if desc_el:
            description = desc_el.get_text(separator="\n", strip=True)

        # ── 設施與服務 ──
        facilities = []
        # 設施區塊
        facility_sections = soup.select('[data-testid="facilities-block"] li') or \
                            soup.select('.important_facility') or \
                            soup.select('[class*="hotel-facilities"] li') or \
                            soup.select('.facilitiesChecklist li')
        for el in facility_sections:
            text = el.get_text(strip=True)
            if text:
                facilities.append(text)

        # 如果沒抓到，嘗試 property-most-popular-facilities
        if not facilities:
            fac_els = soup.select('.hp_desc_important_facilities span') or \
                      soup.select('[data-testid="property-most-popular-facilities"] li')
            facilities = [el.get_text(strip=True) for el in fac_els if el.get_text(strip=True)]

        print(f"   🛎  設施數量: {len(facilities)}")

        # ── 評分 ──
        rating = None
        rating_el = soup.select_one('[data-testid="review-score-right-component"] .ac4a7896c7') or \
                    soup.select_one('[data-testid="review-score"] .b5cd09854e') or \
                    soup.select_one('.review-score-badge') or \
                    soup.select_one('.bui-review-score__badge') or \
                    soup.select_one('[class*="review-score-badge"]')
        if rating_el:
            try:
                rating_text = rating_el.get_text(strip=True).replace(",", ".")
                rating = float(re.search(r'[\d.]+', rating_text).group())
            except Exception:
                pass

        # fallback: 找 JSON-LD 評分
        if rating is None:
            match = re.search(r'"ratingValue"\s*:\s*([\d.]+)', html)
            if match:
                rating = float(match.group(1))

        print(f"   ⭐ 評分: {rating}")

        # ── 周圍地區 ──
        surroundings = ""
        surr_el = soup.select_one('[data-testid="poi-block"]') or \
                  soup.select_one('.hotel_description_wrapper_exp .summary') or \
                  soup.select_one('#surroundings') or \
                  soup.select_one('[class*="surroundings"]') or \
                  soup.select_one('.hp_location_block')
        if surr_el:
            surroundings = surr_el.get_text(separator="\n", strip=True)

        # fallback: nearby transport
        if not surroundings:
            transport_els = soup.select('.hp_location__transport') or \
                            soup.select('[data-testid="distance-poi"] span')
            if transport_els:
                surroundings = "\n".join(el.get_text(strip=True) for el in transport_els[:10])

        result = {
            "name": name,
            "location": location,
            "latitude": lat,
            "longitude": lon,
            "elevation": elevation,
            "description": description,
            "facilities": facilities,
            "rating": rating,
            "surroundings": surroundings,
            "url": url,
        }
        return result

    except Exception as e:
        print(f"  ❌ 爬取失敗: {e}")
        return {
            "name": hotel["name"],
            "url": url,
            "error": str(e),
        }


# ──────────────────────────────────────────────
# 主流程
# ──────────────────────────────────────────────

async def main():
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("🏨 Hotel-Ad 爬蟲啟動")
    print(f"   目標：Booking.com 台灣飯店（評分 9+）")
    print(f"   模式：開發（前 {DEV_LIMIT} 筆）")
    print("=" * 60)

    stealth = Stealth(
        navigator_languages_override=("zh-TW", "zh", "en-US", "en"),
        navigator_platform_override="MacIntel",
    )

    # Stealth.use_async() 包覆 async_playwright()
    async with stealth.use_async(async_playwright()) as p:
        browser = await p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=USER_AGENT,
            locale="zh-TW",
            timezone_id="Asia/Taipei",
            viewport={"width": 1280, "height": 900},
            extra_http_headers={
                "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )
        page = await context.new_page()

        # 第一步：取得飯店清單
        hotel_list = await get_hotel_links(page, limit=DEV_LIMIT)

        if not hotel_list:
            print("❌ 未找到任何飯店，請檢查搜尋 URL 或手動操作瀏覽器")
            await browser.close()
            return

        # 第二步：爬取每間飯店詳細資料
        hotels_data = []
        for i, hotel in enumerate(hotel_list, 1):
            print(f"\n[{i}/{len(hotel_list)}] " + "─" * 40)
            detail = await scrape_hotel_detail(page, hotel)
            hotels_data.append(detail)

            # 每筆之間隨機暫停（降低封鎖風險）
            if i < len(hotel_list):
                await random_delay(3, 6)

        await browser.close()

    # 第三步：儲存 JSON
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(hotels_data, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print(f"✅ 完成！共 {len(hotels_data)} 筆飯店資料")
    print(f"📄 儲存至：{OUTPUT_PATH}")
    print("=" * 60)

    # 簡易摘要
    for h in hotels_data:
        name = h.get('name', '?')
        rating = h.get('rating', '?')
        lat = h.get('latitude', '?')
        lon = h.get('longitude', '?')
        elev = h.get('elevation', '?')
        print(f"  {name} | 評分:{rating} | lat:{lat} lon:{lon} | 海拔:{elev}m")


if __name__ == "__main__":
    asyncio.run(main())
