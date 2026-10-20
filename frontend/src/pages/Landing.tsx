import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { OliveSoftWordmark } from "../components/Brand";
import { LogoThree } from "../components/LogoThree";

/**
 * L'entrée de la plateforme.
 *
 * Une page d'accueil sur un outil interne n'est pas de la décoration : c'est
 * la seule surface où l'on peut dire ce que fait le produit avant que le
 * lecteur ne tombe sur un tableau. Le tableau de bord, lui, suppose déjà
 * qu'on sait pourquoi on est là.
 *
 * **Pourquoi pas de WebGL.** Le même raisonnement que dans `Journey` :
 * three.js coûte environ six cents kilo-octets et une charge GPU permanente,
 * sur des machines qui saturent déjà en faisant tourner cette pile. Ce qui
 * est dessiné ici l'est sur un `<canvas>` 2D, sans aucune dépendance — deux
 * cents lignes contre une bibliothèque, pour un rendu qui tient le même
 * rôle. Si une vraie scène 3D est voulue plus tard, elle peut vivre sur
 * cette route-ci et nulle part ailleurs : rien du reste de l'application
 * n'en dépend.
 *
 * **Pourquoi la constellation va de gauche à droite.** Les nœuds sont teintés
 * selon leur abscisse, dans l'ordre des quatre phases du produit — détection,
 * rapprochement, sélection, dossier. Le fond dit donc la même chose que le
 * texte, au lieu d'être un champ de particules générique posé derrière.
 *
 * **Pourquoi les chiffres sont vrais.** Ils viennent de `/stats/journey`,
 * l'endpoint qui alimente déjà le parcours du tableau de bord. Une page
 * d'accueil qui annonce des nombres inventés est la première chose qu'un jury
 * vérifie. Quand l'API ne répond pas, les libellés restent et les nombres
 * disparaissent — ils ne sont pas remplacés par des valeurs plausibles.
 */

/** Marqueur de première visite. L'entrée s'affiche une fois, pas à chaque
 *  chargement : un opérateur qui ouvre cet outil vingt fois par jour n'a pas
 *  à franchir un portail vingt fois. Elle reste atteignable à `/bienvenue`. */
export const ENTERED_KEY = "olivebid.entered";

interface Phase {
  key: string;
  label: string;
  total: number;
  done: number;
  done_label: string;
  href: string;
}

/** Les quatre phases, dans l'ordre du processus. Les libellés sont ici pour
 *  que la page ait sa forme définitive avant la réponse réseau — et pour
 *  qu'elle l'ait encore si cette réponse n'arrive jamais. */
const FALLBACK: { key: string; label: string; caption: string }[] = [
  { key: "detection", label: "Détection", caption: "Portails surveillés en continu" },
  { key: "matching", label: "Rapprochement", caption: "Consultants face aux exigences" },
  { key: "selection", label: "Sélection", caption: "Figée et verrouillée par un humain" },
  { key: "dossier", label: "Dossier", caption: "CV, matrices, lettres, proposition" },
];

const TINT_TOKENS = ["--chart-1", "--chart-2", "--chart-3", "--teal"];

