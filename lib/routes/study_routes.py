"""Study provider settings (OpenAI key per user)."""

from __future__ import annotations

from .. import copilot_ai, guide_ai, study_settings
from ._types import RequestHandler


def handle_get(handler: RequestHandler, path: str, _qs: dict) -> bool:
    if path == "/api/study/settings":
        out = study_settings.public_settings(handler._current_user)
        out["ready"] = study_settings.study_ready(handler._current_user)
        out["guide_ask_ready"] = guide_ai.guide_ready(handler._current_user)
        out["copilot_ready"] = copilot_ai.copilot_ready(handler._current_user)
        handler.send_json(200, out)
        return True
    return False


def handle_post(handler: RequestHandler, path: str, body: dict) -> bool:
    if path == "/api/study/settings":
        try:
            out = study_settings.update_settings(handler._current_user, body)
            out["ready"] = study_settings.study_ready(handler._current_user)
            out["guide_ask_ready"] = guide_ai.guide_ready(handler._current_user)
            out["copilot_ready"] = copilot_ai.copilot_ready(handler._current_user)
            handler.send_json(200, out)
        except (ValueError, PermissionError) as exc:
            handler.send_json(400, {"error": str(exc)})
        except KeyError:
            handler.send_json(404, {"error": "Account not found"})
        return True
    return False