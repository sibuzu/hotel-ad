from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from bs4 import BeautifulSoup


DATA_DIR = Path("data")
INPUT_HTML = DATA_DIR / "hotel3.html"
OUTPUT_JSON = DATA_DIR / "hotel_desc.json"


def _clean_text(text: str) -> str:
    return " ".join(text.split())


def _clean_url(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def _extract_description(card) -> str:
    candidates: list[str] = []

    for div in card.find_all("div", class_="fff1944c52"):
        text = _clean_text(div.get_text(" ", strip=True))
        if len(text) >= 20:
            candidates.append(text)

    if not candidates:
        for div in card.find_all("div"):
            text = _clean_text(div.get_text(" ", strip=True))
            if len(text) >= 20:
                candidates.append(text)

    return max(candidates, key=len) if candidates else ""


def parse_hotel_description(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    cards = soup.find_all(attrs={"data-testid": "property-card"})
    if not cards:
        raise ValueError("找不到 data-testid=property-card 的區塊")

    hotels: list[dict] = []
    for card in cards:
        title = card.find(attrs={"data-testid": "title"})
        name = _clean_text(title.get_text(strip=True)) if title else ""

        link = card.find("a", attrs={"data-testid": "title-link"})
        url = _clean_url(link["href"]) if link and link.has_attr("href") else ""

        address = card.find(attrs={"data-testid": "address-text"})
        location = _clean_text(address.get_text(strip=True)) if address else ""

        score_block = card.find(attrs={"data-testid": "review-score"})
        score_text = _clean_text(score_block.get_text(" ", strip=True)) if score_block else ""
        score_match = re.search(r"(\d+(?:\.\d+)?)", score_text)
        score = float(score_match.group(1)) if score_match else None

        description = _extract_description(card)

        hotels.append(
            {
                "name": name,
                "url": url,
                "location": location,
                "score": score,
                "description": description,
            }
        )

    return hotels


def main() -> None:
    html = INPUT_HTML.read_text()
    data = parse_hotel_description(html)
    OUTPUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
