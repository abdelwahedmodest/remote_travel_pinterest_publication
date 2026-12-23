"""Étape 06 : publication sur les tableaux Pinterest secondaires."""
from __future__ import annotations

import importlib
import json
import os
import time
from pathlib import Path
from typing import Any, Mapping

from modules.common import Settings, get_logger

logger = get_logger(__name__)
BOARDS_FILE = Path(os.getenv("PINTEREST_BOARDS_FILE", str(Path(__file__).resolve().parent.parent / "pinterest_boards.json")))


def _read_boards() -> list[Any]:
    with BOARDS_FILE.open(encoding="utf-8-sig") as stream:
        boards = json.load(stream)
    if isinstance(boards, dict):
        boards = boards.get("boards")
    if not isinstance(boards, list):
        raise ValueError("Le fichier Pinterest doit contenir une liste de tableaux.")
    return boards


def publish_other_pinterest_boards(
    generated_text: str,
    published_url: str,
    photo_file: Mapping[str, Any],
    settings: Settings | None = None,
    mock: bool = False,
    target_board_ids: str | None = None,
    *,
    title: str = "",
) -> dict[str, object]:
    settings = settings or Settings()
    if settings.pinterest_other_boards_delay_seconds < 0:
        raise ValueError("Le délai entre tableaux doit être positif ou nul.")
    boards = _read_boards() if BOARDS_FILE.is_file() or not mock else []
    excluded_ids = {x.strip() for x in settings.pinterest_excluded_board_ids.split(",") if x.strip()}
    if settings.pinterest_board_id:
        excluded_ids.add(settings.pinterest_board_id)
    raw_targets = target_board_ids if target_board_ids is not None else settings.pinterest_target_board_ids
    targets = {x.strip() for x in raw_targets.split(",") if x.strip()}
    publish = importlib.import_module("modules.05_publish_pinterest_photo_post").publish_pinterest_photo_post
    succeeded, failed = [], []
    excluded = not_targeted = attempted = 0
    seen: set[str] = set()
    for index, board in enumerate(boards, 1):
        board_id = ""
        try:
            if not isinstance(board, dict):
                raise ValueError("Une entrée doit être un objet JSON.")
            board_id = str(board.get("id") or board.get("board_id") or "").strip()
            if board_id in seen or board_id in excluded_ids:
                excluded += 1
                continue
            if board_id:
                seen.add(board_id)
            if targets and board_id not in targets:
                not_targeted += 1
                continue
            if not board_id:
                raise ValueError("Identifiant de tableau manquant.")
            if attempted and not mock:
                time.sleep(settings.pinterest_other_boards_delay_seconds)
            attempted += 1
            result = publish(generated_text, published_url, photo_file, settings=settings,
                             mock=mock, title=title, board_id=board_id)
            succeeded.append({"id": board_id, "pin_id": result["id"]})
        except (ValueError, RuntimeError, OSError) as error:
            failed.append({"id": board_id or f"entrée {index}", "error": str(error)})
            logger.error("Échec du tableau secondaire %s.", board_id or index)
        except Exception as error:
            # Une erreur de transport ne doit pas révéler les en-têtes de requête.
            failed.append({"id": board_id or f"entrée {index}", "error": type(error).__name__})
            logger.error("Erreur de transport sur le tableau secondaire %s.", board_id or index)
    missing = sorted(targets - seen - excluded_ids)
    failed.extend({"id": board_id, "error": "Tableau ciblé absent du fichier."} for board_id in missing)
    return {"total": len(boards), "excluded": excluded, "not_targeted": not_targeted,
            "succeeded": succeeded, "failed": failed, "missing_targets": missing}
