import { createFileRoute, Link, redirect, useNavigate, useRouter } from "@tanstack/react-router";
import { AlertTriangle, Check, Eye, EyeOff, LogOut, RotateCcw, X } from "lucide-react";
import { useState } from "react";

import { FiltresClassement, FiltresSuivi } from "@/components/admin/classement/FiltresClassement";
import { DialogueCorrection } from "@/components/admin/DialogueCorrection";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { Pages } from "@/components/admin/filtres/Pages";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  agirSurLeClassement,
  type BilanLot,
  chargerClassementAValider,
  chargerClassementGestion,
  chargerDecisionsClassement,
  chargerResumeClassement,
  type ClassementGestion,
  type DecisionClassement,
  type DemandeClassement,
  deciderClassement,
  type DecisionsClassement,
  type DemandesClassement,
  ErreurApi,
  type GesteClassement,
  type LigneGestion,
} from "@/lib/api/client";
import { chargerAnnuaireUneFois } from "@/lib/annuaire";
import {
  ACTIONS_DECISIONS,
  CATEGORIES,
  CAUSES,
  ETATS_LIGNE,
  lireRecherche,
  nomComplet,
  ONGLETS_CLASSEMENT,
  parametresApi,
  PERIODES,
  type RechercheClassement,
} from "@/lib/classement-gestion";
import { dateCourte, dateHeure } from "@/lib/dates";
import { auteurSansNom } from "@/lib/journal";

type Vue =
  | { onglet: "classement"; liste: ClassementGestion }
  | { onglet: "a_valider"; liste: DemandesClassement }
  | { onglet: "decisions"; liste: DecisionsClassement };

export const Route = createFileRoute("/_connecte/admin/classement")({
  validateSearch: lireRecherche,
  // L'API refuse de toute façon chaque route à qui n'est pas super-administrateur.
  beforeLoad: ({ context }) => {
    if (!context.admin.super_admin) throw redirect({ to: "/admin" });
  },
  loaderDeps: ({ search }) => search,
  loader: async ({ deps }) => {
    const parametres = parametresApi(deps);
    const vue: Promise<Vue> =
      deps.onglet === "a_valider"
        ? chargerClassementAValider(parametres).then((liste) => ({ onglet: "a_valider", liste }))
        : deps.onglet === "decisions"
          ? chargerDecisionsClassement(parametres).then((liste) => ({ onglet: "decisions", liste }))
          : chargerClassementGestion(parametres).then((liste) => ({ onglet: "classement", liste }));
    const [contenu, resume, annuaire] = await Promise.all([
      vue,
      chargerResumeClassement(),
      chargerAnnuaireUneFois(),
    ]);
    return { vue: contenu, resume, annuaire };
  },
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: Classement,
});

