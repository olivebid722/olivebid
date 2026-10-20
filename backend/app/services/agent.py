"""The prospect-research agent: a loop, not a prompt.

Every other use of a model in this platform is a single round trip — we ask a
question we formulated entirely, we parse one answer, we keep it or discard it.
That is a *call*, and stringing several together is a chain. Neither is an
agent, and the difference is not vocabulary: in a chain **we** decide what
happens next, and here the model does.

    nous   : "renseigne-toi sur ce prospect", outils : recherche_web, ouvrir_page
    modèle : recherche_web("GIP OKANTIS")
    nous   : [exécutons, renvoyons les résultats]
    modèle : ouvrir_page("okantis.fr/a-propos")
    nous   : [exécutons]
    modèle : "il me manque le chiffre d'affaires" → recherche_web(...)
    modèle : rend le dossier structuré.  FIN.

**Two tool protocols, because free models.** A provider that implements
OpenAI's `tools` parameter gets it. Many free OpenRouter endpoints do not, and
on those the loop would end on the first turn with a model describing a tool
call in prose. So there is a fallback: the tools are described in the system
prompt and the model answers with a JSON action, which any instruction-tuned
model can do. `protocol` records which one ran, because a dossier produced
through the fallback is not evidence that native tool-calling works.

**Everything a fact claims is carried with its source.** The schema has no
field for an unsourced assertion: each one holds the URL the agent read it on.
That is the same rule the document module already answers to — a reformulation
that cannot be traced to the CV is refused — applied to the open web, where it
matters more, because here the model is reading pages nobody vetted.

**Bounded twice, and the dossier says which bound it hit.** `max_iterations`
caps the conversation, `max_tokens_total` caps the spend. A run that stops
early is a partial dossier marked partial, never a dossier that looks finished.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

#: Sent by every tool.
#:
#: Wikimedia refuses a request whose User-Agent carries no way to reach the
#: operator — measured: HTTP 403 with "Please respect our robot policy". They
#: are right to, and the rule is a good one to honour everywhere rather than
#: only where it is enforced: a page we fetch is somebody's bandwidth.
_USER_AGENT = "OliveBidBot/1.0 (+https://github.com/LtayefAhmed/CSTAM; recherche prospect)"

__all__ = [
    "AgentResult",
    "ToolCall",
    "research_prospect",
]

#: The shape the agent must end on. Described to the model, and checked on the
#: way out: a key it invents is dropped rather than stored.
_SCHEMA_KEYS = (
    "secteur",
    "taille_estimee",
    "chiffre_affaires_estime",
    "projets_passes",
    "partenaires",
    "exigences_domaine",
    "positionnement_concurrentiel",
    "budget_estime",
)

#: Lists of facts. Each item is an object with `fait` and `source`.
_FACT_LISTS = ("projets_passes", "partenaires", "exigences_domaine")

_SYSTEM = """Tu es un analyste chargé de préparer une réunion commerciale.

On te donne le nom d'un acheteur public ou privé et l'objet de sa consultation.
Tu dois produire un dossier factuel sur CET ACHETEUR — pas sur la consultation.

RÈGLES ABSOLUES
1. Chaque fait que tu affirmes doit venir d'une page que tu as ouverte, et tu
   cites son URL. Un fait sans source n'a pas sa place dans le dossier.
2. Si tu ne trouves pas une information, laisse le champ vide. Ne devine pas.
   Un champ vide est une question que le commercial posera ; un champ inventé
   est une erreur qu'il répétera devant le client.
3. Tu disposes d'un nombre limité d'actions. Cherche, ouvre les deux ou trois
   pages les plus prometteuses, puis conclus.

Quand tu as terminé, réponds UNIQUEMENT par un objet JSON de cette forme :

