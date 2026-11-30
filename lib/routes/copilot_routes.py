"""Optional AI copilots (sniff query, fetch failure explain)."""

from __future__ import annotations

from .. import copilot_ai
from ._types import RequestHandler


def handle_post(handler: RequestHandler, path: str, body: dict) -> bool:
    if path == "/api/search/query-suggest":
        try:
            out = copilot_ai.suggest_sniff_queries(
                handler._current_user,
                str(body.get("intent") or body.get("query") or ""),
                irc_target=body.get("irc_target") or body.get("channel"),
            )
            handler.send_json(200, out)
        except PermissionError as exc:
            handler.send_json(403, {"error": str(exc)})
        except ValueError as exc:
            handler.send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            handler.send_json(502, {"error": str(exc)})
        return True
    prefix = "/api/jobs/"
    suffix = "/explain-failure"
    if path.startswith(prefix) and path.endswith(suffix):
        job_id = path[len(prefix) : -len(suffix)]
        if not job_id or "/" in job_id:
            handler.send_json(400, {"error": "Invalid job id"})
            return True
        try:
            out = copilot_ai.explain_job_for_user(
                handler._current_user,
                job_id,
                admin=handler._is_admin,
            )
            handler.send_json(200, out)
        except PermissionError as exc:
            handler.send_json(403, {"error": str(exc)})
        except KeyError:
            handler.send_json(404, {"error": "Job not found"})
        except ValueError as exc:
            handler.send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            handler.send_json(502, {"error": str(exc)})
        return True
    return False