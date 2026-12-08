#!/usr/bin/env python3
"""Deteta jogos Steam pagos em promoções Free to Keep (não F2P nem Free Weekend)."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

SEARCH_URL = "https://store.steampowered.com/search/results/"
APP_URL = "https://store.steampowered.com/app/{app_id}/"
OUT = Path("steam-extra.json")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; FreeGamesRadar/1.0)",
    "Accept-Language": "en-US,en;q=0.9",
}
TIMEOUT = 30


def get_candidate_app_ids(html):
    """Extrai IDs tanto dos atributos da pesquisa como dos links das cápsulas."""
    soup = BeautifulSoup(html or "", "html.parser")
    found = []
    seen = set()

    for node in soup.select("[data-ds-appid]"):
        raw = node.get("data-ds-appid", "")
        for app_id in re.findall(r"\b\d+\b", raw):
            if app_id not in seen:
                seen.add(app_id)
                found.append(app_id)

    # Fallback: algumas respostas da pesquisa não incluem data-ds-appid.
    for link in soup.select('a[href*="/app/"]'):
        match = re.search(r"/app/(\d+)(?:/|$)", link.get("href", ""))
        if match and match.group(1) not in seen:
            seen.add(match.group(1))
            found.append(match.group(1))

    return found


def is_free_to_keep(page_text):
    """Só aceita a declaração explícita de oferta permanente e temporária."""
    text = re.sub(r"\s+", " ", page_text or "")
    if re.search(r"free weekend|play for free until|free to play", text, re.I):
        return False

    # Esta frase é apresentada pela própria Steam nas promoções Free to Keep.
    return re.search(
        r"Free to keep when you get it before\s+(.+?)(?:\.|$)",
        text,
        re.I,
    )


def main():
    session = requests.Session()
    session.headers.update(HEADERS)

    # A pesquisa da própria Steam devolve artigos a 0 € em promoção.
    # ndl=1 e category1=998 limitam os candidatos a jogos, sem DLC.
    params = {
        "query": "",
        "specials": 1,
        "maxprice": "free",
        "ndl": 1,
        "category1": 998,
        "json": 1,
        "count": 100,
        "cc": "pt",
        "l": "english",
    }

    response = session.get(SEARCH_URL, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    app_ids = get_candidate_app_ids(payload.get("results_html", ""))
    print(f"Steam: {len(app_ids)} candidatos a 100% de desconto encontrados.")

    games = []
    for app_id in app_ids:
        try:
            page = session.get(
                APP_URL.format(app_id=app_id),
                params={"cc": "pt", "l": "english"},
                timeout=TIMEOUT,
            )
            if page.status_code != 200:
                print(f"Steam: página {app_id} respondeu HTTP {page.status_code}.")
                continue

            page_soup = BeautifulSoup(page.text, "html.parser")
            page_text = page_soup.get_text(" ", strip=True)
            deadline_match = is_free_to_keep(page_text)

            # Uma simples página grátis não chega: exige a frase Free to Keep.
            # Isto exclui Free-to-Play e fins de semana gratuitos.
            if not deadline_match:
                continue

            # Confirma que o produto é um jogo completo, não software ou DLC.
            type_node = page_soup.select_one('meta[property="og:type"]')
            page_type = (type_node.get("content", "") if type_node else "").lower()
            if page_type and "game" not in page_type:
                continue

            title_node = page_soup.select_one('meta[property="og:title"]')
            title = title_node.get("content", "").replace(" on Steam", "").strip() if title_node else ""
            if not title:
                title_node = page_soup.select_one("#appHubAppName")
                title = title_node.get_text(" ", strip=True) if title_node else ""
            if not title:
                continue

            image_node = page_soup.select_one('meta[property="og:image"]')
            image = image_node.get("content", "") if image_node else ""

            games.append({
                "id": "steam-" + app_id,
                "title": title,
                "platform": "PC",
                "type": "game",
                "worth": "Oferta Steam — grátis para manter",
                "description": "Jogo pago temporariamente gratuito. Depois de o resgatares durante a promoção, fica na tua biblioteca.",
                "thumbnail": image,
                "end_date": deadline_match.group(1).strip(),
                "open_giveaway_url": APP_URL.format(app_id=app_id),
                "source": "Steam",
            })

        except requests.RequestException as exc:
            print(f"Steam: erro ao verificar {app_id}: {exc}")
        finally:
            # Evita sobrecarregar a loja e reduz o risco de respostas temporárias 429.
            time.sleep(0.5)

    # Não apagar resultados válidos se a Steam mudar temporariamente o HTML
    # ou bloquear uma consulta. Um resultado vazio é registado no log.
    if not games:
        print("Steam: nenhuma oferta Free to Keep confirmada; JSON anterior mantido.")
        return

    data = {
        "source": "Steam",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "games": games,
    }
    OUT.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Steam: {len(games)} jogos Free to Keep guardados em steam-extra.json.")


if __name__ == "__main__":
    main()
