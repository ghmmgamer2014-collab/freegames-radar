#!/usr/bin/env python3
"""Atualiza psplus.json a partir do anúncio mensal oficial da PlayStation."""
import json
import re
from pathlib import Path
from urllib.parse import urljoin

import feedparser
import requests
from bs4 import BeautifulSoup

FEED_URL = "https://blog.playstation.com/category/ps-plus/feed/"
OUTPUT = Path("psplus.json")
HEADERS = {"User-Agent": "FreeGamesRadar/1.0 (monthly lineup updater)"}


def clean_text(node):
    return re.sub(r"\\s+", " ", node.get_text(" ", strip=True))


def main():
    feed = feedparser.parse(FEED_URL)
    candidates = [
        entry for entry in feed.entries
        if "monthly games" in entry.get("title", "").lower()
        and entry.get("link", "").startswith("https://blog.playstation.com/")
    ]
    if not candidates:
        raise RuntimeError("Não foi encontrado um anúncio mensal no feed oficial.")

    # O feed apresenta primeiro os artigos mais recentes.
    article = candidates[0]
    response = requests.get(article.link, headers=HEADERS, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    content = (
        soup.select_one("article")
        or soup.select_one(".article-content")
        or soup.select_one(".post-content")
        or soup
    )

    games = []
    for heading in content.find_all(["h2", "h3"]):
        heading_text = clean_text(heading)
        match = re.search(r"\\|\\s*(PS5(?:\\s*,\\s*PS4)?|PS4)(?:\\s|$)", heading_text, re.I)
        if not match:
            continue

        title = heading_text.split("|", 1)[0].strip(" –—-")
        if not title or "last chance" in title.lower():
            continue

        description = ""
        image_url = ""
        for sibling in heading.find_all_next():
            if sibling.name in ("h2", "h3"):
                break
            if sibling.name == "p" and not description:
                description = clean_text(sibling)
            if sibling.name == "img" and not image_url:
                image_url = sibling.get("src") or sibling.get("data-src") or ""
            if description and image_url:
                break

        platform = "PS5 + PS4" if "PS5" in match.group(1).upper() and "PS4" in match.group(1).upper() else match.group(1).upper()
        games.append({
            "title": title,
            "platform": platform + " · PS PLUS",
            "description": description or "Jogo mensal incluído no PlayStation Plus.",
            "image": urljoin(article.link, image_url) if image_url else "",
            "storeUrl": "https://store.playstation.com/pt-pt/search/" + requests.utils.quote(title)
        })

    if not games:
        raise RuntimeError("O artigo foi encontrado, mas não foi possível reconhecer os jogos. O ficheiro anterior será mantido.")

    title = article.get("title", "")
    month_match = re.search(
        r"for\\s+(January|February|March|April|May|June|July|August|September|October|November|December)",
        title,
        re.I,
    )
    month_names = {
        "January": "Janeiro", "February": "Fevereiro", "March": "Março",
        "April": "Abril", "May": "Maio", "June": "Junho",
        "July": "Julho", "August": "Agosto", "September": "Setembro",
        "October": "Outubro", "November": "Novembro", "December": "Dezembro",
    }
    month = month_names.get(month_match.group(1), "") if month_match else ""
    year_match = re.search(r"20\\d{2}", article.get("published", "") or title)
    year = year_match.group(0) if year_match else ""

    intro = ""
    for paragraph in content.find_all("p"):
        text = clean_text(paragraph)
        if "playstation plus" in text.lower() and ("available" in text.lower() or "from" in text.lower()):
            intro = text
            break

    data = {
        "month": (month + " " + year).strip() or title,
        "availabilityText": intro or "Consulta o anúncio oficial e a PlayStation Store para confirmar as datas e a região.",
        "sourceUrl": article.link,
        "games": games,
    }
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Atualizado: {data['month']} — {len(games)} jogos.")


if __name__ == "__main__":
    main()
