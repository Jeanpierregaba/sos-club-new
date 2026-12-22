import { createFileRoute, Link, redirect, useNavigate, useRouter } from "@tanstack/react-router";
import { AlertTriangle, Check, Loader2, X } from "lucide-react";
import { useState } from "react";

import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { Pages } from "@/components/admin/filtres/Pages";
import { RechercheTexte } from "@/components/admin/filtres/RechercheTexte";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import {
  chargerDemandes,
  deciderDemande,
  type DemandeLigne,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import {
  ETAT_DE_LA_DEMANDE,
  ETATS_DEMANDE,
  filesVisibles,
  lireRecherche,
  origine,
  PROFILS,
  type RechercheDemandes,
  TYPES_DEMANDE,
} from "@/lib/demandes";

export const Route = createFileRoute("/_connecte/admin/demandes")({
  validateSearch: lireRecherche,
  // L'API vérifie de toute façon les droits de chaque file et de chaque demande.
  beforeLoad: ({ context, search }) => {
    const files = filesVisibles(context.admin);
    if (!files.length) throw redirect({ to: "/admin" });
    return { file: files.find((f) => f.code === search.file)?.code ?? files[0]!.code };
  },
  loaderDeps: ({ search }) => search,
  loader: ({ context, deps }) =>
    chargerDemandes({
      file: context.file,
      etat: deps.etat ?? "en_cours",
      recherche: deps.q,
      page: deps.page,
    }),
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: Demandes,
});

type Decision = { demande: DemandeLigne; valider: boolean };

function Demandes() {
  const liste = Route.useLoaderData();
  const { admin, catalogue, file } = Route.useRouteContext();
  const recherche = Route.useSearch();
  const navigate = useNavigate({ from: "/admin/demandes" });
  const filtrer = (changement: Partial<RechercheDemandes>) =>
    void navigate({ search: (avant) => ({ ...avant, ...changement, page: undefined }) });
  const [decision, setDecision] = useState<Decision | null>(null);
  const etat = recherche.etat ?? "en_cours";

  return (
    <div className="space-y-6">
      <EnTeteAdmin sur="Comptes et clubs" bleu="Demandes" vert="à valider">
        Une suppression de compte, un retrait d'un club ou un changement d'établissement n'a d'effet
        qu'après ta validation. D'ici là, le compte et le club restent comme avant. Un refus exige
        un motif, envoyé à la personne.
      </EnTeteAdmin>

      <nav aria-label="Files" className="flex flex-wrap gap-2">
        {filesVisibles(admin).map((f) => (
          <Link
            key={f.code}
            to="/admin/demandes"
            search={{ file: f.code }}
            aria-current={file === f.code ? "page" : undefined}
            className={`rounded-full px-4 py-2 text-sm font-bold ring-1 transition ${
              file === f.code
                ? "bg-night text-white ring-night"
                : "bg-white ring-border hover:ring-night/30"
            }`}
          >
            {f.libelle}
          </Link>
        ))}
      </nav>

      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="min-w-0 flex-1">
          <RechercheTexte
            valeur={recherche.q ?? ""}
            libelle="Rechercher une demande"
            placeholder="Nom de la personne ou du club"
            onChange={(q) => filtrer({ q })}
          />
        </div>
        <select
          aria-label="État des demandes"
          value={etat}
          onChange={(e) =>
            filtrer({
              etat:
                e.target.value === "en_cours"
                  ? undefined
                  : (e.target.value as RechercheDemandes["etat"]),
            })
          }
          className="h-11 rounded-full border bg-white px-4 text-sm font-semibold"
        >
          {Object.entries(ETATS_DEMANDE).map(([code, libelle]) => (
            <option key={code} value={code}>
              {libelle}
            </option>
          ))}
        </select>
      </div>

      <p className="text-sm font-bold text-muted-foreground" aria-live="polite">
        {liste.total === 0
          ? "Aucune demande"
          : liste.total === 1
            ? "1 demande"
            : `${liste.total} demandes`}
      </p>

      {liste.elements.length === 0 ? (
        <p className="rounded-3xl border border-dashed p-8 text-center font-semibold text-muted-foreground">
          {etat === "en_cours" && !recherche.q
            ? "Rien à décider pour le moment."
            : "Aucune demande ne correspond."}
        </p>
      ) : (
        <ul className="divide-y overflow-hidden rounded-3xl bg-white ring-1 ring-border">
          {liste.elements.map((d) => (
            <LigneDemande
              key={d.id}
              demande={d}
              dres={catalogue.dre}
              peutDecider={liste.peut_decider}
              onDecision={(valider) => setDecision({ demande: d, valider })}
            />
          ))}
        </ul>
      )}

      <Pages
        page={recherche.page ?? 1}
        total={liste.total}
        parPage={liste.par_page}
        onPage={(page) =>
          void navigate({ search: (avant) => ({ ...avant, page: page > 1 ? page : undefined }) })
        }
      />

      {decision && (
        <DialogueDecision
          decision={decision}
          superAdmin={liste.super_admin}
          onFerme={() => setDecision(null)}
        />
      )}
    </div>
  );
}

function LigneDemande({
  demande: d,
  dres,
  peutDecider,
  onDecision,
}: {
  demande: DemandeLigne;
  dres: Record<string, string>;
  peutDecider: boolean;
  onDecision: (valider: boolean) => void;
}) {
  const nom = [d.prenom, d.nom].filter(Boolean).join(" ") || "Compte effacé";
  return (
    <li className="flex flex-col gap-3 p-4 md:flex-row md:items-start">
      <div className="min-w-0 flex-1 space-y-1">
        <p className="flex flex-wrap items-baseline gap-x-2 font-extrabold text-ink">
          {nom}
          <span className="text-xs font-bold text-muted-foreground">
            {[d.role && d.role in PROFILS && PROFILS[d.role as keyof typeof PROFILS], d.club_nom]
              .filter(Boolean)
              .join(" · ")}
          </span>
        </p>
        <p className="text-sm font-semibold text-ink">
          {TYPES_DEMANDE[d.type] ?? d.type}
          {d.etablissement_demande && ` vers ${d.etablissement_demande}`}
        </p>
        <p className="text-xs font-medium text-muted-foreground">
          {[
            origine(d),
            `le ${dateCourte(d.cree_le)}`,
            d.dre_code && `DRE ${dres[d.dre_code] ?? d.dre_code}`,
          ]
            .filter(Boolean)
            .join(" · ")}
          {d.en_retard && (
            <span className="ml-2 inline-flex items-center gap-1 font-bold text-logo-red">
              <AlertTriangle aria-hidden className="size-3.5" /> plus de 7 jours
            </span>
          )}
        </p>
        {d.motif && <p className="text-sm font-medium text-ink">« {d.motif} »</p>}
        {d.etat !== "en_cours" && (
          <p className="text-xs font-semibold text-muted-foreground">
            {ETAT_DE_LA_DEMANDE[d.etat]}
            {d.decide_le && ` le ${dateCourte(d.decide_le)}`}
            {d.motif_decision && ` : ${d.motif_decision}`}
          </p>
        )}
      </div>
      {d.etat === "en_cours" && peutDecider && (
        <div className="flex shrink-0 gap-2">
          <Button
            size="sm"
            variant="destructive"
            className="rounded-full"
            onClick={() => onDecision(true)}
          >
            <Check aria-hidden className="size-4" /> Valider
          </Button>
          <Button
            size="sm"
            variant="outline"
            className="rounded-full"
            onClick={() => onDecision(false)}
          >
            <X aria-hidden className="size-4" /> Refuser
          </Button>
        </div>
      )}
    </li>
  );
}

// Qui lit le motif d'un refus : la personne pour sa propre demande, l'encadrant pour son retrait, sinon le journal.
const effetDuRefus = (d: DemandeLigne) => {
  if (d.type === "suppression")
    return d.par === "soi"
      ? "Rien ne change : la personne garde son compte et lit ton motif."
      : "Rien ne change : le compte reste ouvert, et ton motif va au journal.";
  if (d.type === "changement_etablissement")
    return "Rien ne change : l'élève reste dans son établissement et son club, et lit ton motif.";
  return d.par === "encadreur"
    ? "Rien ne change : l'élève reste membre, et l'encadrant qui a demandé lit ton motif."
    : "Rien ne change : l'élève reste membre, et ton motif va au journal.";
};

const EFFETS: Record<string, string> = {
  suppression:
    "Le compte est déconnecté et s'efface dans 30 jours. La personne peut encore retirer sa demande d'ici là.",
  retrait_affiliation: "La personne quitte le club tout de suite.",
  changement_etablissement:
    "L'élève quitte son club et passe au nouvel établissement ; son affiliation au club de cet établissement attend la confirmation de son encadrant.",
};

function DialogueDecision({
  decision: { demande, valider },
  superAdmin,
  onFerme,
}: {
  decision: Decision;
  superAdmin: boolean;
  onFerme: () => void;
}) {
  const router = useRouter();
  const [motif, setMotif] = useState("");
  // Spec 079 : cochée d'avance ; le super-administrateur la décoche pour garder la place.
  const [sortir, setSortir] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const nom = [demande.prenom, demande.nom].filter(Boolean).join(" ");

  const confirmer = async () => {
    if (!valider && motif.trim().length < 3) {
      setErreur("Indique un motif d'au moins 3 caractères : il est envoyé à la personne.");
      return;
    }
    setErreur(null);
    setEnCours(true);
    try {
      await deciderDemande(demande.id, {
        valider,
        version: demande.version,
        motif: motif.trim() || null,
        sortir_du_classement: valider && superAdmin && demande.utilisateur_id !== null && sortir,
      });
      await router.invalidate();
      onFerme();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  };

  return (
    <Dialog open onOpenChange={(o) => !o && !enCours && onFerme()}>
      <DialogContent className="rounded-3xl">
        <DialogHeader>
          <DialogTitle className="text-2xl text-logo-blue">
            {valider ? "Valider la demande ?" : "Refuser la demande ?"}
          </DialogTitle>
          <DialogDescription>
            <strong>{nom}</strong> — {TYPES_DEMANDE[demande.type]}.{" "}
            {valider ? EFFETS[demande.type] : effetDuRefus(demande)}
          </DialogDescription>
        </DialogHeader>
        {erreur && (
          <Alert variant="destructive">
            <AlertDescription>{erreur}</AlertDescription>
          </Alert>
        )}
        <label className="grid gap-1.5 text-sm font-bold">
          {valider ? "Motif (facultatif, inscrit au journal)" : "Motif (envoyé à la personne)"}
          <Textarea
            value={motif}
            onChange={(e) => setMotif(e.target.value)}
            maxLength={500}
            rows={3}
            className="font-medium"
          />
        </label>
        {valider && superAdmin && demande.utilisateur_id && (
          <label className="flex items-start gap-2 text-sm font-semibold">
            <Checkbox
              checked={sortir}
              onCheckedChange={(c) => setSortir(c === true)}
              className="mt-0.5"
            />
            Sortir aussi du classement. Sinon, la personne garde sa place jusqu'à ta décision dans «
            Classement ».
          </label>
        )}
        <DialogFooter className="gap-2">
          <Button variant="outline" className="rounded-full" disabled={enCours} onClick={onFerme}>
            Annuler
          </Button>
          <Button
            onClick={confirmer}
            disabled={enCours}
            className={`rounded-full font-bold ${valider ? "bg-logo-red hover:bg-logo-red/90" : ""}`}
          >
            {enCours && <Loader2 className="size-4 animate-spin" />}
            {valider ? "Valider" : "Refuser"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
