"""Per-user Study provider and OpenAI key (accounts.json)."""

from __future__ import annotations

import re

from . import accounts

STUDY_PROVIDERS = frozenset({"openai", "local"})
_KEY_MIN_LEN = 20
_KEY_PATTERN = re.compile(r"^(?:sk|xai)-[A-Za-z0-9_\-]+$")


def normalize_provider(raw: object) -> str:
    val = str(raw or "openai").strip().lower()
    if val not in STUDY_PROVIDERS:
        raise ValueError("provider must be openai or local")
    return val


def normalize_openai_api_key(raw: object) -> str | None:
    if raw is None:
        return None
    key = str(raw).strip()
    if not key:
        return None
    if len(key) < _KEY_MIN_LEN:
        raise ValueError("API key looks too short")
    if not _KEY_PATTERN.match(key):
        raise ValueError("API key should look like OpenAI (sk-…) or xAI (xai-…)")
    return key


def normalize_openai_model(raw: object) -> str | None:
    if raw is None:
        return None
    model = str(raw).strip()
    if not model:
        return None
    if len(model) > 64 or not re.match(r"^[a-zA-Z0-9._\-]+$", model):
        raise ValueError("model name invalid")
    return model


def _row(username: str) -> dict | None:
    return accounts.get_user(username)


def provider_for(username: str) -> str:
    row = _row(username)
    if not row:
        return "openai"
    return normalize_provider(row.get("study_ai_provider") or "openai")


def openai_api_key_for(username: str) -> str | None:
    row = _row(username)
    if not row:
        return None
    val = str(row.get("study_openai_api_key") or "").strip()
    return val or None


def openai_model_for(username: str) -> str | None:
    row = _row(username)
    if not row:
        return None
    val = str(row.get("study_openai_model") or "").strip()
    return val or None


def model_matches_vendor(model: str, api_key: str) -> bool:
    from . import openai_chat

    name = str(model or "").strip().lower()
    if not name:
        return True
    vendor = openai_chat.api_vendor(api_key)
    if vendor == "xai":
        return name.startswith("grok")
    return not name.startswith("grok")


def effective_model_for(username: str) -> str:
    from . import openai_chat

    key = openai_api_key_for(username)
    if not key:
        return openai_chat.default_model()
    stored = openai_model_for(username)
    if stored and model_matches_vendor(stored, key):
        return stored
    return openai_chat.default_model_for_key(key)


def _sanitize_stored_model(username: str) -> None:
    key = openai_api_key_for(username)
    stored = openai_model_for(username)
    if not key or not stored:
        return
    if model_matches_vendor(stored, key):
        return
    accounts.update_user(username, {"study_openai_model": None})


def key_hint(username: str) -> str | None:
    key = openai_api_key_for(username)
    if not key or len(key) < 4:
        return None
    return f"…{key[-4:]}"


def study_ready(username: str) -> bool:
    provider = provider_for(username)
    if provider == "local":
        from . import llama_local

        return bool(llama_local.ai_ready().get("ready"))
    return bool(openai_api_key_for(username))


def public_settings(username: str) -> dict:
    from . import llama_local
    from . import openai_chat

    _sanitize_stored_model(username)
    local = llama_local.ai_ready()
    has_key = bool(openai_api_key_for(username))
    provider = provider_for(username)
    key = openai_api_key_for(username)
    default_m = openai_chat.default_model_for_key(key) if key else openai_chat.default_model()
    stored = openai_model_for(username)
    return {
        "ok": True,
        "provider": provider,
        "openai_configured": has_key,
        "openai_key_hint": key_hint(username),
        "api_vendor": openai_chat.api_vendor(key) if key else None,
        "openai_model": stored,
        "effective_model": effective_model_for(username) if key else default_m,
        "default_openai_model": default_m,
        "local_sample_available": bool(local.get("ready")),
        "local_sample_enabled": bool(local.get("enabled")),
    }


def update_settings(username: str, body: dict) -> dict:
    fields: dict = {}
    if "provider" in body:
        fields["study_ai_provider"] = normalize_provider(body.get("provider"))
    if "openai_api_key" in body:
        raw = body.get("openai_api_key")
        if raw is None or str(raw).strip() == "":
            fields["study_openai_api_key"] = None
        else:
            fields["study_openai_api_key"] = normalize_openai_api_key(raw)
    if "openai_model" in body:
        raw = body.get("openai_model")
        if raw is None or str(raw).strip() == "":
            fields["study_openai_model"] = None
        else:
            fields["study_openai_model"] = normalize_openai_model(raw)
    if not fields:
        raise ValueError("Nothing to save")
    accounts.update_user(username, fields)
    return public_settings(username)