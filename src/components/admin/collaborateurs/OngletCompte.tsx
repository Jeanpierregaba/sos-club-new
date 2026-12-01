import { useRouter } from "@tanstack/react-router";
import { Loader2, Mail } from "lucide-react";
import { useState } from "react";

import { DialogueCode } from "@/components/admin/collaborateurs/DialogueCode";
import { Champ, CHAMP_ADMIN } from "@/components/admin/DialogueFormulaire";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { dateHeure } from "@/lib/admin";
import {
  annulerEmail,
  changerEmailCollaborateur,
  modifierCompte,
  type CollaborateurDetail,
} from "@/lib/api/client";

export type Agir = (fonction: () => Promise<unknown>, succes: string) => Promise<boolean>;

// Spec 059 : nom, prénom, identifiant (effet immédiat), et e-mail confirmé par un lien.
export function OngletCompte({
  c,
  agir,
  enCours,
  onSucces,
  lien,
  onLien,
}: {
  c: CollaborateurDetail;
  agir: Agir;
  enCours: boolean;
  onSucces: (texte: string) => void;
  // Le lien de test, gardé par la fiche : l'onglet repart de zéro à chaque enregistrement.
  lien: string | null;
  onLien: (lien: string | null) => void;
}) {
  const router = useRouter();
  const [prenom, setPrenom] = useState(c.prenom);
  const [nom, setNom] = useState(c.nom);
  const [identifiant, setIdentifiant] = useState(c.identifiant ?? "");
  const [motif, setMotif] = useState("");
  const [email, setEmail] = useState("");
  const [dialogue, setDialogue] = useState<"email" | "annuler" | null>(null);
  const fige = c.statut === "revoque";
  const invite = c.identifiant === null;
  const change =
    prenom.trim() !== c.prenom || nom.trim() !== c.nom || identifiant !== (c.identifiant ?? "");

  return (
    <div className="space-y-6">
      <section className="space-y-4 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
        <h2 className="text-xl text-logo-blue">Identité</h2>
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            void agir(
              () =>
                modifierCompte(c.id, {
                  version: c.version,
                  prenom,
                  nom,
                  identifiant: invite ? null : identifiant,
                  motif: motif.trim(),
                }),
              "Compte enregistré.",
            );
          }}
        >
          <div className="grid gap-4 sm:grid-cols-3">
            <Champ libelle="Prénom">
              <input
                value={prenom}
                onChange={(e) => setPrenom(e.target.value)}
                maxLength={100}
                disabled={fige}
                className={CHAMP_ADMIN}
              />
            </Champ>
            <Champ libelle="Nom">
              <input
                value={nom}
                onChange={(e) => setNom(e.target.value)}
                maxLength={100}
                disabled={fige}
                className={CHAMP_ADMIN}
              />
            </Champ>
            <Champ libelle="Identifiant">
              <input
                value={identifiant}
                onChange={(e) => setIdentifiant(e.target.value)}
                maxLength={30}
                disabled={fige || invite}
                placeholder={invite ? "Choisi à l'activation" : undefined}
                className={CHAMP_ADMIN}
              />
            </Champ>
          </div>
          {!invite && identifiant !== c.identifiant && (
            <p className="text-sm font-semibold">
              Cette personne sera prévenue par e-mail de son nouvel identifiant.
            </p>
          )}
          {!fige && (
            <div className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
              <Champ libelle="Motif (inscrit au journal)">
                <Textarea
                  value={motif}
                  onChange={(e) => setMotif(e.target.value)}
                  maxLength={500}
                  rows={2}
                  className="font-medium"
                />
              </Champ>
              <Button
                type="submit"
                disabled={enCours || !change || motif.trim().length < 3}
                className="btn-fx h-11 rounded-full px-6 font-bold"
              >
                {enCours && <Loader2 className="size-4 animate-spin" />} Enregistrer
              </Button>
            </div>
          )}
        </form>
      </section>

      <section className="space-y-3 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
        <h2 className="text-xl text-logo-blue">Adresse e-mail</h2>
        <p className="break-all font-semibold">{c.email}</p>
        {c.email_en_attente && (
          <div className="rounded-2xl bg-sun/20 p-4 text-sm font-semibold">
            <p className="break-words">
              {c.email_en_attente.email} attend sa confirmation, jusqu'au{" "}
              {dateHeure(c.email_en_attente.expire_le)}. D'ici là, l'adresse actuelle reste valable.
            </p>
            <Button
              variant="outline"
              className="mt-3 rounded-full font-bold"
              onClick={() => setDialogue("annuler")}
            >
              Annuler ce changement
            </Button>
          </div>
        )}
        {lien && (
          <div className="rounded-2xl bg-sun/20 p-4 text-sm font-semibold">
            SMTP non configuré : transmets toi-même ce lien (environnement de test seulement).
            <code className="mt-2 block break-all rounded-lg bg-white p-2 font-mono text-xs">
              {lien}
            </code>
          </div>
        )}
        {!fige && (
          <Button
            variant="outline"
            className="rounded-full font-bold"
            onClick={() => {
              setEmail("");
              onLien(null);
              setDialogue("email");
            }}
          >
            <Mail className="size-4" /> Changer l'adresse
          </Button>
        )}
      </section>

      {dialogue === "email" && (
        <DialogueCode
          titre="Changer l'adresse e-mail"
          description={
            invite
              ? "L'invitation en cours est annulée et une nouvelle part à la bonne adresse."
              : "La nouvelle adresse reçoit un lien à confirmer sous 24 heures, et l'ancienne est prévenue. Après la confirmation, cette personne devra se reconnecter, et sa double authentification ne pourra pas être réinitialisée pendant 24 heures."
          }
          bouton="Changer l'adresse"
          onFerme={() => setDialogue(null)}
          onConfirme={async (motifDialogue, code) => {
            const reponse = await changerEmailCollaborateur(c.id, {
              version: c.version,
              email,
              motif: motifDialogue,
              code,
            });
            onLien(reponse.lien_de_test ?? null);
            onSucces(
              invite
                ? reponse.collaborateur.invitation_envoi === "echec"
                  ? "Adresse changée, mais l'invitation n'a pas pu partir : renvoie-la depuis « Sécurité »."
                  : `Adresse changée : une nouvelle invitation part à ${reponse.collaborateur.email}.`
                : "Lien de confirmation envoyé à la nouvelle adresse.",
            );
            await router.invalidate();
          }}
        >
          <Champ libelle="Nouvelle adresse">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              maxLength={254}
              className={CHAMP_ADMIN}
            />
          </Champ>
        </DialogueCode>
      )}
      {dialogue === "annuler" && (
        <DialogueMotif
          ouvert
          onOuvert={(o) => !o && setDialogue(null)}
          titre="Annuler le changement d'adresse"
          description="Le lien envoyé cesse de fonctionner tout de suite. L'adresse actuelle ne change pas."
          bouton="Annuler le changement"
          onConfirme={async (motifDialogue) => {
            await annulerEmail(c.id, motifDialogue);
            onLien(null);
            onSucces("Changement d'adresse annulé.");
            await router.invalidate();
          }}
        />
      )}
    </div>
  );
}
