import { useEffect, useRef, useState } from "react";
import { OliveMark } from "./Brand";
import markSource from "../assets/olivesoft-mark.svg?raw";

/**
 * La marque OliveSoft, extrudée en volume.
 *
 * **Pourquoi three.js ici et nulle part ailleurs.** J'avais écarté WebGL pour
 * le reste de l'application, et cet écart tient toujours : six cents
 * kilo-octets et une charge GPU permanente sur une page de tableaux, sur des
 * machines qui saturent déjà en faisant tourner cette pile, se paient sans
 * rien rendre. Ce composant est le cas inverse — c'est la seule page dont
 * l'objet *est* de faire impression — et il est construit pour que ce coût
 * ne sorte jamais de cette page :
 *
 * - `three` est chargé par `import()` dynamique, donc il part dans un morceau
 *   séparé que seule la route `/bienvenue` demande. Le reste de
 *   l'application n'embarque pas un octet de plus.
 * - Tant que le morceau n'est pas arrivé, la marque plate est affichée. Il
 *   n'y a donc pas de trou, pas de saut de mise en page, et pas d'attente
 *   avant de voir le logo.
 * - Si WebGL est indisponible, si le contexte est perdu, ou si le
 *   téléchargement échoue, la marque plate reste. Un logo absent est un défaut
 *   bien plus grave qu'un logo immobile.
 * - `prefers-reduced-motion` fige la pose : le volume reste, la rotation non.
 *
 * **Pourquoi la géométrie vient du vrai fichier.** Les dix-huit tracés sont
 * ceux du SVG officiel, lus par `SVGLoader` et extrudés. Rien n'est
 * redessiné : une approximation à la main d'un logo d'entreprise se voit
 * immédiatement par ceux qui connaissent l'original, et ce sont précisément
 * eux qui regarderont cet écran.
 *
 * **Pourquoi la couleur est calculée par sommet.** Le dégradé officiel
 * (#00DDDC vers #73E49A) court du bas vers le haut du logo. Un matériau uni
 * par tracé perdrait ce dégradé ; une texture le figerait sous un seul angle.
 * La rampe est donc écrite dans les sommets, et l'éclairage la traverse comme
 * il traverserait un objet réel.
 */

/** Les deux bornes du dégradé officiel, lues dans le fichier source. */
const C_BAS = 0x00dddc;
const C_HAUT = 0x73e49a;

