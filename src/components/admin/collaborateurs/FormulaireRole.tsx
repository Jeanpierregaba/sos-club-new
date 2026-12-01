import { Link, useRouter } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";
import { useState } from "react";

import { EcartDroits } from "@/components/admin/collaborateurs/EcartDroits";
import {
  BadgeActif,
  Champ,
  CHAMP_ADMIN,
  DialogueFormulaire,
} from "@/components/admin/DialogueFormulaire";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { MatriceDroits } from "@/components/admin/MatriceDroits";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cleDroit, depuisCles, memesDroits } from "@/lib/admin";
import {
  apercevoirRole,
  changerActifRole,
  creerRole,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  modifierRole,
  type ApercuRole,
  type Catalogue,
  type RoleDetail,
} from "@/lib/api/client";

const NOMBRE_MAX_NOM = 100;

// Créer, dupliquer ou modifier un rôle (spec 059). Avant d'enregistrer, un aperçu dit qui est touché.
export function FormulaireRole({
  role,
  modele,
  catalogue,
}: {
  role: RoleDetail | null;
  modele: RoleDetail | null;
  catalogue: Catalogue;
}) {
  const router = useRouter();
  const depart = role ?? modele;
  const [nom, setNom] = useState(role?.nom ?? (modele ? `${modele.nom.slice(0, 90)} (copie)` : ""));
  const [description, setDescription] = useState(depart?.description ?? "");
  const [droits, setDroits] = useState(new Set(depart?.droits.map(cleDroit)));
  const [motif, setMotif] = useState("");
  const [apercu, setApercu] = useState<ApercuRole | null>(null);
  const [ouvert, setOuvert] = useState<"enregistrer" | "actif" | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const modifie =
    role !== null &&
    (nom !== role.nom ||
      description !== (role.description ?? "") ||
      !memesDroits(droits, new Set(role.droits.map(cleDroit))));
  const pret = nom.trim() !== "" && droits.size > 0;

  const preparer = async () => {
    setErreur(null);
    setEnCours(true);
    try {
      setApercu(role ? await apercevoirRole(role.id, depuisCles(droits)) : null);
      setMotif("");
      setOuvert("enregistrer");
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  };

  const enregistrer = async () => {
    const entree = {
      nom,
      description: description.trim() || null,
      droits: depuisCles(droits),
      motif: motif.trim(),
    };
    if (role && apercu) {
      await modifierRole(role.id, {
        ...entree,
        // La version lue avec la fiche : un rôle modifié ailleurs depuis est refusé.
        version: role.version,
        suiveurs: apercu.touches.map((p) => p.id),
      });
    } else {
      await creerRole(entree);
    }
    // Le catalogue, chargé par la page parente, porte les rôles : il se recharge aussi.
    await router.invalidate();
    await router.navigate({ to: "/admin/collaborateurs/roles" });
  };

  const changeDroits = apercu !== null && apercu.ajoutes.length + apercu.retires.length > 0;

  return (
    <section className="space-y-4 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h1 className="min-w-0 break-words text-3xl text-logo-blue">
          {role ? role.nom : "Nouveau rôle"}
        </h1>
        {role && <BadgeActif actif={role.actif} />}
      </div>
      {erreur && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Champ libelle="Nom du rôle">
          <input
            value={nom}
            onChange={(e) => setNom(e.target.value)}
            maxLength={NOMBRE_MAX_NOM}
            className={CHAMP_ADMIN}
          />
        </Champ>
        <Champ libelle="Description (facultatif)">
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={300}
            className={CHAMP_ADMIN}
          />
        </Champ>
      </div>
      <MatriceDroits catalogue={catalogue} valeur={droits} onChange={setDroits} />
      {role && role.sur_mesure.length > 0 && (
        <p className="text-sm font-medium">
          <span className="font-bold">Sur mesure, donc pas touchés : </span>
          {role.sur_mesure.map((p, i) => (
            <span key={p.id}>
              {i > 0 && ", "}
              <Link
                to="/admin/collaborateurs/$id"
                params={{ id: p.id }}
                search={{ onglet: "role" }}
                className="font-bold text-logo-blue hover:underline"
              >
                {p.nom}
              </Link>
            </span>
          ))}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          onClick={preparer}
          disabled={!pret || enCours}
          className="btn-fx h-11 rounded-full px-6 font-bold"
        >
          {enCours && <Loader2 className="size-4 animate-spin" />}
          {role ? "Vérifier et enregistrer" : "Créer le rôle"}
        </Button>
        {role && (
          <Button
            variant="outline"
            className={`h-11 rounded-full font-bold ${role.actif ? "text-logo-red" : ""}`}
            // Le rôle se recharge ensuite : une saisie en cours serait perdue.
            disabled={modifie}
            onClick={() => setOuvert("actif")}
          >
            {role.actif ? "Désactiver" : "Réactiver"}
          </Button>
        )}
      </div>
      {!pret && (
        <p className="text-sm font-medium text-muted-foreground">
          Donne un nom au rôle et coche au moins un droit.
        </p>
      )}

      {ouvert === "enregistrer" && (
        <DialogueFormulaire
          ouvert
          onOuvert={(o) => !o && setOuvert(null)}
          titre={role ? "Enregistrer ce rôle" : "Créer ce rôle"}
          bouton={role ? "Enregistrer" : "Créer"}
          desactive={motif.trim().length < 3}
          onEnvoie={enregistrer}
        >
          {apercu && (
            <div className="rounded-2xl bg-mist-soft p-4 text-sm font-semibold">
              {!changeDroits && <p>Les droits ne changent pas : personne n'est touché.</p>}
              {changeDroits && (
                <>
                  <EcartDroits
                    catalogue={catalogue}
                    ajoutes={apercu.ajoutes}
                    retires={apercu.retires}
                  />
                  <p className="mt-2">
                    {apercu.touches.length === 0
                      ? "Personne ne suit ce rôle."
                      : `Change tout de suite pour : ${apercu.touches.map((p) => p.nom).join(", ")}.`}
                  </p>
                  {apercu.touches.some((p) => p.double_auth_a_activer) && (
                    <p className="mt-2 text-logo-red">
                      Devront activer la double authentification avant de continuer :{" "}
                      {apercu.touches
                        .filter((p) => p.double_auth_a_activer)
                        .map((p) => p.nom)
                        .join(", ")}
                      .
                    </p>
                  )}
                </>
              )}
            </div>
          )}
          <Champ libelle="Motif (inscrit au journal)">
            <Textarea
              value={motif}
              onChange={(e) => setMotif(e.target.value)}
              maxLength={500}
              rows={2}
              className="font-medium"
            />
          </Champ>
        </DialogueFormulaire>
      )}
      {ouvert === "actif" && role && (
        <DialogueMotif
          ouvert
          onOuvert={(o) => !o && setOuvert(null)}
          titre={role.actif ? "Désactiver ce rôle" : "Réactiver ce rôle"}
          description={
            role.actif
              ? "Il ne pourra plus être donné. Les collaborateurs qui l'ont gardent leurs droits."
              : "Il pourra de nouveau être donné."
          }
          bouton={role.actif ? "Désactiver" : "Réactiver"}
          danger={role.actif}
          onConfirme={async (m) => {
            await changerActifRole(role.id, !role.actif, m);
            await router.invalidate();
          }}
        />
      )}
    </section>
  );
}
