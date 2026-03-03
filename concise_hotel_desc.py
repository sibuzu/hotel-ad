"""
concise_hotel_desc.py
=====================
解析單一飯店 HTML 檔，提取重要資訊並輸出為精簡 JSON。

Usage:
    python concise_hotel_desc.py <hotel.html>

Example:
    python concise_hotel_desc.py data/hotels/lulumumu-ru-mu-yi-lan.zh-tw.html
    → output: data/desc/lulumumu-ru-mu-yi-lan.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

# ──────────────────────────────────────────────
# 輸出目錄
# ──────────────────────────────────────────────

OUTPUT_DIR = Path(__file__).parent / "data" / "desc"


# ──────────────────────────────────────────────
# 工具函式
# ──────────────────────────────────────────────

def _clean(text: str) -> str:
    """清除多餘空白"""
    return " ".join(text.split()).strip()


def _html_to_filename(html_path: Path) -> str:
    """lulumumu-ru-mu-yi-lan.zh-tw.html → lulumumu-ru-mu-yi-lan.json"""
    stem = html_path.stem  # 去掉最後的 .html
    # 再去掉語言後綴（e.g. .zh-tw）
    stem = re.sub(r"\.[a-z]{2}(?:-[a-z]{2,4})?$", "", stem)
    return stem + ".json"


# ──────────────────────────────────────────────
# 1. 從 JSON-LD 提取結構化資料
# ──────────────────────────────────────────────

def _parse_json_ld(html: str) -> dict:
    """解析 <script type="application/ld+json"> 取得結構化飯店資料"""
    result: dict = {}
    # 可能有多個 ld+json block，取第一個含 "@type":"Hotel" 或含 name 的
    for m in re.finditer(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.DOTALL | re.IGNORECASE,
    ):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        # 只取飯店類型
        if data.get("@type") not in ("Hotel", "LodgingBusiness", "VacationRental", "Accommodation"):
            continue

        # 名稱
        result["name"] = data.get("name", "")

        # meta description / short description
        result["meta_description"] = data.get("description", "")

        # URL
        result["url"] = data.get("url", "")

        # 地址
        addr = data.get("address", {})
        result["street_address"] = _clean(addr.get("streetAddress", ""))
        result["address_locality"] = _clean(addr.get("addressLocality", ""))
        result["address_region"] = _clean(addr.get("addressRegion", ""))
        result["country"] = _clean(addr.get("addressCountry", ""))
        result["postal_code"] = addr.get("postalCode", "")

        # 評分
        agg = data.get("aggregateRating", {})
        result["score"] = agg.get("ratingValue")
        result["review_count"] = agg.get("reviewCount")

        # 經緯度（JSON-LD 有時含 geo）
        geo = data.get("geo", {})
        result["latitude"] = geo.get("latitude")
        result["longitude"] = geo.get("longitude")

        # 圖片
        result["image"] = data.get("image", "")

        break  # 只需要第一個 Hotel block

    return result


# ──────────────────────────────────────────────
# 2. 從 HTML 提取更多資料
# ──────────────────────────────────────────────

def _parse_html(html: str, soup: BeautifulSoup) -> dict:
    result: dict = {}

    # ── 飯店 ID（從 JS 變數） ──
    m = re.search(r"b_hotel_id\s*:\s*['\"](\d+)['\"]", html)
    result["hotel_id"] = m.group(1) if m else None

    # ── 標準 URL（canonical） ──
    canonical = soup.find("link", rel="canonical")
    if canonical and canonical.get("href"):
        result["canonical_url"] = canonical["href"]

    # ── 完整描述（比 JSON-LD 的 description 更長） ──
    desc_el = (
        soup.select_one("#property_description_content")
        or soup.select_one('[data-testid="property-description"]')
        or soup.select_one(".hp_desc_main_content")
        or soup.select_one(".hotel_description_wrapper_exp")
    )
    if desc_el:
        result["description"] = _clean(desc_el.get_text(" ", strip=True))

    # ── 設施 / Amenities ──
    amenities: list[str] = []

    # 方法 1: f6b6d2a959 class
    fac_els = soup.select(".f6b6d2a959")
    if fac_els:
        amenities = [_clean(el.get_text()) for el in fac_els if _clean(el.get_text())]

    # 方法 2: hp_desc_important_facilities（older page structure）
    if not amenities:
        fac_els = soup.select(".hp_desc_important_facilities span:not(.fac_icon)")
        if fac_els:
            amenities = [_clean(el.get_text()) for el in fac_els if _clean(el.get_text())]

    # 方法 3: data-testid facilities block
    if not amenities:
        fac_els = soup.select('[data-testid="facilities-block"] li')
        if fac_els:
            amenities = [_clean(el.get_text()) for el in fac_els if _clean(el.get_text())]

    # 方法 4: property most popular facilities
    if not amenities:
        fac_els = soup.select('[data-testid="property-most-popular-facilities"] li')
        if fac_els:
            amenities = [_clean(el.get_text()) for el in fac_els if _clean(el.get_text())]

    # 方法 5: facilitiesChecklist
    if not amenities:
        fac_els = soup.select(".hp-desc-highlighted-facilities__list-item")
        if fac_els:
            amenities = [_clean(el.get_text()) for el in fac_els if _clean(el.get_text())]

    # 方法 6: 從 JS 變數 b_hotel_facilities 解析
    if not amenities:
        m = re.search(r"b_hotel_facilities\s*=\s*(\[.*?\]);", html, re.DOTALL)
        if m:
            try:
                facilities_raw = json.loads(m.group(1))
                for group in facilities_raw:
                    for item in group.get("facilities", []):
                        name = item.get("name") or item.get("facilityName", "")
                        if name:
                            amenities.append(_clean(name))
            except Exception:
                pass

    # 去除重複，並保留原有順序
    result["amenities"] = list(dict.fromkeys(amenities))

    # ── 經緯度 fallback（data-atlas-latlng / b_lat / b_lon / data-coords） ──
    if not result.get("latitude"):
        latlng_el = soup.select_one("[data-atlas-latlng]")
        if latlng_el:
            latlng = latlng_el.get("data-atlas-latlng", "").split(",")
            if len(latlng) == 2:
                try:
                    result["latitude"] = float(latlng[0])
                    result["longitude"] = float(latlng[1])
                except ValueError:
                    pass

        if not result.get("latitude"):
            m = re.search(r"b_lat\s*[=:]\s*([-\d.]+)", html)
            lat = float(m.group(1)) if m else None
            m = re.search(r"b_lon\s*[=:]\s*([-\d.]+)", html)
            lon = float(m.group(1)) if m else None
            result["latitude"] = result.get("latitude") or lat
            result["longitude"] = result.get("longitude") or lon

    # ── 評分 fallback ──
    if result.get("score") is None:
        m = re.search(r'"ratingValue"\s*:\s*([\d.]+)', html)
        if m:
            result["score"] = float(m.group(1))

    # ── 語言 ──
    html_el = soup.find("html")
    result["lang"] = html_el.get("lang", "") if html_el else ""

    return result


# ──────────────────────────────────────────────
# 合併與整理
# ──────────────────────────────────────────────

def parse(html_path: Path) -> dict:
    html = html_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "lxml")

    ld = _parse_json_ld(html)
    extra = _parse_html(html, soup)

    # 合併（ld 優先，extra 補充）
    merged: dict = {}

    merged["hotel_id"] = extra.get("hotel_id")
    merged["name"] = ld.get("name") or extra.get("name", "")
    merged["url"] = ld.get("canonical_url") or extra.get("canonical_url") or ld.get("url", "")
    merged["lang"] = extra.get("lang", "")

    # 位置
    merged["address"] = {
        "street": ld.get("street_address", ""),
        "locality": ld.get("address_locality", ""),
        "region": ld.get("address_region", ""),
        "country": ld.get("country", ""),
        "postal_code": ld.get("postal_code", ""),
    }
    merged["latitude"] = extra.get("latitude") or ld.get("latitude")
    merged["longitude"] = extra.get("longitude") or ld.get("longitude")

    # 評分
    merged["score"] = extra.get("score") or ld.get("score")
    merged["review_count"] = ld.get("review_count")

    # 描述：優先用 HTML 裡的長版，其次用 JSON-LD 的短版
    merged["description"] = extra.get("description") or ld.get("meta_description", "")

    # 設施
    merged["amenities"] = extra.get("amenities", [])

    return merged


# ──────────────────────────────────────────────
# 主程式
# ──────────────────────────────────────────────

def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python concise_hotel_desc.py <hotel.html>")
        print("Example:")
        print("  python concise_hotel_desc.py data/hotels/lulumumu-ru-mu-yi-lan.zh-tw.html")
        sys.exit(1)

    html_path = Path(sys.argv[1])
    if not html_path.exists():
        print(f"❌ 找不到檔案: {html_path}")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_name = _html_to_filename(html_path)
    output_path = OUTPUT_DIR / output_name

    print(f"📄 解析: {html_path}")
    data = parse(html_path)

    output_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"✅ 輸出: {output_path}")
    print(f"   飯店名稱  : {data.get('name', '?')}")
    print(f"   地區      : {data['address'].get('region', '?')}")
    print(f"   評分      : {data.get('score', '?')}")
    print(f"   設施數量  : {len(data.get('amenities', []))}")
    print(f"   描述長度  : {len(data.get('description', ''))} 字")


if __name__ == "__main__":
    main()
