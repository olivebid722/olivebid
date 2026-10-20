import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Badge, Card, Empty, ErrorState, Loading } from "../components/ui";
import { useToast } from "../components/toast";
import { TopBar } from "../components/Layout";

/**
 * Bring your own key.
 *
 * The platform ships with no provider key and works without one — every model
 * step falls back to a deterministic result. But a client who has an OpenAI or
 * Anthropic account should not have to edit a `.env` and restart containers to
 * use it. They paste it here, like they already do for a tender portal's
 * credentials, and the whole platform switches over.
 *
 * **The key is never shown again.** It leaves the browser once, on the way in.
 * Everything after that is the provider, the last four characters, and the
 * result of the last check. A screen that can re-display a secret is a screen
 * that leaks it to whoever is standing behind the user.
 *
 * **Saving tests immediately.** A mistyped key says so here, where it was
 * typed — not three days later inside a failed generation that somebody then
 * debugs as a template problem.
 */
interface Credential {
  id: string;
  purpose: string;
  provider: string;
  base_url: string | null;
  model: string | null;
  hint: string;
  last_check: string;
  last_check_detail: string | null;
  updated_at: string | null;
}

const PURPOSES: { value: string; label: string; help: string }[] = [
  {
    value: "llm",
    label: "Modèle de la plateforme",
    help: "Nettoyage OCR, lecture des exigences d'un cahier des charges, reformulation des CV, rédaction de la lettre. Sans clé, tout cela tourne en déterministe.",
  },
  {
    value: "agent",
    label: "Agent de recherche prospect",
    help: "Le seul usage sans repli déterministe : un agent choisit ses actions, il n'existe pas de version sans modèle. Demande un modèle sachant appeler des outils.",
  },
  {
    value: "search",
    label: "Recherche web de l'agent",
    help: "Tavily ou Brave. Sans clé, l'agent se rabat sur Wikipédia, qui ne trouve que les organisations ayant un article.",
  },
];

const LLM_PROVIDERS = ["openai", "anthropic", "mistral", "openrouter", "ollama"];
const SEARCH_PROVIDERS = ["tavily", "brave"];

