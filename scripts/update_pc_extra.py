#!/usr/bin/env python3
"""Obtém ofertas gratuitas temporárias de jogos completos diretamente do catálogo Epic."""
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

URL = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
PARAMS = {"locale": "pt-PT", "country": "PT", "allowCountries": "PT"}
OUT = Path("pc-extra.json")


def promotions_for(item):
    promotions = item.get("promotions") or {}
    return (promotions.get("promotionalOffers") or [])


def main():
    response = requests.get(URL, params=PARAMS, timeout=30, headers={"User-Agent": "FreeGamesRadar/1.0"})
    response.raise_for_status()
    payload = response.json()
    elements = (
        payload.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", [])
    )

    offers = []
    now = datetime.now(timezone.utc)
    for item in elements:
        if item.get("offerType") != "BASE_GAME":
            continue
        if item.get("price", {}).get("totalPrice", {}).get("discountPrice") != 0:
            continue
        for group in promotions_for(item):
            for offer in group.get("promotionalOffers", []):
                try:
                    start = datetime.fromisoformat(offer["startDate"].replace("Z", "+00:00"))
                    end = datetime.fromisoformat(offer["endDate"].replace("Z", "+00:00"))
                except (KeyError, ValueError, TypeError):
                    continue
                if not (start <= now <= end):
                    continue
                slug = ""
                mappings = item.get("offerMappings") or []
                if mappings:
                    slug = mappings[0].get("pageSlug", "")
                if not slug:
                    slug = item.get("productSlug", "")
                if not slug:
                    continue
                images = item.get("keyImages") or []
                image = next((x.get("url") for x in images if x.get("type") in ("OfferImageWide", "DieselStoreFrontWide")), "")
                offers.append({
                    "id": "epic-" + str(item.get("id") or slug),
                    "title": item.get("title", "Jogo Epic Games"),
                    "platform": "PC",
                    "type": "game",
                    "worth": "100% de desconto",
                    "description": item.get("description", ""),
                    "thumbnail": image,
                    "end_date": end.strftime("%Y-%m-%d %H:%M:%S"),
                    "open_giveaway_url": "https://store.epicgames.com/pt-PT/p/" + slug,
                    "source": "Epic Games Store",
                })
                break

    data = {"source": "Epic Games Store", "updatedAt": now.isoformat(), "games": offers}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Epic Games: {len(offers)} ofertas temporárias de jogos completos.")
    

if __name__ == "__main__":
    main()
