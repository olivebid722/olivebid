"""API keys the user brings, kept encrypted.

The platform ships with no provider key and is useful without one: every LLM
step falls back to a deterministic result. But a client who *has* an OpenAI or
Anthropic account should not have to edit a `.env` and restart containers to
use it — they should paste the key into a screen, like they already do for a
tender portal's credentials.

**Why a row and not an environment variable.** Environment variables belong to
the deployment; these belong to the organisation. Two tenants on one instance
have different keys, a key is rotated without a restart, and the person
rotating it is not the person with shell access. The connectors made this
distinction years ago — J360's password is a credential, not configuration —
and a model provider is the same kind of thing.

**Why encrypted, and what that does and does not buy.** The ciphertext is
Fernet, keyed by `SMARTTENDER_SECURITY__ENCRYPTION_KEY`. It protects against a
database dump, a backup copied somewhere careless, and a `SELECT` by someone
with read access to Postgres. It does NOT protect against someone who can read
the application's environment — they have the key. That is the honest
boundary, and it is worth having: a leaked database is the common incident, a
compromised application host is a different and worse one.

The plaintext key is never returned by the API. `hint` carries the last four
characters so a human can tell two keys apart, which is the only thing they
ever need to do with it after saving.
"""

from __future__ import annotations

import uuid as uuid_module

from sqlalchemy import Boolean, Index, LargeBinary, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

__all__ = ["ApiCredential"]


class ApiCredential(Base, TimestampMixin):
    """One provider key, for one organisation."""

    __tablename__ = "api_credentials"
    __table_args__ = (
        # One active key per purpose per organisation. Rotating replaces it;
        # the history is not kept, because a superseded secret is a liability
        # rather than an audit record.
        UniqueConstraint("tenant_id", "purpose", name="uq_credential_tenant_purpose"),
        Index("ix_api_credentials_tenant", "tenant_id"),
        {"comment": "Provider API keys supplied by the user, encrypted at rest."},
    )

    id: Mapped[uuid_module.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid_module.uuid4
    )
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, default="default")

    #: What the key is used FOR, not who issues it: `llm` (the platform's
    #: refinement, adaptation and letter), `agent` (prospect research),
    #: `search` (the agent's web search). Keyed by purpose because that is
    #: what the code asks for — "give me the key for the agent" — and because
    #: one provider can serve two purposes with different keys.
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)

    #: `openai` | `anthropic` | `mistral` | `openrouter` | `tavily` | `brave` …
    #: Stored so the UI can show it and so `base_url` can be defaulted, never
    #: used to decide behaviour: the client speaks one protocol.
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)

    secret: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    #: Last four characters, in clear. Enough to tell two keys apart and
    #: useless to anyone who steals it.
    hint: Mapped[str] = mapped_column(String(8), nullable=False, default="")

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    #: Result of the last reachability check: `unknown` | `ok` | `failed`.
    #: A key that was pasted wrong should say so on the screen where it was
    #: pasted, not three days later inside a failed generation.
    last_check: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    last_check_detail: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