function Classement() {
  const { vue, resume, annuaire } = Route.useLoaderData();
  const recherche = Route.useSearch();
  const navigate = useNavigate({ from: "/admin/classement" });
  const filtrer = (changement: Partial<RechercheClassement>) =>
    void navigate({ search: (avant) => ({ ...avant, ...changement, page: undefined }) });
  const allerA = (page: number) =>
    void navigate({ search: (avant) => ({ ...avant, page: page > 1 ? page : undefined }) });

  return (
    <div className="space-y-6">
      <EnTeteAdmin sur="Points" bleu="Gestion du" vert="classement">
        Une personne ou un club garde sa place tant que tu n'as pas validé sa sortie. Chaque geste
        demande un motif, inscrit au journal. Les points eux-mêmes se corrigent au registre.
      </EnTeteAdmin>

      {resume.verification_en_retard && (
        <Alert variant="destructive">
          <AlertTriangle aria-hidden className="size-4" />
          <AlertDescription>
            {resume.derniere_verification
              ? `La vérification régulière du classement n'a pas tourné depuis le ${dateHeure(resume.derniere_verification)}.`
              : "La vérification régulière du classement n'a encore jamais tourné."}{" "}
            Les sorties à valider peuvent manquer : préviens l'équipe technique.
          </AlertDescription>
        </Alert>
      )}
      {resume.en_retard > 0 && (
        <Alert>
          <AlertTriangle aria-hidden className="size-4" />
          <AlertDescription>
            {resume.en_retard === 1
              ? "1 demande attend depuis plus de 7 jours."
              : `${resume.en_retard} demandes attendent depuis plus de 7 jours.`}
          </AlertDescription>
        </Alert>
      )}

      <nav aria-label="Vues" className="flex flex-wrap gap-2">
        {ONGLETS_CLASSEMENT.map((o) => {
          const actif = (recherche.onglet ?? "classement") === o.code;
          return (
            <Link
              key={o.code}
              to="/admin/classement"
              search={o.code === "classement" ? {} : { onglet: o.code }}
              aria-current={actif ? "page" : undefined}
              className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-bold ring-1 transition ${
                actif
                  ? "bg-night text-white ring-night"
                  : "bg-white ring-border hover:ring-night/30"
              }`}
            >
              {o.libelle}
              {o.code === "a_valider" && resume.a_valider > 0 && (
                <span className="rounded-full bg-logo-red px-2 py-0.5 text-xs font-extrabold text-white">
                  {resume.a_valider}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {vue.onglet === "classement" && (
        <VueClassement
          liste={vue.liste}
          recherche={recherche}
          annuaire={annuaire}
          filtrer={filtrer}
        />
      )}
      {vue.onglet === "a_valider" && (
        <VueAValider liste={vue.liste} recherche={recherche} filtrer={filtrer} />
      )}
      {vue.onglet === "decisions" && (
        <VueDecisions liste={vue.liste} recherche={recherche} filtrer={filtrer} />
      )}

      <Pages
        page={recherche.page ?? 1}
        total={vue.liste.total}
        parPage={vue.liste.par_page}
        onPage={allerA}
      />
    </div>
  );
}

// L'onglet « Classement » ------------------------------------------------------------------------------------------

const GESTES: Record<
  GesteClassement,
  { bouton: string; titre: string; aide: string; danger?: boolean }
> = {
  masquer: {
    bouton: "Masquer",
    titre: "Masquer des classements publics ?",
    aide: "La personne disparaît des classements publics. Elle garde ses points et son rang, que l'équipe et elle-même voient toujours.",
  },
  reafficher: {
    bouton: "Réafficher",
    titre: "Réafficher dans les classements publics ?",
    aide: "La personne reparaît dans les classements publics, à son rang.",
  },
  sortir: {
    bouton: "Sortir",
    titre: "Sortir du classement ?",
    aide: "La ligne quitte le classement tout de suite et n'y revient que si tu la remets. Les points restent au registre.",
    danger: true,
  },
  remettre: {
    bouton: "Remettre",
    titre: "Remettre au classement ?",
    aide: "La ligne reprend sa place selon ses points. Si une cause de sortie existe encore, elle est maintenue par ta décision.",
  },
};

type Geste = { geste: GesteClassement; ligne: LigneGestion };
type Tranche = { valider: boolean; ligne: LigneGestion };

function VueClassement({
  liste,
  recherche,
  annuaire,
  filtrer,
}: {
  liste: ClassementGestion;
  recherche: RechercheClassement;
  annuaire: Awaited<ReturnType<typeof chargerAnnuaireUneFois>>;
  filtrer: (changement: Partial<RechercheClassement>) => void;
}) {
  const router = useRouter();
  const [geste, setGeste] = useState<Geste | null>(null);
  const [tranche, setTranche] = useState<Tranche | null>(null);
  const [aCorriger, setACorriger] = useState<{ id: string; libelle: string } | null>(null);
  const categorie = recherche.categorie ?? "eleves";
  const periode = recherche.periode ?? "semestre";

  return (
    <section className="space-y-4" aria-label="Classement">
      <div className="flex flex-wrap items-center gap-2">
        {Object.entries(CATEGORIES).map(([code, libelle]) => (
          <button
            key={code}
            type="button"
            aria-pressed={categorie === code}
            onClick={() =>
              filtrer({
                categorie:
                  code === "eleves" ? undefined : (code as RechercheClassement["categorie"]),
              })
            }
            className={`rounded-full px-4 py-2 text-sm font-bold ring-1 ${
              categorie === code ? "bg-logo-blue text-white ring-logo-blue" : "bg-white ring-border"
            }`}
          >
            {libelle}
          </button>
        ))}
        <select
          aria-label="Période"
          value={periode}
          onChange={(e) =>
            filtrer({ periode: e.target.value === "semestre" ? undefined : "historique" })
          }
          className="h-10 w-full min-w-0 truncate rounded-full border bg-white px-4 text-sm font-semibold sm:ml-auto sm:w-auto sm:max-w-md"
        >
          {Object.entries(PERIODES).map(([code, libelle]) => (
            <option key={code} value={code}>
              {libelle}
              {code === "semestre" && liste.semestre ? ` (${liste.semestre})` : ""}
            </option>
          ))}
        </select>
      </div>

      <FiltresClassement
        recherche={recherche}
        annuaire={annuaire}
        noms={liste.noms ?? {}}
        total={liste.total}
        onChange={filtrer}
      />

      {periode === "semestre" && !liste.semestre ? (
        <Vide>Aucun semestre en cours : choisis « Depuis le début ».</Vide>
      ) : liste.lignes.length === 0 ? (
        <Vide>Aucune ligne ne correspond à ces filtres.</Vide>
      ) : (
        <ul className="divide-y overflow-hidden rounded-3xl bg-white ring-1 ring-border">
          {liste.lignes.map((ligne) => (
            <LigneClassement
              key={ligne.utilisateur_id ?? ligne.club_cible_id}
              ligne={ligne}
              onGeste={(g) => setGeste({ geste: g, ligne })}
              onTranche={(valider) => setTranche({ valider, ligne })}
              onClub={(club) => filtrer({ club })}
              onCorriger={() =>
                ligne.utilisateur_id &&
                setACorriger({ id: ligne.utilisateur_id, libelle: nomComplet(ligne) })
              }
            />
          ))}
        </ul>
      )}

      <DialogueCorrection
        ouvert={aCorriger !== null}
        onOuvert={(ouvert) => !ouvert && setACorriger(null)}
        onFait={() => router.invalidate()}
        beneficiaire={aCorriger}
      />
      {geste && (
        <DialogueMotif
          ouvert
          onOuvert={(o) => !o && setGeste(null)}
          titre={GESTES[geste.geste].titre}
          description={
            <>
              <strong>{nomComplet(geste.ligne)}</strong> — {GESTES[geste.geste].aide}
            </>
          }
          bouton={GESTES[geste.geste].bouton}
          danger={GESTES[geste.geste].danger ?? false}
          onConfirme={async (motif) => {
            await agirSurLeClassement({
              geste: geste.geste,
              motif,
              ...(geste.ligne.club_cible_id
                ? { club_id: geste.ligne.club_cible_id }
                : { utilisateur_id: geste.ligne.utilisateur_id }),
            });
            await router.invalidate();
          }}
        />
      )}
      {tranche?.ligne.sortie_id && tranche.ligne.sortie_version && (
        <DialogueMotif
          ouvert
          onOuvert={(o) => !o && setTranche(null)}
          titre={tranche.valider ? "Valider la sortie ?" : "Garder sa place ?"}
          description={
            <>
              <strong>{nomComplet(tranche.ligne)}</strong> —{" "}
              {tranche.valider
                ? "la ligne quitte le classement tout de suite."
                : "la ligne reste classée malgré cette cause, jusqu'à une autre cause ou ta décision."}
            </>
          }
          bouton={tranche.valider ? "Valider la sortie" : "Garder sa place"}
          danger={tranche.valider}
          onConfirme={async (motif) => {
            const bilan = await deciderClassement({
              demandes: [{ id: tranche.ligne.sortie_id!, version: tranche.ligne.sortie_version! }],
              valider: tranche.valider,
              motif,
            });
            await router.invalidate();
            if (bilan.erreurs[0]) throw new ErreurApi(409, bilan.erreurs[0].message);
          }}
        />
      )}
    </section>
  );
}

const COULEURS_ETAT: Record<LigneGestion["etat"], string> = {
  classe: "bg-primary/10 text-primary",
  a_valider: "bg-sun/30 text-night",
  maintenu: "bg-logo-blue/10 text-logo-blue",
  masque: "bg-muted text-muted-foreground",
  sorti: "bg-logo-red/10 text-logo-red",
};

// La fiche, le registre et la correction des points d'une ligne. Un compte effacé n'a plus ni fiche ni correction.
function LiensLigne({
  ligne,
  onCorriger,
  onClub,
}: {
  ligne: LigneGestion;
  onCorriger: () => void;
  onClub: (club: string) => void;
}) {
  const lien = "font-bold text-logo-blue hover:underline";
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
      {ligne.club_id && ligne.utilisateur_id && (
        <button type="button" onClick={() => onClub(ligne.club_id!)} className={lien}>
          Filtrer sur son club
        </button>
      )}
      {ligne.utilisateur_id && !ligne.efface && (
        <>
          <button type="button" onClick={onCorriger} className={lien}>
            Corriger les points
          </button>
          <Link to="/admin/inscrits/$id" params={{ id: ligne.utilisateur_id }} className={lien}>
            Ouvrir la fiche
          </Link>
        </>
      )}
      {ligne.club_cible_id && (
        <Link to="/admin/clubs" search={ligne.nom ? { q: ligne.nom } : {}} className={lien}>
          Ouvrir le club
        </Link>
      )}
      <Link
        to="/admin/points/registre"
        search={
          ligne.club_cible_id
            ? { club_id: ligne.club_cible_id }
            : { utilisateur_id: ligne.utilisateur_id ?? undefined }
        }
        className={lien}
      >
        Voir le registre
      </Link>
    </p>
  );
}

function LigneClassement({
  ligne,
  onGeste,
  onTranche,
  onClub,
  onCorriger,
}: {
  ligne: LigneGestion;
  onGeste: (geste: GesteClassement) => void;
  onTranche: (valider: boolean) => void;
  onClub: (club: string) => void;
  onCorriger: () => void;
}) {
  const personne = ligne.utilisateur_id !== null;
  return (
    <li className="flex flex-col gap-3 p-4 lg:flex-row lg:items-center">
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <span className="w-12 shrink-0 text-right text-lg font-extrabold text-ink">
          {ligne.rang ?? "—"}
        </span>
        <div className="min-w-0 space-y-1">
          <p className="font-extrabold text-ink">
            {nomComplet(ligne) || ligne.nom}
            {ligne.efface && (
              <span className="ml-2 text-xs text-muted-foreground">compte effacé</span>
            )}
          </p>
          <p className="text-xs font-semibold text-muted-foreground">
            {[
              ligne.identifiant,
              personne && ligne.club,
              ligne.etablissement,
              ligne.iesg,
              `DRE ${ligne.dre}`,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
          <div className="flex flex-wrap items-center gap-2 text-xs font-bold">
            <span className={`rounded-full px-2.5 py-0.5 ${COULEURS_ETAT[ligne.etat]}`}>
              {ETATS_LIGNE[ligne.etat]}
            </span>
            {ligne.masque && ligne.etat !== "sorti" && (
              <span className="rounded-full bg-muted px-2.5 py-0.5 text-muted-foreground">
                Masqué du public
              </span>
            )}
            {ligne.cause && <span className="text-muted-foreground">{CAUSES[ligne.cause]}</span>}
          </div>
          {ligne.motif_place && ligne.decide_le && (
            <p className="text-xs font-medium text-muted-foreground">
              Décision du {dateCourte(ligne.decide_le)} : {ligne.motif_place}
            </p>
          )}
          <LiensLigne ligne={ligne} onCorriger={onCorriger} onClub={onClub} />
        </div>
      </div>
      <p className="shrink-0 text-right font-extrabold text-ink lg:w-24">
        {ligne.points.toLocaleString("fr-FR")} pts
      </p>
      <div className="flex shrink-0 flex-wrap gap-2 lg:justify-end">
        {ligne.etat === "a_valider" && (
          <>
            <Button
              size="sm"
              variant="destructive"
              className="rounded-full"
              onClick={() => onTranche(true)}
            >
              <Check aria-hidden className="size-4" /> Valider la sortie
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="rounded-full"
              onClick={() => onTranche(false)}
            >
              <X aria-hidden className="size-4" /> Garder sa place
            </Button>
          </>
        )}
        {personne && (
          <Button
            size="sm"
            variant="outline"
            className="rounded-full"
            onClick={() => onGeste(ligne.masque ? "reafficher" : "masquer")}
          >
            {ligne.masque ? (
              <Eye aria-hidden className="size-4" />
            ) : (
              <EyeOff aria-hidden className="size-4" />
            )}
            {ligne.masque ? "Réafficher" : "Masquer"}
          </Button>
        )}
        {ligne.etat === "sorti" ? (
          <Button
            size="sm"
            variant="outline"
            className="rounded-full"
            onClick={() => onGeste("remettre")}
          >
            <RotateCcw aria-hidden className="size-4" /> Remettre
          </Button>
        ) : (
          ligne.etat !== "a_valider" && (
            <Button
              size="sm"
              variant="outline"
              className="rounded-full"
              onClick={() => onGeste("sortir")}
            >
              <LogOut aria-hidden className="size-4" /> Sortir
            </Button>
          )
        )}
      </div>
    </li>
  );
}

function Vide({ children }: { children: React.ReactNode }) {
  return (
    <p className="rounded-3xl border border-dashed p-8 text-center font-semibold text-muted-foreground">
      {children}
    </p>
  );
}

// L'onglet « À valider » -------------------------------------------------------------------------------------------

const avantApres = (d: DemandeClassement) => {
  const { rang_avant, points_avant, rang_apres, points_apres } = d.effet;
  const cote = (rang: number | null | undefined, points: number | null | undefined) =>
    `${rang ? `${rang}e` : "hors classement"} · ${(points ?? 0).toLocaleString("fr-FR")} pts`;
  const apres =
    d.type === "sortie_classement" ? "hors du classement" : cote(rang_apres, points_apres);
  return `${cote(rang_avant, points_avant)} → ${apres}`;
};

function VueAValider({
  liste,
  recherche,
  filtrer,
}: {
  liste: DemandesClassement;
  recherche: RechercheClassement;
  filtrer: (changement: Partial<RechercheClassement>) => void;
}) {
  const router = useRouter();
  const [coches, setCoches] = useState<Set<string>>(new Set());
  const [decision, setDecision] = useState<boolean | null>(null);
  const [bilan, setBilan] = useState<BilanLot | null>(null);
  const choisies = liste.elements.filter((d) => coches.has(d.id));
  const toutes = liste.elements.length > 0 && choisies.length === liste.elements.length;
  const basculer = (id: string) =>
    setCoches((avant) => {
      const suite = new Set(avant);
      if (!suite.delete(id)) suite.add(id);
      return suite;
    });

  return (
    <section className="space-y-4" aria-label="À valider">
      <FiltresSuivi recherche={recherche} total={liste.total} onChange={filtrer} />

      {bilan && (
        <Alert variant={bilan.erreurs.length ? "destructive" : "default"}>
          <AlertDescription>
            {bilan.traitees === 1 ? "1 demande traitée." : `${bilan.traitees} demandes traitées.`}
            {bilan.erreurs.length > 0 &&
              ` ${bilan.erreurs.length} non traitée(s) : ${[...new Set(bilan.erreurs.map((e) => e.message))].join(" ")}`}
          </AlertDescription>
        </Alert>
      )}

      {liste.elements.length === 0 ? (
        <Vide>Rien à valider : toutes les places sont tranchées.</Vide>
      ) : (
        <>
          <div className="sticky top-0 z-10 flex flex-wrap items-center gap-3 rounded-2xl bg-white/95 p-3 ring-1 ring-border backdrop-blur">
            <label className="flex items-center gap-2 text-sm font-bold">
              <Checkbox
                checked={toutes}
                onCheckedChange={() =>
                  setCoches(toutes ? new Set() : new Set(liste.elements.map((d) => d.id)))
                }
              />
              Tout cocher sur la page
            </label>
            <span className="text-sm font-semibold text-muted-foreground">
              {choisies.length} choisie{choisies.length > 1 ? "s" : ""}
            </span>
            <div className="ml-auto flex gap-2">
              <Button
                size="sm"
                variant="destructive"
                className="rounded-full"
                disabled={!choisies.length}
                onClick={() => setDecision(true)}
              >
                <Check aria-hidden className="size-4" /> Valider
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="rounded-full"
                disabled={!choisies.length}
                onClick={() => setDecision(false)}
              >
                <X aria-hidden className="size-4" /> Refuser
              </Button>
            </div>
          </div>
          <ul className="divide-y overflow-hidden rounded-3xl bg-white ring-1 ring-border">
            {liste.elements.map((d) => (
              <li key={d.id} className="flex gap-3 p-4">
                <Checkbox
                  checked={coches.has(d.id)}
                  onCheckedChange={() => basculer(d.id)}
                  aria-label={`Choisir la demande de ${nomComplet(d) || d.club_nom}`}
                  className="mt-1"
                />
                <div className="min-w-0 flex-1 space-y-1">
                  <p className="font-extrabold text-ink">
                    {d.club_id ? `Club ${d.club_nom}` : nomComplet(d)}
                    <span className="ml-2 text-xs font-bold text-muted-foreground">
                      {d.type === "sortie_classement"
                        ? "Sortie"
                        : `Baisse de ${d.montant ?? 0} pts`}
                    </span>
                  </p>
                  <p className="text-sm font-semibold text-ink">{avantApres(d)}</p>
                  <p className="text-xs font-medium text-muted-foreground">
                    {[
                      d.cause && CAUSES[d.cause],
                      d.mouvement_motif,
                      d.motif,
                      `depuis le ${dateCourte(d.cree_le)}`,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                    {d.en_retard && (
                      <span className="ml-2 font-bold text-logo-red">plus de 7 jours</span>
                    )}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {decision !== null && (
        <DialogueMotif
          ouvert
          onOuvert={(o) => !o && setDecision(null)}
          titre={
            decision
              ? `Valider ${choisies.length} demande${choisies.length > 1 ? "s" : ""} ?`
              : `Refuser ${choisies.length} demande${choisies.length > 1 ? "s" : ""} ?`
          }
          description={
            decision
              ? "Les sorties validées quittent le classement ; les baisses validées sont retirées des points du classement."
              : "Les personnes et les clubs gardent leur place et leurs points, maintenus par ta décision."
          }
          bouton={decision ? "Valider" : "Refuser"}
          danger={decision}
          onConfirme={async (motif) => {
            const resultat = await deciderClassement({
              demandes: choisies.map((d) => ({ id: d.id, version: d.version })),
              valider: decision,
              motif,
            });
            setBilan(resultat);
            setCoches(new Set());
            await router.invalidate();
          }}
        />
      )}
    </section>
  );
}

// L'onglet « Décisions » -------------------------------------------------------------------------------------------

const concerne = (d: DecisionClassement) =>
  nomComplet({
    prenom: d.concerne_prenom,
    nom: d.concerne_nom,
    pseudonyme: d.concerne_pseudonyme,
  }) || (d.club_nom ? `Club ${d.club_nom}` : "—");

function VueDecisions({
  liste,
  recherche,
  filtrer,
}: {
  liste: DecisionsClassement;
  recherche: RechercheClassement;
  filtrer: (changement: Partial<RechercheClassement>) => void;
}) {
  return (
    <section className="space-y-4" aria-label="Décisions">
      <FiltresSuivi recherche={recherche} total={liste.total} onChange={filtrer} />
      {liste.elements.length === 0 ? (
        <Vide>Aucune décision ne correspond à ces filtres.</Vide>
      ) : (
        <ul className="divide-y overflow-hidden rounded-3xl bg-white ring-1 ring-border">
          {liste.elements.map((d) => {
            const motif = typeof d.details["motif"] === "string" ? d.details["motif"] : null;
            return (
              <li key={d.id} className="space-y-1 p-4">
                <p className="flex flex-wrap items-baseline gap-x-2 font-extrabold text-ink">
                  {concerne(d)}
                  <span className="text-xs font-bold text-muted-foreground">
                    {ACTIONS_DECISIONS[d.action as keyof typeof ACTIONS_DECISIONS] ?? d.action}
                  </span>
                </p>
                <p className="text-xs font-medium text-muted-foreground">
                  {[
                    dateHeure(d.quand),
                    d.auteur_libelle ?? auteurSansNom(d.action),
                    d.club_nom && d.concerne_id && `Club ${d.club_nom}`,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                {motif && <p className="text-sm font-medium text-ink">{motif}</p>}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
