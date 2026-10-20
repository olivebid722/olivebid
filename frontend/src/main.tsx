import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, redirect, RouterProvider } from "react-router-dom";
import { ToastProvider } from "./components/toast";
import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { Landing, ENTERED_KEY } from "./pages/Landing";
import { Tenders } from "./pages/Tenders";
import { Scrape } from "./pages/Scrape";
import { Upload } from "./pages/Upload";
import { ImportCvs } from "./pages/ImportCvs";
import { ProfileSearch } from "./pages/ProfileSearch";
import { Schedules } from "./pages/Schedules";
import { Sources } from "./pages/Sources";
import { Notifications } from "./pages/Notifications";
import { Admin } from "./pages/Admin";
import { Dossiers } from "./pages/Dossiers";
import { References } from "./pages/References";
import { ApiKeys } from "./pages/ApiKeys";
import { Templates } from "./pages/Templates";
import "./styles.css";

const qc = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 5000 },
  },
});

/**
 * Première visite : passer par l'entrée.
 *
 * Écrit comme un `loader` et non comme un `<Navigate>` dans l'élément : les
 * loaders de toutes les routes correspondantes s'exécutent avant le premier
 * rendu, donc la redirection n'affiche pas une image du tableau de bord
 * complet — barre latérale, en-tête — avant de l'emporter. Un portail qui
 * laisse voir ce qu'il y a derrière avant de s'ouvrir n'est pas un portail.
 *
 * En cas d'échec de lecture du stockage — navigation privée, site data
 * bloquées — on va au tableau de bord. L'erreur par défaut doit être de
 * laisser travailler, pas de barrer la route.
 */
function gate() {
  try {
    if (window.localStorage.getItem(ENTERED_KEY) !== "1") {
      return redirect("/bienvenue");
    }
  } catch {
    /* ignoré volontairement — voir ci-dessus */
  }
  return null;
}

const router = createBrowserRouter([
  // Hors du `Layout` : l'entrée occupe tout l'écran, sans barre latérale ni
  // en-tête. Elle reste atteignable à la main, ce qui est ce qui permet de la
  // remontrer pendant une démonstration sans vider le stockage du navigateur.
  { path: "/bienvenue", element: <Landing /> },
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Dashboard />, loader: gate },
      { path: "tenders", element: <Tenders /> },
      { path: "scrape", element: <Scrape /> },
      { path: "upload", element: <Upload /> },
      { path: "matching/cv-import", element: <ImportCvs /> },
      { path: "matching/recherche", element: <ProfileSearch /> },
      { path: "dossiers", element: <Dossiers /> },
      { path: "schedules", element: <Schedules /> },
      { path: "sources", element: <Sources /> },
      { path: "notifications", element: <Notifications /> },
      { path: "admin/gabarits", element: <Templates /> },
      { path: "references", element: <References /> },
      { path: "admin/cles", element: <ApiKeys /> },
      { path: "admin", element: <Admin /> },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </QueryClientProvider>
  </React.StrictMode>
);
