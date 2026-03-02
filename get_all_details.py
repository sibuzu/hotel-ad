"""
get_all_details.py
==================
讀取 data/hotel_desc.json，依序抓取每間飯店的詳細頁面 HTML。
- 自動跳過已下載的檔案（可中斷後繼續）
- 隨機延遲，避免被列入黑名單
- 顯示進度、預計完成時間

Usage:
    python get_all_details.py [--delay-min 30] [--delay-max 90]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright
from playwright_stealth import Stealth

# ──────────────────────────────────────────────
# 設定
# ──────────────────────────────────────────────

DATA_DIR = Path(__file__).parent / "data"
INPUT_JSON = DATA_DIR / "hotel_desc.json"
OUTPUT_DIR = DATA_DIR / "hotels"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


# ──────────────────────────────────────────────
# 工具函式
# ──────────────────────────────────────────────

def url_to_filename(url: str) -> str:
    """URL → 檔案名稱（取路徑最後一段）"""
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    filename = path.split("/")[-1]
    return filename or "unknown.html"


def fmt_duration(seconds: float) -> str:
    """將秒數格式化為人類可讀字串"""
    td = timedelta(seconds=int(seconds))
    h, rem = divmod(td.seconds, 3600)
    m, s = divmod(rem, 60)
    if td.days > 0:
        return f"{td.days}天 {h:02d}:{m:02d}:{s:02d}"
    return f"{h:02d}:{m:02d}:{s:02d}"


def print_progress(
    current: int,
    total: int,
    start_time: float,
    hotel_name: str,
    skipped: int,
) -> None:
    """印出進度條與預計完成時間"""
    elapsed = time.time() - start_time
    done = current  # 已完成（包含 skip 與實際下載）
    remaining = total - done

    # ETA 計算：只用實際花了時間的部分（done > 0 才算）
    if done > 0:
        avg_sec = elapsed / done
        eta_sec = avg_sec * remaining
        eta_str = fmt_duration(eta_sec)
        finish_at = datetime.now() + timedelta(seconds=eta_sec)
        finish_str = finish_at.strftime("%m/%d %H:%M")
    else:
        eta_str = "計算中..."
        finish_str = "--"

    pct = done / total * 100
    bar_len = 30
    filled = int(bar_len * done / total)
    bar = "█" * filled + "░" * (bar_len - filled)

    print(
        f"\n[{bar}] {done}/{total} ({pct:.1f}%)"
        f"  略過:{skipped}  耗時:{fmt_duration(elapsed)}"
        f"  剩餘:{eta_str}  預計完成:{finish_str}"
    )
    print(f"  ➡  {hotel_name}")


# ──────────────────────────────────────────────
# Playwright 抓取
# ──────────────────────────────────────────────

async def dismiss_popups(page) -> None:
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

    try:
        await page.keyboard.press("Escape")
        await asyncio.sleep(0.5)
    except Exception:
        pass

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
        except Exception:
            pass


async def fetch_and_save(page, url: str, output_path: Path) -> bool:
    """抓取頁面並存檔，回傳是否成功"""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=90000)

        # 等待初始渲染
        await asyncio.sleep(random.uniform(2.5, 4.5))

        await dismiss_popups(page)

        # 等待主要內容
        for sel in [
            '[data-testid="property-title"]',
            'h2[class*="pp-header__title"]',
            "#hotelTmpl",
            "#hp_hotel_name",
        ]:
            try:
                await page.wait_for_selector(sel, timeout=12000)
                print(f"  ✔ 主要內容就緒: {sel}")
                break
            except Exception:
                pass

        # 滾動觸發 lazy load
        for scroll_y in [800, 2000, 0]:
            await page.evaluate(
                f"window.scrollTo(0, Math.min({scroll_y}, document.body.scrollHeight))"
            )
            await asyncio.sleep(0.8)

        html = await page.content()
        output_path.write_text(html, encoding="utf-8")
        kb = output_path.stat().st_size / 1024
        print(f"  💾 已儲存 {output_path.name} ({kb:.0f} KB)")
        return True

    except Exception as e:
        print(f"  ❌ 失敗: {e}")
        return False


# ──────────────────────────────────────────────
# 主流程
# ──────────────────────────────────────────────

async def main(delay_min: float, delay_max: float) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 讀取 hotel_desc.json
    hotels = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    total = len(hotels)

    # 統計已下載 / 待下載
    pending = []
    skipped_init = 0
    for h in hotels:
        url = h.get("url", "")
        if not url:
            skipped_init += 1
            continue
        fname = url_to_filename(url)
        out = OUTPUT_DIR / fname
        if out.exists() and out.stat().st_size > 10_000:
            skipped_init += 1
        else:
            pending.append((h["name"], url, out))

    print("=" * 60)
    print(f"🏨 批次抓取飯店詳細頁面")
    print(f"   總共：{total} 間")
    print(f"   已下載（略過）：{skipped_init} 間")
    print(f"   待下載：{len(pending)} 間")
    print(f"   延遲設定：{delay_min}–{delay_max} 秒/間")
    if pending:
        est_avg = (delay_min + delay_max) / 2 + 20  # 20s for page load
        est_total = est_avg * len(pending)
        print(f"   預估總時間：{fmt_duration(est_total)}")
    print("=" * 60)

    if not pending:
        print("✅ 全部已下載完畢！")
        return

    stealth = Stealth(
        navigator_languages_override=("zh-TW", "zh", "en-US", "en"),
        navigator_platform_override="MacIntel",
    )

    start_time = time.time()
    success_count = 0
    fail_count = 0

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

        for idx, (name, url, out_path) in enumerate(pending, start=1):
            # 進度顯示（以所有 pending 計算）
            done_so_far = idx - 1  # 前 idx-1 已完成
            print_progress(
                current=skipped_init + done_so_far,
                total=total,
                start_time=start_time,
                hotel_name=f"[{idx}/{len(pending)}] {name}",
                skipped=skipped_init,
            )
            print(f"  🌐 {url}")

            ok = await fetch_and_save(page, url, out_path)
            if ok:
                success_count += 1
            else:
                fail_count += 1

            # 非最後一筆才延遲
            if idx < len(pending):
                delay = random.uniform(delay_min, delay_max)
                print(f"  ⏳ 等待 {delay:.0f} 秒後繼續...")
                await asyncio.sleep(delay)

        await browser.close()

    elapsed = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"✅ 批次完成！")
    print(f"   成功：{success_count} 間")
    print(f"   失敗：{fail_count} 間")
    print(f"   略過：{skipped_init} 間")
    print(f"   總耗時：{fmt_duration(elapsed)}")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="批次抓取 Booking.com 飯店詳細頁")
    parser.add_argument(
        "--delay-min",
        type=float,
        default=30.0,
        help="每間飯店之間的最小延遲秒數（預設 30）",
    )
    parser.add_argument(
        "--delay-max",
        type=float,
        default=90.0,
        help="每間飯店之間的最大延遲秒數（預設 90）",
    )
    args = parser.parse_args()
    asyncio.run(main(args.delay_min, args.delay_max))
