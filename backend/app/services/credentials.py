"""Reading and writing the API keys a user brought.

One rule runs through this module: **a key the platform cannot protect is a
key the platform refuses to store.** Without
`SMARTTENDER_SECURITY__ENCRYPTION_KEY` every write here fails loudly and says
why. Generating a key silently, or falling back to a hardcoded one, would let
the screen report "clé enregistrée" over a column anyone with a database dump
can read — which is worse than refusing, because it is believed.

Resolution order, when something needs a provider key:

    1. the organisation's stored credential, if active
    2. the deployment's environment variable
    3. nothing — and the caller falls back to its deterministic path

The stored key wins because it is the more specific one: an environment
variable is what the operator configured for everybody, a credential is what
this organisation chose for itself.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.logging import get_logger

logger = get_logger(__name__)

__all__ = [
    "CredentialError",
    "ResolvedProvider",
    "PROVIDER_DEFAULTS",
    "decrypt_secret",
    "encrypt_secret",
    "resolve_provider",
]

#: Sensible base URL and model per provider, so the screen can fill them in.
#: Overridable on every credential: a self-hosted vLLM is "openai" as far as
#: the protocol is concerned and lives at a different address.
PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "anthropic": {
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-sonnet-5-5",
    },
    "mistral": {"base_url": "https://api.mistral.ai/v1", "model": "mistral-small-latest"},
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "nvidia/nemotron-3-super-120b-a12b:free",
    },
    "ollama": {"base_url": "http://localhost:11434/v1", "model": "llama3.1"},
    "tavily": {"base_url": "", "model": ""},
    "brave": {"base_url": "", "model": ""},
}


class CredentialError(Exception):
    """A key cannot be stored or read."""


@dataclass(slots=True)
class ResolvedProvider:
    """What a caller needs to talk to a provider, and where it came from."""

    api_key: str
    base_url: str
    model: str
    provider: str
    #: `credential` | `environment` | `none` — shown in the interface so a
    #: user can tell whether the key they just pasted is the one in use.
    source: str


def _fernet():
    from app.core.config import get_settings

    key = (get_settings().security.encryption_key or "").strip()
    if not key:
        raise CredentialError(
            "SMARTTENDER_SECURITY__ENCRYPTION_KEY n'est pas configurée. "
            "Sans elle, une clé d'API serait stockée en clair : le dépôt est "
            "refusé plutôt que de le laisser croire."
        )
    try:
        from cryptography.fernet import Fernet

        return Fernet(key.encode() if isinstance(key, str) else key)
    except ImportError as exc:  # pragma: no cover - declared dependency
        raise CredentialError("La bibliothèque de chiffrement est absente.") from exc
    except Exception as exc:
        raise CredentialError(
            "SMARTTENDER_SECURITY__ENCRYPTION_KEY n'est pas une clé Fernet valide "
            "(32 octets encodés en base64 url-safe)."
        ) from exc


def encrypt_secret(plaintext: str) -> tuple[bytes, str]:
    """Returns (ciphertext, hint). The hint is the last four characters."""
    if not plaintext or not plaintext.strip():
        raise CredentialError("La clé est vide.")
    clean = plaintext.strip()
    return _fernet().encrypt(clean.encode()), clean[-4:]


def decrypt_secret(ciphertext: bytes) -> str:
    try:
        return _fernet().decrypt(ciphertext).decode()
    except CredentialError:
        raise
    except Exception as exc:
        # Almost always a rotated encryption key against old rows. Saying so
        # beats "invalid token", which sends people looking at the API key.
        raise CredentialError(
            "Déchiffrement impossible. La clé de chiffrement a-t-elle changé "
            "depuis l'enregistrement ?"
        ) from exc


def resolve_provider(purpose: str, *, tenant: str, session) -> ResolvedProvider:
    """The key to use for one purpose, stored one first.

    Takes a SYNCHRONOUS session: every caller is a worker. The API never needs
    a provider key — it dispatches to the AI worker — so an async variant
    would exist only to be unused.
    """
    from app.core.config import get_settings
    from app.db.models.credential import ApiCredential

    settings = get_settings()

    row = (
        session.query(ApiCredential)
        .filter(ApiCredential.tenant_id == tenant)
        .filter(ApiCredential.purpose == purpose)
        .filter(ApiCredential.is_active.is_(True))
        .first()
    )
    if row is not None:
        try:
            secret = decrypt_secret(row.secret)
        except CredentialError as exc:
            # Degrade to the environment rather than fail: an unreadable
            # credential is a configuration problem, and the deployment may
            # still have a working key.
            logger.warning("credentials.unreadable", purpose=purpose, error=str(exc)[:160])
        else:
            defaults = PROVIDER_DEFAULTS.get(row.provider, {})
            return ResolvedProvider(
                api_key=secret,
                base_url=row.base_url or defaults.get("base_url", ""),
                model=row.model or defaults.get("model", ""),
                provider=row.provider,
                source="credential",
            )

    if purpose == "agent":
        key, base_url, model = settings.agent.resolved(settings.llm)
        provider = "openrouter" if "openrouter" in (base_url or "") else "mistral"
    elif purpose == "search":
        key = settings.agent.search_api_key
        base_url, model, provider = "", "", settings.agent.search_provider
    else:
        key = settings.llm.mistral_api_key
        base_url, model, provider = settings.llm.base_url, settings.llm.model, "mistral"

    return ResolvedProvider(
        api_key=key or "",
        base_url=base_url or "",
        model=model or "",
        provider=provider,
        source="environment" if key else "none",
    )
