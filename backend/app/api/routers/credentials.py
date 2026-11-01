"""Managing the provider keys an organisation brought.

The plaintext key leaves the browser once, on the way in, and never comes
back: every response carries only the provider, the last four characters and
the result of the last check. A screen that can re-display a secret is a
screen that leaks it to whoever is standing behind the user.

Saving runs a reachability check immediately. A mistyped key should say so on
the screen where it was typed, not three days later inside a failed
generation that somebody then debugs as a template problem.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Any

import anyio
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, get_session, require_principal
from app.core.logging import get_logger
from app.db.models.credential import ApiCredential
from app.services.credentials import (
    PROVIDER_DEFAULTS,
    CredentialError,
    encrypt_secret,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/credentials", tags=["credentials"])

__all__ = ["router"]

_PURPOSES = {"llm", "agent", "search"}


class CredentialWrite(BaseModel):
    #: `llm` (refinement, CV adaptation, letter) · `agent` (prospect research)
    #: · `search` (the agent's web search).
    purpose: str = Field(max_length=16)
    provider: str = Field(max_length=32)
    api_key: str = Field(min_length=8, max_length=512)
    base_url: str | None = Field(default=None, max_length=512)
    model: str | None = Field(default=None, max_length=128)


def _as_dict(row: ApiCredential) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "purpose": row.purpose,
        "provider": row.provider,
        "base_url": row.base_url,
        "model": row.model,
        # Never the secret. The hint is what a human needs to tell two keys
        # apart, and it is the only part they ever need again.
        "hint": row.hint,
        "is_active": row.is_active,
        "last_check": row.last_check,
        "last_check_detail": row.last_check_detail,
        "created_by": row.created_by,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


async def _dump(session: AsyncSession, row: ApiCredential) -> dict[str, Any]:
    """Sérialiser une ligne qui vient d'être écrite.

    `_as_dict` seul ne suffit pas après une écriture : `updated_at` est posée
    par le serveur, donc expirée dès le `flush()`, et la relire est une
    entrée-sortie qu'un accès d'attribut ne peut pas attendre. Le
    rafraîchissement se fait donc ici, où l'on a le droit d'attendre, et toute
    route qui écrit passe par cette fonction plutôt que par `_as_dict`.
    """
    await session.refresh(row)
    return _as_dict(row)


def _probe(provider: str, api_key: str, base_url: str, model: str) -> tuple[str, str]:
    """One cheap call, to prove the key works before anything depends on it."""
    import httpx

    try:
        if provider == "tavily":
            response = httpx.post(
                "https://api.tavily.com/search",
                json={"api_key": api_key, "query": "test", "max_results": 1},
                timeout=25,
            )
        elif provider == "brave":
            response = httpx.get(
                "https://api.search.brave.com/res/v1/web/search",
                params={"q": "test", "count": 1},
                headers={"X-Subscription-Token": api_key, "Accept": "application/json"},
                timeout=25,
            )
        else:
            response = httpx.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 1,
                    "messages": [{"role": "user", "content": "ok"}],
                },
                timeout=30,
            )
    except Exception as exc:
        return "failed", f"{type(exc).__name__}: {str(exc)[:160]}"

    if response.status_code < 400:
        return "ok", ""
    if response.status_code == 429:
        # The key is valid — the account is rate-limited. Reporting that as a
        # bad key sends the user to regenerate a key that was never the
        # problem.
        return "ok", "Clé valide, mais le quota du fournisseur est atteint."
    if response.status_code in (401, 403):
        return "failed", "Clé refusée par le fournisseur (401/403)."
    return "failed", f"HTTP {response.status_code}: {response.text[:140]}"


def _invalidate() -> None:
    """Drop the workers' cached lookup.

    Best effort, and in-process only: this runs in the API, while the LLM
    lives in the workers. Their own 60-second TTL is what actually makes a
    saved key take effect there — this just spares the API the same wait.
    """
    try:
        from app.services.llm import reset_credential_cache

        reset_credential_cache()
    except Exception:  # pragma: no cover - never worth failing a save
        pass


@router.get("", summary="Provider keys for this organisation")
async def list_credentials(
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    rows = (
        (
            await session.execute(
                select(ApiCredential).where(ApiCredential.tenant_id == principal.tenant)
            )
        )
        .scalars()
        .all()
    )
    return {
        "items": [_as_dict(row) for row in rows],
        # So the screen can prefill a base URL and a model the moment somebody
        # picks a provider, instead of asking them to know them.
        "providers": PROVIDER_DEFAULTS,
    }


@router.put("", summary="Store or replace a provider key")
async def save_credential(
    payload: CredentialWrite,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    if payload.purpose not in _PURPOSES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Usage inconnu : {payload.purpose}. Attendu : {', '.join(sorted(_PURPOSES))}.",
        )

    defaults = PROVIDER_DEFAULTS.get(payload.provider, {})
    base_url = payload.base_url or defaults.get("base_url", "")
    model = payload.model or defaults.get("model", "")

    try:
        ciphertext, hint = await anyio.to_thread.run_sync(
            lambda: encrypt_secret(payload.api_key)
        )
    except CredentialError as exc:
        # 503, not 422: nothing is wrong with what the user sent. The
        # deployment cannot protect it.
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    state, detail = await anyio.to_thread.run_sync(
        lambda: _probe(payload.provider, payload.api_key, base_url, model)
    )

    row = (
        await session.execute(
            select(ApiCredential)
            .where(ApiCredential.tenant_id == principal.tenant)
            .where(ApiCredential.purpose == payload.purpose)
        )
    ).scalar_one_or_none()

    if row is None:
        row = ApiCredential(tenant_id=principal.tenant, purpose=payload.purpose)
        session.add(row)

    row.provider = payload.provider
    row.base_url = base_url or None
    row.model = model or None
    row.secret = ciphertext
    row.hint = hint
    row.is_active = True
    row.last_check = state
    row.last_check_detail = detail or None
    row.created_by = principal.identity
    await session.flush()

    _invalidate()
    logger.info(
        "api.credential_saved",
        purpose=payload.purpose,
        provider=payload.provider,
        check=state,
        actor=principal.identity,
    )
    return await _dump(session, row)


@router.post("/{credential_id}/check", summary="Re-test a stored key")
async def check_credential(
    credential_id: uuid_module.UUID,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    row = await _load(session, credential_id, principal.tenant)

    from app.services.credentials import decrypt_secret

    # Tout ce dont le thread a besoin est lu ici, dans le contexte asynchrone,
    # et passé par valeur. Lire `row.provider` depuis le thread paraît
    # inoffensif, mais un attribut expiré y déclenche un chargement paresseux,
    # donc une entrée-sortie hors contexte greenlet : SQLAlchemy lève
    # `MissingGreenlet` et le bouton de diagnostic répond 500.
    cipher = row.secret
    provider = row.provider
    base_url = row.base_url or ""
    model = row.model or ""

    try:
        secret = await anyio.to_thread.run_sync(lambda: decrypt_secret(cipher))
    except CredentialError as exc:
        row.last_check = "failed"
        row.last_check_detail = str(exc)[:300]
        await session.flush()
        return await _dump(session, row)

    state, detail = await anyio.to_thread.run_sync(
        lambda: _probe(provider, secret, base_url, model)
    )
    row.last_check = state
    row.last_check_detail = detail or None
    await session.flush()
    return await _dump(session, row)


@router.delete(
    "/{credential_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Forget a provider key",
)
async def delete_credential(
    credential_id: uuid_module.UUID,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> None:
    row = await _load(session, credential_id, principal.tenant)
    await session.delete(row)
    _invalidate()
    logger.info("api.credential_deleted", purpose=row.purpose, actor=principal.identity)


async def _load(
    session: AsyncSession, credential_id: uuid_module.UUID, tenant: str
) -> ApiCredential:
    row = (
        await session.execute(
            select(ApiCredential)
            .where(ApiCredential.id == credential_id)
            .where(ApiCredential.tenant_id == tenant)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Clé introuvable.")
    return row
