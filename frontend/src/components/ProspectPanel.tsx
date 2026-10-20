import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Badge, ErrorState, Spinner } from "./ui";

/**
 * What the agent found about the buyer — and how it got there.
 *
 * The trace is shown by default rather than hidden behind a toggle, and that
 * is the whole point of the panel. A list of facts about a company is
 * indistinguishable from a model's unaided opinion, which is exactly what it
 * must not be mistaken for. Showing the searches it ran, the pages it opened
 * and which of them actually named the buyer is what turns the dossier from
 * an assertion into evidence somebody can check.
 *
 * Polling, not waiting. A run is eight model calls and several web requests —
 * twenty to sixty seconds measured — so the request returns immediately in
 * `pending` and this asks again every three seconds. A spinner that holds an
 * HTTP connection for a minute is how a demo ends on a gateway timeout.
 */
interface Fact {
  fait: string;
  source: string;
}

interface Dossier {
  id: string;
  buyer: string;
  status: "pending" | "ok" | "empty" | "failed";
  facts: Record<string, Fact | Fact[]>;
  trace: {
    outil: string;
    arguments: Record<string, unknown>;
    caracteres: number;
    ok: boolean;
    detail: string;
  }[];
  entity_confirmed: boolean;
  stop_reason: string | null;
  protocol: string | null;
  iterations: number;
  tokens_in: number;
  tokens_out: number;
  model: string | null;
  search_provider: string | null;
  error: string | null;
  created_at: string | null;
}

const LABELS: Record<string, string> = {
  secteur: "Secteur",
  taille_estimee: "Taille estimée",
  chiffre_affaires_estime: "Chiffre d'affaires estimé",
  projets_passes: "Projets passés",
  partenaires: "Partenaires",
  exigences_domaine: "Exigences métier",
  positionnement_concurrentiel: "Positionnement concurrentiel",
  budget_estime: "Budget estimé",
};

