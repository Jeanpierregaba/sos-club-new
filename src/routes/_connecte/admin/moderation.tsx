import { createFileRoute, Link, redirect, useNavigate, useRouter } from "@tanstack/react-router";
import { Check, Eye, EyeOff, Loader2, PenLine, Undo2, X } from "lucide-react";
import { useEffect, useState } from "react";

import { BrouillonEquipe } from "@/components/admin/BrouillonEquipe";
import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { EtatContenu } from "@/components/articles/EtatContenu";
import { GaleriePhotos } from "@/components/articles/Photos";
import { TexteArticle } from "@/components/articles/TexteArticle";
import { ChampsRapport } from "@/components/rapports/ChampsRapport";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  TYPES_EVENEMENT,
  aCommence,
  depuisLome,
  momentEvenement,
  plageEvenement,
} from "@/lib/agenda";
import { peut, peutVoirInscrits } from "@/lib/admin";
import {
  abandonnerBrouillonEquipe,
  chargerApercuModeration,
  chargerAxes,
  chargerFileModeration,
  deciderModeration,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  type ApercuModeration,
  equipeAjouterPhoto,
  equipeModifierPhoto,
  equipeRemplacerPhoto,
  equipeRetirerPhoto,
  modifierBrouillonEquipe,
  type AxePublic,
  type ChampsArticle,
  type PhotoModeration,
  type ModeleRapport,
  type ReseauPartage,
  type RapportModeration,
  urlDocumentModeration,
  urlPhotoModeration,
  type EtatContenu as Etat,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import { nomDuReseau } from "@/lib/partages";
import { ApercuPartage } from "@/components/partages/ApercuPartage";
import { actionsRetire } from "@/lib/moderation";
import { MODELES } from "@/lib/rapports";

type Recherche = {
  etat?: Etat | undefined;
  type?: TypeContenu | undefined;
  axe?: string | undefined;
  profil?: "eleve" | "encadreur" | undefined;
  dre?: string | undefined;
  club?: string | undefined;
  du?: string | undefined;
  au?: string | undefined;
};
type Decision = "corriger" | "refuser" | "depublier" | "renvoyer";
// Les types du moteur de modération (specs 023, 025 et 026).
type TypeContenu =
  | "article"
  | "commentaire"
  | "actualite"
  | "fiche_club"
  | "rapport_activite"
  | "rapport_mensuel"
  | "bilan_semestriel"
  | "evenement"
  | "partage"
  | "forum"
  | "message_forum"
  | "article_equipe";
const TYPES: { code: TypeContenu; libelle: string }[] = [
  { code: "article", libelle: "Articles" },
  { code: "actualite", libelle: "Actualités des clubs" },
  { code: "fiche_club", libelle: "Fiches des clubs" },
  { code: "commentaire", libelle: "Commentaires" },
  // Spec 038 : privés, approuvés sans publication.
  { code: "rapport_activite", libelle: "Rapports d'activité" },
  { code: "rapport_mensuel", libelle: "Rapports mensuels" },
  { code: "bilan_semestriel", libelle: "Bilans semestriels" },
  // Spec 041 : décidés avec le droit « agenda : approuver ».
  { code: "evenement", libelle: "Événements de l'agenda" },
  // Spec 044 : décidés avec le droit « partages : approuver ».
  { code: "partage", libelle: "Partages déclarés" },
  // Spec 058 : les forums publics et chacun de leurs messages.
  { code: "forum", libelle: "Forums publics" },
  { code: "message_forum", libelle: "Messages des forums" },
  // Spec 061 : décidés avec le droit « Contenus : approuver ».
  { code: "article_equipe", libelle: "Articles de l'équipe" },
];
const BADGES: Partial<Record<string, string>> = {
  commentaire: "Commentaire",
  forum: "Forum public",
  message_forum: "Message de forum",
  actualite: "Actualité du club",
  fiche_club: "Fiche du club",
  rapport_activite: "Rapport d'activité",
  rapport_mensuel: "Rapport mensuel",
  bilan_semestriel: "Bilan semestriel",
  evenement: "Événement",
  partage: "Partage",
  article_equipe: "Article de l'équipe",
};

const ONGLETS: { etat: Etat; libelle: string }[] = [
  { etat: "en_attente", libelle: "À modérer" },
  { etat: "publie", libelle: "Publiés" },
  { etat: "a_corriger", libelle: "À corriger" },
  { etat: "refuse", libelle: "Refusés" },
  { etat: "depublie", libelle: "Retirés" },
];
const ETATS = new Set<string>(ONGLETS.map((o) => o.etat));

const CHAMPS: { cle: string; libelle: string }[] = [
  { cle: "titre", libelle: "Titre" },
  { cle: "chapo", libelle: "Chapô" },
  { cle: "axe_code", libelle: "Axe" },
  { cle: "texte", libelle: "Texte" },
  { cle: "presentation", libelle: "Présentation" },
  { cle: "afficher_club", libelle: "Club affiché" },
];

const DECISIONS: Record<Decision, { titre: string; bouton: string; aide: string }> = {
  corriger: {
    titre: "Demander une correction ?",
    bouton: "Demander la correction",
    aide: "L'auteur lit ce message, corrige son article et le soumet de nouveau.",
  },
  refuser: {
    titre: "Refuser ce contenu ?",
    bouton: "Refuser",
    aide: "L'auteur lit ce motif. Un contenu jamais publié est alors clos ; pour une nouvelle version, la version en ligne reste.",
  },
  depublier: {
    titre: "Retirer ce contenu du site ?",
    bouton: "Retirer du site",
    aide: "Le contenu disparaît du site tout de suite. L'auteur lit ce motif ; ses points restent acquis.",
  },
  // Spec 074 : un contenu retiré repart chez son auteur, qui le corrige et le soumet de nouveau.
  renvoyer: {
    titre: "Renvoyer pour correction ?",
    bouton: "Renvoyer à l'auteur",
    aide: "Le contenu reste hors ligne. L'auteur lit ce message, le corrige et le soumet de nouveau à la modération.",
  },
};

export const Route = createFileRoute("/_connecte/admin/moderation")({
  validateSearch: (search: Record<string, unknown>): Recherche => {
    const etat =
      typeof search["etat"] === "string" && ETATS.has(search["etat"]) ? search["etat"] : null;
    const axe = typeof search["axe"] === "string" ? search["axe"] : null;
    const dre = typeof search["dre"] === "string" ? search["dre"] : null;
    const profil =
      search["profil"] === "eleve" || search["profil"] === "encadreur" ? search["profil"] : null;
    const type = TYPES.find((t) => t.code === search["type"])?.code ?? null;
    const club = typeof search["club"] === "string" ? search["club"].slice(0, 100) : null;
    const jour = (v: unknown) =>
      typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) ? v : null;
    const du = jour(search["du"]);
    const au = jour(search["au"]);
    return {
      ...(etat && etat !== "en_attente" ? { etat: etat as Etat } : {}),
      ...(type ? { type } : {}),
      ...(axe ? { axe } : {}),
      ...(profil ? { profil } : {}),
      ...(dre ? { dre } : {}),
      ...(club ? { club } : {}),
      ...(du ? { du } : {}),
      ...(au ? { au } : {}),
    };
  },
  beforeLoad: ({ context }) => {
    if (!peut(context.admin, "moderation", "consulter")) throw redirect({ to: "/admin" });
  },
  loaderDeps: ({ search }) => search,
  loader: async ({ deps }) => {
    const [file, axes] = await Promise.all([
      chargerFileModeration({
        etat: deps.etat ?? "en_attente",
        type: deps.type,
        axe: deps.axe,
        profil: deps.profil,
        dre: deps.dre,
        club: deps.club,
        du: deps.du,
        au: deps.au,
      }),
      chargerAxes().catch(() => []),
    ]);
    return { file, axes };
  },
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: Moderation,
});

