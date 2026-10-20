import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Badge, Card, Empty, ErrorState, Loading } from "../components/ui";
import { useToast } from "../components/toast";
import { TopBar } from "../components/Layout";

/**
 * The reference library — what the firm has already delivered.
 *
 * The third corpus, beside tenders and CVs, and the one a commercial proposal
 * is actually built from. A buyer asks "have you done this before?" long
 * before they ask who would staff it, so this is the evidence the deck leads
 * with.
 *
 * **Naming rights are a field, not a guess.** Most consulting contracts
 * restrict naming the client, and the restriction differs per engagement. The
 * form therefore asks explicitly, defaults to "no", and the screen shows the
 * state on every card — because the expensive mistake here is a client named
 * in a submitted proposal who should not have been.
 */
interface Reference {
  id: string;
  title: string;
  service_line: string;
  sector: string | null;
  client_label: string;
  client_nameable: boolean;
  client_name: string | null;
  context: string | null;
  solution: string | null;
  outcome: string | null;
  technologies: string[];
  year_start: number | null;
  year_end: number | null;
  duration_months: number | null;
  team_size: number | null;
  budget_band: string | null;
  provenance: string;
  source_url: string | null;
}

const LINES = [
  "Data Integration",
  "Data Platform",
  "BI & Dashboarding",
  "AI Development",
  "Salesforce Ecosystem",
];