export function LogoThree({ size = 132 }: { size?: number }) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [live, setLive] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    let disposed = false;
    let cleanup: (() => void) | undefined;

    (async () => {
      let THREE: typeof import("three");
      let SVGLoader: typeof import("three/examples/jsm/loaders/SVGLoader.js")["SVGLoader"];
      try {
        THREE = await import("three");
        ({ SVGLoader } = await import("three/examples/jsm/loaders/SVGLoader.js"));
      } catch {
        return; // La marque plate reste en place.
      }
      if (disposed) return;

      const renderer = tryRenderer(THREE);
      if (!renderer) return;

      const dpr = Math.min(2, window.devicePixelRatio || 1);
      renderer.setPixelRatio(dpr);
      renderer.setSize(size, size, false);
      renderer.setClearColor(0x000000, 0);

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
      camera.position.set(0, 0, 3.6);

      /* ---- la géométrie, depuis le fichier officiel -------------------- */
      const parsed = new SVGLoader().parse(markSource);
      const group = new THREE.Group();

      for (const path of parsed.paths) {
        // `SVGLoader.createShapes` gère les trous : la moitié en nuage de
        // points est faite de contours séparés, pas d'un tracé unique.
        for (const shape of SVGLoader.createShapes(path)) {
          const geometry = new THREE.ExtrudeGeometry(shape, {
            depth: 7,
            bevelEnabled: true,
            bevelThickness: 1.4,
            bevelSize: 1.1,
            bevelSegments: 3,
            curveSegments: 10,
          });
          group.add(new THREE.Mesh(geometry));
        }
      }

      // Recentrer et normaliser : le SVG est en unités de 90 x 118 avec son
      // origine en haut à gauche, et Y descend. Sans cela l'objet tourne
      // autour d'un point situé hors de lui-même.
      group.scale.y = -1;
      const box = new THREE.Box3().setFromObject(group);
      const centre = box.getCenter(new THREE.Vector3());
      const taille = box.getSize(new THREE.Vector3());
      const facteur = 1.55 / Math.max(taille.x, taille.y);

      const pivot = new THREE.Group();
      group.position.sub(centre);
      pivot.add(group);
      pivot.scale.setScalar(facteur);
      scene.add(pivot);

      /* ---- le dégradé, inscrit dans les sommets ------------------------ */
      const bas = new THREE.Color(C_BAS);
      const haut = new THREE.Color(C_HAUT);
      const temp = new THREE.Color();

      // Les bornes de la rampe se mesurent dans l'espace du SVG, sur
      // l'ensemble des tracés — pas sur la boîte monde calculée plus haut,
      // qui a déjà subi le centrage, le `scale.y = -1` et le facteur
      // d'échelle. Mélanger les deux repères donnait un `t` hors bornes,
      // écrêté à une seule extrémité : le logo sortait uni.
      let yMin = Infinity;
      let yMax = -Infinity;
      for (const child of group.children) {
        const attr = (child as import("three").Mesh).geometry.getAttribute(
          "position"
        );
        for (let i = 0; i < attr.count; i += 1) {
          const y = attr.getY(i);
          if (y < yMin) yMin = y;
          if (y > yMax) yMax = y;
        }
      }
      const etendue = Math.max(1e-6, yMax - yMin);

      for (const child of group.children) {
        const mesh = child as import("three").Mesh;
        const position = mesh.geometry.getAttribute("position");
        const couleurs = new Float32Array(position.count * 3);
        for (let i = 0; i < position.count; i += 1) {
          // En coordonnées SVG, Y descend : y = yMin est le haut du logo,
          // donc le vert, et y = yMax le bas, donc le turquoise. C'est le
          // sens du dégradé officiel, relu dans le fichier.
          const t = clamp01((position.getY(i) - yMin) / etendue);
          temp.copy(haut).lerp(bas, t);
          couleurs[i * 3] = temp.r;
          couleurs[i * 3 + 1] = temp.g;
          couleurs[i * 3 + 2] = temp.b;
        }
        mesh.geometry.setAttribute(
          "color",
          new THREE.BufferAttribute(couleurs, 3)
        );
        mesh.material = new THREE.MeshStandardMaterial({
          vertexColors: true,
          metalness: 0.28,
          roughness: 0.33,
        });
      }

      /* ---- lumière ------------------------------------------------------ */
      // Trois sources, et aucune blanche pure : un logo éclairé en blanc sur
      // les deux faces perd le relief que l'extrusion vient d'ajouter.
      scene.add(new THREE.AmbientLight(0xffffff, 1.5));
      const cle = new THREE.DirectionalLight(0xffffff, 2.6);
      cle.position.set(2, 3, 4);
      scene.add(cle);
      const contre = new THREE.DirectionalLight(0x9ad7ff, 1.5);
      contre.position.set(-3, -1, 2);
      scene.add(contre);

      host.appendChild(renderer.domElement);
      renderer.domElement.style.display = "block";
      setLive(true);

      /* ---- animation ---------------------------------------------------- */
      const reduit = !!window.matchMedia?.("(prefers-reduced-motion: reduce)")
        .matches;
      // Une pose de trois quarts, jamais de face : c'est l'angle qui montre
      // l'épaisseur, et l'épaisseur est tout ce que la 3D apporte ici.
      const POSE = 0.42;
      let visee = POSE;
      let courant = POSE;
      let frame = 0;

      function onPointer(event: PointerEvent) {
        const rect = renderer!.domElement.getBoundingClientRect();
        const dx = (event.clientX - (rect.left + rect.width / 2)) / rect.width;
        visee = POSE + clamp(dx, -1, 1) * 0.55;
      }
      function onLeave() {
        visee = POSE;
      }

      if (!reduit) {
        window.addEventListener("pointermove", onPointer);
        host!.addEventListener("pointerleave", onLeave);
      }

      const debut = performance.now();
      function boucle(now: number) {
        const t = (now - debut) / 1000;
        // Un balancement lent plus la visée du curseur, amortis ensemble :
        // une rotation continue transforme un logo en objet décoratif, un
        // balancement le laisse être un logo.
        const souhaite = reduit ? POSE : visee + Math.sin(t * 0.45) * 0.22;
        courant += (souhaite - courant) * 0.06;
        pivot.rotation.y = courant;
        pivot.rotation.x = reduit ? -0.08 : -0.08 + Math.sin(t * 0.32) * 0.05;
        renderer!.render(scene, camera);
        if (!reduit) frame = requestAnimationFrame(boucle);
      }
      frame = requestAnimationFrame(boucle);

      function onVisibility() {
        cancelAnimationFrame(frame);
        if (!document.hidden && !reduit) frame = requestAnimationFrame(boucle);
      }
      document.addEventListener("visibilitychange", onVisibility);

      // Une perte de contexte GPU n'est pas rare sur portable : plutôt qu'un
      // carré noir, on revient à la marque plate.
      function onLost(event: Event) {
        event.preventDefault();
        setLive(false);
      }
      renderer.domElement.addEventListener("webglcontextlost", onLost);

      cleanup = () => {
        cancelAnimationFrame(frame);
        window.removeEventListener("pointermove", onPointer);
        host!.removeEventListener("pointerleave", onLeave);
        document.removeEventListener("visibilitychange", onVisibility);
        renderer!.domElement.removeEventListener("webglcontextlost", onLost);
        for (const child of group.children) {
          const mesh = child as import("three").Mesh;
          mesh.geometry.dispose();
          (mesh.material as import("three").Material).dispose();
        }
        renderer!.dispose();
        renderer!.domElement.remove();
      };
    })();

    return () => {
      disposed = true;
      cleanup?.();
    };
  }, [size]);

  return (
    <div
      className="logo3d"
      ref={hostRef}
      style={{ width: size, height: size }}
      aria-hidden={live}
    >
      {/* La marque plate occupe la place jusqu'à ce que le volume arrive, et
          y reste s'il n'arrive pas. Elle est masquée plutôt que démontée :
          la remonter au moindre incident de contexte GPU doit être immédiat. */}
      <div className="logo3d-flat" hidden={live}>
        <OliveMark size={size * 0.74} />
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/** Un contexte WebGL peut manquer — machine sans GPU, pilote sur liste noire,
 *  trop de contextes ouverts. `WebGLRenderer` lève dans ce cas. */
function tryRenderer(THREE: typeof import("three")) {
  try {
    return new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch {
    return null;
  }
}

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
const clamp01 = (v: number) => clamp(v, 0, 1);
