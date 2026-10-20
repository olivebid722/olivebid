"""Mistral, used to refine what the deterministic pipeline could not.

An *improvement*, never a dependency. Every call site keeps its deterministic
result and only replaces it when the model returns something better-formed, so
a missing key, an exhausted quota, a timeout or an outage costs quality and
never availability. That is not defensive habit — it is what lets this be
switched on for one document type and off for another without the pipeline
noticing.

Three locks stand between a document and the network, and each catches what the
others do not:

1. **Scope.** ``LlmSettings.allows(kind)`` decides whether this *kind* of
   document may be sent at all, and defaults to tenders only.
2. **Redaction.** Whatever is sent passes through :mod:`app.services.redaction`
   first. Public notices lose nothing; a CV loses its identity and keeps its
   competence.
3. **Bounds.** A character ceiling per call and a timeout, because a model that
   silently costs more on a long dossier is how a free tier becomes a bill, and
   a slow one is how ingestion stops.

The redaction step is not optional even for tenders. A notice names its buyer's
contact — a person, with an email and a phone — and that person did not consent
to anything either.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

__all__ = [
    "LlmResult",
    "MistralClient",
    "get_llm",
    "reset_credential_cache",
    "reset_llm",
]


@dataclass(slots=True)
class LlmResult:
    """What a call produced, and what it cost.

    ``ok`` is false for every failure mode — disabled, out of scope, refused,
    timed out, malformed. The caller checks one flag and keeps its own result
    otherwise; it never has to distinguish "the model is off" from "the model
    broke", because the correct response is identical.
    """

    ok: bool
    content: str = ""
    reason: str | None = None
    #: Tokens the call consumed, as the API reported them. Read rather than
    #: estimated: this is the number the audit trail needs and the one that
    #: bounds what the LLM layer costs. The response carried it from the
    #: first call and it was being discarded.
    tokens_in: int = 0
    tokens_out: int = 0
    #: Which model answered. A document produced six months ago was produced
    #: by a specific one, and "mistral-small-latest" will not mean then what
    #: it means now.
    model: str | None = None
    #: Placeholders substituted before sending. Surfaced so a run can be shown
    #: to have been anonymised, without recording what was removed.
    redactions: dict[str, int] | None = None

    def as_json(self) -> Any | None:
        """Parse the content as JSON, tolerating a fenced code block.

        Models wrap JSON in ``` fences even when told not to. Failing on that
        would discard a correct answer over its packaging.
        """
        if not self.ok or not self.content:
            return None
        body = self.content.strip()
        if body.startswith("```"):
            body = body.split("\n", 1)[-1]
            body = body.rsplit("```", 1)[0]
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            logger.info("llm.non_json_response", head=body[:120])
            return None


#: How long a credential read is trusted before the database is asked again.
#:
#: Workers are long-lived processes, so a key saved through the interface has
#: to reach them without a restart. Reading the row on every call would put a
#: query in front of every LLM request for a value that changes a few times a
#: year; a minute is short enough that "I pasted the key, why is nothing using
#: it" never becomes a support question, and long enough to be free.
_CREDENTIAL_TTL_SECONDS = 60.0

_credential_cache: dict[str, tuple[float, Any]] = {}
_credential_lock = threading.Lock()


def _credential_override(tenant: str = "default"):
    """The organisation's stored LLM key, or None.

    Every failure returns None and the caller falls back to the environment.
    A platform that refuses to run because it could not read an optional
    credential has turned an improvement into a dependency, which is the one
    thing the LLM integration is not allowed to become.
    """
    import time

    now = time.monotonic()
    with _credential_lock:
        cached = _credential_cache.get(tenant)
        if cached and now - cached[0] < _CREDENTIAL_TTL_SECONDS:
            return cached[1]

    resolved = None
    try:
        from app.db.session import session_scope
        from app.services.credentials import resolve_provider

        with session_scope() as session:
            candidate = resolve_provider("llm", tenant=tenant, session=session)
        if candidate.source == "credential" and candidate.api_key:
            resolved = candidate
    except Exception as exc:
        logger.info("llm.credential_lookup_skipped", error=str(exc)[:160])

    with _credential_lock:
        _credential_cache[tenant] = (now, resolved)
    return resolved


