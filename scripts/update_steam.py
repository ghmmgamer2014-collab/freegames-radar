#!/usr/bin/env python3
"""Deteta jogos Steam pagos temporariamente gratuitos (free-to-keep), sem recolher free-to-play."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

SEARCH_URL = "https://store.steampowered.com/search/results/"
APP_URL = "https://store.steampowered.com/app/{app_id}/"
OUT = Path("steam-extra.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; FreeGamesRadar/1.0)"}


def main():
    session = requests.Session()
    session.headers.update(HEADERS)
    params = {
        "query": "", "specials": 1, "maxprice": "free", "json": 1,
        "count": 100, "cc": "pt", "l": "portuguese",
    }
    response = session.get(SEARCH_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()
    soup = BeautifulSoup(payload.get("results_html", ""), "html.parser")

    games = []
    seen = set()
    for row in soup.select("a.search_result"):
        app_id = row.get("data-ds-appid", "").split(",")[0].strip()
        if not app_id.isdigit() or app_id in seen:
            continue
        seen.add(app_id)

        # Confirmar na própria página Steam que é uma oferta "Free to keep",
        # e não um jogo free-to-play nem apenas um fim de semana gratuito.
        page = session.get(APP_URL.format(app_id=app_id), params={"cc": "pt", "l": "portuguese"}, timeout=30)
        if page.status_code != 200:
            continue
        page_soup = BeautifulSoup(page.text, "html.parser")
        page_text = page_soup.get_text(" ", strip=True)
        if not re.search(r"Free to keep when you get it before|Grátis para manter.*antes", page_text, re.I):
            continue

        title_node = row.select_one(".title")
        title = title_node.get_text(" ", strip=True) if title_node else ""
        if not title:
            meta_title = page_soup.select_one('meta[property="og:title"]')
            title = meta_title.get("content", "").split(" on Steam")[0] if meta_title else ""
        if not title:
            continue

        image_node = page_soup.select_one('meta[property="og:image"]')
        image = image_node.get("content", "") if image_node else ""
        deadline_match = re.search(
            r"(?:Free to keep when you get it before|Grátis para manter[^.]{0,80}?antes de)\\s*([^.<]+)",
            page_text, re.I
        )
        deadline = deadline_match.group(1).strip() if deadline_match else "Prazo indicado na página Steam"

        games.append({
            "id": "steam-" + app_id,
            "title": title,
            "platform": "PC",
            "type": "game",
            "worth": "Oferta Steam — grátis para manter",
            "description": "Jogo pago temporariamente gratuito para adicionar à biblioteca Steam. Confirma a disponibilidade na tua região.",
            "thumbnail": image,
            "end_date": deadline,
            "open_giveaway_url": APP_URL.format(app_id=app_id),
            "source": "Steam",
        })

    data = {
        "source": "Steam",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "games": games,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Steam: {len(games)} jogos pagos identificados como grátis para manter.")


if __name__ == "__main__":
    main()