export function References() {
  const toast = useToast();
  const client = useQueryClient();
  const [line, setLine] = useState("");
  const [open, setOpen] = useState(false);

  const query = useQuery({
    queryKey: ["references", line],
    queryFn: () =>
      api.get<{ total: number; items: Reference[] }>(
        "/references",
        line ? { service_line: line } : {}
      ),
    refetchOnWindowFocus: false,
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/references/${id}`),
    onSuccess: () => {
      toast.ok("Référence supprimée — ses passages sont retirés de l'index.");
      client.invalidateQueries({ queryKey: ["references"] });
    },
    onError: (error) => toast.err(error instanceof Error ? error.message : "Échec."),
  });

  const items = query.data?.items ?? [];

  return (
    <>
      {/* Le bouton d'ajout rejoint la barre superieure : c'est l'action
          principale de l'ecran, et elle a sa place a cote du titre plutot
          que dans le flux, ou elle descendait avec le contenu. */}
      <TopBar
        title="Références projets"
        sub="Ce que l'entreprise a déjà livré. L'acheteur demande « l'avez-vous déjà fait ? » avant de demander qui le ferait."
        actions={
          <button className="btn sm primary" onClick={() => setOpen((v) => !v)}>
            {open ? "Fermer" : "+ Ajouter une référence"}
          </button>
        }
      />
      <div className="content stack" style={{ gap: 18 }}>

        {open && <ReferenceForm onDone={() => setOpen(false)} />}

        <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
          {[["", "Toutes"], ...LINES.map((l) => [l, l])].map(([value, label]) => (
            <button
              key={value}
              className={line === value ? "btn sm primary" : "btn sm ghost"}
              onClick={() => setLine(value)}
            >
              {label}
            </button>
          ))}
        </div>

        {query.isLoading && <Loading label="Lecture des références…" />}
        {query.error && <ErrorState error={query.error} />}
        {query.data && items.length === 0 && (
          <Empty>
            Aucune référence{line && ` sur « ${line} »`}. Sans elles, une
            proposition n'a rien à citer : les blocs « missions comparables »
            restent vides.
          </Empty>
        )}

        <div className="stack" style={{ gap: 10 }}>
          {items.map((item) => (
            <Card key={item.id}>
              <div className="row spread" style={{ gap: 12 }}>
                <div className="row" style={{ gap: 8, minWidth: 0, flexWrap: "wrap" }}>
                  <Badge color="teal">{item.service_line}</Badge>
                  {item.provenance === "public" ? (
                    <Badge color="blue">publique</Badge>
                  ) : (
                    <Badge color="violet">{item.provenance}</Badge>
                  )}
                  {/* The flag, on every card. It decides what a generated
                      document may print, so it is not a detail hidden in a
                      form. */}
                  {item.client_nameable ? (
                    <Badge color="amber">client citable</Badge>
                  ) : (
                    <Badge color="rose">client anonyme</Badge>
                  )}
                </div>
                <button
                  className="btn sm ghost"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(item.id)}
                  title="Supprime la fiche et ses passages indexés"
                >
                  ✕
                </button>
              </div>

              <div style={{ marginTop: 8 }}>
                <strong>{item.title}</strong>
              </div>
              <div className="tiny muted">
                {item.client_nameable && item.client_name
                  ? item.client_name
                  : item.client_label}
                {item.sector && ` · ${item.sector}`}
                {item.year_end && ` · ${item.year_start ?? "?"}–${item.year_end}`}
                {item.team_size && ` · ${item.team_size} consultants`}
                {item.budget_band && ` · ${item.budget_band}`}
              </div>

              {item.outcome && (
                <div style={{ marginTop: 8 }}>
                  <div className="tiny muted">Résultat</div>
                  <div>{item.outcome}</div>
                </div>
              )}

              {item.technologies.length > 0 && (
                <div className="tiny muted" style={{ marginTop: 8 }}>
                  {item.technologies.join(" · ")}
                </div>
              )}

              {item.source_url && (
                <div className="tiny" style={{ marginTop: 6 }}>
                  <a href={item.source_url} target="_blank" rel="noreferrer">
                    source publique
                  </a>
                </div>
              )}
            </Card>
          ))}
        </div>
      </div>
    </>
  );
}

/* -------------------------------------------------------------------------- */
function ReferenceForm({ onDone }: { onDone: () => void }) {
  const toast = useToast();
  const client = useQueryClient();
  const [form, setForm] = useState({
    title: "",
    service_line: LINES[0],
    sector: "",
    client_label: "",
    client_nameable: false,
    client_name: "",
    context: "",
    solution: "",
    outcome: "",
    technologies: "",
    year_start: "",
    year_end: "",
    team_size: "",
    budget_band: "",
    provenance: "internal",
  });

  const set = (key: string, value: unknown) =>
    setForm((f) => ({ ...f, [key]: value }));

  const create = useMutation({
    mutationFn: () =>
      api.post("/references", {
        title: form.title,
        service_line: form.service_line,
        sector: form.sector || null,
        client_label: form.client_label,
        client_nameable: form.client_nameable,
        // Sent only when allowed. The API refuses a name without the flag,
        // and sending one anyway would turn a deliberate safeguard into a
        // validation error the user has to decipher.
        client_name: form.client_nameable ? form.client_name || null : null,
        context: form.context || null,
        solution: form.solution || null,
        outcome: form.outcome || null,
        technologies: form.technologies
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        year_start: form.year_start ? Number(form.year_start) : null,
        year_end: form.year_end ? Number(form.year_end) : null,
        team_size: form.team_size ? Number(form.team_size) : null,
        budget_band: form.budget_band || null,
        provenance: form.provenance,
      }),
    onSuccess: () => {
      toast.ok("Référence ajoutée — elle sera indexée dans quelques secondes.");
      client.invalidateQueries({ queryKey: ["references"] });
      onDone();
    },
    onError: (error) => toast.err(error instanceof Error ? error.message : "Échec."),
  });

  const field = (key: string, label: string, hint?: string) => (
    <label className="stack" style={{ gap: 4 }}>
      <span className="tiny muted">{label}</span>
      <input
        className="input"
        value={String((form as Record<string, unknown>)[key] ?? "")}
        onChange={(e) => set(key, e.target.value)}
        placeholder={hint}
      />
    </label>
  );

  const area = (key: string, label: string, hint?: string) => (
    <label className="stack" style={{ gap: 4 }}>
      <span className="tiny muted">{label}</span>
      <textarea
        className="input"
        rows={3}
        value={String((form as Record<string, unknown>)[key] ?? "")}
        onChange={(e) => set(key, e.target.value)}
        placeholder={hint}
      />
    </label>
  );

  return (
    <Card title="Nouvelle référence">
      <div className="grid cols-2" style={{ gap: 12 }}>
        {field("title", "Intitulé", "Entrepôt de données et gouvernance")}
        <label className="stack" style={{ gap: 4 }}>
          <span className="tiny muted">Ligne de service</span>
          <select
            className="select"
            value={form.service_line}
            onChange={(e) => set("service_line", e.target.value)}
          >
            {LINES.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </label>
        {field("client_label", "Client — description toujours imprimable", "Un groupe de distribution")}
        {field("sector", "Secteur", "Distribution spécialisée")}
      </div>

      {/* The naming question, given its own block rather than a checkbox lost
          in a grid. It is the field with a contractual consequence. */}
      <div className="stack" style={{ gap: 6, marginTop: 12 }}>
        <label className="row tiny" style={{ gap: 8, cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={form.client_nameable}
            onChange={(e) => set("client_nameable", e.target.checked)}
          />
          <span>
            Le contrat autorise à <strong>nommer ce client</strong> dans un
            document remis
          </span>
        </label>
        {form.client_nameable ? (
          field("client_name", "Nom du client", "Groupe Tessandier")
        ) : (
          <div className="tiny muted">
            Par défaut, non. Les documents générés citeront la description
            ci-dessus, jamais un nom.
          </div>
        )}
      </div>

      <div className="stack" style={{ gap: 12, marginTop: 12 }}>
        {area("context", "Contexte", "Le problème que le client avait.")}
        {area("solution", "Ce que nous avons fait")}
        {area(
          "outcome",
          "Résultat",
          "Un chiffre ou un changement opérationnel. C'est ce qui s'imprime sur la slide."
        )}
      </div>

      <div className="grid cols-2" style={{ gap: 12, marginTop: 12 }}>
        {field("technologies", "Technologies, séparées par des virgules", "Snowflake, dbt")}
        {field("budget_band", "Fourchette budgétaire", "250 à 500 k€")}
        {field("year_start", "Année de début", "2023")}
        {field("year_end", "Année de fin", "2024")}
        {field("team_size", "Taille de l'équipe", "5")}
        <label className="stack" style={{ gap: 4 }}>
          <span className="tiny muted">Provenance</span>
          <select
            className="select"
            value={form.provenance}
            onChange={(e) => set("provenance", e.target.value)}
          >
            <option value="internal">Saisie interne</option>
            <option value="public">Adossée à une page publiée</option>
            <option value="seed">Corpus de démonstration</option>
          </select>
        </label>
      </div>

      <div className="row" style={{ gap: 8, marginTop: 14 }}>
        <button
          className="btn sm primary"
          disabled={create.isPending || !form.title || !form.client_label}
          onClick={() => create.mutate()}
        >
          {create.isPending ? "Enregistrement…" : "Enregistrer"}
        </button>
        <button className="btn sm ghost" onClick={onDone}>
          Annuler
        </button>
      </div>
    </Card>
  );
}
