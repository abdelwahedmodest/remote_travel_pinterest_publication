"""Sélection des articles, génération éditoriale et recherche d’images."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import requests

from dedup import canonical_url


def setting(name: str) -> str:
    value = os.getenv(name, "").strip()
    return "" if value == "placeholder" else value


def normalized_key(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.strip().casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def compact(value: str, limit: int) -> str:
    text = " ".join(value.split())
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 0, limit + 1)
    return text[:cut].rstrip(" ,;:") if cut > 0 else ""


def web_url(value: str, *, image: bool = False) -> str:
    parts = urlsplit(value.strip())
    schemes = ("https",) if image else ("http", "https")
    if parts.scheme.lower() not in schemes or not parts.hostname or parts.username:
        raise ValueError("URL d’image HTTPS invalide." if image else "URL d’article invalide.")
    return value.strip()


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    destination: str
    theme: str = ""
    angle: str = ""
    description: str = ""
    image_url: str = ""


def read_articles(path: str | None = None) -> list[Article]:
    """Lit un export CSV local ou une URL CSV publique, dans l’ordre des lignes."""
    local = path or setting("TRAVEL_CSV_PATH")
    remote = setting("TRAVEL_CSV_URL")
    if local:
        text = Path(local).read_text(encoding="utf-8-sig")
    elif remote:
        response = requests.get(web_url(remote), timeout=30)
        response.raise_for_status()
        text = response.content.decode("utf-8-sig")
    else:
        raise ValueError("Indiquez --input, TRAVEL_CSV_PATH ou TRAVEL_CSV_URL.")
    articles = []
    for raw in csv.DictReader(io.StringIO(text)):
        row = {normalized_key(k): (v or "").strip() for k, v in raw.items() if k is not None}
        def get(*names: str) -> str:
            return next((row[normalized_key(n)] for n in names if row.get(normalized_key(n))), "")
        status = normalized_key(get("Status", "statut_publication"))
        if status not in ("publie", "published"):
            continue
        if normalized_key(get("Pinterest shared", "Pinterest partage", "pinterest_partage")) in ("oui", "yes"):
            continue
        title = get("Article title", "title", "nom_article")
        link = get("Published URL", "link", "published_url")
        if not title or not link:
            continue
        canonical_url(link)
        articles.append(Article(
            title=title, link=web_url(link),
            destination=get("Destination / geographic focus", "destination", "destination / geographic"),
            theme=get("Editorial theme", "theme", "rubrique"),
            angle=get("Suggested article angle", "angle"),
            description=get("description", "pin description"),
            image_url=get("image_url", "image url"),
        ))
    return articles


def generate_text(article: Article, profile: str) -> tuple[str, str]:
    """Utilise la description fournie ou demande un texte éditorial à Gemini."""
    if article.description:
        return compact(article.title, 100), compact(article.description, 800)
    key, model = setting("GEMINI_API_KEY"), setting("GEMINI_MODEL")
    if not key or not model:
        raise ValueError("GEMINI_API_KEY et GEMINI_MODEL sont requis si la description est absente.")
    language = "espagnol" if profile == "diario24" else "français"
    prompt = (
        f"Rédige en {language} un titre Pinterest de 100 caractères maximum et une "
        "description naturelle de 150 à 400 caractères, avec des mots-clés pertinents. "
        "N’invente aucun fait. Réponds en JSON avec title et description.\n"
        + json.dumps({"titre": article.title, "destination": article.destination,
                      "thème": article.theme, "angle": article.angle}, ensure_ascii=False)
    )
    response = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": key},
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json"}},
        timeout=(10, 60),
    )
    response.raise_for_status()
    try:
        content = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(content)
        title = compact(data["title"], 100)
        description = compact(data["description"], 800)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        raise ValueError("Réponse Gemini inexploitable.") from exc
    if not title or not description:
        raise ValueError("Titre ou description Gemini vide.")
    return title, description


def find_image(article: Article) -> tuple[str, str]:
    """Réutilise l’image fournie ou recherche une photo Unsplash."""
    if article.image_url:
        return web_url(article.image_url, image=True), ""
    key = setting("UNSPLASH_ACCESS_KEY")
    if not key:
        raise ValueError("UNSPLASH_ACCESS_KEY est requis si image_url est absent.")
    query = article.destination or article.theme or article.title
    response = requests.get(
        "https://api.unsplash.com/search/photos",
        headers={"Authorization": f"Client-ID {key}"},
        params={"query": query, "orientation": "portrait", "per_page": 1}, timeout=30,
    )
    response.raise_for_status()
    try:
        photo = response.json()["results"][0]
        url = web_url(photo["urls"]["regular"], image=True)
        author = photo.get("user", {}).get("name", "")
        credit = f"Photo : {author} / Unsplash" if author else "Photo : Unsplash"
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        raise ValueError("Aucune image Unsplash exploitable.") from exc
    return url, credit


def build_payload(board: str, title: str, description: str, link: str, image: str) -> dict:
    if not board or not title.strip() or not description.strip():
        raise ValueError("Tableau, titre et description sont obligatoires.")
    if not compact(title, 100) or not compact(description, 800):
        raise ValueError("Titre ou description trop long sans séparation de mots.")
    return {
        "board_id": board, "title": compact(title, 100),
        "description": compact(description, 800), "link": web_url(link),
        "media_source": {"source_type": "image_url", "url": web_url(image, image=True)},
    }


DEMO = Article(
    title="Découvrir Lisbonne à pied",
    link="https://example.com/guide-lisbonne",
    destination="Lisbonne",
    theme="Voyage urbain",
    angle="Balades de quartier",
    description="Explorez Lisbonne à pied et préparez vos balades de quartier avec ce guide de voyage.",
    image_url="https://images.example.com/lisbonne.jpg",
)