export function Landing() {
  const navigate = useNavigate();
  const [leaving, setLeaving] = useState(false);

  const journey = useQuery({
    queryKey: ["journey"],
    queryFn: () => api.get<{ phases: Phase[] }>("/stats/journey"),
    retry: false,
    staleTime: 60_000,
  });

  const byKey = useMemo(() => {
    const map = new Map<string, Phase>();
    for (const phase of journey.data?.phases ?? []) map.set(phase.key, phase);
    return map;
  }, [journey.data]);

  /** La sortie est différée du temps de la transition, pas de son double :
   *  un fondu qu'on attend plus longtemps qu'il ne dure se lit comme une
   *  latence du produit. */
  function enter() {
    if (leaving) return;
    setLeaving(true);
    try {
      window.localStorage.setItem(ENTERED_KEY, "1");
    } catch {
      /* Mode privé, stockage refusé : l'entrée se réaffichera, et ce n'est
         pas une raison de ne pas entrer. */
    }
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    window.setTimeout(() => navigate("/"), reduced ? 0 : 420);
  }

  // Entrée au clavier, sans avoir à atteindre le bouton. Une page qui n'a
  // qu'une seule action doit répondre à la touche qui veut dire « continue ».
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Enter" && event.key !== " " && event.key !== "Escape") return;
      const tag = (event.target as HTMLElement | null)?.tagName;
      if (tag === "BUTTON" || tag === "INPUT" || tag === "TEXTAREA") return;
      event.preventDefault();
      enter();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <div className={leaving ? "landing is-leaving" : "landing"}>
      <Constellation />
      <div className="landing-veil" aria-hidden />

      <main className="landing-inner">
        <div className="landing-mark">
          <LogoThree size={140} />
          <div className="landing-lockup">
            <span className="landing-wordmark">OliveBid</span>
            {/* Le logotype officiel, en `currentColor` : il prend la couleur
                de cette ligne au lieu de l'imposer, donc il tient sur les
                deux themes sans seconde version du fichier. */}
            <span className="landing-by">
              une plateforme <OliveSoftWordmark height={14} />
            </span>
          </div>
        </div>

        <h1 className="landing-title">
          De l'appel d'offres détecté
          <br />
          à la proposition commerciale.
        </h1>

        <p className="landing-lede">
          La plateforme surveille les portails, rapproche vos consultants des
          exigences d'un dossier, puis produit la réponse — CV adaptés, matrice
          de conformité, lettre d'accompagnement, proposition commerciale. Un
          humain valide avant que le moindre document ne sorte.
        </p>

        <div className="landing-phases">
          {FALLBACK.map((phase, index) => {
            const live = byKey.get(phase.key);
            return (
              <div
                key={phase.key}
                className="landing-phase"
                style={
                  {
                    "--tint": `var(${TINT_TOKENS[index]})`,
                    animationDelay: `${520 + index * 90}ms`,
                  } as React.CSSProperties
                }
              >
                <span className="landing-phase-step">
                  {String(index + 1).padStart(2, "0")}
                </span>
                {/* Le libellé de l'API quand il est là : deux écrans qui
                    nomment différemment la même phase apprennent au lecteur
                    qu'il s'agit de deux choses. */}
                <span className="landing-phase-label">
                  {live?.label ?? phase.label}
                </span>
                {/* Pas de zéro de remplacement : tant que le chiffre n'est pas
                    connu, la ligne reste vide. */}
                <span className="landing-phase-value mono">
                  {live ? live.total.toLocaleString("fr-FR") : ""}
                </span>
                <span className="landing-phase-caption">{phase.caption}</span>
              </div>
            );
          })}
        </div>

        <div className="landing-actions">
          {/* Pas d'`autoFocus` : il dessinait l'anneau de focus au chargement,
              sur une page sans aucun autre élément focalisable, ce qui se lit
              comme un défaut de rendu plutôt que comme une indication. La
              touche Entrée fonctionne de toute façon — elle est écoutée sur la
              fenêtre, pas sur le bouton. */}
          <button className="landing-cta" onClick={enter}>
            Entrer dans la plateforme
            <svg viewBox="0 0 24 24" aria-hidden focusable="false">
              <path d="M5 12h12M13 6l6 6-6 6" />
            </svg>
          </button>
          <span className="landing-hint">
            ou appuyez sur <kbd>Entrée</kbd>
          </span>
        </div>

        {/* Trois phrases courtes, pas trois arguments : à pleine largeur elles
            tiennent sur une ligne, et une ligne de trois est une signature là
            où un repli en 1 + 2 ressemble à une mise en page ratée. */}
        <ul className="landing-facts">
          <li>Vos propres clés d'API, chiffrées au repos</li>
          <li>Chaque affirmation rattachée à sa source</li>
          <li>
            Export <span className="mono">.docx</span>{" "}
            <span className="mono">.pptx</span> <span className="mono">.pdf</span>
          </li>
        </ul>
      </main>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/**
 * Le fond : un graphe de nœuds à la dérive, relié quand deux nœuds se
 * rapprochent, traversé d'impulsions qui vont vers la droite.
 *
 * Trois contraintes gouvernent ce qui suit, et elles expliquent pourquoi le
 * code est plus long qu'un champ d'étoiles :
 *
 * 1. **Les couleurs viennent du thème, pas du fichier.** Elles sont relues
 *    sur `documentElement` et re-relues quand `data-theme` change. Un fond
 *    codé en dur aurait l'air juste dans un thème et faux dans l'autre, et le
 *    bouton de thème est présent sur tous les écrans.
 * 2. **`prefers-reduced-motion` dessine une image et s'arrête.** Pas un fond
 *    vide : le lecteur qui demande moins de mouvement veut la composition,
 *    pas l'absence de composition.
 * 3. **La boucle s'arrête quand l'onglet est caché.** Des frames calculées
 *    pour personne sont du budget que personne ne récupère — et cette page
 *    reste souvent ouverte dans un onglet pendant une démonstration.
 */
function Constellation() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const node = canvasRef.current;
    if (!node) return;
    const context = node.getContext("2d");
    if (!context) return;
    // Réaffectés avec des types non-nullables : le rétrécissement obtenu par
    // les gardes ci-dessus ne survit pas à l'entrée dans les fermetures de
    // rendu, et un `!` à chaque appel serait quarante assertions pour deux
    // vérifications déjà faites.
    const canvas: HTMLCanvasElement = node;
    const ctx: CanvasRenderingContext2D = context;

    const reduced = !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    /* ---- palette, relue sur le thème courant --------------------------- */
    let tints: string[] = [];
    let linkRgb = "120, 130, 145";

    function readPalette() {
      const style = getComputedStyle(document.documentElement);
      tints = TINT_TOKENS.map(
        (token) => style.getPropertyValue(token).trim() || "#2563eb"
      );
      // La teinte des liens suit le texte : sur fond clair il faut assombrir,
      // sur fond sombre éclaircir, et `--muted-2` est déjà le token qui
      // répond à cette question dans les deux thèmes.
      linkRgb = toRgb(style.getPropertyValue("--muted-2")) ?? linkRgb;
    }
    readPalette();

    const themeWatch = new MutationObserver(readPalette);
    themeWatch.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    const schemeWatch = window.matchMedia?.("(prefers-color-scheme: dark)");
    schemeWatch?.addEventListener?.("change", readPalette);

    /* ---- état ----------------------------------------------------------- */
    interface Node {
      x: number;
      y: number;
      vx: number;
      vy: number;
      r: number;
      tint: number;
    }
    interface Pulse {
      a: number;
      b: number;
      t: number;
      speed: number;
    }

    let width = 0;
    let height = 0;
    let nodes: Node[] = [];
    let pulses: Pulse[] = [];
    let linkDistance = 150;

    /** La teinte dépend de l'abscisse : le fond parcourt les quatre phases de
     *  gauche à droite, comme le produit. */
    function tintIndex(x: number) {
      const slot = Math.floor((x / Math.max(1, width)) * TINT_TOKENS.length);
      return Math.max(0, Math.min(TINT_TOKENS.length - 1, slot));
    }

    function seed() {
      // Densité par surface, plafonnée. Un écran 4K ne doit pas coûter quatre
      // fois le travail d'un 1080p pour la même image.
      const target = Math.round(
        Math.min(96, Math.max(28, (width * height) / 17000))
      );
      linkDistance = Math.max(110, Math.min(190, Math.hypot(width, height) / 11));
      nodes = Array.from({ length: target }, () => {
        const x = Math.random() * width;
        return {
          x,
          y: Math.random() * height,
          vx: (Math.random() - 0.5) * 0.17,
          vy: (Math.random() - 0.5) * 0.17,
          r: 1.1 + Math.random() * 1.9,
          tint: tintIndex(x),
        };
      });
      pulses = [];
    }

    function resize() {
      const rect = canvas.getBoundingClientRect();
      // Plafonné à 2 : au-delà le coût croît et la différence ne se voit plus
      // sur des disques de deux pixels.
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      width = Math.max(1, Math.round(rect.width));
      height = Math.max(1, Math.round(rect.height));
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      seed();
    }
    resize();

    const sizeWatch = new ResizeObserver(resize);
    sizeWatch.observe(canvas);

    /* ---- rendu ---------------------------------------------------------- */
    let frame = 0;
    let lastSpawn = 0;

    function draw(now: number) {
      ctx.clearRect(0, 0, width, height);

      if (!reduced) {
        for (const node of nodes) {
          node.x += node.vx;
          node.y += node.vy;
          // Rebond plutôt que réapparition de l'autre côté : un nœud qui
          // traverse le bord emporterait sa teinte dans la phase voisine.
          if (node.x < 0 || node.x > width) node.vx *= -1;
          if (node.y < 0 || node.y > height) node.vy *= -1;
          node.x = Math.max(0, Math.min(width, node.x));
          node.y = Math.max(0, Math.min(height, node.y));
          node.tint = tintIndex(node.x);
        }
      }

      // Liens. Dessinés avant les nœuds pour passer dessous, et opacifiés par
      // la distance — un graphe à opacité constante se lit comme une grille,
      // pas comme un réseau qui se forme.
      ctx.lineWidth = 1;
      for (let i = 0; i < nodes.length; i += 1) {
        for (let j = i + 1; j < nodes.length; j += 1) {
          const distance = Math.hypot(nodes[i].x - nodes[j].x, nodes[i].y - nodes[j].y);
          if (distance > linkDistance) continue;
          const alpha = (1 - distance / linkDistance) * 0.3;
          ctx.strokeStyle = `rgba(${linkRgb}, ${alpha.toFixed(3)})`;
          ctx.beginPath();
          ctx.moveTo(nodes[i].x, nodes[i].y);
          ctx.lineTo(nodes[j].x, nodes[j].y);
          ctx.stroke();
        }
      }

      // Impulsions : un point qui remonte un lien vers la droite. C'est ce qui
      // distingue un réseau d'un décor — quelque chose circule.
      if (!reduced && now - lastSpawn > 520 && nodes.length > 4 && pulses.length < 14) {
        lastSpawn = now;
        const a = Math.floor(Math.random() * nodes.length);
        let best = -1;
        let bestDistance = linkDistance;
        for (let j = 0; j < nodes.length; j += 1) {
          if (j === a || nodes[j].x <= nodes[a].x) continue;
          const distance = Math.hypot(nodes[a].x - nodes[j].x, nodes[a].y - nodes[j].y);
          if (distance < bestDistance) {
            bestDistance = distance;
            best = j;
          }
        }
        if (best >= 0) {
          pulses.push({ a, b: best, t: 0, speed: 0.006 + Math.random() * 0.008 });
        }
      }

      pulses = pulses.filter((pulse) => {
        if (!reduced) pulse.t += pulse.speed;
        if (pulse.t >= 1) return false;
        const from = nodes[pulse.a];
        const to = nodes[pulse.b];
        if (!from || !to) return false;
        // Fondu aux deux bouts : une impulsion qui apparaît et disparaît net
        // ressemble à un artefact d'affichage.
        const fade = Math.sin(pulse.t * Math.PI);
        ctx.fillStyle = withAlpha(tints[to.tint], 0.85 * fade);
        ctx.beginPath();
        ctx.arc(
          from.x + (to.x - from.x) * pulse.t,
          from.y + (to.y - from.y) * pulse.t,
          1.9,
          0,
          Math.PI * 2
        );
        ctx.fill();
        return true;
      });

      for (const node of nodes) {
        ctx.fillStyle = withAlpha(tints[node.tint] ?? tints[0], 0.55);
        ctx.beginPath();
        ctx.arc(node.x, node.y, node.r, 0, Math.PI * 2);
        ctx.fill();
      }

      if (!reduced) frame = requestAnimationFrame(draw);
    }

    frame = requestAnimationFrame(draw);

    // Un onglet caché ne consomme rien ; au retour on repart d'une frame.
    function onVisibility() {
      cancelAnimationFrame(frame);
      if (!document.hidden) frame = requestAnimationFrame(draw);
    }
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      cancelAnimationFrame(frame);
      sizeWatch.disconnect();
      themeWatch.disconnect();
      schemeWatch?.removeEventListener?.("change", readPalette);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  return <canvas className="landing-canvas" ref={canvasRef} aria-hidden />;
}

/* -------------------------------------------------------------------------- */
/** `#rrggbb` → `"r, g, b"`. Les tokens du thème sont tous hexadécimaux ;
 *  toute autre notation renvoie `null` et laisse la valeur de repli en place
 *  plutôt que de produire une couleur invalide. */
function toRgb(value: string): string | null {
  const match = /^#?([0-9a-f]{6})$/i.exec(value.trim());
  if (!match) return null;
  const n = parseInt(match[1], 16);
  return `${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}`;
}

function withAlpha(color: string, alpha: number): string {
  const rgb = toRgb(color);
  return rgb ? `rgba(${rgb}, ${alpha.toFixed(3)})` : color;
}
