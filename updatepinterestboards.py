"""Liste les tableaux Pinterest accessibles, sans stocker de jeton."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from modules.common import PROJECT_ROOT, Settings, load_environment, require_config_value


def fetch_boards(token: str) -> list[dict[str, str]]:
    import requests

    boards = []
    bookmark = None
    while True:
        params = {"page_size": 250}
        if bookmark:
            params["bookmark"] = bookmark
        response = requests.get("https://api.pinterest.com/v5/boards",
                                headers={"Authorization": f"Bearer {token}"},
                                params=params, timeout=60)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f"Lecture Pinterest refusée (HTTP {response.status_code}).")
        data = response.json()
        boards.extend({"id": str(board["id"]), "name": str(board.get("name", ""))}
                      for board in data.get("items", []) if board.get("id"))
        next_bookmark = data.get("bookmark")
        if not next_bookmark or next_bookmark == bookmark:
            return boards
        bookmark = next_bookmark


def main() -> int:
    import os
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blog", choices=("automation", "travel", "diario24"))
    args = parser.parse_args()
    load_environment(args.blog)
    token = require_config_value(Settings().pinterest_access_token, "PINTEREST_ACCESS_TOKEN")
    path = Path(os.getenv("PINTEREST_BOARDS_OUTPUT_FILE") or PROJECT_ROOT / "pinterest_boards.json")
    boards = fetch_boards(token)
    path.write_text(json.dumps(boards, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(boards)} tableau(x) enregistré(s) dans {path}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
