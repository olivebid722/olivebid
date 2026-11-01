import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { ToastProvider } from "./components/toast";
import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { Landing } from "./pages/Landing";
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

const router = createBrowserRouter([
  // L'entrée EST la racine. Elle occupe tout l'écran, sans barre latérale ni
  // en-tête, et s'affiche sans condition : ouvrir `localhost:3000` suffit à
  // la revoir. Le portail ne reposait plus sur rien de mémorisé, donc rien à
  // vider pour recommencer une démonstration.
  //
  // `/bienvenue` reste un alias : la documentation, les captures et les liens
  // déjà écrits y renvoient.
  { path: "/", element: <Landing /> },
  { path: "/bienvenue", element: <Landing /> },
  {
    // Route sans chemin : le `Layout` enveloppe les écrans sans occuper `/`,
    // que l'entrée prend désormais. Les enfants portent donc des chemins
    // absolus.
    element: <Layout />,
    children: [
      { path: "/tableau-de-bord", element: <Dashboard /> },
      { path: "/tenders", element: <Tenders /> },
      { path: "/scrape", element: <Scrape /> },
      { path: "/upload", element: <Upload /> },
      { path: "/matching/cv-import", element: <ImportCvs /> },
      { path: "/matching/recherche", element: <ProfileSearch /> },
      { path: "/dossiers", element: <Dossiers /> },
      { path: "/schedules", element: <Schedules /> },
      { path: "/sources", element: <Sources /> },
      { path: "/notifications", element: <Notifications /> },
      { path: "/admin/gabarits", element: <Templates /> },
      { path: "/references", element: <References /> },
      { path: "/admin/cles", element: <ApiKeys /> },
      { path: "/admin", element: <Admin /> },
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
