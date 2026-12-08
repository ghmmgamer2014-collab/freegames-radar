#!/usr/bin/env python3
"""Procura ofertas Steam free-to-keep e exclui free-to-play e fins de semana gratuitos."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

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
        "count": 100, "cc": "pt", "l": "english",
    }
    response = session.get(SEARCH_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()
    soup = BeautifulSoup(payload.get("results_html", ""), "html.parser")

    games = []
    for row in soup.select("a.search_result"):
        app_ids = row.get("data-ds-appid", "").split(",")
        app_id = app_ids[0].strip() if app_ids else ""
        if not app_id.isdigit():
            continue

        # Usar a página inglesa da Steam para uma verificação consistente.
        page = session.get(APP_URL.format(app_id=app_id),
                           params={"cc": "pt", "l": "english"}, timeout=30)
        if page.status_code != 200:
            continue
        page_soup = BeautifulSoup(page.text, "html.parser")
        page_text = page_soup.get_text(" ", strip=True)

        # A Steam usa esta frase nas ofertas temporárias "Free to keep".
        # Não aceitar apenas o preço atual de 0,00 €, que também inclui F2P.
        if not re.search(r"Free to keep when you get it before", page_text, re.I):
            continue

        title_node = row.select_one(".title")
        title = title_node.get_text(" ", strip=True) if title_node else ""
        if not title:
            meta = page_soup.select_one('meta[property="og:title"]')
            title = meta.get("content", "").replace(" on Steam", "").strip() if meta else ""
        if not title:
            continue

        image_node = page_soup.select_one('meta[property="og:image"]')
        image = image_node.get("content", "") if image_node else ""
        deadline_match = re.search(
            r"Free to keep when you get it before\\s*([^.<]+)", page_text, re.I
        )
        deadline = deadline_match.group(1).strip() if deadline_match else "Ver prazo na Steam"

        games.append({
            "id": "steam-" + app_id,
            "title": title,
            "platform": "PC",
            "type": "game",
            "worth": "Oferta Steam — grátis para manter",
            "description": "Jogo pago temporariamente gratuito para adicionar à biblioteca Steam.",
            "thumbnail": image,
            "end_date": deadline,
            "open_giveaway_url": APP_URL.format(app_id=app_id),
            "source": "Steam",
        })

    if not games:
        # Não substituir dados válidos por uma lista vazia se a Steam alterar o HTML.
        print("Steam: nenhuma oferta free-to-keep foi confirmada; ficheiro anterior mantido.")
        return

    data = {
        "source": "Steam",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "games": games,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Steam: {len(games)} jogos pagos identificados como grátis para manter.")


if __name__ == "__main__":
    main()