export function ApiKeys() {
  const toast = useToast();
  const client = useQueryClient();

  const query = useQuery({
    queryKey: ["credentials"],
    queryFn: () =>
      api.get<{ items: Credential[]; providers: Record<string, { base_url: string; model: string }> }>(
        "/credentials"
      ),
    refetchOnWindowFocus: false,
  });

  const recheck = useMutation({
    mutationFn: (id: string) => api.post(`/credentials/${id}/check`),
    onSuccess: () => client.invalidateQueries({ queryKey: ["credentials"] }),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/credentials/${id}`),
    onSuccess: () => {
      toast.ok("Clé oubliée.");
      client.invalidateQueries({ queryKey: ["credentials"] });
    },
  });

  const stored = query.data?.items ?? [];
  const byPurpose = Object.fromEntries(stored.map((c) => [c.purpose, c]));

  return (
    <>
      <TopBar
        title="Clés d'API"
        sub={
          <>
            Collez vos propres clés : la plateforme bascule dessus sans
            redémarrage et sans toucher à un fichier. Elles sont{" "}
            <strong>chiffrées en base</strong> et ne sont jamais réaffichées —
            seuls les quatre derniers caractères restent visibles.
          </>
        }
      />
      <div className="content stack" style={{ gap: 18 }}>        {query.isLoading && <Loading label="Lecture des clés…" />}
        {query.error && <ErrorState error={query.error} />}

        {query.data && stored.length === 0 && (
          <Empty>
            Aucune clé enregistrée. La plateforme fonctionne quand même : chaque
            étape qui utiliserait un modèle retombe sur son chemin déterministe.
            Seule la recherche prospect est impossible sans clé.
          </Empty>
        )}

        <div className="stack" style={{ gap: 14 }}>
          {PURPOSES.map((purpose) => (
            <PurposeCard
              key={purpose.value}
              purpose={purpose}
              existing={byPurpose[purpose.value]}
              defaults={query.data?.providers ?? {}}
              onRecheck={() => recheck.mutate(byPurpose[purpose.value].id)}
              onRemove={() => remove.mutate(byPurpose[purpose.value].id)}
              busy={recheck.isPending || remove.isPending}
            />
          ))}
        </div>
      </div>
    </>
  );
}

/* -------------------------------------------------------------------------- */
function PurposeCard({
  purpose,
  existing,
  defaults,
  onRecheck,
  onRemove,
  busy,
}: {
  purpose: { value: string; label: string; help: string };
  existing?: Credential;
  defaults: Record<string, { base_url: string; model: string }>;
  onRecheck: () => void;
  onRemove: () => void;
  busy: boolean;
}) {
  const toast = useToast();
  const client = useQueryClient();
  const options = purpose.value === "search" ? SEARCH_PROVIDERS : LLM_PROVIDERS;

  // Le fournisseur deja enregistre, pas le premier de la liste : sinon le
  // formulaire affiche « openai » au-dessus d'une cle openrouter active, et
  // un enregistrement bascule le fournisseur sans que personne l'ait demande.
  const [provider, setProvider] = useState(
    existing && options.includes(existing.provider) ? existing.provider : options[0]
  );
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");

  const save = useMutation({
    mutationFn: () =>
      api.put<Credential>("/credentials", {
        purpose: purpose.value,
        provider,
        api_key: apiKey,
        base_url: baseUrl || null,
        model: model || null,
      }),
    onSuccess: (data) => {
      setApiKey("");
      // The probe's verdict is the message. "Saved" alone would hide a key
      // that was stored and does not work.
      if (data.last_check === "ok") {
        toast.ok(
          data.last_check_detail
            ? `Clé enregistrée. ${data.last_check_detail}`
            : "Clé enregistrée et vérifiée."
        );
      } else {
        toast.err(`Clé enregistrée mais refusée : ${data.last_check_detail ?? "—"}`);
      }
      client.invalidateQueries({ queryKey: ["credentials"] });
    },
    onError: (error) =>
      toast.err(error instanceof Error ? error.message : "Enregistrement impossible."),
  });

  const pick = (value: string) => {
    setProvider(value);
    const d = defaults[value];
    setBaseUrl(d?.base_url ?? "");
    setModel(d?.model ?? "");
  };

  return (
    <Card>
      <div className="row spread" style={{ gap: 12 }}>
        <div className="row" style={{ gap: 8 }}>
          <strong>{purpose.label}</strong>
          {existing ? (
            existing.last_check === "ok" ? (
              <Badge color="teal">active</Badge>
            ) : (
              <Badge color="rose">refusée</Badge>
            )
          ) : (
            <Badge color="violet">aucune clé</Badge>
          )}
        </div>
        {existing && (
          <div className="row" style={{ gap: 6 }}>
            <button className="btn sm ghost" disabled={busy} onClick={onRecheck}>
              ↻ Retester
            </button>
            <button className="btn sm ghost" disabled={busy} onClick={onRemove}>
              ✕
            </button>
          </div>
        )}
      </div>

      <div className="tiny muted" style={{ marginTop: 6, maxWidth: 720 }}>
        {purpose.help}
      </div>

      {existing && (
        <div className="tiny" style={{ marginTop: 8 }}>
          <span className="mono">
            {existing.provider} · ****{existing.hint}
            {existing.model && ` · ${existing.model}`}
          </span>
          {existing.last_check_detail && (
            <div className="muted" style={{ marginTop: 2 }}>
              {existing.last_check_detail}
            </div>
          )}
        </div>
      )}

      <div className="grid cols-2" style={{ gap: 10, marginTop: 12 }}>
        <label className="stack" style={{ gap: 4 }}>
          <span className="tiny muted">Fournisseur</span>
          <select className="select" value={provider} onChange={(e) => pick(e.target.value)}>
            {options.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>
        <label className="stack" style={{ gap: 4 }}>
          <span className="tiny muted">
            {existing ? "Remplacer la clé" : "Clé d'API"}
          </span>
          <input
            className="input"
            type="password"
            autoComplete="off"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="sk-…"
          />
        </label>
        {purpose.value !== "search" && (
          <>
            <label className="stack" style={{ gap: 4 }}>
              <span className="tiny muted">Modèle</span>
              <input
                className="input"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder={defaults[provider]?.model ?? ""}
              />
            </label>
            <label className="stack" style={{ gap: 4 }}>
              <span className="tiny muted">URL de base</span>
              <input
                className="input"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder={defaults[provider]?.base_url ?? ""}
              />
            </label>
          </>
        )}
      </div>

      <button
        className="btn sm primary"
        style={{ marginTop: 12 }}
        disabled={save.isPending || apiKey.length < 8}
        onClick={() => save.mutate()}
      >
        {save.isPending ? "Vérification…" : "Enregistrer et tester"}
      </button>
    </Card>
  );
}
