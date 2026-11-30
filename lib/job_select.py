"""Create download jobs from search result rows."""

from __future__ import annotations

from typing import Any

from . import jobs
from . import irc_targets
from . import job_download
from . import quota
from . import soulseek_limits
from .download_reserve import estimate_download_reserve_bytes
from .irc_commands import resolve_download_command
from .irc_worker import worker

BATCH_MAX = 5


def _queue_download(owner: str, **fields) -> dict:
    reserve = int(fields.pop("quota_reserve_bytes", 0) or 0)
    if reserve <= 0:
        reserve = estimate_download_reserve_bytes(row=fields.get("_reserve_row"))
    fields.pop("_reserve_row", None)
    with quota.storage_transaction(owner):
        quota.assert_download_can_fit(reserve, owner)
        job = jobs.create_job(
            "download",
            owner=owner,
            quota_reserve_bytes=reserve,
            **fields,
        )
    worker.enqueue(job["id"])
    return job


def create_download_from_search(
    parent: dict,
    *,
    command: str,
    title: str | None,
    irc_target: str | None,
    owner: str,
    validated_channel,
    row: dict[str, Any] | None = None,
    xdcc: dict[str, Any] | None = None,
    soulseek: dict[str, Any] | None = None,
) -> dict:
    parent_channel = validated_channel(parent.get("channel"))
    row_target = irc_target
    if parent_channel == irc_targets.SEARCH_ALL_ID:
        if not row_target:
            raise ValueError("irc_target required for all-network search results")
        channel = validated_channel(row_target)
    else:
        channel = parent_channel

    soulseek_blob = soulseek
    if soulseek_blob is None and isinstance(row, dict):
        if job_download.row_is_soulseek(row):
            soulseek_blob = job_download.validate_soulseek_row(row)
            channel = irc_targets.SOULSEEK_INDEX_ID

    if soulseek_blob:
        soulseek_limits.assert_download_allowed(owner)
        soulseek_limits.record_download(owner)
        cmd = command if command.strip() else "soulseek"
        reserve = estimate_download_reserve_bytes(row=row, soulseek=soulseek_blob)
        job = _queue_download(
            owner,
            command=cmd,
            channel=channel,
            title=title,
            parent_id=str(parent.get("id") or ""),
            download_kind="soulseek",
            soulseek=soulseek_blob,
            quota_reserve_bytes=reserve,
        )
        return job

    xdcc_blob = xdcc
    if xdcc_blob is None and isinstance(row, dict):
        if job_download.row_is_xdcc(row):
            xdcc_blob = job_download.validate_xdcc_row(row)
            channel = validated_channel(str(row.get("irc_target") or parent_channel))

    all_results = parent.get("results") if isinstance(parent.get("results"), list) else []
    results = list(all_results)
    if parent_channel == irc_targets.SEARCH_ALL_ID:
        results = [r for r in results if str(r.get("irc_target") or "") == channel]

    if xdcc_blob:
        irc_cmd = command if command.strip() else f"!xdcc #{xdcc_blob['slot']}"
        fields: dict[str, Any] = {"xdcc": xdcc_blob}
        reserve = estimate_download_reserve_bytes(row=row)
        job = _queue_download(
            owner,
            command=irc_cmd,
            channel=channel,
            title=title,
            parent_id=str(parent.get("id") or ""),
            download_kind="xdcc",
            quota_reserve_bytes=reserve,
            **fields,
        )
        return job

    irc_cmd, rewrite_hint, redirect = resolve_download_command(
        channel,
        command,
        title=title,
        search_results=results,
        all_search_results=all_results if parent_channel == irc_targets.SEARCH_ALL_ID else None,
    )
    if redirect:
        channel = validated_channel(redirect)
    fields = {}
    if irc_cmd != command:
        fields["command_original"] = command
    if redirect:
        fields["fetch_redirect_target"] = redirect
    if rewrite_hint:
        fields["command_rewrite_hint"] = rewrite_hint
    reserve = estimate_download_reserve_bytes(row=row)
    job = _queue_download(
        owner,
        command=irc_cmd,
        channel=channel,
        title=title,
        parent_id=str(parent.get("id") or ""),
        quota_reserve_bytes=reserve,
        **fields,
    )
    return job