def reset_credential_cache() -> None:
    """Drop the cached lookup. Called when a key is saved or removed."""
    with _credential_lock:
        _credential_cache.clear()


class MistralClient:
    """A minimal, failure-tolerant client. No SDK — one endpoint, one shape."""

    def __init__(self) -> None:
        settings = get_settings().llm
        self.settings = settings

    def _provider(self) -> tuple[str, str, str]:
        """(api_key, base_url, model) — the stored credential first."""
        override = _credential_override()
        if override is not None:
            return (
                override.api_key,
                override.base_url or self.settings.base_url,
                override.model or self.settings.model,
            )
        return (
            self.settings.mistral_api_key,
            self.settings.base_url,
            self.settings.model,
        )

    # ------------------------------------------------------------------
    def complete(
        self,
        *,
        system: str,
        user: str,
        kind: str,
        known_names: list[str] | None = None,
        max_tokens: int = 1200,
    ) -> LlmResult:
        """Send one prompt. Returns a result rather than raising, always.

        ``kind`` is ``tender`` or ``cv`` and is checked against the configured
        scope before anything is prepared — the cheapest possible refusal, and
        one that cannot be skipped by a caller that forgot.
        """
        settings = self.settings
        # A stored credential enables the path just as an environment key
        # does; checking only the latter would leave a user who pasted a key
        # looking at a deterministic fallback with no explanation.
        if not settings.enabled and _credential_override() is None:
            return LlmResult(ok=False, reason="disabled")
        if not settings.allows(kind):
            return LlmResult(ok=False, reason=f"out_of_scope:{kind}")

        from app.services.redaction import redact

        report = redact(user, known_names=known_names)
        payload_text = report.text[: settings.max_input_chars]
        truncated = len(report.text) > settings.max_input_chars

        try:
            content, usage = self._post(system, payload_text, max_tokens)
        except Exception as exc:
            # Every failure lands here and looks the same to the caller, which
            # is the point: the deterministic result is kept either way.
            logger.warning(
                "llm.call_failed", kind=kind, error=str(exc)[:200],
                error_type=type(exc).__name__,
            )
            return LlmResult(ok=False, reason=type(exc).__name__)

        logger.info(
            "llm.call_completed",
            kind=kind,
            chars_sent=len(payload_text),
            truncated=truncated,
            # Counts only. Logging the values would move the personal data
            # rather than remove it.
            redactions=report.counts,
            chars_received=len(content),
            **usage,
        )
        return LlmResult(
            ok=True, content=content, redactions=report.counts, **usage
        )

    # ------------------------------------------------------------------
    def _post(self, system: str, user: str, max_tokens: int) -> tuple[str, dict[str, Any]]:
        import httpx

        settings = self.settings
        api_key, base_url, model = self._provider()
        response = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": settings.temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=settings.timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        usage = body.get("usage") or {}
        return (
            str(body["choices"][0]["message"]["content"] or ""),
            {
                "tokens_in": int(usage.get("prompt_tokens") or 0),
                "tokens_out": int(usage.get("completion_tokens") or 0),
                "model": str(body.get("model") or model),
            },
        )

    def health(self) -> LlmResult:
        """One cheap call, to prove the key works before anything depends on it."""
        return self.complete(
            system="Réponds exactement: OK",
            user="ping",
            kind="tender",
            max_tokens=8,
        )


_client: MistralClient | None = None
_lock = threading.Lock()


def get_llm() -> MistralClient:
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = MistralClient()
    return _client


def reset_llm() -> None:
    """Drop the cached client. Tests and configuration reloads only."""
    global _client
    _client = None
