import { createFileRoute, Link, redirect, useRouter } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { BadgeStatut } from "@/components/admin/BadgeStatut";
import { OngletCompte, type Agir } from "@/components/admin/collaborateurs/OngletCompte";
import { OngletRole } from "@/components/admin/collaborateurs/OngletRole";
import { OngletSecurite } from "@/components/admin/collaborateurs/OngletSecurite";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { dateCourte, dateHeure, libelleRole } from "@/lib/admin";
import { chargerCollaborateur, ErreurApi, MESSAGE_INDISPONIBLE } from "@/lib/api/client";

const ONGLETS = { compte: "Compte", role: "Rôle et permissions", securite: "Sécurité" } as const;
type Onglet = keyof typeof ONGLETS;

export const Route = createFileRoute("/_connecte/admin/collaborateurs/$id")({
  beforeLoad: ({ context }) => {
    if (!context.admin.super_admin) throw redirect({ to: "/admin" });
  },
  validateSearch: (s: Record<string, unknown>): { onglet?: Onglet } =>
    typeof s["onglet"] === "string" && Object.hasOwn(ONGLETS, s["onglet"])
      ? { onglet: s["onglet"] as Onglet }
      : {},
  loader: ({ params }) => chargerCollaborateur(params.id),
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: PageCollaborateur,
});

function PageCollaborateur() {
  const { id } = Route.useParams();
  // Une autre personne : aucun message ni champ de la précédente.
  return <FicheCollaborateur key={id} />;
}

function FicheCollaborateur() {
  const { admin, catalogue } = Route.useRouteContext();
  const c = Route.useLoaderData();
  const { onglet = "compte" } = Route.useSearch();
  const router = useRouter();
  const moiMeme = c.identifiant === admin.identifiant;
  const [message, setMessage] = useState<{ ok: boolean; texte: string } | null>(null);
  const [enCours, setEnCours] = useState(false);
  const annonce = useRef<HTMLDivElement>(null);
  // Le bouton « Enregistrer » est en bas de la grille, le message en haut : il doit se voir.
  useEffect(() => {
    if (message) annonce.current?.scrollIntoView({ block: "center" });
  }, [message]);
  const [lien, setLien] = useState<string | null>(null);

  const agir: Agir = async (fonction, succes) => {
    setMessage(null);
    setEnCours(true);
    try {
      await fonction();
      setMessage({ ok: true, texte: succes });
      await router.invalidate();
      return true;
    } catch (e) {
      setMessage({ ok: false, texte: e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE });
      return false;
    } finally {
      setEnCours(false);
    }
  };
  const dire = (texte: string | null) => setMessage(texte ? { ok: true, texte } : null);
  const invitation = c.statut === "invitation_envoyee" || c.statut === "invitation_expiree";
  // La version change à chaque modification : les champs repartent alors de ce que l'API a enregistré.
  const cle = `${c.id}-${c.version}`;

  return (
    <div className="space-y-6">
      <Link
        to="/admin/collaborateurs"
        className="inline-flex items-center gap-1.5 text-sm font-bold text-logo-blue hover:underline"
      >
        <ArrowLeft className="size-4" /> Tous les collaborateurs
      </Link>

      <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
        <h1 className="text-3xl text-logo-blue">
          {c.prenom} {c.nom}
        </h1>
        <p className="mt-1 break-words font-semibold text-muted-foreground">
          {c.email}
          {c.identifiant && <> · {c.identifiant}</>}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <BadgeStatut statut={c.statut} />
          <span className="rounded-full bg-night px-2.5 py-0.5 text-xs font-extrabold text-white">
            {libelleRole(c, catalogue.roles)}
          </span>
          <span className="text-xs font-semibold text-muted-foreground">
            {c.double_auth_active
              ? "Double authentification active"
              : "Sans double authentification"}
            {" · "}Droits revus le {dateCourte(c.revu_le)}
          </span>
        </div>
        {invitation && (
          <p className="mt-2 text-sm font-medium text-muted-foreground">
            Invitation{" "}
            {c.statut === "invitation_expiree"
              ? "expirée"
              : `valable jusqu'au ${dateHeure(c.invitation_expire_le)}`}
            {c.invitation_envoi === "echec" && " · l'e-mail n'a pas pu partir"}
          </p>
        )}
        {message && (
          <Alert
            ref={annonce}
            variant={message.ok ? "default" : "destructive"}
            className="mt-4"
            role={message.ok ? "status" : "alert"}
          >
            <AlertDescription className="font-semibold">{message.texte}</AlertDescription>
          </Alert>
        )}
      </section>

      <nav aria-label="Fiche du collaborateur" className="flex flex-wrap gap-2">
        {(Object.keys(ONGLETS) as Onglet[]).map((o) => (
          <Link
            key={o}
            to="/admin/collaborateurs/$id"
            params={{ id: c.id }}
            search={{ onglet: o }}
            replace
            resetScroll={false}
            onClick={() => setMessage(null)}
            aria-current={o === onglet ? "page" : undefined}
            className={`rounded-full px-4 py-2 text-sm font-bold transition ${
              o === onglet
                ? "bg-night text-white"
                : "bg-white ring-1 ring-border hover:ring-night/30"
            }`}
          >
            {ONGLETS[o]}
          </Link>
        ))}
      </nav>

      {onglet === "compte" && (
        <OngletCompte
          key={cle}
          c={c}
          agir={agir}
          enCours={enCours}
          onSucces={dire}
          lien={lien}
          onLien={setLien}
        />
      )}
      {onglet === "role" && (
        <OngletRole
          key={cle}
          c={c}
          catalogue={catalogue}
          moiMeme={moiMeme}
          agir={agir}
          enCours={enCours}
        />
      )}
      {onglet === "securite" && (
        <OngletSecurite
          c={c}
          catalogue={catalogue}
          moiMeme={moiMeme}
          agir={agir}
          enCours={enCours}
          onMessage={dire}
        />
      )}
    </div>
  );
}
