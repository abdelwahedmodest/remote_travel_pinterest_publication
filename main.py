"""Prépare et publie les articles de voyage sur Pinterest."""
from __future__ import annotations

import argparse
import json
import logging
import sys

import requests
from dotenv import load_dotenv

from dedup import Journal
from pinterest_client import PinterestError, publish_pin
from travel_content import DEMO, build_payload, find_image, generate_text, read_articles, setting

LOG = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="Fichier CSV UTF-8 des articles")
    parser.add_argument("--profile", choices=("travel", "automation", "diario24"), default="travel")
    parser.add_argument("--limit", type=int, default=1, help="Nombre maximal de Pins")
    parser.add_argument("--state", default=".state/pinterest.sqlite3", help="Journal SQLite persistant")
    parser.add_argument("--dry-run", action="store_true", help="Affiche les payloads sans publier")
    parser.add_argument("--demo", action="store_true", help="Exemple hors ligne, exige --dry-run")
    args = parser.parse_args()
    if args.limit < 1 or (args.demo and not args.dry_run):
        parser.error("--limit doit être positif et --demo exige --dry-run")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_dotenv()
    board = setting("PINTEREST_BOARD_ID")
    token = setting("PINTEREST_ACCESS_TOKEN")
    if not args.dry_run and (not board or not token):
        LOG.error("PINTEREST_BOARD_ID et PINTEREST_ACCESS_TOKEN sont requis.")
        return 1
    board = board or "dry-run-board"
    journal = None
    try:
        articles = [DEMO] if args.demo else read_articles(args.input)
        journal = Journal(args.state, read_only=args.dry_run)
        count = 0
        for article in articles:
            if count >= args.limit:
                break
            if journal.seen(board, article.link):
                LOG.info("Article déjà traité : %s", article.link)
                continue
            title, description = generate_text(article, args.profile)
            image, credit = find_image(article)
            if credit:
                description = description[:max(0, 797 - len(credit))].rstrip() + " · " + credit
            payload = build_payload(board, title, description, article.link, image)
            if args.dry_run:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
                count += 1
                continue
            if not journal.reserve(board, article.link):
                LOG.info("Article réservé par une autre exécution : %s", article.link)
                continue
            try:
                pin_id = publish_pin(payload, access_token=token, board_id=board)
            except PinterestError as exc:
                if exc.uncertain:
                    journal.uncertain(board, article.link)
                else:
                    journal.release(board, article.link)
                raise
            journal.finish(board, article.link, pin_id)
            LOG.info("Pin créé : %s pour %s", pin_id, article.link)
            count += 1
        LOG.info("%d payload(s) préparé(s) ou publié(s).", count)
        return 0
    except (ValueError, OSError, requests.RequestException, PinterestError) as exc:
        LOG.error("%s", exc)
        return 1
    finally:
        if journal is not None:
            journal.close()


if __name__ == "__main__":
    sys.exit(main())
