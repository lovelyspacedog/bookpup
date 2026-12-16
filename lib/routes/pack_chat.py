"""Household pack chat API."""

from __future__ import annotations

from .. import bot_reply
from .. import bugbot
from .. import featurecat
from .. import pack_chat
from ._types import RequestHandler


def handle_get(handler: RequestHandler, path: str, qs: dict) -> bool:
    if path == "/api/pack/chat/peers":
        peers = pack_chat.list_dm_peers(handler._current_user, is_admin=handler._is_admin)
        handler.send_json(200, {"peers": peers})
        return True
    if path == "/api/pack/chat/bugbot/open":
        bugbot.ensure_intro(handler._current_user)
        snap = pack_chat.snapshot(
            touch_user=handler._current_user,
            viewer=handler._current_user,
            is_admin=handler._is_admin,
        )
        handler.send_json(
            200,
            {
                "ok": True,
                "latest_id": snap["latest_id"],
                "latest_del_seq": snap["latest_del_seq"],
            },
        )
        return True
    if path == "/api/pack/chat/featurecat/open":
        featurecat.ensure_intro(handler._current_user)
        snap = pack_chat.snapshot(
            touch_user=handler._current_user,
            viewer=handler._current_user,
            is_admin=handler._is_admin,
        )
        handler.send_json(
            200,
            {
                "ok": True,
                "latest_id": snap["latest_id"],
                "latest_del_seq": snap["latest_del_seq"],
            },
        )
        return True
    if path != "/api/pack/chat":
        return False
    try:
        after = int((qs.get("after") or ["0"])[0])
    except (ValueError, TypeError, IndexError):
        after = 0
    try:
        del_after = int((qs.get("del_after") or ["0"])[0])
    except (ValueError, TypeError, IndexError):
        del_after = 0
    data = pack_chat.snapshot(
        after,
        del_after,
        touch_user=handler._current_user,
        viewer=handler._current_user,
        is_admin=handler._is_admin,
    )
    handler.send_json(200, data)
    return True


def handle_post(handler: RequestHandler, path: str, body: dict) -> bool:
    if path == "/api/pack/chat":
        text = str(body.get("message") or "")
        raw_to = body.get("to")
        to_user = str(raw_to).strip() if raw_to is not None and str(raw_to).strip() else None

        def send() -> None:
            to_key = (to_user or "").lower()
            if to_key == pack_chat.BUGBOT_SENDER:
                if bot_reply.is_clear_command(text):
                    bugbot.on_clear_thread(handler._current_user)
                    mid = 0
                else:
                    mid = pack_chat.append_message(handler._current_user, text, to=to_user)
                    try:
                        bugbot.on_user_report(
                            handler._current_user, text, pack_message_id=mid
                        )
                    except ValueError as exc:
                        handler.send_json(400, {"error": str(exc)})
                        return
            elif to_key == pack_chat.FEATURECAT_SENDER:
                if bot_reply.is_clear_command(text):
                    featurecat.on_clear_thread(handler._current_user)
                    mid = 0
                else:
                    mid = pack_chat.append_message(handler._current_user, text, to=to_user)
                    try:
                        featurecat.on_user_submission(
                            handler._current_user, text, pack_message_id=mid
                        )
                    except ValueError as exc:
                        handler.send_json(400, {"error": str(exc)})
                        return
            else:
                parent_raw = body.get("parent_id")
                parent_id = int(parent_raw) if parent_raw is not None else None
                atts = body.get("attachments")
                att_list = atts if isinstance(atts, list) else None
                mid = pack_chat.append_message(
                    handler._current_user,
                    text,
                    to=to_user,
                    parent_id=parent_id,
                    attachments=att_list,
                )
            snap = pack_chat.snapshot(
                touch_user=handler._current_user,
                viewer=handler._current_user,
                is_admin=handler._is_admin,
            )
            handler.send_json(
                200,
                {
                    "ok": True,
                    "id": mid,
                    "latest_id": snap["latest_id"],
                    "latest_del_seq": snap["latest_del_seq"],
                },
            )

        handler.dispatch(send)
        return True
    if path == "/api/pack/chat/clear":
        if not handler._is_admin:
            handler.send_json(403, {"error": "Admin access required"})
            return True

        def clear() -> None:
            pack_chat.clear_messages()
            snap = pack_chat.snapshot(
                touch_user=handler._current_user,
                viewer=handler._current_user,
                is_admin=handler._is_admin,
            )
            handler.send_json(
                200,
                {
                    "ok": True,
                    "latest_id": snap["latest_id"],
                    "latest_del_seq": snap["latest_del_seq"],
                },
            )

        handler.dispatch(clear)
        return True
    if path.startswith("/api/pack/chat/") and path.endswith("/reactions"):
        rest = path[: -len("/reactions")].strip("/")
        mid_s = rest.split("/")[-1]
        try:
            message_id = int(mid_s)
        except ValueError:
            raise ValueError("Invalid message id")

        def react() -> None:
            emoji = str(body.get("emoji") or "")
            row = pack_chat.toggle_reaction(message_id, handler._current_user, emoji)
            msg = pack_chat.enrich_row(row, handler._current_user, is_admin=handler._is_admin)
            handler.send_json(200, {"ok": True, "message": msg})

        handler.dispatch(react)
        return True
    if path == "/api/pack/chat/attachments/claim-copy":
        try:
            message_id = int(body.get("message_id"))
            attachment_index = int(body.get("attachment_index"))
        except (TypeError, ValueError):
            raise ValueError("message_id and attachment_index required")

        def claim() -> None:
            payload = pack_chat.claim_attachment_copy(
                message_id, attachment_index, handler._current_user
            )
            handler.send_json(200, {"ok": True, **payload})

        handler.dispatch(claim)
        return True
    return False


def handle_delete(handler: RequestHandler, path: str, qs: dict | None = None) -> bool:
    prefix = "/api/pack/chat/"
    if not path.startswith(prefix):
        return False
    rest = path[len(prefix) :].strip()
    if not rest or "/" in rest:
        return False
    try:
        message_id = int(rest)
    except ValueError:
        handler.send_json(400, {"error": "Invalid message id"})
        return True

    def drop() -> None:
        pack_chat.delete_message(
            message_id,
            handler._current_user,
            is_admin=handler._is_admin,
        )
        snap = pack_chat.snapshot(
            touch_user=handler._current_user,
            viewer=handler._current_user,
            is_admin=handler._is_admin,
        )
        handler.send_json(
            200,
            {
                "ok": True,
                "latest_id": snap["latest_id"],
                "latest_del_seq": snap["latest_del_seq"],
            },
        )

    handler.dispatch(drop)
    return True