export function ProspectPanel({
  tenderId,
  buyer,
}: {
  tenderId: string;
  buyer: string | null;
}) {
  const client = useQueryClient();
  const [launched, setLaunched] = useState(false);

  const query = useQuery({
    queryKey: ["prospect", tenderId],
    queryFn: () => api.get<Dossier>(`/tenders/${tenderId}/prospect`),
    retry: false,
    refetchOnWindowFocus: false,
    // Only while a run is in flight. Polling a finished dossier would ask the
    // server the same question forever for a row that cannot change.
    refetchInterval: (q) =>
      (q.state.data as Dossier | undefined)?.status === "pending" ? 3000 : false,
  });

  const launch = useMutation({
    mutationFn: () =>
      api.post<Dossier>(`/tenders/${tenderId}/prospect`, buyer ? { buyer } : {}),
    onSuccess: (data) => {
      setLaunched(true);
      client.setQueryData(["prospect", tenderId], data);
    },
  });

  const dossier = query.data;
  const missing = !dossier && !query.isLoading;

  if (missing && !launched) {
    return (
      <div className="stack" style={{ gap: 10 }}>
        <div className="tiny muted">
          Un agent cherche sur le web qui est cet acheteur : secteur, taille,
          partenaires, projets passés. Chaque fait est rapporté{" "}
          <strong>avec la page qui l'affirme</strong> ; un fait sans source
          n'entre pas au dossier.
        </div>
        <button
          className="btn sm primary"
          disabled={launch.isPending || !buyer}
          onClick={() => launch.mutate()}
          title={buyer ? undefined : "Cet avis ne nomme pas d'acheteur"}
        >
          {launch.isPending ? "Lancement…" : "◎ Rechercher le prospect"}
        </button>
        {!buyer && (
          <div className="tiny warn">
            Cet avis ne nomme pas d'acheteur. L'agent a besoin d'un nom pour
            vérifier qu'il lit les bonnes pages.
          </div>
        )}
        {launch.error && <ErrorState error={launch.error} />}
      </div>
    );
  }

  if (!dossier) return <Spinner />;

  if (dossier.status === "pending") {
    return (
      <div className="row" style={{ gap: 10 }}>
        <Spinner />
        <span className="tiny muted">
          Recherche en cours sur « {dossier.buyer} » — comptez une minute.
        </span>
      </div>
    );
  }

  const facts = Object.entries(dossier.facts || {});

  return (
    <div className="stack" style={{ gap: 14 }}>
      <div className="row spread">
        <div className="row" style={{ gap: 8 }}>
          <strong>{dossier.buyer}</strong>
          {dossier.entity_confirmed ? (
            <Badge color="teal">entité confirmée</Badge>
          ) : (
            <Badge color="amber">entité non confirmée</Badge>
          )}
        </div>
        <button
          className="btn sm ghost"
          disabled={launch.isPending}
          onClick={() => launch.mutate()}
        >
          {launch.isPending ? "…" : "↻ Relancer"}
        </button>
      </div>

      {/* The two failure modes read very differently and must not share a
          message. "Nothing found" is a result about the buyer; "the provider
          refused" is a result about us. */}
      {dossier.status === "empty" && (
        <div className="tiny warn">
          {dossier.stop_reason === "entity_not_found" ? (
            <>
              Aucune page lue ne nomme cet acheteur. Les faits trouvés
              concernaient une autre organisation au nom proche, et ont été{" "}
              <strong>écartés</strong> : une proposition bâtie dessus
              décrirait la mauvaise entreprise.
            </>
          ) : (
            <>L'agent n'a trouvé aucun fait sourçable sur cet acheteur.</>
          )}
        </div>
      )}

      {dossier.status === "failed" && (
        <div className="tiny warn">
          La recherche s'est interrompue : {dossier.error || "erreur inconnue"}.
          {dossier.trace.length > 0 &&
            " Les étapes déjà effectuées sont conservées ci-dessous."}
        </div>
      )}

      {facts.length > 0 && (
        <div className="stack" style={{ gap: 10 }}>
          {facts.map(([key, value]) => (
            <div key={key}>
              <div className="tiny muted">{LABELS[key] ?? key}</div>
              {Array.isArray(value) ? (
                <ul className="stack" style={{ gap: 4, margin: 0, paddingLeft: 18 }}>
                  {value.map((item, index) => (
                    <li key={index}>
                      {item.fait}{" "}
                      <a
                        className="tiny"
                        href={item.source}
                        target="_blank"
                        rel="noreferrer"
                      >
                        source
                      </a>
                    </li>
                  ))}
                </ul>
              ) : (
                <div>
                  {value.fait}{" "}
                  <a className="tiny" href={value.source} target="_blank" rel="noreferrer">
                    source
                  </a>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {dossier.trace.length > 0 && (
        <details open>
          <summary className="tiny muted">
            Ce que l'agent a fait — {dossier.trace.length} action
            {dossier.trace.length > 1 ? "s" : ""}
          </summary>
          <div className="stack" style={{ gap: 4, marginTop: 8 }}>
            {dossier.trace.map((call, index) => {
              const arg = Object.values(call.arguments || {})[0];
              return (
                <div key={index} className="row tiny" style={{ gap: 8 }}>
                  <span className="mono muted" style={{ minWidth: 112 }}>
                    {call.outil}
                  </span>
                  <span style={{ flex: 1, minWidth: 0 }} className="truncate">
                    {String(arg ?? "")}
                  </span>
                  {call.detail && <Badge color="teal">{call.detail}</Badge>}
                  {!call.ok && <Badge color="rose">échec</Badge>}
                </div>
              );
            })}
          </div>
        </details>
      )}

      {/* Provenance, in one line. A dossier six months old was produced by a
          specific model through a specific search provider, and neither name
          will mean then what it means now. */}
      <div className="tiny muted">
        {dossier.iterations} itération{dossier.iterations > 1 ? "s" : ""} ·{" "}
        {dossier.tokens_in + dossier.tokens_out} tokens · {dossier.model} ·
        recherche {dossier.search_provider}
        {dossier.protocol === "json_text" && " · protocole texte (outils natifs indisponibles)"}
      </div>
    </div>
  );
}
