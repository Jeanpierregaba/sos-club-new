import { createFileRoute, useNavigate, useRouter } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight, Lock } from "lucide-react";
import { useRef } from "react";

import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { FicheJournal } from "@/components/admin/journal/FicheJournal";
import { FiltresJournal, type NomsFiltres } from "@/components/admin/journal/FiltresJournal";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { dateHeure } from "@/lib/admin";
import {
  chargerAnnuaire,
  chargerJournal,
  type DreAnnuaire,
  type OperationJournal,
  type PageJournal,
} from "@/lib/api/client";
import {
  categorieAction,
  libelleAction,
  libelleCategorie,
  libelleConcerne,
  libelleProfil,
  libelleTypeCible,
  lireRecherche,
  parametresApi,
  type RechercheJournal,
} from "@/lib/journal";

// Les DRE et leurs IESG changent rarement : chargées une fois par visite, dans le navigateur seulement (le serveur
// du site sert tout le monde et ne garde rien). Un échec n'est pas gardé : la visite suivante réessaie.
let annuaire: Promise<DreAnnuaire[]> | null = null;
const chargerAnnuaireUneFois = () => {
  if (typeof window === "undefined") return chargerAnnuaire().catch(() => []);
  return (annuaire ??= chargerAnnuaire().catch(() => {
    annuaire = null;
    return [];
  }));
};

export const Route = createFileRoute("/_connecte/admin/journal")({
  validateSearch: lireRecherche,
  // La fiche ouverte (`entree`) ne change pas la liste : pas de rechargement.
  loaderDeps: ({ search: { entree: _e, ...filtres } }) => filtres,
  loader: async ({ deps }): Promise<{ journal: PageJournal; annuaire: DreAnnuaire[] }> => {
    const [journal, dre] = await Promise.all([
      chargerJournal(parametresApi(deps)),
      chargerAnnuaireUneFois(),
    ]);
    return { journal, annuaire: dre };
  },
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: Journal,
});

