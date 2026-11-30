"""Pup guide Q&A (optional per-user API key)."""

from __future__ import annotations

from .. import guide_ai
from ._types import RequestHandler


def handle_post(handler: RequestHandler, path: str, body: dict) -> bool:
    if path != "/api/guide/ask":
        return False
    history = body.get("history")
    if history is not None and not isinstance(history, list):
        handler.send_json(400, {"error": "history must be a list"})
        return True
    client = f"guide-ai:{handler._current_user}"
    try:
        out = guide_ai.ask(
            handler._current_user,
            str(body.get("question") or ""),
            history if isinstance(history, list) else None,
            client_key=client,
            page_title=body.get("page_title"),
        )
        handler.send_json(200, out)
    except PermissionError as exc:
        handler.send_json(403, {"error": str(exc)})
    except ValueError as exc:
        handler.send_json(400, {"error": str(exc)})
    except FileNotFoundError as exc:
        handler.send_json(500, {"error": str(exc)})
    except RuntimeError as exc:
        handler.send_json(502, {"error": str(exc)})
    return True