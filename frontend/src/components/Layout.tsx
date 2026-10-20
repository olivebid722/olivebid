import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Health, Page, Notification } from "../api/types";
import { Breadcrumb } from "./Breadcrumb";
import { OliveMark } from "./Brand";
import { HEALTH_LABEL } from "../lib/format";
import { Dot } from "./ui";
import { ThemeToggle } from "./ThemeToggle";

/**
 * The sidebar mirrors the process, in the order it runs.
 *
 * Grouping by phase rather than by feature means the menu teaches the product:
 * a reader who has never opened OliveBid can tell from the headings that a
 * tender is detected, profiles are matched to it, a selection is frozen, and
 * documents come out. The previous grouping predated two thirds of that and
 * left module 3 with no entry point at all.
 */
const NAV = [
  {
    section: "Pilotage",
    items: [
      { to: "/", icon: "◈", label: "Tableau de bord", end: true },
      { to: "/notifications", icon: "◉", label: "Notifications", badge: true },
    ],
  },
  {
    section: "1 · Détection",
    items: [
      { to: "/tenders", icon: "▤", label: "Appels d'offres" },
      { to: "/scrape", icon: "⧉", label: "Lancer un scraping" },
      { to: "/upload", icon: "⭱", label: "Import manuel" },
      { to: "/schedules", icon: "◷", label: "Planifications" },
      { to: "/sources", icon: "⊞", label: "Sources & santé" },
    ],
  },
  {
    section: "2 · Rapprochement",
    items: [
      { to: "/matching/cv-import", icon: "⧫", label: "Import des CV" },
      { to: "/matching/recherche", icon: "⌕", label: "Recherche de profils" },
    ],
  },
  {
    // The section that did not exist. A frozen selection is a durable object
    // and a dossier is the platform's output; both now have a door.
    section: "3 · Dossiers",
    items: [
      { to: "/dossiers", icon: "▣", label: "Sélections & documents" },
      // The third corpus deserved a door of its own. A proposal is built from
      // delivered projects before it is built from CVs, and until now the
      // library backing that argument existed only as endpoints.
      { to: "/references", icon: "◆", label: "Références projets" },
      { to: "/admin/gabarits", icon: "▧", label: "Gabarits" },
    ],
  },
  {
    section: "Système",
    items: [
      { to: "/admin/cles", icon: "⚿", label: "Clés d'API" },
      // `end` : sans lui, /admin/cles et /admin/gabarits allument aussi
      // cette entree, et deux elements de menu actifs ne designent plus rien.
      { to: "/admin", icon: "⚙", label: "Administration", end: true },
    ],
  },
];

export function Layout() {
  const { pathname } = useLocation();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: () => api.get<Health>("/health"),
    refetchInterval: 15000,
  });

  const unread = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: () =>
      api.get<Page<Notification>>("/notifications", { unread_only: true, page_size: 1 }),
    refetchInterval: 20000,
  });
  const unreadCount = unread.data?.total ?? 0;

  const h = health.data;
  const healthTone = !h
    ? "gray"
    : h.status === "healthy"
    ? "green"
    : h.degraded_components.length
    ? "amber"
    : "red";

  return (
    <div className="app">
      <aside className="sidebar">
        {/* Le logo mène à l'entrée, pas au tableau de bord : celui-ci est déjà
            le premier élément du menu, juste dessous, et un lien qui double son
            voisin ne sert à rien. L'entrée, elle, ne s'affiche qu'à la première
            visite et n'aurait sinon aucun chemin de retour. */}
        <Link className="brand" to="/bienvenue" title="Revoir la page d'accueil">
          {/* La marque officielle OliveSoft, a ses couleurs. Elle
              remplace le carre de quatre pastilles qui tenait la place : un
              placeholder dans une soumission a un concours organise par
              l'entreprise concernee se remarque avant le reste. */}
          <OliveMark size={30} />
          <div>
            <div className="brand-name">OliveBid</div>
            {/* Reads from the build, not from a number somebody has to remember to
                change. It said "Module 1" for two modules longer than it was
                true. */}
            <div className="brand-sub">Veille · Rapprochement · Propositions</div>
          </div>
        </Link>

        {NAV.map((group) => (
          <div key={group.section}>
            <div className="nav-section">{group.section}</div>
            {group.items.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={(item as any).end}
                className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              >
                <span className="ico">{item.icon}</span>
                {item.label}
                {(item as any).badge && unreadCount > 0 && (
                  <span className="nav-badge">{unreadCount}</span>
                )}
              </NavLink>
            ))}
          </div>
        ))}

        <div className="spacer" />
        <div
          className="row tiny muted"
          style={{ padding: "10px", borderTop: "1px solid var(--line)" }}
          title={h ? JSON.stringify(h.checks, null, 2) : ""}
        >
          <Dot color={healthTone} />
          {/* « Système healthy » était la seule phrase mi-anglaise
              mi-française de l'interface, et elle était affichée en
              permanence, sur tous les écrans. */}
          <span>{h ? `Système ${HEALTH_LABEL[h.status] ?? h.status}` : "…"}</span>
          {h && <span className="mono" style={{ marginLeft: "auto" }}>v{h.version}</span>}
        </div>
      </aside>

      {/* `key` on the route path replays the entrance animation on every
          navigation. Without it React reuses the subtree and the page swaps
          with no transition at all, which reads as a flicker. */}
      <main className="main" key={pathname}>
        <Breadcrumb />
        <div className="page-enter">
          <Outlet context={{ health: h }} />
        </div>
      </main>
    </div>
  );
}

export function TopBar({
  title,
  sub,
  actions,
}: {
  title: string;
  /** Un noeud, pas une chaine : certaines pages ont besoin d'une emphase
      dans leur sous-titre, et la contourner en la retirant appauvrit la
      phrase pour une raison qui n'a rien a voir avec elle. */
  sub?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="topbar">
      <div>
        <h1>{title}</h1>
        {sub && <div className="sub">{sub}</div>}
      </div>
      <div className="topbar-right">
        {actions}
        {/* Always present, on every page: a theme control a user has to hunt
            for is one they stop using. */}
        <ThemeToggle />
      </div>
    </div>
  );
}