function Journal() {
  const { journal, annuaire } = Route.useLoaderData();
  const recherche = Route.useSearch();
  const naviguer = useNavigate({ from: Route.fullPath });
  const routeur = useRouter();
  // Un filtre change la liste sans fermer la fiche ouverte (une recherche tapée peut partir juste après un clic).
  const filtrer = (changement: Partial<RechercheJournal>) =>
    naviguer({ search: (avant) => ({ ...avant, ...changement, page: undefined }) });
  // Ouvrir une fiche ajoute une page à l'historique : « Retour » la ferme. La fermer revient donc en arrière, sauf si
  // elle a été ouverte par une adresse partagée.
  const ouverteIci = useRef(false);
  const ouvrir = (id: string) => {
    ouverteIci.current = true;
    void naviguer({ search: (avant) => ({ ...avant, entree: id }) });
  };
  const fermer = () => {
    if (ouverteIci.current) {
      ouverteIci.current = false;
      routeur.history.back();
    } else {
      void naviguer({ search: (avant) => ({ ...avant, entree: undefined }), replace: true });
    }
  };
  // Un lien de la fiche (« Toutes ses opérations »…) la ferme et filtre la liste.
  const filtrerDepuisFiche = (changement: Partial<RechercheJournal>) => {
    ouverteIci.current = false;
    void naviguer({
      search: (avant) => ({ ...avant, ...changement, page: undefined, entree: undefined }),
    });
  };
  const pages = Math.max(1, Math.ceil(journal.total / journal.par_page));

  // Les noms des pastilles « Opérations de… », « Concernant… », lus dans les lignes affichées.
  const lignes = journal.evenements;
  const noms: NomsFiltres = {
    auteur: lignes.find((e) => e.auteur_id === recherche.auteur)?.auteur_libelle,
    concerne: (() => {
      const e = lignes.find((l) => l.concerne?.id === recherche.concerne);
      return e ? libelleConcerne(e) : null;
    })(),
    club: lignes.find((e) => e.club?.id === recherche.club)?.club?.nom,
    etablissement: lignes.find((e) => e.etablissement?.id === recherche.etablissement)
      ?.etablissement?.nom,
    cible: lignes.find((e) => e.cible_id === recherche.cible_id)?.cible_libelle,
  };

  return (
    <div className="space-y-6">
      <EnTeteAdmin sur="Traçabilité" bleu="Journal" vert="d'audit">
        <span className="inline-flex items-center gap-1.5">
          <Lock className="size-4" /> Chaque opération sensible, avec son auteur, la personne
          concernée et sa date. Aucune entrée ne peut être modifiée ni supprimée.
        </span>
      </EnTeteAdmin>

      <FiltresJournal recherche={recherche} annuaire={annuaire} noms={noms} onChange={filtrer} />

      <p className="text-sm font-semibold text-muted-foreground" aria-live="polite">
        {journal.total} opération{journal.total > 1 ? "s" : ""}
        {journal.total > 0 && " · clique sur une ligne pour voir son détail"}
      </p>

      <div className="overflow-x-auto rounded-3xl bg-white shadow-sm ring-1 ring-border">
        <table className="w-full min-w-[56rem] text-sm">
          <thead className="bg-mist-soft text-left text-[11px] font-extrabold uppercase tracking-wider text-ink/70">
            <tr>
              <th scope="col" className="px-4 py-3">
                Date (UTC)
              </th>
              <th scope="col" className="px-4 py-3">
                Action
              </th>
              <th scope="col" className="px-4 py-3">
                Auteur
              </th>
              <th scope="col" className="px-4 py-3">
                Concerné
              </th>
              <th scope="col" className="px-4 py-3">
                Établissement
              </th>
            </tr>
          </thead>
          <tbody>
            {lignes.map((e) => (
              <Ligne
                key={e.id}
                entree={e}
                active={e.id === recherche.entree}
                filtreAuteur={Boolean(recherche.auteur)}
                onOuvrir={() => ouvrir(e.id)}
                onFiltrer={filtrer}
              />
            ))}
            {lignes.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-10 text-center font-semibold text-muted-foreground"
                >
                  Aucune opération pour ces filtres.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {pages > 1 && (
        <div className="flex items-center justify-end gap-2 text-sm font-semibold">
          <button
            type="button"
            disabled={journal.page <= 1}
            onClick={() => naviguer({ search: (a) => ({ ...a, page: journal.page - 1 }) })}
            aria-label="Page précédente"
            className="inline-flex size-9 items-center justify-center rounded-full border bg-white disabled:opacity-40"
          >
            <ChevronLeft className="size-4" />
          </button>
          <span>
            {journal.page} / {pages}
          </span>
          <button
            type="button"
            disabled={journal.page >= pages}
            onClick={() => naviguer({ search: (a) => ({ ...a, page: journal.page + 1 }) })}
            aria-label="Page suivante"
            className="inline-flex size-9 items-center justify-center rounded-full border bg-white disabled:opacity-40"
          >
            <ChevronRight className="size-4" />
          </button>
        </div>
      )}

      <FicheJournal id={recherche.entree} onFermer={fermer} onFiltrer={filtrerDepuisFiche} />
    </div>
  );
}

// Toute la ligne ouvre la fiche à la souris ; au clavier, c'est le nom de l'action, un vrai bouton, qui l'ouvre (la
// fiche lui rend la main en se fermant). Le nom de l'auteur filtre.
function Ligne({
  entree: e,
  active,
  filtreAuteur,
  onOuvrir,
  onFiltrer,
}: {
  entree: OperationJournal;
  active: boolean;
  filtreAuteur: boolean;
  onOuvrir: () => void;
  onFiltrer: (changement: Partial<RechercheJournal>) => void;
}) {
  const concerne = libelleConcerne(e);
  const detailConcerne = e.concerne
    ? libelleProfil(e.concerne.profil)
    : e.cible_type && concerne
      ? libelleTypeCible(e.cible_type)
      : null;
  return (
    <tr
      onClick={onOuvrir}
      className={`cursor-pointer border-t align-top transition hover:bg-mist-soft/60 focus-within:bg-mist-soft/60 ${active ? "bg-logo-blue/5" : ""}`}
    >
      <td className="whitespace-nowrap px-4 py-3 font-semibold text-muted-foreground">
        {dateHeure(e.quand)}
      </td>
      <td className="px-4 py-3">
        <button
          type="button"
          data-ouvrir={e.id}
          onClick={(clic) => {
            clic.stopPropagation();
            onOuvrir();
          }}
          className="rounded-sm text-left font-bold outline-none focus-visible:ring-2 focus-visible:ring-logo-blue focus-visible:ring-offset-2"
        >
          {libelleAction(e.action)}
          <span className="sr-only"> : voir le détail</span>
        </button>
        <p className="text-xs text-muted-foreground">
          {libelleCategorie(categorieAction(e.action))}
        </p>
      </td>
      <td className="px-4 py-3">
        {e.auteur_id && !filtreAuteur ? (
          <button
            type="button"
            onClick={(clic) => {
              clic.stopPropagation();
              onFiltrer({ auteur: e.auteur_id ?? undefined });
            }}
            title="Voir toutes ses opérations"
            className="text-left font-semibold text-logo-blue hover:underline"
          >
            {e.auteur_libelle ?? "—"}
          </button>
        ) : (
          <span className="font-semibold">{e.auteur_libelle ?? "Automatique"}</span>
        )}
        {libelleProfil(e.auteur_profil) && (
          <p className="text-xs text-muted-foreground">{libelleProfil(e.auteur_profil)}</p>
        )}
      </td>
      <td className="px-4 py-3">
        {concerne ? (
          <>
            <p className="font-semibold wrap-anywhere">{concerne}</p>
            {detailConcerne && <p className="text-xs text-muted-foreground">{detailConcerne}</p>}
          </>
        ) : (
          <span className="text-muted-foreground">—</span>
        )}
      </td>
      <td className="px-4 py-3">
        {e.etablissement ? (
          <>
            <p className="font-semibold">{e.etablissement.nom}</p>
            <p className="text-xs text-muted-foreground">
              {[e.club?.nom, e.iesg?.nom].filter(Boolean).join(" · ")}
            </p>
          </>
        ) : e.dre ? (
          <span className="text-muted-foreground">DRE {e.dre.nom ?? e.dre.code}</span>
        ) : (
          <span className="text-muted-foreground">—</span>
        )}
      </td>
    </tr>
  );
}
