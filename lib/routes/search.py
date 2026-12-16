"""Search workspace and saved searches."""

from __future__ import annotations

from .. import irc_targets, jobs, search_run, search_workspace
from ..soulseek_limits import SoulseekLimitError
from ._types import RequestHandler


def handle_get(handler: RequestHandler, path: str, _qs: dict) -> bool:
    if path == "/api/search/workspace":
        handler.send_json(200, search_workspace.get_workspace())
        return True
    if path == "/api/search/saved":
        ws = search_workspace.get_workspace()
        handler.send_json(200, {"saved": ws.get("saved") or []})
        return True
    return False


def handle_post(handler: RequestHandler, path: str, body: dict) -> bool:
    if path == "/api/search/workspace/draft":
        draft = search_workspace.update_draft(body)
        handler.send_json(200, {"ok": True, "draft": draft})
        return True
    if path == "/api/search/saved":
        draft_patch = {}
        for key in ("query", "channel", "filter", "results", "job_id"):
            if key in body:
                draft_patch[key] = body[key]
        if draft_patch:
            search_workspace.update_draft(draft_patch)
        out = search_workspace.save_draft_as(str(body.get("name") or ""))
        handler.send_json(201, out)
        return True
    if path.startswith("/api/search/saved/") and path.endswith("/schedule"):
        saved_id = path[len("/api/search/saved/") : -len("/schedule")]
        if not saved_id or "/" in saved_id:
            raise ValueError("Invalid saved id")
        try:
            ws = search_workspace.update_saved_schedule(saved_id, body)
        except KeyError:
            handler.send_json(404, {"error": "Saved search not found"})
            return True
        handler.send_json(200, {"ok": True, "workspace": ws})
        return True
    if path.startswith("/api/search/saved/") and path.endswith("/load"):
        saved_id = path[len("/api/search/saved/") : -len("/load")]
        if not saved_id or "/" in saved_id:
            raise ValueError("Invalid saved id")
        try:
            draft = search_workspace.load_saved(saved_id)
        except KeyError:
            handler.send_json(404, {"error": "Saved search not found"})
            return True
        handler.send_json(200, {"ok": True, "draft": draft})
        return True
    if path == "/api/search/saved/reorder":
        ws = search_workspace.reorder_saved(body.get("order") or [])
        handler.send_json(200, {"ok": True, "workspace": ws})
        return True
    if path == "/api/search/schedule-combine":
        ws = search_workspace.update_schedule_combine_rules(body.get("rules"))
        handler.send_json(200, {"ok": True, "workspace": ws})
        return True
    if path == "/api/search":
        query = str(body.get("query") or "").strip()
        if not query:
            raise ValueError("query required")
        channel = handler._validated_irc_channel(body.get("channel"))
        try:
            full = search_run.start_search(handler._current_user, query, channel)
        except SoulseekLimitError as exc:
            payload = {"error": str(exc)}
            if exc.limits:
                payload["soulseek_limits"] = exc.limits
            handler.send_json(429, payload)
            return True
        ch = irc_targets.normalize_channel_id(channel)
        if ch in (irc_targets.XDCC_INDEX_ID, irc_targets.SOULSEEK_INDEX_ID):
            payload = jobs.job_summary(full)
            if full.get("state") == "done":
                payload["results"] = full.get("results")
                payload["result_count"] = full.get("result_count", 0)
            handler.send_json(201, {"job": payload})
            return True
        handler.send_json(201, {"job": jobs.job_summary(full)})
        return True
    return False


def handle_delete(handler: RequestHandler, path: str, qs: dict | None = None) -> bool:
    if not path.startswith("/api/search/saved/"):
        return False
    saved_id = path[len("/api/search/saved/") :]
    if not saved_id or "/" in saved_id or saved_id in ("reorder",):
        handler.send_json(404, {"error": "Not found"})
        return True

    def drop_saved() -> None:
        try:
            ws = search_workspace.delete_saved(saved_id)
        except KeyError:
            handler.send_json(404, {"error": "Saved search not found"})
            return
        handler.send_json(200, {"ok": True, "workspace": ws})

    handler.dispatch(drop_saved)
    return True