function Moderation() {
  const { admin, catalogue } = Route.useRouteContext();
  const { file, axes } = Route.useLoaderData();
  const recherche = Route.useSearch();
  const etat = recherche.etat ?? "en_attente";
  const navigate = useNavigate({ from: "/admin/moderation" });
  const [ouvert, setOuvert] = useState<string | null>(null);
  const libelleAxe = (code: string | null | undefined) =>
    axes.find((a) => a.code === code)?.libelle ?? code ?? "";

  return (
    <div className="space-y-6">
      <EnTeteAdmin sur="Publications" bleu="Centre de" vert="modération">
        Relis chaque contenu avant sa publication : rien n'est visible sur le site sans ta
        validation. L'approbation crédite les points de l'auteur, une seule fois.
        {admin.perimetre_dre &&
          ` Tu vois les contenus des auteurs de la DRE ${catalogue.dre[admin.perimetre_dre]}.`}
      </EnTeteAdmin>

      <nav aria-label="États" className="flex flex-wrap gap-2">
        {ONGLETS.map((o) => (
          <Link
            key={o.etat}
            to="/admin/moderation"
            search={{ ...recherche, etat: o.etat === "en_attente" ? undefined : o.etat }}
            className={`rounded-full px-4 py-2 text-sm font-bold ring-1 transition ${
              etat === o.etat
                ? "bg-night text-white ring-night"
                : "bg-white ring-border hover:ring-night/30"
            }`}
          >
            {o.libelle}
            {etat === o.etat && ` (${file.total})`}
          </Link>
        ))}
      </nav>

      <div className="flex flex-wrap gap-3">
        <select
          aria-label="Filtrer par type"
          value={recherche.type ?? ""}
          onChange={(e) =>
            void navigate({
              search: {
                ...recherche,
                type: (e.target.value || undefined) as Recherche["type"],
              },
            })
          }
          className="h-10 rounded-full border bg-white px-4 text-sm font-semibold"
        >
          <option value="">Tous les contenus</option>
          {TYPES.map((t) => (
            <option key={t.code} value={t.code}>
              {t.libelle}
            </option>
          ))}
        </select>
        <select
          aria-label="Filtrer par axe"
          value={recherche.axe ?? ""}
          onChange={(e) =>
            void navigate({ search: { ...recherche, axe: e.target.value || undefined } })
          }
          className="h-10 rounded-full border bg-white px-4 text-sm font-semibold"
        >
          <option value="">Tous les axes</option>
          {axes.map((a) => (
            <option key={a.code} value={a.code}>
              {a.libelle}
            </option>
          ))}
        </select>
        <select
          aria-label="Filtrer par profil"
          value={recherche.profil ?? ""}
          onChange={(e) =>
            void navigate({
              search: {
                ...recherche,
                profil: (e.target.value || undefined) as Recherche["profil"],
              },
            })
          }
          className="h-10 rounded-full border bg-white px-4 text-sm font-semibold"
        >
          <option value="">Élèves et encadrants</option>
          <option value="eleve">Élèves</option>
          <option value="encadreur">Encadrants</option>
        </select>
        {/* Un collaborateur de DRE ne voit que la sienne : le filtre ne sert qu'au niveau national. */}
        {!admin.perimetre_dre && (
          <select
            aria-label="Filtrer par DRE"
            value={recherche.dre ?? ""}
            onChange={(e) =>
              void navigate({ search: { ...recherche, dre: e.target.value || undefined } })
            }
            className="h-10 rounded-full border bg-white px-4 text-sm font-semibold"
          >
            <option value="">Toutes les DRE</option>
            {Object.entries(catalogue.dre).map(([code, nom]) => (
              <option key={code} value={code}>
                {nom}
              </option>
            ))}
          </select>
        )}
        <FiltreClub
          valeur={recherche.club ?? ""}
          onChange={(club) => void navigate({ search: { ...recherche, club: club || undefined } })}
        />
        <label className="flex flex-wrap items-center gap-2 text-sm font-semibold">
          Soumis du
          <input
            type="date"
            aria-label="Soumis à partir du"
            value={recherche.du ?? ""}
            max={recherche.au}
            onChange={(e) =>
              void navigate({ search: { ...recherche, du: e.target.value || undefined } })
            }
            className="h-10 rounded-full border bg-white px-4 text-sm font-semibold"
          />
          au
          <input
            type="date"
            aria-label="Soumis jusqu'au"
            value={recherche.au ?? ""}
            min={recherche.du}
            onChange={(e) =>
              void navigate({ search: { ...recherche, au: e.target.value || undefined } })
            }
            className="h-10 rounded-full border bg-white px-4 text-sm font-semibold"
          />
        </label>
      </div>

      {file.contenus.length === 0 ? (
        <p className="rounded-3xl bg-white p-6 font-medium text-muted-foreground ring-1 ring-border">
          {etat === "en_attente" ? "Aucun contenu à modérer pour l'instant." : "Aucun contenu ici."}
        </p>
      ) : (
        <ul className="grid gap-3">
          {file.contenus.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setOuvert(c.id)}
                className="w-full rounded-3xl bg-white p-5 text-left shadow-sm ring-1 ring-border transition hover:ring-night/30"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <EtatContenu etat={c.etat} enLigne={c.en_ligne} />
                  {c.nouvelle_version && (
                    <span className="rounded-full bg-sky/15 px-2.5 py-0.5 text-xs font-bold text-logo-blue">
                      Nouvelle version
                    </span>
                  )}
                  {BADGES[c.type] && (
                    <span className="rounded-full bg-lilac px-2.5 py-0.5 text-xs font-bold text-ink">
                      {BADGES[c.type]}
                    </span>
                  )}
                  <span className="text-xs font-semibold text-muted-foreground">
                    {libelleAxe(c.axe_code)}
                  </span>
                </div>
                <p className="mt-2 text-lg font-extrabold text-logo-blue">{c.titre}</p>
                {c.parent && (
                  <p className="text-sm font-semibold text-muted-foreground">
                    {c.type === "message_forum" ? "Dans le forum" : "Sur l'article"} «{" "}
                    {c.parent.titre} »
                  </p>
                )}
                {c.club && (
                  <p className="text-sm font-semibold text-muted-foreground">
                    Au nom du {c.club.nom}
                  </p>
                )}
                <p className="text-sm font-semibold text-ink">
                  {c.auteur.nom}{" "}
                  <span className="font-medium text-muted-foreground">
                    · {c.auteur.profil === "eleve" ? "élève" : "encadreur"}
                    {c.auteur.etablissement && ` · ${c.auteur.etablissement}`}
                    {c.auteur.dre_code &&
                      ` · ${catalogue.dre[c.auteur.dre_code] ?? c.auteur.dre_code}`}
                  </span>
                </p>
                <p className="mt-1 text-xs font-semibold text-muted-foreground">
                  {c.soumis_le
                    ? `Soumis le ${dateCourte(c.soumis_le)}`
                    : `Modifié le ${dateCourte(c.modifie_le)}`}
                </p>
              </button>
            </li>
          ))}
        </ul>
      )}

      <Apercu
        id={ouvert}
        onFerme={() => setOuvert(null)}
        libelleAxe={libelleAxe}
        axes={axes}
        decideur={peut(admin, "moderation", "approuver")}
        depublieur={peut(admin, "moderation", "depublier")}
        ficheVisible={peutVoirInscrits(admin)}
      />
    </div>
  );
}