{
  "secteur": {"fait": "...", "source": "https://..."},
  "taille_estimee": {"fait": "...", "source": "https://..."},
  "chiffre_affaires_estime": {"fait": "...", "source": "https://..."},
  "projets_passes": [{"fait": "...", "source": "https://..."}],
  "partenaires": [{"fait": "...", "source": "https://..."}],
  "exigences_domaine": [{"fait": "...", "source": "https://..."}],
  "positionnement_concurrentiel": {"fait": "...", "source": "https://..."},
  "budget_estime": {"fait": "...", "source": "https://..."}
}

Omets une clé plutôt que de la remplir sans source."""

_FALLBACK_PROTOCOL = """

Ce modèle n'appelle pas d'outils nativement. Pour utiliser un outil, réponds
UNIQUEMENT par :

{"outil": "recherche_web", "arguments": {"requete": "..."}}
{"outil": "ouvrir_page", "arguments": {"url": "https://..."}}

Pour conclure, réponds par le JSON du dossier, sans clé "outil"."""

_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "recherche_web",
            "description": "Cherche sur le web et renvoie des titres, URL et extraits.",
            "parameters": {
                "type": "object",
                "properties": {
                    "requete": {"type": "string", "description": "La requête à envoyer."}
                },
                "required": ["requete"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ouvrir_page",
            "description": "Ouvre une URL et renvoie son texte.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "L'adresse à ouvrir."}
                },
                "required": ["url"],
            },
        },
    },
]


@dataclass(slots=True)
class ToolCall:
    """One action the model chose, and what it got back."""

    tool: str
    arguments: dict[str, Any]
    result_chars: int
    ok: bool
    detail: str = ""


@dataclass(slots=True)
class AgentResult:
    """A prospect dossier, and how it was reached."""

    ok: bool
    facts: dict[str, Any] = field(default_factory=dict)
    trace: list[ToolCall] = field(default_factory=list)
    iterations: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    model: str = ""
    protocol: str = "native"
    #: Whether any page actually named the buyer. False means the agent only
    #: ever read pages about something else.
    entity_confirmed: bool = False
    #: `complete` | `iterations` | `tokens` | `failed` | `entity_not_found`
    stop_reason: str = "complete"
    error: str = ""

    @property
    def tokens_total(self) -> int:
        return self.tokens_in + self.tokens_out


# --------------------------------------------------------------------------
# Tools
# --------------------------------------------------------------------------
#: Words that name a kind of organisation rather than the organisation.
#:
#: "Enseigne Lumen Mode" is the same prospect as "Lumen Mode"; requiring the
#: prefix would reject the page that does mention it.
_GENERIC_PREFIXES = frozenset(
    {
        "enseigne", "groupe", "societe", "société", "cabinet", "office", "agence",
        "entreprise", "compagnie", "etablissement", "établissement", "direction",
        "ministere", "ministère", "gip", "sa", "sas", "sarl", "spa", "the",
    }
)


def _entity_core(buyer: str) -> str:
    """The distinctive part of a buyer's name, normalised."""
    from app.core.identity import normalize_text

    words = [w for w in normalize_text(buyer).split() if w and w not in _GENERIC_PREFIXES]
    return " ".join(words)


def _page_mentions(text: str, core: str) -> bool:
    """Whether a page is about this organisation, as a CONTIGUOUS phrase.

    Token overlap is not enough, and the corpus proved it. Asked about the
    fictional "Enseigne Lumen Mode", the agent searched seven times, found
    nothing, and settled on `lumenfashionconsulting.com` — a real fashion
    consultancy — then reported its sector, its past projects and its
    positioning as the prospect's. Every fact carried a source, so the
    sourcing rule held perfectly; the source was simply about somebody else.
    That page contains "Lumen", so any per-word check passes it. It does not
    contain "lumen mode".

    A commercial proposal built on that describes the wrong company, which is
    worse than one that admits it found nothing.
    """
    from app.core.identity import normalize_text

    return bool(core) and core in normalize_text(text)


