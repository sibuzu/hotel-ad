"""
get_hotel_details.py
====================
給定一個 Booking.com 飯店頁面 URL，使用 Playwright + Stealth 抓取頁面 HTML，
並儲存至 data/hotels/<filename>.html

Usage:
    python get_hotel_details.py <url>

Example:
    python get_hotel_details.py https://www.booking.com/hotel/tw/lulumumu-ru-mu-yi-lan.zh-tw.html
"""

from __future__ import annotations

import asyncio
import random
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright
from playwright_stealth import Stealth

# ──────────────────────────────────────────────
# 設定
# ──────────────────────────────────────────────

OUTPUT_DIR = Path(__file__).parent / "data" / "hotels"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


# ──────────────────────────────────────────────
# 工具函式
# ──────────────────────────────────────────────

async def random_delay(min_sec: float = 2.0, max_sec: float = 5.0) -> None:
    """隨機等待，降低被封鎖風險"""
    delay = random.uniform(min_sec, max_sec)
    print(f"  ⏳ 等待 {delay:.1f} 秒...")
    await asyncio.sleep(delay)


def url_to_filename(url: str) -> str:
    """
    將 URL 轉換成安全的檔案名稱。
    例：https://www.booking.com/hotel/tw/lulumumu-ru-mu-yi-lan.zh-tw.html
        → lulumumu-ru-mu-yi-lan.zh-tw.html
    """
    parts = urlsplit(url)
    # 取路徑最後一段
    path = parts.path.rstrip("/")
    filename = path.split("/")[-1]
    if not filename:
        # fallback: 用 netloc+path 清理後當名稱
        filename = re.sub(r"[^a-zA-Z0-9._-]", "_", parts.netloc + parts.path)
    return filename


async def dismiss_popups(page) -> None:
    """嘗試關閉常見彈窗（Cookie、Genius 登入、Newsletter 等）"""
    # Cookie 同意
    for sel in [
        'button[id*="accept"]',
        'button[data-testid="accept-cookie"]',
        "#onetrust-accept-btn-handler",
    ]:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await asyncio.sleep(1)
                print("  ✔ 關閉 Cookie 彈窗")
                break
        except Exception:
            pass

    # Escape 關閉 modal
    try:
        await page.keyboard.press("Escape")
        await asyncio.sleep(0.5)
    except Exception:
        pass

    # 嘗試點擊各種 close 按鈕
    for sel in [
        'button[aria-label="關閉"]',
        'button[aria-label="Close"]',
        'button[data-testid="header-close-button"]',
        ".modal-close",
        '[data-testid="dismiss-button"]',
    ]:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await asyncio.sleep(0.5)
                print(f"  ✔ 關閉彈窗: {sel}")
        except Exception:
            pass


async def fetch_hotel_page(url: str) -> str:
    """使用 Playwright + Stealth 抓取飯店頁面 HTML"""
    stealth = Stealth(
        navigator_languages_override=("zh-TW", "zh", "en-US", "en"),
        navigator_platform_override="MacIntel",
    )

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

        print(f"🌐 前往：{url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=90000)
        await random_delay(3, 5)

        # 關閉彈窗
        await dismiss_popups(page)

        # 等待主要內容出現（飯店名稱或描述）
        print("  ⌛ 等待頁面內容載入...")
        selectors_to_wait = [
            '[data-testid="property-title"]',
            'h2[class*="pp-header__title"]',
            '#hotelTmpl',
            '#hp_hotel_name',
        ]
        for sel in selectors_to_wait:
            try:
                await page.wait_for_selector(sel, timeout=15000)
                print(f"  ✔ 偵測到主要內容: {sel}")
                break
            except Exception:
                pass

        # 稍作滾動讓懶加載內容出現
        await page.evaluate("window.scrollTo(0, Math.min(800, document.body.scrollHeight))")
        await asyncio.sleep(1)
        await page.evaluate("window.scrollTo(0, Math.min(2000, document.body.scrollHeight))")
        await asyncio.sleep(1)
        await page.evaluate("window.scrollTo(0, 0)")
        await asyncio.sleep(0.5)

        html = await page.content()
        await browser.close()

    return html


async def main(url: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    filename = url_to_filename(url)
    output_path = OUTPUT_DIR / filename

    print("=" * 60)
    print("🏨 Hotel Detail 抓取工具")
    print(f"   URL:    {url}")
    print(f"   輸出:   {output_path}")
    print("=" * 60)

    html = await fetch_hotel_page(url)

    output_path.write_text(html, encoding="utf-8")

    print(f"\n✅ 完成！HTML 已儲存至：{output_path}")
    print(f"   檔案大小：{output_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python get_hotel_details.py <url>")
        print("Example:")
        print(
            "  python get_hotel_details.py "
            "https://www.booking.com/hotel/tw/lulumumu-ru-mu-yi-lan.zh-tw.html"
        )
        sys.exit(1)

    target_url = sys.argv[1]
    asyncio.run(main(target_url))
