import * as DialogPrimitive from "@radix-ui/react-dialog";
import { useRouter, useRouterState } from "@tanstack/react-router";
import { ArrowRight, X } from "lucide-react";
import { type MouseEvent, useEffect, useRef, useState } from "react";

import { dejaVue, lienInterne, noterVue, popupPermis } from "@/lib/annonces-popup";
import { chargerAnnonceEnCours, type AnnoncePublique } from "@/lib/api/client";
import { lien, pageSansLangue } from "@/lib/langues";
import { m } from "@/paraglide/messages.js";

// Délai après l'ouverture de la page, pour ne pas couvrir le premier affichage.
const DELAI_MS = 800;

/**
 * L'annonce en cours (spec 069), en popup, une fois par visite. Chargée dans le navigateur seulement, à la première
 * page qui l'autorise ; une erreur (API, image) n'affiche rien.
 */
export function PopupAnnonce() {
  const router = useRouter();
  const chemin = useRouterState({ select: (s) => s.location.pathname });
  const permis = popupPermis(pageSansLangue(chemin));
  const demandee = useRef(false);
  const [annonce, setAnnonce] = useState<AnnoncePublique | null>(null);
  // L'image, téléchargée une seule fois puis gardée en mémoire : l'API l'envoie sans cache.
  const [source, setSource] = useState<string | null>(null);
  const [prete, setPrete] = useState(false);
  const [fermee, setFermee] = useState(false);

  useEffect(() => {
    if (!permis || demandee.current) return;
    demandee.current = true;
    let actif = true;
    chargerAnnonceEnCours()
      .then((a) => {
        if (actif && a && !dejaVue(a)) setAnnonce(a);
      })
      .catch(() => undefined);
    return () => {
      actif = false;
    };
  }, [permis]);

  // L'image est chargée et décodée avant d'ouvrir : jamais de fenêtre vide ni d'image cassée.
  useEffect(() => {
    if (!annonce) return;
    let actif = true;
    let adresse: string | undefined;
    let minuterie: ReturnType<typeof setTimeout> | undefined;
    const image = new Image();
    fetch(annonce.image)
      .then((reponse) => {
        if (!reponse.ok) throw new Error("image indisponible");
        return reponse.blob();
      })
      .then((octets) => {
        if (!actif) return;
        const locale = URL.createObjectURL(octets);
        adresse = locale;
        image.onload = () => {
          setSource(locale);
          minuterie = setTimeout(() => setPrete(true), DELAI_MS);
        };
        image.src = locale;
      })
      .catch(() => undefined);
    return () => {
      actif = false;
      image.onload = null;
      clearTimeout(minuterie);
      if (adresse) URL.revokeObjectURL(adresse);
    };
  }, [annonce]);

  if (!annonce || !source) return null;

  const fermer = () => {
    noterVue(annonce);
    setFermee(true);
  };
  const interne = annonce.lien ? lienInterne(annonce.lien) : false;
  // Un clic sur la zone transparente autour de l'image ferme, comme un clic sur le fond.
  const fermerHorsImage = (e: MouseEvent) => {
    if (e.target === e.currentTarget) fermer();
  };

  return (
    <DialogPrimitive.Root
      open={prete && permis && !fermee}
      onOpenChange={(ouvert) => {
        if (!ouvert) fermer();
      }}
    >
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-black/70 data-[state=open]:animate-in data-[state=open]:fade-in-0" />
        <DialogPrimitive.Content
          aria-describedby={undefined}
          onClick={fermerHorsImage}
          className="fixed left-1/2 top-1/2 z-50 flex max-h-[90vh] w-max max-w-[90vw] -translate-x-1/2 -translate-y-1/2 flex-col items-center gap-3 outline-none data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95"
        >
          <DialogPrimitive.Title className="sr-only">
            {m.annonce_popup_titre()}
          </DialogPrimitive.Title>
          <img
            src={source}
            alt={annonce.texte_alternatif}
            className="block max-h-[calc(90vh-4rem)] max-w-full rounded-2xl object-contain shadow-2xl"
          />
          <div className="flex flex-wrap justify-center gap-2" onClick={fermerHorsImage}>
            {annonce.lien && (
              <a
                href={interne ? lien(annonce.lien) : annonce.lien}
                {...(interne ? {} : { target: "_blank", rel: "noopener noreferrer" })}
                onClick={(e) => {
                  fermer();
                  // Ctrl, Cmd, Maj ou clic du milieu : le navigateur ouvre l'onglet lui-même.
                  const modifie =
                    e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey;
                  if (interne && annonce.lien && !modifie) {
                    e.preventDefault();
                    router.history.push(lien(annonce.lien));
                  }
                }}
                className="inline-flex h-11 items-center gap-2 rounded-full bg-primary px-5 text-sm font-bold text-primary-foreground shadow-card hover:opacity-90"
              >
                {m.annonce_popup_en_savoir_plus()} <ArrowRight className="size-4" aria-hidden />
                {!interne && <span className="sr-only">{m.annonce_popup_nouvel_onglet()}</span>}
              </a>
            )}
            <DialogPrimitive.Close className="inline-flex h-11 items-center gap-2 rounded-full bg-white px-5 text-sm font-bold text-ink shadow-card hover:bg-muted">
              <X className="size-4" aria-hidden /> {m.annonce_popup_fermer()}
            </DialogPrimitive.Close>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