def _search_wikipedia(query: str, *, limit: int, timeout: float) -> tuple[str, bool]:
    """Wikipedia's open search API. No key, no rate limit worth the name.

    Narrow by construction: it finds organisations that have an article. For a
    large buyer that is often the one page carrying sector, size and history in
    a form nobody has to guess at; for a small one it returns nothing, and the
    agent is told so and moves on.
    """
    import httpx

    try:
        response = httpx.get(
            "https://fr.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": query,
                "srlimit": limit,
                "srprop": "snippet",
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
        hits = (response.json().get("query") or {}).get("search") or []
    except Exception as exc:
        return f"La recherche a échoué ({type(exc).__name__}).", False

    if not hits:
        return "Aucun résultat. Essaie une requête plus large.", True

    import re as _re

    lines = []
    for hit in hits:
        title = hit.get("title", "")
        snippet = _re.sub(r"<[^>]+>", "", hit.get("snippet", ""))
        slug = title.replace(" ", "_")
        lines.append(f"- {title}\n  https://fr.wikipedia.org/wiki/{slug}\n  {snippet}")
    return "\n".join(lines), True


def _search_tavily(query: str, *, limit: int, timeout: float, key: str) -> tuple[str, bool]:
    import httpx

    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            json={"api_key": key, "query": query, "max_results": limit},
            timeout=timeout,
        )
        response.raise_for_status()
        hits = response.json().get("results") or []
    except Exception as exc:
        return f"La recherche a échoué ({type(exc).__name__}).", False
    if not hits:
        return "Aucun résultat. Essaie une requête plus large.", True
    return "\n".join(
        f"- {h.get('title', '')}\n  {h.get('url', '')}\n  {(h.get('content') or '')[:300]}"
        for h in hits
    ), True


def _search_brave(query: str, *, limit: int, timeout: float, key: str) -> tuple[str, bool]:
    import httpx

    try:
        response = httpx.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": limit},
            headers={"X-Subscription-Token": key, "Accept": "application/json"},
            timeout=timeout,
        )
        response.raise_for_status()
        hits = ((response.json().get("web") or {}).get("results")) or []
    except Exception as exc:
        return f"La recherche a échoué ({type(exc).__name__}).", False
    if not hits:
        return "Aucun résultat. Essaie une requête plus large.", True
    return "\n".join(
        f"- {h.get('title', '')}\n  {h.get('url', '')}\n  {(h.get('description') or '')[:300]}"
        for h in hits
    ), True


def _search_duckduckgo(query: str, *, limit: int, timeout: float) -> tuple[str, bool]:
    """Kept, and not in the automatic order.

    Measured: HTTP 202 and an anti-bot page with zero results. Scraping a
    search engine was always going to end that way. It stays here so the day
    it works again nobody has to rewrite it.
    """
    import re as _re
    from urllib.parse import unquote

    import httpx

    from app.connectors.parsing.selectors import parse_html

    try:
        response = httpx.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": _USER_AGENT},
            timeout=timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
    except Exception as exc:
        return f"La recherche a échoué ({type(exc).__name__}).", False

    soup = parse_html(response.text)
    lines = []
    for item in soup.select(".result__body")[:limit]:
        title = item.select_one(".result__a")
        if not title:
            continue
        href = title.get("href") or ""
        match = _re.search(r"uddg=([^&]+)", href)
        if match:
            href = unquote(match.group(1))
        snippet = item.select_one(".result__snippet")
        lines.append(
            f"- {title.get_text(strip=True)}\n  {href}\n  "
            f"{snippet.get_text(strip=True) if snippet else ''}"
        )
    if not lines:
        return "Aucun résultat. Essaie une requête plus large.", True
    return "\n".join(lines), True