function Apercu({
  id,
  onFerme,
  libelleAxe,
  axes,
  decideur,
  depublieur,
  ficheVisible,
}: {
  id: string | null;
  onFerme: () => void;
  libelleAxe: (code: string | null | undefined) => string;
  axes: AxePublic[];
  decideur: boolean;
  depublieur: boolean;
  ficheVisible: boolean;
}) {
  const router = useRouter();
  const [apercu, setApercu] = useState<ApercuModeration | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [approbation, setApprobation] = useState(false);
  const [decision, setDecision] = useState<Decision | null>(null);
  // Spec 038 : approuver un rapport comme doublon d'un rapport approuvé du même club (aucun point).
  const [doublonDe, setDoublonDe] = useState<{ id: string; reference: string } | null>(null);
  // Spec 074 : sur un contenu retiré, le brouillon de l'équipe, la republication et l'abandon du brouillon.
  const [edition, setEdition] = useState(false);
  const [republication, setRepublication] = useState(false);
  const [abandon, setAbandon] = useState(false);

  useEffect(() => {
    setApercu(null);
    setErreur(null);
    if (!id) return;
    let actif = true;
    chargerApercuModeration(id)
      .then((a) => actif && setApercu(a))
      .catch(
        (e: unknown) =>
          actif && setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE),
      );
    return () => {
      actif = false;
    };
  }, [id]);

  const apres = async (nouveau: ApercuModeration) => {
    setApercu(nouveau);
    await router.invalidate();
  };

  const soumise = apercu?.soumise as Record<string, string> | null | undefined;
  const publiee = apercu?.publiee as Record<string, string> | null | undefined;
  const enAttente = apercu?.etat === "en_attente";
  // Un commentaire (spec 025) : un texte simple, jugé avec l'article qu'il commente.
  const commentaire = apercu?.type === "commentaire" || apercu?.type === "message_forum";
  // Un forum public (spec 058) : son titre, son axe et sa présentation.
  const forum = apercu?.type === "forum";
  // Une proposition de fiche (spec 026) : l'avant est la fiche actuelle du club, l'après la proposition.
  const fiche = apercu?.type === "fiche_club";
  // Un événement de l'agenda (spec 041) : décider exige aussi le droit de l'agenda ; sans lui, lecture seule.
  const evenement = apercu?.type === "evenement";
  // Un partage déclaré (spec 044) : le modérateur ouvre lui-même le lien de la publication.
  const partage = apercu?.type === "partage";
  const peutDecider = decideur && (apercu?.decision_possible ?? true);
  const peutRetirer = depublieur && (apercu?.decision_possible ?? true);
  const rapport = apercu?.rapport ?? null;
  const retire = apercu ? actionsRetire(apercu) : [];
  // En attente : la version soumise. Sinon : ce qui est en ligne (le modérateur qui dépublie lit ce qui est publié).
  const affichee = enAttente ? soumise : (publiee ?? soumise);
  // Spec 075 : un événement déjà commencé s'approuve encore, sans invitation ; il paraît parmi les passés.
  // La ligne « a commencé » ne sert que là où une approbation ou une republication se décide.
  const commence =
    evenement && (enAttente || apercu?.etat === "depublie") && aCommence(affichee?.["debut"]);
  // Les photos de la version affichée, et ce qui change par rapport à la version en ligne (spec 024).
  const photosAffichees = apercu
    ? enAttente || !publiee
      ? apercu.photos_soumises
      : apercu.photos_publiees
    : [];
  const enLigneIds = new Set(apercu?.photos_publiees.map((p) => p.id) ?? []);
  const soumisesIds = new Set(apercu?.photos_soumises.map((p) => p.id) ?? []);
  const comparer = Boolean(apercu?.nouvelle_version && enAttente);
  const ajoutees = comparer ? apercu!.photos_soumises.filter((p) => !enLigneIds.has(p.id)) : [];
  const retirees = comparer ? apercu!.photos_publiees.filter((p) => !soumisesIds.has(p.id)) : [];
  // Les photos de la version en ligne qui ne sont plus dans la version soumise.
  const noteRetirees = retirees.length > 0 && (
    <p className="mt-2 text-sm font-semibold text-muted-foreground">
      {retirees.length} photo{retirees.length > 1 ? "s" : ""} de la version en ligne retirée
      {retirees.length > 1 ? "s" : ""} dans cette version
      {retirees.some((r) => r.legende)
        ? ` : ${retirees
            .map((r) => r.legende)
            .filter(Boolean)
            .join(", ")}`
        : ""}
      .
    </p>
  );
  // Sous chaque photo : couverture (en lecture seule), photo ajoutée, attestation.
  const detailsPhoto = (p: PhotoModeration, avecCouverture: boolean) => (
    <>
      {(avecCouverture && p.couverture) || ajoutees.some((a) => a.id === p.id) ? (
        <p className="mt-2 flex flex-wrap gap-2 text-xs font-bold">
          {avecCouverture && p.couverture && (
            <span className="rounded-full bg-sun/30 px-2 py-0.5">Couverture</span>
          )}
          {ajoutees.some((a) => a.id === p.id) && (
            <span className="rounded-full bg-sky/20 px-2 py-0.5 text-logo-blue">
              {p.par_equipe ? "Ajoutée par l'équipe" : "Ajoutée"}
            </span>
          )}
        </p>
      ) : null}
      {avecCouverture && p.legende && <p className="mt-1 text-sm">{p.legende}</p>}
      <p className="mt-1 text-xs text-muted-foreground">
        Attestée le {dateCourte(p.attestee_le)} : « {p.attestation} »
      </p>
    </>
  );
  const changements =
    soumise && publiee ? CHAMPS.filter((c) => soumise[c.cle] !== publiee[c.cle]) : [];
  const valeur = (cle: string, champs: Record<string, string> | null | undefined) => {
    const v: unknown = champs?.[cle];
    if (cle === "axe_code") return libelleAxe(typeof v === "string" ? v : null);
    if (typeof v === "boolean") return v ? "Oui" : "Non";
    return typeof v === "string" ? v : "";
  };

  return (
    <Dialog open={id !== null} onOpenChange={(o) => !o && onFerme()}>
      <DialogContent className="max-h-[92dvh] w-full max-w-3xl overflow-y-auto sm:rounded-[2rem]">
        <DialogHeader>
          <DialogTitle className="pr-6 text-2xl text-logo-blue">
            {commentaire
              ? apercu?.type === "message_forum"
                ? "Message de forum"
                : "Commentaire"
              : partage
                ? `${affichee?.["nature"] === "partage" ? "Partage" : "Republication"} sur ${nomDuReseau((affichee?.["reseau"] ?? "facebook") as ReseauPartage)}`
                : fiche
                  ? `Fiche du ${apercu?.club?.nom ?? "club"}`
                  : rapport
                    ? affichee?.["titre"] || MODELES[rapport.modele as ModeleRapport].libelle
                    : (affichee?.["titre"] ?? "Aperçu")}
          </DialogTitle>
          <DialogDescription>
            {apercu
              ? `${apercu.auteur.nom} · ${apercu.auteur.profil === "eleve" ? "élève" : "encadreur"}${apercu.auteur.etablissement ? ` · ${apercu.auteur.etablissement}` : ""}`
              : "Chargement du contenu."}
          </DialogDescription>
        </DialogHeader>

        {erreur && (
          <Alert variant="destructive">
            <AlertDescription>{erreur}</AlertDescription>
          </Alert>
        )}
        {!apercu && !erreur && <Loader2 className="mx-auto size-6 animate-spin text-logo-blue" />}

        {apercu && affichee && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <EtatContenu etat={apercu.etat} enLigne={apercu.en_ligne} />
              <span className="font-semibold text-muted-foreground">
                {libelleAxe(affichee["axe_code"])}
              </span>
              {ficheVisible && (
                <Link
                  to="/admin/inscrits/$id"
                  params={{ id: apercu.auteur.id }}
                  className="font-bold text-logo-blue underline-offset-4 hover:underline"
                >
                  Fiche de l'auteur
                </Link>
              )}
              {apercu.parent && (
                <span className="font-semibold">
                  {apercu.type === "message_forum" ? "Dans le forum" : "Sur"}{" "}
                  {apercu.parent.adresse ? (
                    <a
                      href={`/articles/${apercu.parent.adresse}`}
                      target="_blank"
                      rel="noreferrer"
                      className="font-bold text-logo-blue underline-offset-4 hover:underline"
                    >
                      « {apercu.parent.titre} »
                    </a>
                  ) : (
                    `« ${apercu.parent.titre} »`
                  )}
                </span>
              )}
              {apercu.en_ligne && apercu.adresse && (
                <a
                  href={`/articles/${apercu.adresse}`}
                  target="_blank"
                  rel="noreferrer"
                  className="font-bold text-logo-blue underline-offset-4 hover:underline"
                >
                  Voir en ligne
                </a>
              )}
            </div>

            {apercu.brouillon_equipe && (
              <div
                role="status"
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-sun/25 p-4 text-sm ring-1 ring-sun"
              >
                <p>
                  <strong>Brouillon de l'équipe, pas encore en ligne.</strong> Ce que tu lis
                  contient les modifications de l'équipe. Republie le contenu pour les publier, ou
                  renvoie-le à son auteur.
                </p>
                {retire.includes("abandonner") && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="rounded-full font-bold"
                    onClick={() => setAbandon(true)}
                  >
                    <Undo2 className="size-4" /> Abandonner les modifications
                  </Button>
                )}
              </div>
            )}

            {changements.length > 0 && (
              <section className="space-y-3 rounded-2xl bg-sky/10 p-4 ring-1 ring-sky/30">
                <h3 className="font-extrabold text-logo-blue">
                  Ce qui change par rapport à la version en ligne
                </h3>
                {changements.map((c) => (
                  <div key={c.cle} className="grid gap-2 text-sm sm:grid-cols-2">
                    <div>
                      <p className="text-xs font-extrabold uppercase text-muted-foreground">
                        {c.libelle} · avant
                      </p>
                      <p className="mt-1 max-h-48 overflow-y-auto whitespace-pre-line rounded-xl bg-white p-3">
                        {valeur(c.cle, publiee)}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs font-extrabold uppercase text-muted-foreground">
                        {c.libelle} · après
                      </p>
                      <p className="mt-1 max-h-48 overflow-y-auto whitespace-pre-line rounded-xl bg-white p-3 ring-2 ring-sky/40">
                        {valeur(c.cle, soumise)}
                      </p>
                    </div>
                  </div>
                ))}
              </section>
            )}

            {rapport ? (
              <>
                <BlocRapport
                  rapport={rapport}
                  club={apercu.club?.nom ?? null}
                  decideur={peutDecider && enAttente}
                  onDoublon={(v) => {
                    setDoublonDe(v);
                    setApprobation(true);
                  }}
                />
                <ChampsRapport
                  modele={rapport.modele as ModeleRapport}
                  donnees={affichee as unknown as Record<string, unknown>}
                  documents={rapport.documents}
                  urlDocument={(piece) => urlDocumentModeration(apercu.id, piece)}
                />
              </>
            ) : fiche ? (
              <FicheAvantApres
                avant={apercu.fiche_actuelle}
                apres={affichee as unknown as { description: string | null; axes: string[] }}
                libelleAxe={libelleAxe}
              />
            ) : evenement ? (
              <ApercuEvenement
                champs={affichee as unknown as Record<string, unknown>}
                libelleAxe={libelleAxe}
                commence={commence}
              />
            ) : partage ? (
              <ApercuPartage champs={affichee} />
            ) : forum ? (
              <p className="whitespace-pre-line break-words rounded-2xl bg-carnet p-5 text-ink">
                {affichee["presentation"]}
              </p>
            ) : commentaire ? (
              <p className="whitespace-pre-line break-words rounded-2xl bg-carnet p-5 text-ink">
                {affichee["texte"]}
              </p>
            ) : (
              <article className="rounded-2xl bg-carnet p-5">
                <p className="text-lg font-semibold text-ink/80">{affichee["chapo"]}</p>
                <TexteArticle texte={affichee["texte"] ?? ""} className="mt-4" />
              </article>
            )}

            {apercu.photos_modifiables ? (
              <section className="space-y-2">
                <p className="text-sm text-muted-foreground">
                  {enAttente
                    ? "Tu peux ajouter, remplacer ou retirer des photos : elles seront publiées avec l'article s'il est approuvé."
                    : apercu.etat === "depublie"
                      ? "Tu peux ajouter, remplacer ou retirer des photos : elles restent dans le brouillon de l'équipe, hors ligne, jusqu'à la republication."
                      : "Tu peux ajouter, remplacer ou retirer des photos : chaque changement est publié aussitôt, et l'auteur est prévenu."}
                </p>
                <GaleriePhotos
                  sujet={apercu}
                  vue={(a) => ({
                    id: a.id,
                    version: a.version,
                    photos:
                      a.etat === "en_attente" || !a.publiee ? a.photos_soumises : a.photos_publiees,
                  })}
                  modifiable
                  onSujet={(a) => void apres(a)}
                  operations={{
                    envoyer: equipeAjouterPhoto,
                    remplacer: equipeRemplacerPhoto,
                    modifier: equipeModifierPhoto,
                    retirer: equipeRetirerPhoto,
                    url: urlPhotoModeration,
                  }}
                  details={(p) => detailsPhoto(p, false)}
                  className="space-y-4 rounded-2xl bg-white p-4 ring-1 ring-border"
                />
                {noteRetirees}
              </section>
            ) : (
              photosAffichees.length > 0 && (
                <section>
                  <h3 className="font-extrabold text-logo-blue">
                    Photos ({photosAffichees.length})
                  </h3>
                  <ul className="mt-2 grid gap-3 sm:grid-cols-2">
                    {photosAffichees.map((p) => (
                      <li key={p.id} className="rounded-2xl bg-white p-3 ring-1 ring-border">
                        {p.effacee ? (
                          <p className="flex aspect-[4/3] items-center justify-center rounded-xl bg-mist text-sm text-muted-foreground">
                            Photo effacée
                          </p>
                        ) : (
                          <a
                            href={urlPhotoModeration(apercu.id, p.id, "grande")}
                            target="_blank"
                            rel="noreferrer"
                          >
                            <img
                              src={urlPhotoModeration(apercu.id, p.id, "grande")}
                              alt={p.legende ?? "Photo soumise"}
                              width={p.largeur}
                              height={p.hauteur}
                              loading="lazy"
                              className="w-full rounded-xl object-contain"
                            />
                          </a>
                        )}
                        {detailsPhoto(p, true)}
                      </li>
                    ))}
                  </ul>
                  {noteRetirees}
                </section>
              )
            )}

            {apercu.decisions.length > 0 && (
              <section>
                <h3 className="font-extrabold text-logo-blue">Historique</h3>
                <ul className="mt-2 space-y-1 text-sm">
                  {apercu.decisions.map((d, i) => (
                    <li key={i}>
                      <strong>
                        {d.decision === "approuver" && !d.decide_par
                          ? "Publié d'office"
                          : d.republication
                            ? "Republié"
                            : LIBELLES_DECISIONS[d.decision]}
                      </strong>{" "}
                      le {dateCourte(d.decide_le)}
                      {d.decide_par && ` par ${d.decide_par}`}
                      {d.motif && <span className="text-muted-foreground"> : {d.motif}</span>}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <div className="flex flex-wrap gap-2 border-t pt-4">
              {peutDecider && enAttente && (
                <>
                  <Button
                    className="rounded-full font-bold"
                    onClick={() => {
                      setDoublonDe(null);
                      setApprobation(true);
                    }}
                  >
                    <Check className="size-4" /> Approuver
                  </Button>
                  {apercu.correction_possible && (
                    <Button
                      variant="outline"
                      className="rounded-full font-bold"
                      onClick={() => setDecision("corriger")}
                    >
                      <PenLine className="size-4" /> Demander une correction
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    className="rounded-full font-bold"
                    onClick={() => setDecision("refuser")}
                  >
                    <X className="size-4" /> Refuser
                  </Button>
                </>
              )}
              {peutRetirer && apercu.en_ligne && apercu.depublication_possible && (
                <Button
                  variant="outline"
                  className="rounded-full font-bold text-logo-red"
                  onClick={() => setDecision("depublier")}
                >
                  <EyeOff className="size-4" /> Retirer du site
                </Button>
              )}
              {retire.includes("republier") && (
                <Button className="rounded-full font-bold" onClick={() => setRepublication(true)}>
                  <Eye className="size-4" /> Republier
                </Button>
              )}
              {retire.includes("modifier") && (
                <Button
                  variant="outline"
                  className="rounded-full font-bold"
                  onClick={() => setEdition(true)}
                >
                  <PenLine className="size-4" /> Modifier
                </Button>
              )}
              {retire.includes("renvoyer") && (
                <Button
                  variant="outline"
                  className="rounded-full font-bold"
                  onClick={() => setDecision("renvoyer")}
                >
                  <Undo2 className="size-4" /> Renvoyer pour correction
                </Button>
              )}
            </div>
          </div>
        )}

        <DialogueFormulaire
          ouvert={approbation}
          onOuvert={setApprobation}
          titre={
            doublonDe
              ? `Approuver comme doublon de ${doublonDe.reference} ?`
              : rapport
                ? "Approuver ce rapport ?"
                : "Approuver et publier ?"
          }
          description={
            doublonDe
              ? "Le rapport est archivé et lié à l'original, sans aucun point. Rien n'est publié."
              : rapport
                ? `Le rapport reste privé : rien n'est publié. ${pointsPrevus(rapport)}`
                : apercu?.nouvelle_version
                  ? commence
                    ? "L'événement a déjà commencé : cette nouvelle version remplace la version en ligne sans que les invités soient prévenus. Aucun point n'est crédité de nouveau."
                    : "Cette nouvelle version remplace la version en ligne. Aucun point n'est crédité de nouveau."
                  : commence
                    ? "L'événement a déjà commencé : il paraît dans l'agenda (parmi les événements passés une fois terminé), sans invitation aux membres du club. Un encadrant auteur reçoit ses points."
                    : apercu?.type === "evenement"
                      ? "L'événement paraît dans l'agenda public et les membres du club sont invités. Un encadrant auteur reçoit ses points."
                      : apercu?.type === "fiche_club"
                        ? "La fiche publique du club prend aussitôt cette description et ces axes."
                        : apercu?.type === "actualite"
                          ? "L'actualité est publiée au nom du club, sur sa fiche et dans les articles. Elle ne rapporte pas de points."
                          : apercu?.type === "partage"
                            ? affichee?.["nature"] === "partage"
                              ? "Le partage est validé : l'autrice ou l'auteur de l'article reçoit les points de ce réseau, au barème en vigueur. Rien n'est publié."
                              : "La republication est validée : son auteur reçoit les points de la republication, au barème en vigueur. Rien n'est publié."
                            : apercu?.type === "forum"
                              ? "Le forum s'ouvre au public et les membres du club sont prévenus. Son encadrant reçoit +30 points, pour deux forums par mois au plus."
                              : apercu?.type === "message_forum"
                                ? "Le message paraît dans le forum. Il ne rapporte pas de points."
                                : apercu?.type === "commentaire"
                                  ? "Le commentaire apparaît sous l'article. Son auteur reçoit +5 points, dans la limite de 5 commentaires rémunérés par jour."
                                  : "L'article est publié sur le site et l'auteur reçoit ses points."
          }
          bouton="Approuver"
          onEnvoie={async () => {
            if (!apercu) return;
            await apres(
              await deciderModeration(
                apercu.id,
                "approuver",
                apercu.version,
                undefined,
                doublonDe?.id,
              ),
            );
          }}
        />
        <DialogueMotif
          ouvert={decision !== null}
          onOuvert={(o) => !o && setDecision(null)}
          titre={decision ? DECISIONS[decision].titre : ""}
          description={decision ? DECISIONS[decision].aide : ""}
          bouton={decision ? DECISIONS[decision].bouton : ""}
          danger={decision !== "corriger" && decision !== "renvoyer"}
          onConfirme={async (motif) => {
            if (!apercu || !decision) return;
            await apres(await deciderModeration(apercu.id, decision, apercu.version, motif));
          }}
        />
        <DialogueFormulaire
          ouvert={republication}
          onOuvert={setRepublication}
          titre="Remettre ce contenu en ligne ?"
          description={
            apercu?.brouillon_equipe
              ? "Le contenu revient en ligne avec les modifications de l'équipe, à la même adresse. Son auteur est prévenu ; aucun point n'est crédité de nouveau."
              : "Le contenu revient en ligne tel qu'il a été retiré, à la même adresse. Son auteur est prévenu ; aucun point n'est crédité de nouveau."
          }
          bouton="Republier"
          onEnvoie={async () => {
            if (!apercu) return;
            await apres(await deciderModeration(apercu.id, "republier", apercu.version));
          }}
        />
        <DialogueFormulaire
          ouvert={abandon}
          onOuvert={setAbandon}
          titre="Abandonner les modifications de l'équipe ?"
          description="Le brouillon de l'équipe est effacé : le contenu redevient la version retirée. Rien ne change en ligne."
          bouton="Abandonner"
          danger
          onEnvoie={async () => {
            if (!apercu) return;
            await apres(await abandonnerBrouillonEquipe(apercu.id, apercu.version));
          }}
        />
        {edition && apercu && affichee && (
          <BrouillonEquipe
            ouvert={edition}
            onOuvert={setEdition}
            axes={axes}
            libelleAxe={libelleAxe}
            champs={affichee as unknown as ChampsArticle}
            onEnregistre={async (champs) => {
              await apres(await modifierBrouillonEquipe(apercu.id, champs, apercu.version));
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function pointsPrevus(rapport: RapportModeration) {
  const parts = [
    rapport.points_auteur !== null ? `+${rapport.points_auteur} pour l'encadrant auteur` : null,
    rapport.points_club !== null ? `+${rapport.points_club} pour le club` : null,
  ].filter(Boolean);
  return parts.length > 0 ? `Points crédités : ${parts.join(", ")}.` : "Aucun point n'est crédité.";
}

// Ce qui est propre à un rapport (spec 038) : référence, période, alerte de doublon et points prévus.
function BlocRapport({
  rapport,
  club,
  decideur,
  onDoublon,
}: {
  rapport: RapportModeration;
  club: string | null;
  decideur: boolean;
  onDoublon: (original: { id: string; reference: string }) => void;
}) {
  return (
    <section className="space-y-3 rounded-2xl bg-mist-soft p-4 text-sm">
      <p className="font-semibold">
        <strong>{rapport.reference ?? "Sans référence"}</strong>
        {club && ` · ${club}`}
        {rapport.periode && ` · ${rapport.periode}`}
        {rapport.type_activite && ` · ${rapport.type_activite}`}
      </p>
      <p className="text-muted-foreground">{pointsPrevus(rapport)}</p>
      {rapport.doublon_de && (
        <p className="font-semibold">
          Approuvé comme doublon de {rapport.doublon_de.reference} (« {rapport.doublon_de.titre} »).
        </p>
      )}
      {rapport.doublons_probables.length > 0 && (
        <div role="status" className="rounded-xl bg-sun/30 p-3 ring-1 ring-sun">
          <p className="font-bold">Doublon probable : même club, même date et même type.</p>
          <ul className="mt-2 space-y-2">
            {rapport.doublons_probables.map((v) => (
              <li key={v.id} className="flex flex-wrap items-center gap-2">
                <span>
                  {v.reference} · « {v.titre} » · {LIBELLES_ETATS[v.etat] ?? v.etat}
                </span>
                {decideur && v.etat === "publie" && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="rounded-full font-bold"
                    onClick={() => onDoublon({ id: v.id, reference: v.reference })}
                  >
                    Approuver comme doublon de {v.reference}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

const LIBELLES_ETATS: Partial<Record<string, string>> = {
  en_attente: "en attente",
  publie: "approuvé",
  a_corriger: "à corriger",
};

const LIBELLES_DECISIONS: Record<ApercuModeration["decisions"][number]["decision"], string> = {
  approuver: "Approuvé",
  corriger: "Correction demandée",
  refuser: "Refusé",
  depublier: "Retiré du site",
};

// L'avant / après d'une proposition de fiche (spec 026) : description et axes.
function FicheAvantApres({
  avant,
  apres,
  libelleAxe,
}: {
  avant: { description: string | null; axes: string[] } | null | undefined;
  apres: { description: string | null; axes: string[] };
  libelleAxe: (code: string | null | undefined) => string;
}) {
  const colonne = (
    titre: string,
    fiche: { description: string | null; axes: string[] } | null | undefined,
    accent: boolean,
  ) => (
    <div>
      <p className="text-xs font-extrabold uppercase text-muted-foreground">{titre}</p>
      <div
        className={`mt-1 space-y-2 rounded-xl bg-white p-3 text-sm ${accent ? "ring-2 ring-sky/40" : ""}`}
      >
        <p className="whitespace-pre-line">{fiche?.description ?? "(sans description)"}</p>
        <p className="text-muted-foreground">
          Axes : {fiche && fiche.axes.length > 0 ? fiche.axes.map(libelleAxe).join(", ") : "aucun"}
        </p>
      </div>
    </div>
  );
  return (
    <section className="grid gap-3 rounded-2xl bg-sky/10 p-4 ring-1 ring-sky/30 sm:grid-cols-2">
      {colonne("Fiche actuelle", avant, false)}
      {colonne("Proposition", apres, true)}
    </section>
  );
}

// L'aperçu d'un événement de l'agenda (spec 041) : la date à l'heure de Lomé, le lieu ou le lien, le programme.
function ApercuEvenement({
  champs,
  libelleAxe,
  commence,
}: {
  champs: Record<string, unknown>;
  libelleAxe: (code: string | null | undefined) => string;
  commence: boolean;
}) {
  const texte = (cle: string) => (typeof champs[cle] === "string" ? (champs[cle] as string) : null);
  const debut = texte("debut");
  const fin = texte("fin");
  return (
    <article className="space-y-3 rounded-2xl bg-carnet p-5">
      <p className="text-sm font-extrabold uppercase text-logo-blue">
        {TYPES_EVENEMENT[texte("type") ?? ""] ?? texte("type")} · {libelleAxe(texte("axe_code"))}
      </p>
      {debut && fin && (
        <p className="font-bold">{plageEvenement(depuisLome(debut), depuisLome(fin))}</p>
      )}
      {commence && debut && (
        <p className="font-semibold text-amber-800">
          Cet événement a commencé le {momentEvenement(depuisLome(debut))}.
        </p>
      )}
      <p className="font-semibold">
        {champs["en_ligne"] === true ? `En ligne : ${texte("lien") ?? ""}` : texte("lieu")}
        {typeof champs["places"] === "number" ? ` · ${champs["places"]} places` : ""}
        {texte("public_vise") ? ` · ${texte("public_vise")}` : ""}
      </p>
      {texte("objectif") && <p className="font-medium">Objectif : {texte("objectif")}</p>}
      <p className="whitespace-pre-line font-medium text-ink/80">{texte("description")}</p>
    </article>
  );
}

// Le nom du club, ou une partie : la recherche part quand la saisie s'arrête, pour ne pas recharger à chaque lettre.
function FiltreClub({ valeur, onChange }: { valeur: string; onChange: (club: string) => void }) {
  const [saisie, setSaisie] = useState(valeur);
  useEffect(() => setSaisie(valeur), [valeur]);
  useEffect(() => {
    if (saisie.trim() === valeur) return;
    const minuterie = setTimeout(() => onChange(saisie.trim()), 400);
    return () => clearTimeout(minuterie);
  }, [saisie, valeur, onChange]);
  return (
    <input
      type="search"
      aria-label="Filtrer par club"
      placeholder="Nom du club"
      maxLength={100}
      value={saisie}
      onChange={(e) => setSaisie(e.target.value)}
      className="h-10 w-48 rounded-full border bg-white px-4 text-sm font-semibold"
    />
  );
}
