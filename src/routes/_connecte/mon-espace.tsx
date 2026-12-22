import { createFileRoute, Link, redirect, useRouter } from "@tanstack/react-router";
import { Brain, ClipboardList, KeyRound, LogOut, PartyPopper, Pencil } from "lucide-react";
import { useState } from "react";

import { Champ, CHAMP_ADMIN, DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { ChoixEtablissement, type EtablissementChoisi } from "@/components/ChoixEtablissement";
import { BlocClub } from "@/components/clubs/BlocClub";
import {
  CartesPoints,
  DernieresLignes,
  DialogueMotDePasse,
  EnTeteEspace,
  EtablissementAffiche,
  Info,
  MotDePasseChange,
} from "@/components/espace/commun";
import { BandeauFiche } from "@/components/espace/BandeauFiche";
import { BandeauMotDePasse } from "@/components/espace/BandeauMotDePasse";
import { CarteMembre } from "@/components/espace/CarteMembre";
import { ClassementDuClub, RangsPersonnels } from "@/components/espace/MesClassements";
import { MesPartages } from "@/components/partages/MesPartages";
import { PointsClub, TableauAnnuel } from "@/components/espace/TableauAnnuel";
import { EspaceEncadreur } from "@/components/espace/EspaceEncadreur";
import { MesDonnees } from "@/components/espace/MesDonnees";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { MonAxe } from "@/components/MonAxe";
import { Button } from "@/components/ui/button";
import { useDeconnexion } from "@/hooks/use-deconnexion";
import {
  chargerEspaceEleve,
  chargerMaGamification,
  chargerPointsDuClub,
  chargerEspaceEncadreur,
  chargerMesRapports,
  chargerEspaceVisiteur,
  chargerMonClubSante,
  chargerMonClub,
  chargerMaCarte,
  chargerMonClassement,
  ErreurApi,
  modifierProfilEleve,
  type Classe,
  type ClassementPersonnel,
  type MaCarte,
  type EspaceEleve,
  type EspaceVisiteur,
  type MonClub,
  type PointsDuClub,
  type TableauGamification,
} from "@/lib/api/client";
import { CLASSES, libelleClasse } from "@/lib/classes";
import { libelleRegion } from "@/lib/visiteurs";

const LIBELLES_ROLE = {
  eleve: "Élève",
  encadreur: "Encadrant",
  admin: "Admin",
  visiteur: "Visiteur",
  invite: "Joueur sans compte",
} as const;

export const Route = createFileRoute("/_connecte/mon-espace")({
  validateSearch: (search: Record<string, unknown>): { bienvenue?: boolean } =>
    search["bienvenue"] === true || search["bienvenue"] === "true" ? { bienvenue: true } : {},
  // Rien en cache : les données d'un compte ne doivent pas s'afficher, même un instant, au compte suivant.
  gcTime: 0,
  // Un collaborateur a son propre espace (spec 015).
  beforeLoad: ({ context }) => {
    if (context.moi.role === "admin") throw redirect({ to: "/admin" });
  },
  loader: async ({ context }) => {
    try {
      if (context.moi.role === "eleve") {
        const [espace, club, gamification, pointsClub, classement, carte] = await Promise.all([
          chargerEspaceEleve(),
          chargerMonClub(),
          // Spec 034 : le tableau annuel (carte de membre comprise) et le total du club ; sans eux, l'espace reste
          // lisible.
          chargerMaGamification().catch(() => null),
          chargerPointsDuClub().catch(() => null),
          // Spec 036 : les rangs personnels ; sans eux, l'espace reste lisible.
          chargerMonClassement().catch(() => null),
          // Spec 040 : le numéro et le statut de la carte, sur la carte de membre.
          chargerMaCarte().catch(() => null),
        ]);
        return {
          eleve: espace,
          club,
          gamification,
          pointsClub,
          classement,
          carte,
          encadreur: null,
        };
      }
      if (context.moi.role === "encadreur") {
        const encadreur = await chargerEspaceEncadreur();
        // Spec 033 : un encadreur vérifié est rattaché au club de son établissement, qu'il suit dans « Mon Club
        // Santé ».
        const [monClubSante, pointsClub, classement, rapports] =
          encadreur.etat === "actif"
            ? await Promise.all([
                chargerMonClubSante().catch(() => null),
                chargerPointsDuClub().catch(() => null),
                chargerMonClassement().catch(() => null),
                // Spec 038 : les rapports à finir ou à corriger, pour le bloc « À faire ».
                chargerMesRapports()
                  .then((r) => r.rapports.filter((x) => x.mien))
                  .catch(() => null),
              ])
            : [null, null, null, null];
        return {
          eleve: null,
          club: null,
          encadreur,
          monClubSante,
          pointsClub,
          classement,
          rapports,
        };
      }
      if (context.moi.role === "visiteur") {
        return {
          eleve: null,
          club: null,
          encadreur: null,
          visiteur: await chargerEspaceVisiteur(),
        };
      }
    } catch (e) {
      // Un compte créé avant les specs 017 et 018 n'a pas de profil : il garde l'espace simple.
      if (e instanceof ErreurApi && (e.statut === 403 || e.statut === 404))
        return {
          eleve: null,
          club: null,
          encadreur: null,
          message: e.message,
        };
      throw e;
    }
    return { eleve: null, club: null, encadreur: null };
  },
  head: () => ({
    meta: [
      { title: "Mon espace — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: MonEspace,
});

function MonEspace() {
  const donnees = Route.useLoaderData();
  const { moi } = Route.useRouteContext();
  if (donnees.eleve)
    return (
      <EspaceDeLEleve
        espace={donnees.eleve}
        club={donnees.club}
        gamification={"gamification" in donnees ? donnees.gamification : null}
        pointsClub={"pointsClub" in donnees ? donnees.pointsClub : null}
        classement={"classement" in donnees ? donnees.classement : null}
        carte={"carte" in donnees ? donnees.carte : null}
      />
    );
  if (donnees.encadreur)
    return (
      <EspaceEncadreur
        espace={donnees.encadreur}
        prenom={moi.prenom}
        monClubSante={"monClubSante" in donnees ? donnees.monClubSante : null}
        pointsClub={"pointsClub" in donnees ? donnees.pointsClub : null}
        classement={"classement" in donnees ? donnees.classement : null}
        rapports={"rapports" in donnees ? donnees.rapports : null}
      />
    );
  if ("visiteur" in donnees && donnees.visiteur)
    return <EspaceDuVisiteur espace={donnees.visiteur} />;
  return <EspaceSimple message={"message" in donnees ? donnees.message : undefined} />;
}

// L'espace minimal d'un visiteur (spec 030) : son profil et les quiz, sans points ni certification.
function EspaceDuVisiteur({ espace }: { espace: EspaceVisiteur }) {
  const { bienvenue } = Route.useSearch();
  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <EnTeteEspace nom={espace.prenom} commentaires>
          {null}
        </EnTeteEspace>
        {bienvenue && (
          <div className="mt-6 flex items-start gap-3 rounded-3xl bg-primary/10 p-5 ring-1 ring-primary/30">
            <PartyPopper aria-hidden className="mt-0.5 size-6 shrink-0 text-primary" />
            <p className="font-semibold text-ink">
              Ton adresse est confirmée : bienvenue sur la plateforme des Clubs Santé !
            </p>
          </div>
        )}
        <section className="mt-6 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border">
          <h2 className="text-2xl">
            <span className="text-logo-blue">Teste tes</span>{" "}
            <span className="text-primary">connaissances</span>
          </h2>
          <p className="mt-2 font-medium text-muted-foreground">
            Joue aux quiz santé, à ton rythme. Les points, les classements et la certification Génie
            Imhotep sont réservés aux élèves et aux encadrants des Clubs Santé.
          </p>
          <Button asChild className="btn-fx mt-5 rounded-full font-bold">
            <Link to="/quiz">
              <Brain className="size-4" /> Jouer aux quiz
            </Link>
          </Button>
        </section>
        <section className="mt-6 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border">
          <h2 className="text-2xl">
            <span className="text-logo-blue">Mon</span> <span className="text-primary">profil</span>
          </h2>
          <dl className="mt-4 grid gap-3 text-sm">
            <Info terme="Nom" valeur={`${espace.prenom} ${espace.nom}`} />
            <Info terme="Email" valeur={espace.email} />
            <Info terme="Téléphone" valeur={espace.telephone ?? "Aucun"} />
            <Info terme="Ville" valeur={espace.ville} />
            <Info terme="Région" valeur={libelleRegion(espace.region)} />
            {espace.statut && <Info terme="Statut" valeur={espace.statut} />}
          </dl>
        </section>
        <MesDonnees />
      </div>
    </main>
  );
}

function EspaceSimple({ message }: { message?: string | undefined }) {
  const { moi } = Route.useRouteContext();
  const { seDeconnecter, erreur, enCours } = useDeconnexion();

  return (
    <main className="flex min-h-screen items-center justify-center bg-mist-soft px-4 py-10">
      <section className="w-full max-w-lg rounded-3xl bg-card p-6 text-center shadow-card sm:p-8">
        <h1 className="text-3xl text-logo-blue">
          Salut <span className="text-primary">{moi.prenom} !</span>
        </h1>
        <p className="mt-2 text-muted-foreground">
          Rôle : <strong className="text-foreground">{LIBELLES_ROLE[moi.role]}</strong>
        </p>
        <p className="mt-1 text-sm text-muted-foreground">
          {message ?? "Ton espace s'enrichira bientôt."}
        </p>

        {erreur && (
          <Alert variant="destructive" className="mt-6 text-left">
            <AlertDescription>{erreur}</AlertDescription>
          </Alert>
        )}

        <div className="mt-6 flex flex-col items-center gap-4">
          <Button
            variant="outline"
            onClick={seDeconnecter}
            disabled={enCours}
            className="h-12 rounded-full px-6 font-bold"
          >
            <LogOut className="h-5 w-5" />
            Me déconnecter
          </Button>
          <Link
            to="/"
            className="text-sm font-bold text-logo-blue underline-offset-4 hover:underline"
          >
            Retour à l'accueil
          </Link>
        </div>
      </section>
    </main>
  );
}

function EspaceDeLEleve({
  espace,
  club,
  gamification,
  pointsClub,
  classement,
  carte,
}: {
  espace: EspaceEleve;
  club: MonClub;
  gamification: TableauGamification | null;
  pointsClub: PointsDuClub | null;
  classement: ClassementPersonnel | null;
  carte: MaCarte | null;
}) {
  const { bienvenue } = Route.useSearch();
  const router = useRouter();
  const [profil, setProfil] = useState(false);
  const [motDePasse, setMotDePasse] = useState(false);
  const [motDePasseChange, setMotDePasseChange] = useState(false);
  const { moi } = Route.useRouteContext();
  const { points } = espace;

  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-5xl">
        <EnTeteEspace
          nom={espace.pseudonyme}
          articles
          monClub={club.club?.president === true || club.affiliation?.etat === "active"}
          rapports={club.club?.president === true}
          agendaClub={club.club?.president === true}
          forumsClub={club.affiliation?.etat === "active" || club.club?.president === true}
          evenements={club.affiliation?.etat === "active" || club.club?.president === true}
          carte
        >
          {motDePasseChange && <MotDePasseChange />}
        </EnTeteEspace>
        {moi.mot_de_passe_provisoire && !motDePasseChange && (
          <BandeauMotDePasse onChanger={() => setMotDePasse(true)} />
        )}
        {bienvenue && (
          <div className="mt-6 flex items-start gap-3 rounded-3xl bg-primary/10 p-5 ring-1 ring-primary/30">
            <PartyPopper aria-hidden className="mt-0.5 size-6 shrink-0 text-primary" />
            <p className="font-semibold text-ink">
              Bienvenue dans les Clubs Santé !{" "}
              {points.total > 0 && (
                <>
                  Tes <strong>{points.total} points de bienvenue</strong> sont crédités.{" "}
                </>
              )}
              Réussis des quiz et publie des articles pour gagner des points.
            </p>
          </div>
        )}
        {bienvenue && (
          // L'élève est connecté d'office après l'inscription : sans ce rappel, il découvre à sa première
          // déconnexion qu'il ne sait plus quoi taper, et confond souvent identifiant et pseudonyme.
          <div className="mt-4 flex items-start gap-3 rounded-3xl bg-logo-blue/10 p-5 ring-1 ring-logo-blue/30">
            <KeyRound aria-hidden className="mt-0.5 size-6 shrink-0 text-logo-blue" />
            <p className="text-ink">
              Pour te reconnecter, tape ton identifiant de connexion{" "}
              <strong className="font-mono">{moi.identifiant}</strong>, pas ton pseudonyme, puis ton
              mot de passe. Note-les tous les deux dans ton cahier.
            </p>
          </div>
        )}

        <BandeauFiche espace={espace} />

        <CartesPoints points={points} />
        {classement && <RangsPersonnels classement={classement} />}
        <MesPartages />

        {gamification && (
          <CarteMembre
            pseudonyme={espace.pseudonyme}
            club={club.affiliation?.etat === "active" ? (club.club?.nom ?? null) : null}
            jeux={gamification.jeux}
            carte={carte}
          />
        )}
        {gamification && <TableauAnnuel tableau={gamification} />}
        {pointsClub && <PointsClub points={pointsClub} />}
        {club.affiliation?.etat === "active" && <ClassementDuClub />}

        <BlocClub
          club={club.club}
          affiliation={club.affiliation ?? null}
          onRafraichir={async () => {
            await router.invalidate();
          }}
        />

        <MonAxe />

        <div className="mt-6 grid gap-6 lg:grid-cols-[1.3fr_1fr]">
          <DernieresLignes points={points} />

          <section className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border">
            <h2 className="text-2xl">
              <span className="text-logo-blue">Mon</span>{" "}
              <span className="text-primary">profil</span>
            </h2>
            <dl className="mt-4 grid gap-3 text-sm">
              <Info
                terme="Identifiant de connexion"
                valeur={<span className="font-mono">{moi.identifiant}</span>}
              />
              <Info terme="Pseudonyme" valeur={espace.pseudonyme} />
              <Info terme="Classe" valeur={libelleClasse(espace.classe)} />
              <Info
                terme="Établissement"
                valeur={
                  <>
                    <EtablissementAffiche etablissement={espace.etablissement} />
                    {espace.etablissement_demande && <ChangementEnAttente espace={espace} />}
                  </>
                }
              />
              {/* Le club dont l'élève est membre (spec 020), président compris : membre de droit. */}
              <Info
                terme="Club"
                valeur={
                  espace.adhesion?.etat === "active"
                    ? espace.adhesion.club_nom
                    : "Aucun pour l'instant"
                }
              />
              <Info terme="Email" valeur={espace.email ?? "Aucun"} />
            </dl>
            <div className="mt-6 flex flex-wrap gap-2">
              <Button onClick={() => setProfil(true)} className="rounded-full font-bold">
                <Pencil className="size-4" /> Modifier
              </Button>
              <Button
                variant="outline"
                onClick={() => setMotDePasse(true)}
                className="rounded-full font-bold"
              >
                <KeyRound className="size-4" /> Mot de passe
              </Button>
              <Button asChild variant="outline" className="rounded-full font-bold">
                <Link to="/ma-fiche">
                  <ClipboardList className="size-4" /> Ma fiche d'adhésion
                </Link>
              </Button>
            </div>
            <p className="mt-4 text-xs font-medium text-muted-foreground">
              Ton identifiant sert à te connecter : garde-le pour toi. Ton pseudonyme, lui, est
              public. Pour changer de pseudonyme, demande-le à l'équipe nationale.
            </p>
          </section>
        </div>
        <MesDonnees />
      </div>

      <DialogueProfil espace={espace} ouvert={profil} onOuvert={setProfil} />
      <DialogueMotDePasse
        ouvert={motDePasse}
        onOuvert={setMotDePasse}
        onFait={() => setMotDePasseChange(true)}
      />
    </main>
  );
}

// Spec 079 : un membre confirmé garde son établissement jusqu'à la validation de l'équipe ; il retire sa demande
// en revenant à son établissement.
function ChangementEnAttente({ espace }: { espace: EspaceEleve }) {
  const router = useRouter();
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const retirer = async () => {
    setErreur(null);
    setEnvoi(true);
    try {
      await modifierProfilEleve({
        version: espace.version,
        etablissement_id: espace.etablissement.id,
      });
      await router.invalidate();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Le retrait n'a pas abouti : réessaie.");
    } finally {
      setEnvoi(false);
    }
  };
  return (
    <span className="mt-2 block rounded-2xl bg-sun/20 px-3 py-2">
      <span className="block font-bold text-ink">
        Changement demandé vers {espace.etablissement_demande?.nom}
      </span>
      <span className="block font-medium text-muted-foreground">
        L'équipe nationale doit le valider : d'ici là, tu restes membre de ton club actuel.
      </span>
      <Button
        size="sm"
        variant="outline"
        disabled={envoi}
        onClick={() => void retirer()}
        className="mt-2 rounded-full font-bold"
      >
        Retirer ma demande
      </Button>
      {erreur && (
        <span role="alert" className="mt-1 block font-medium text-destructive">
          {erreur}
        </span>
      )}
    </span>
  );
}

function DialogueProfil({
  espace,
  ouvert,
  onOuvert,
}: {
  espace: EspaceEleve;
  ouvert: boolean;
  onOuvert: (ouvert: boolean) => void;
}) {
  const router = useRouter();
  const actuel: EtablissementChoisi = {
    id: espace.etablissement.id,
    nom: espace.etablissement.nom,
    detail: `${espace.etablissement.iesg} · ${espace.etablissement.dre}`,
  };
  const [classe, setClasse] = useState<Classe>(espace.classe);
  const [etablissement, setEtablissement] = useState<EtablissementChoisi | null>(actuel);
  const [email, setEmail] = useState(espace.email ?? "");

  return (
    <DialogueFormulaire
      ouvert={ouvert}
      onOuvert={(o) => {
        if (o) {
          setClasse(espace.classe);
          setEtablissement(actuel);
          setEmail(espace.email ?? "");
        }
        onOuvert(o);
      }}
      titre="Modifier mon profil"
      description={
        espace.adhesion?.etat === "active"
          ? "Ton pseudonyme ne change pas ici : demande-le à l'équipe nationale. Un nouvel établissement attend la validation de l'équipe : tu restes membre de ton club jusque-là."
          : "Ton pseudonyme ne change pas ici : demande-le à l'équipe nationale."
      }
      bouton="Enregistrer"
      onEnvoie={async () => {
        if (!etablissement) throw new ErreurApi(422, "Choisis ton établissement dans la liste.");
        await modifierProfilEleve({
          version: espace.version,
          classe,
          etablissement_id: etablissement.id,
          email: email.trim(),
        });
        await router.invalidate();
      }}
    >
      <Champ libelle="Classe">
        <select
          value={classe}
          onChange={(e) => setClasse(e.target.value as Classe)}
          className={CHAMP_ADMIN}
        >
          {CLASSES.map((c) => (
            <option key={c.valeur} value={c.valeur}>
              {c.libelle}
            </option>
          ))}
        </select>
      </Champ>
      <div className="grid gap-1.5 text-sm font-bold">
        Établissement
        <ChoixEtablissement valeur={etablissement} onChoix={setEtablissement} />
      </div>
      <Champ libelle="Email (facultatif)">
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          maxLength={254}
          autoComplete="email"
          className={CHAMP_ADMIN}
        />
      </Champ>
    </DialogueFormulaire>
  );
}