def _search(
    query: str, *, limit: int, timeout: float, settings, override=None
) -> tuple[str, bool]:
    """Dispatch to whichever provider this organisation can actually use.

    `override` is a credential the user stored through the interface; it wins
    over the environment, because it is the more specific of the two — an
    environment variable is what the operator configured for everybody.
    """
    if override and override.api_key:
        provider = (override.provider or "auto").lower()
        key = override.api_key
    else:
        provider = (settings.search_provider or "auto").lower()
        key = settings.search_api_key

    if provider == "auto":
        provider = "tavily" if key else "wikipedia"

    if provider == "tavily" and key:
        return _search_tavily(query, limit=limit, timeout=timeout, key=key)
    if provider == "brave" and key:
        return _search_brave(query, limit=limit, timeout=timeout, key=key)
    if provider == "duckduckgo":
        return _search_duckduckgo(query, limit=limit, timeout=timeout)
    return _search_wikipedia(query, limit=limit, timeout=timeout)


def _open_page(url: str, *, max_chars: int, timeout: float) -> tuple[str, bool]:
    """Fetch a page and return its text."""
    import httpx

    from app.connectors.parsing.selectors import parse_html

    if not url.lower().startswith(("http://", "https://")):
        return "URL invalide : elle doit commencer par http:// ou https://.", False

    try:
        response = httpx.get(
            url,
            headers={"User-Agent": _USER_AGENT},
            timeout=timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
    except Exception as exc:
        return f"Page inaccessible ({type(exc).__name__}).", False

    soup = parse_html(response.text)
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())
    if not text:
        return "La page ne contient pas de texte lisible.", False
    return text[:max_chars], True


def _run_tool(
    name: str, arguments: dict[str, Any], settings, core: str = "",
    search_override=None,
) -> tuple[str, bool, bool]:
    """Returns (output, ok, confirms_entity)."""
    if name == "recherche_web":
        output, ok = _search(
            str(arguments.get("requete") or ""),
            limit=settings.max_search_results,
            timeout=settings.timeout_seconds,
            settings=settings,
            override=search_override,
        )
        # A search result list is a set of candidates, never a confirmation:
        # the snippets are written by the engine, not by the organisation.
        return output, ok, False
    if name == "ouvrir_page":
        output, ok = _open_page(
            str(arguments.get("url") or ""),
            max_chars=settings.max_page_chars,
            timeout=settings.timeout_seconds,
        )
        if not ok:
            return output, ok, False
        confirms = _page_mentions(output, core)
        if not confirms:
            # Told to the model as part of the tool result, where it cannot be
            # missed, rather than left to a line in the system prompt.
            output = (
                f"ATTENTION : cette page ne mentionne nulle part « {core} ». "
                "Elle concerne probablement une autre organisation au nom proche. "
                "N'en tire aucun fait sur l'acheteur demandé.\n\n" + output
            )
        return output, ok, confirms
    return f"Outil inconnu : {name}.", False, False


# --------------------------------------------------------------------------
# The loop
# --------------------------------------------------------------------------
#: Pauses between retries after a 429, in seconds.
#:
#: An agent makes several calls in a row, which is precisely the shape a free
#: tier rate-limits. Measured on Mistral's free tier: the first run died on
#: `429 Too Many Requests` at iteration 1, so without this the agent was not
#: slow, it was unusable. `Retry-After` is honoured when the provider sends
#: one; these are the fallback.
_RETRY_PAUSES = (2.0, 5.0, 12.0)


def _post(messages, *, key, base_url, model, timeout, tools=None):
    import time

    import httpx

    body: dict[str, Any] = {"model": model, "temperature": 0.0, "messages": messages}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"

    last: Exception | None = None
    for attempt, pause in enumerate((*_RETRY_PAUSES, None)):
        response = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=body,
            timeout=timeout,
        )
        if response.status_code != 429:
            response.raise_for_status()
            return response.json()

        if pause is None:
            response.raise_for_status()
        wait = pause
        header = response.headers.get("Retry-After")
        if header:
            try:
                wait = min(float(header), 30.0)
            except ValueError:
                pass
        logger.info("agent.rate_limited", attempt=attempt + 1, waiting=wait)
        time.sleep(wait)

    raise last or RuntimeError("unreachable")


