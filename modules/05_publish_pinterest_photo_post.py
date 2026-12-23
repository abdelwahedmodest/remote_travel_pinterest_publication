"""Étape 05 : publication d’une photo binaire sur le tableau Pinterest principal."""
from __future__ import annotations

import base64
from typing import Any, Mapping

from modules.common import Settings, build_published_url, get_logger, require_config_value

logger = get_logger(__name__)
PINS_URL = "https://api.pinterest.com/v5/pins"


def publish_pinterest_photo_post(
    generated_text: str,
    published_url: str,
    photo_file: Mapping[str, Any],
    settings: Settings | None = None,
    mock: bool = False,
    *,
    title: str = "",
    board_id: str | None = None,
) -> dict[str, str]:
    """Crée un Pin à partir des octets téléchargés à l’étape 04."""
    if not generated_text.strip() or not published_url.strip():
        raise ValueError("La description et l’URL de l’article sont obligatoires.")
    data = photo_file.get("data")
    if not photo_file.get("file_name") or not isinstance(data, bytes) or not data:
        raise ValueError("Le fichier photo doit contenir un nom et des octets.")
    settings = settings or Settings()
    target = board_id or settings.pinterest_board_id
    link = build_published_url(published_url, settings)
    pin_title = " ".join((title or generated_text.splitlines()[0]).split())[:100]
    description = generated_text.strip()
    if len(description) > 800:
        description = description[:801].rsplit(" ", 1)[0] or description[:800]
    if mock:
        logger.info("Mode mock : publication Pinterest simulée (%s).", photo_file["file_name"])
        return {"id": "mock-pinterest-pin-id", "message": description}
    target = require_config_value(target, "PINTEREST_BOARD_ID")
    token = require_config_value(settings.pinterest_access_token, "PINTEREST_ACCESS_TOKEN")
    import requests

    if data.startswith(b"\xff\xd8\xff"):
        content_type = "image/jpeg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        content_type = "image/png"
    else:
        raise ValueError("Pinterest attend une image JPEG ou PNG.")
    payload = {
        "board_id": target,
        "title": pin_title,
        "description": description,
        "link": link,
        "media_source": {
            "source_type": "image_base64",
            "content_type": content_type,
            "data": base64.b64encode(data).decode("ascii"),
        },
    }
    response = requests.post(
        PINS_URL, headers={"Authorization": f"Bearer {token}"},
        json=payload, timeout=90,
    )
    if not 200 <= response.status_code < 300:
        raise RuntimeError(f"Publication Pinterest refusée (HTTP {response.status_code}).")
    pin_id = response.json().get("id")
    if not pin_id:
        raise RuntimeError("Pinterest n’a pas renvoyé d’identifiant de Pin.")
    logger.info("Pin Pinterest créé (id=%s).", pin_id)
    return {"id": str(pin_id), "message": description}
