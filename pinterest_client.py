"""Client de création de Pins Pinterest v5."""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

ENDPOINT = "https://api.pinterest.com/v5/pins"
LOG = logging.getLogger(__name__)


class PinterestError(RuntimeError):
    """Une erreur dont uncertain indique si un Pin a pu être créé."""

    def __init__(self, message: str, *, uncertain: bool = False):
        super().__init__(message)
        self.uncertain = uncertain


def _retry_delay(value: str | None, attempt: int) -> float:
    if value:
        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                date = parsedate_to_datetime(value)
                if date.tzinfo is None:
                    date = date.replace(tzinfo=timezone.utc)
                return max(0.0, (date - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return float(2 ** attempt)


def publish_pin(payload: dict, *, access_token: str | None = None,
                board_id: str | None = None, retries: int = 3) -> str:
    """Crée un Pin et renvoie son ID. Seuls les refus 429 sont retentés."""
    token = (access_token or os.getenv("PINTEREST_ACCESS_TOKEN", "")).strip()
    board = (board_id or os.getenv("PINTEREST_BOARD_ID", "")).strip()
    if not token or token == "placeholder" or not board or board == "placeholder":
        raise PinterestError("PINTEREST_ACCESS_TOKEN et PINTEREST_BOARD_ID sont requis.")
    if payload.get("board_id") != board:
        raise PinterestError("Le tableau du payload ne correspond pas au tableau configuré.")
    if retries < 0:
        raise ValueError("retries doit être positif ou nul.")
    for attempt in range(retries + 1):
        try:
            response = requests.post(
                ENDPOINT, headers={"Authorization": f"Bearer {token}"},
                json=payload, timeout=(10, 45),
            )
        except requests.RequestException as exc:
            raise PinterestError("Résultat réseau incertain, vérifiez le tableau avant de réessayer.",
                                 uncertain=True) from exc
        if response.status_code == 429:
            delay = _retry_delay(response.headers.get("Retry-After"), attempt)
            if attempt == retries or delay > 60:
                raise PinterestError("Limite Pinterest atteinte (HTTP 429).")
            LOG.warning("HTTP 429, nouvel essai dans %.1f s.", delay)
            time.sleep(delay)
            continue
        if response.status_code == 401:
            raise PinterestError("HTTP 401, jeton Pinterest refusé ou expiré.")
        if not 200 <= response.status_code < 300:
            raise PinterestError(f"Pinterest a répondu HTTP {response.status_code}.",
                                 uncertain=response.status_code >= 500)
        try:
            pin_id = response.json()["id"]
            if not pin_id:
                raise ValueError("ID vide")
        except (ValueError, KeyError, TypeError) as exc:
            raise PinterestError("Réponse Pinterest sans ID exploitable.", uncertain=True) from exc
        return str(pin_id)
    raise PinterestError("Nombre de tentatives dépassé.")