def _extract_json(text: str) -> dict[str, Any] | None:
    """The first JSON object in a reply.

    Models wrap JSON in prose and in fenced blocks however they were tuned, so
    the brace-matching scan is not pedantry: a strict `json.loads` on the whole
    reply fails on output that is otherwise perfectly good.
    """
    if not text:
        return None
    start = text.find("{")
    while start != -1:
        depth = 0
        for index in range(start, len(text)):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = json.loads(text[start : index + 1])
                    except json.JSONDecodeError:
                        break
                    if isinstance(parsed, dict):
                        return parsed
                    break
        start = text.find("{", start + 1)
    return None


def _clean_facts(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep what the schema declares, drop what it does not.

    A model that invents a key is a model whose output nobody checked. Facts
    without a source are dropped too — the rule is in the prompt, and a rule
    only enforced in the prompt is a suggestion.
    """
    facts: dict[str, Any] = {}
    for key in _SCHEMA_KEYS:
        value = raw.get(key)
        if value is None:
            continue
        if key in _FACT_LISTS:
            items = [
                {"fait": str(v.get("fait")).strip(), "source": str(v.get("source")).strip()}
                for v in (value if isinstance(value, list) else [])
                if isinstance(v, dict) and v.get("fait") and v.get("source")
            ]
            if items:
                facts[key] = items
        elif isinstance(value, dict) and value.get("fait") and value.get("source"):
            facts[key] = {
                "fait": str(value["fait"]).strip(),
                "source": str(value["source"]).strip(),
            }
    return facts


def _finish(result: "AgentResult") -> "AgentResult":
    """Keep the dossier only if some page actually named the buyer.

    Discarding facts feels harsh and is the cheaper error. A dossier whose
    every line is sourced to the wrong company reads as researched, gets
    quoted in a proposal, and is discovered by the client. An empty dossier
    marked `entity_not_found` tells the commercial team the prospect has no
    web presence worth the name — which is itself useful, and true.
    """
    if result.facts and not result.entity_confirmed:
        logger.warning(
            "agent.entity_not_confirmed",
            dropped=len(result.facts),
            tools=len(result.trace),
        )
        result.facts = {}
        result.ok = False
        result.stop_reason = "entity_not_found"
    return result


def research_prospect(
    *,
    buyer: str,
    subject: str,
    settings=None,
    model_override=None,
    search_override=None,
) -> AgentResult:
    """Research one buyer. Returns a dossier, partial or empty, never an exception.

    `model_override` and `search_override` are credentials the organisation
    stored through the interface. Resolved by the caller rather than here:
    this module has no database access and should not grow one — it is the
    loop, not the place keys live.
    """
    from app.core.config import get_settings

    root = get_settings()
    agent = settings or root.agent
    if model_override and model_override.api_key:
        key = model_override.api_key
        base_url = model_override.base_url or root.llm.base_url
        model = model_override.model or root.llm.model
    else:
        key, base_url, model = agent.resolved(root.llm)
    if not key:
        return AgentResult(ok=False, stop_reason="failed", error="no_api_key")

    result = AgentResult(ok=False, model=model)
    core = _entity_core(buyer)
    task = (
        f"Acheteur : {buyer}\n"
        f"Objet de la consultation : {subject}\n\n"
        "Produis le dossier sur cet acheteur."
    )
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": task},
    ]
    tools: list[dict[str, Any]] | None = _TOOLS

    for iteration in range(1, agent.max_iterations + 1):
        result.iterations = iteration
        try:
            body = _post(
                messages,
                key=key,
                base_url=base_url,
                model=model,
                timeout=agent.timeout_seconds,
                tools=tools,
            )
        except Exception as exc:
            detail = str(exc)[:200]
            # A provider that rejects `tools` is answering about the protocol,
            # not about the prospect. Drop to the text protocol and keep going
            # rather than losing the run to a capability mismatch.
            if tools is not None and ("tool" in detail.lower() or "400" in detail):
                logger.info("agent.tools_unsupported", detail=detail)
                tools = None
                result.protocol = "json_text"
                messages[0] = {"role": "system", "content": _SYSTEM + _FALLBACK_PROTOCOL}
                continue
            result.stop_reason = "failed"
            result.error = f"{type(exc).__name__}: {detail}"
            logger.warning("agent.call_failed", error=result.error)
            return result

        usage = body.get("usage") or {}
        result.tokens_in += int(usage.get("prompt_tokens") or 0)
        result.tokens_out += int(usage.get("completion_tokens") or 0)
        result.model = str(body.get("model") or model)

        message = (body.get("choices") or [{}])[0].get("message") or {}
        content = str(message.get("content") or "")
        calls = message.get("tool_calls") or []

        # --- native tool protocol ---------------------------------------
        if calls:
            messages.append(message)
            for call in calls:
                function = call.get("function") or {}
                name = str(function.get("name") or "")
                try:
                    arguments = json.loads(function.get("arguments") or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                output, ok, confirms = _run_tool(name, arguments, agent, core, search_override)
                result.entity_confirmed = result.entity_confirmed or confirms
                result.trace.append(
                    ToolCall(
                        tool=name,
                        arguments=arguments,
                        result_chars=len(output),
                        ok=ok,
                        detail="entité confirmée" if confirms else "",
                    )
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id") or name,
                        "content": output,
                    }
                )
        else:
            parsed = _extract_json(content)
            # --- text tool protocol -------------------------------------
            if parsed and parsed.get("outil"):
                name = str(parsed.get("outil"))
                arguments = parsed.get("arguments") or {}
                output, ok, confirms = _run_tool(name, arguments, agent, core, search_override)
                result.entity_confirmed = result.entity_confirmed or confirms
                result.trace.append(
                    ToolCall(
                        tool=name,
                        arguments=arguments,
                        result_chars=len(output),
                        ok=ok,
                        detail="entité confirmée" if confirms else "",
                    )
                )
                messages.append({"role": "assistant", "content": content})
                messages.append({"role": "user", "content": f"Résultat de {name} :\n{output}"})
            elif parsed:
                result.facts = _clean_facts(parsed)
                result.ok = bool(result.facts)
                result.stop_reason = "complete"
                _finish(result)
                logger.info(
                    "agent.completed",
                    iterations=result.iterations,
                    tools=len(result.trace),
                    facts=len(result.facts),
                    tokens=result.tokens_total,
                    protocol=result.protocol,
                )
                return result
            else:
                # No tool call and no JSON: the model is talking. Say so and
                # let it try once more rather than ending on prose.
                messages.append({"role": "assistant", "content": content})
                messages.append(
                    {
                        "role": "user",
                        "content": "Réponds uniquement par le JSON du dossier, ou appelle un outil.",
                    }
                )

        if result.tokens_total >= agent.max_tokens_total:
            result.stop_reason = "tokens"
            break
    else:
        result.stop_reason = "iterations"

    # Out of budget. Ask once for whatever was gathered, so a run that spent
    # its allowance still returns the facts it found instead of nothing.
    try:
        body = _post(
            messages + [
                {
                    "role": "user",
                    "content": "Budget épuisé. Donne le JSON du dossier avec ce que tu as trouvé.",
                }
            ],
            key=key,
            base_url=base_url,
            model=model,
            timeout=agent.timeout_seconds,
        )
        content = str(((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
        parsed = _extract_json(content)
        if parsed:
            result.facts = _clean_facts(parsed)
            result.ok = bool(result.facts)
    except Exception as exc:
        result.error = f"{type(exc).__name__}: {str(exc)[:160]}"

    _finish(result)
    logger.info(
        "agent.stopped",
        stop_reason=result.stop_reason,
        iterations=result.iterations,
        facts=len(result.facts),
        tokens=result.tokens_total,
    )
    return result
