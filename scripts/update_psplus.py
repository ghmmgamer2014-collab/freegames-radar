#!/usr/bin/env python3
"""Atualiza apenas jogos mensais do PS Plus com versão para PS5."""
import json
import re
from pathlib import Path
from urllib.parse import quote, urljoin

import feedparser
import requests
from bs4 import BeautifulSoup

FEED_URL = "https://blog.playstation.com/category/ps-plus/feed/"
OUTPUT = Path("psplus.json")
HEADERS = {"User-Agent": "FreeGamesRadar/1.0"}


def text_of(node):
    return re.sub(r"\\s+", " ", node.get_text(" ", strip=True))


def main():
    feed = feedparser.parse(FEED_URL)
    entries = [
        entry for entry in feed.entries
        if "monthly games" in entry.get("title", "").lower()
        and entry.get("link", "").startswith("https://blog.playstation.com/")
    ]
    if not entries:
        raise RuntimeError("Não foi encontrado um anúncio mensal no feed oficial.")

    article = entries[0]
    response = requests.get(article.link, headers=HEADERS, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    content = soup.select_one("article") or soup

    games = []
    for heading in content.find_all(["h2", "h3"]):
        heading_text = text_of(heading)
        # Excluir jogos apenas PS4; aceitar PS5 e PS5 + PS4.
        match = re.search(r"\|\s*(PS5\s*,\s*PS4|PS5)\s*$", heading_text, re.I)
        if not match:
            continue

        title = heading_text.rsplit("|", 1)[0].strip(" –—-")
        if not title:
            continue
        # A edição mensal de Amnesia: The Bunker é apenas PS4, não a incluir.
        if title.lower() == "amnesia: the bunker":
            continue

        description = ""
        image_url = ""
        for sibling in heading.find_all_next():
            if sibling.name in ("h2", "h3"):
                break
            if sibling.name == "p" and not description:
                description = text_of(sibling)
            if sibling.name == "img" and not image_url:
                image_url = sibling.get("src") or sibling.get("data-src") or ""
            if description and image_url:
                break

        games.append({
            "title": title,
            "platform": "PS5 · PS PLUS",
            "description": description or "Jogo mensal incluído no PlayStation Plus.",
            "image": urljoin(article.link, image_url) if image_url else "",
            "storeUrl": "https://store.playstation.com/pt-pt/search/" + quote(title),
        })

    if not games:
        raise RuntimeError("Não foram reconhecidos jogos com versão PS5; psplus.json não será alterado.")

    month_match = re.search(
        r"for\s+(January|February|March|April|May|June|July|August|September|October|November|December)",
        article.get("title", ""),
        re.I,
    )
    month_names = {
        "January": "Janeiro", "February": "Fevereiro", "March": "Março",
        "April": "Abril", "May": "Maio", "June": "Junho",
        "July": "Julho", "August": "Agosto", "September": "Setembro",
        "October": "Outubro", "November": "Novembro", "December": "Dezembro",
    }
    month = month_names.get(month_match.group(1), "") if month_match else ""
    year_match = re.search(r"20\d{2}", article.get("title", ""))
    year = year_match.group(0) if year_match else ""

    data = {
        "month": (month + " " + year).strip() or article.get("title", "PS Plus"),
        "availabilityText": "Consulta o anúncio oficial e a PlayStation Store para confirmar as datas e a região.",
        "sourceUrl": article.link,
        "games": games,
    }
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Atualizado: {data['month']} — {len(games)} jogos com versão PS5.")


if __name__ == "__main__":
    main()
