import { useRouter } from "@tanstack/react-router";
import { Ban, CheckCheck, Crown, KeyRound, Mail, Pause, Play } from "lucide-react";
import { useState } from "react";

import { DialogueCode } from "@/components/admin/collaborateurs/DialogueCode";
import type { Agir } from "@/components/admin/collaborateurs/OngletCompte";
import { Champ, CHAMP_ADMIN } from "@/components/admin/DialogueFormulaire";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { LienMotDePasse } from "@/components/admin/LienMotDePasse";
import { Button } from "@/components/ui/button";
import { dateHeure } from "@/lib/admin";
import {
  annulerInvitation,
  changerStatutCollaborateur,
  marquerRevu,
  nommerSuperAdmin,
  reinitialiserDoubleAuth,
  renvoyerInvitation,
  retirerSuperAdmin,
  type Catalogue,
  type CollaborateurDetail,
} from "@/lib/api/client";

type Action = "suspendre" | "reactiver" | "revoquer" | "double-auth" | "annuler";

const DIALOGUES: Record<
  Action,
  { titre: string; description: string; bouton: string; danger: boolean; succes: string }
> = {
  suspendre: {
    titre: "Suspendre ce collaborateur",
    description: "Ses sessions sont coupées immédiatement. Tu pourras le réactiver.",
    bouton: "Suspendre",
    danger: true,
    succes: "Compte suspendu.",
  },
  reactiver: {
    titre: "Réactiver ce collaborateur",
    description: "Il pourra de nouveau se connecter avec ses droits actuels.",
    bouton: "Réactiver",
    danger: false,
    succes: "Compte réactivé.",
  },
  revoquer: {
    titre: "Révoquer ce collaborateur",
    description: "Retrait définitif : le compte ne pourra plus être réactivé.",
    bouton: "Révoquer",
    danger: true,
    succes: "Compte révoqué.",
  },
  annuler: {
    titre: "Annuler l'invitation",
    description:
      "Le lien envoyé cesse de fonctionner tout de suite. Tu pourras renvoyer une invitation.",
    bouton: "Annuler l'invitation",
    danger: true,
    succes: "Invitation annulée.",
  },
  "double-auth": {
    titre: "Réinitialiser la double authentification",
    description:
      "À utiliser si le téléphone est perdu. Il devra la réactiver à sa prochaine connexion.",
    bouton: "Réinitialiser",
    danger: true,
    succes: "Double authentification réinitialisée.",
  },
};

const BOUTON = "rounded-full font-bold";

export function OngletSecurite({
  c,
  catalogue,
  moiMeme,
  agir,
  enCours,
  onMessage,
}: {
  c: CollaborateurDetail;
  catalogue: Catalogue;
  moiMeme: boolean;
  agir: Agir;
  enCours: boolean;
  onMessage: (texte: string | null) => void;
}) {
  const router = useRouter();
  const [dialogue, ouvrirDialogue] = useState<Action | null>(null);
  const [statut, setStatut] = useState<"nommer" | "retirer" | null>(null);
  const [role, setRole] = useState("");
  const invitation = c.statut === "invitation_envoyee" || c.statut === "invitation_expiree";
  // Le message d'une action passée ne reste pas affiché pendant ou après la suivante.
  const setDialogue = (action: Action | null) => {
    if (action) onMessage(null);
    ouvrirDialogue(action);
  };

  if (moiMeme) {
    return (
      <section className="rounded-3xl bg-white p-6 font-medium shadow-sm ring-1 ring-border md:p-8">
        Tu ne peux pas agir sur la sécurité de ton propre compte d'ici. Ton mot de passe et ta
        double authentification se gèrent dans « Sécurité du compte ».
      </section>
    );
  }

  const manque = [
    c.statut !== "actif" && "un compte actif",
    c.perimetre_dre && "un périmètre national",
    c.fin_acces && "aucune date de fin d'accès",
    !c.double_auth_active && "sa double authentification active",
  ].filter(Boolean);

  return (
    <div className="space-y-6">
      <section className="space-y-4 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
        <h2 className="text-xl text-logo-blue">Accès au compte</h2>
        <div className="flex flex-wrap gap-2">
          {invitation && (
            <Button
              variant="outline"
              className={BOUTON}
              disabled={enCours}
              onClick={() =>
                agir(
                  () => renvoyerInvitation(c.id),
                  "Nouvelle invitation envoyée : l'ancien lien ne marche plus.",
                )
              }
            >
              <Mail className="size-4" /> Renvoyer l'invitation
            </Button>
          )}
          {c.statut === "invitation_envoyee" && (
            <Button
              variant="outline"
              className={`${BOUTON} text-logo-red`}
              onClick={() => setDialogue("annuler")}
            >
              <Ban className="size-4" /> Annuler l'invitation
            </Button>
          )}
          {c.statut === "actif" && (
            <>
              <Button
                variant="outline"
                className={BOUTON}
                disabled={enCours}
                onClick={() => agir(() => marquerRevu(c.id), "Droits marqués comme revus.")}
              >
                <CheckCheck className="size-4" /> Marquer revu
              </Button>
              <Button variant="outline" className={BOUTON} onClick={() => setDialogue("suspendre")}>
                <Pause className="size-4" /> Suspendre
              </Button>
            </>
          )}
          {c.statut === "suspendu" && (
            <Button variant="outline" className={BOUTON} onClick={() => setDialogue("reactiver")}>
              <Play className="size-4" /> Réactiver
            </Button>
          )}
          <LienMotDePasse
            collaborateur={c}
            onOuvre={() => onMessage(null)}
            onEnvoye={(texte) => onMessage(texte)}
          />
          {c.double_auth_active && c.statut !== "revoque" && (
            <Button
              variant="outline"
              className={BOUTON}
              disabled={c.double_auth_protegee_jusqu_au !== null}
              onClick={() => setDialogue("double-auth")}
            >
              <KeyRound className="size-4" /> Réinitialiser la 2FA
            </Button>
          )}
          {(c.statut === "actif" || c.statut === "suspendu") && (
            <Button
              variant="outline"
              className={`${BOUTON} text-logo-red`}
              onClick={() => setDialogue("revoquer")}
            >
              <Ban className="size-4" /> Révoquer
            </Button>
          )}
        </div>
        {c.double_auth_protegee_jusqu_au && (
          <p className="text-sm font-semibold">
            Son adresse vient de changer : sa double authentification ne peut pas être réinitialisée
            avant le {dateHeure(c.double_auth_protegee_jusqu_au)}.
          </p>
        )}
        {c.statut === "revoque" && (
          <p className="text-sm font-semibold">Ce compte est révoqué : il ne se modifie plus.</p>
        )}
      </section>

      {c.statut !== "revoque" && (
        <section className="space-y-3 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
          <h2 className="text-xl text-logo-blue">Super-administrateur</h2>
          <p className="text-sm font-medium text-muted-foreground">
            Un super-administrateur a tous les droits, et gère les collaborateurs et les rôles.
          </p>
          {c.super_admin ? (
            <Button
              variant="outline"
              className={`${BOUTON} text-logo-red`}
              onClick={() => {
                onMessage(null);
                setRole("");
                setStatut("retirer");
              }}
            >
              <Crown className="size-4" /> Retirer ce statut
            </Button>
          ) : (
            <>
              <Button
                variant="outline"
                className={BOUTON}
                disabled={manque.length > 0}
                onClick={() => {
                  onMessage(null);
                  setStatut("nommer");
                }}
              >
                <Crown className="size-4" /> Nommer super-administrateur
              </Button>
              {manque.length > 0 && (
                <p className="text-sm font-semibold">Il faut d'abord : {manque.join(", ")}.</p>
              )}
            </>
          )}
        </section>
      )}

      {dialogue && (
        <DialogueMotif
          ouvert
          onOuvert={(o) => !o && setDialogue(null)}
          {...DIALOGUES[dialogue]}
          onConfirme={async (motif) => {
            if (dialogue === "double-auth") await reinitialiserDoubleAuth(c.id, motif);
            else if (dialogue === "annuler") await annulerInvitation(c.id, motif);
            else await changerStatutCollaborateur(c.id, dialogue, motif);
            onMessage(DIALOGUES[dialogue].succes);
            await router.invalidate();
          }}
        />
      )}
      {statut === "nommer" && (
        <DialogueCode
          titre="Nommer super-administrateur"
          description={`${c.prenom} ${c.nom} aura tous les droits, sur tout le territoire, et en sera prévenu par e-mail. Son rôle et ses droits actuels sont remplacés.`}
          bouton="Nommer"
          danger
          onFerme={() => setStatut(null)}
          onConfirme={async (motif, code) => {
            await nommerSuperAdmin(c.id, { version: c.version, motif, code });
            onMessage("Cette personne est maintenant super-administrateur.");
            await router.invalidate();
          }}
        />
      )}
      {statut === "retirer" && (
        <DialogueCode
          titre="Retirer le statut de super-administrateur"
          description={`${c.prenom} ${c.nom} ne gardera que les droits du rôle choisi, tout de suite, et en sera prévenu par e-mail. Tu pourras ensuite ajuster ses droits.`}
          bouton="Retirer"
          danger
          onFerme={() => setStatut(null)}
          onConfirme={async (motif, code) => {
            await retirerSuperAdmin(c.id, {
              version: c.version,
              role_id: role || null,
              role_version: catalogue.roles.find((r) => r.id === role)?.version ?? null,
              droits: catalogue.roles.find((r) => r.id === role)?.droits ?? [],
              motif,
              code,
            });
            onMessage("Cette personne n'est plus super-administrateur.");
            await router.invalidate();
          }}
        >
          <Champ libelle="Rôle à lui laisser">
            <select value={role} onChange={(e) => setRole(e.target.value)} className={CHAMP_ADMIN}>
              <option value="">Aucun droit</option>
              {catalogue.roles
                .filter((r) => r.actif)
                .map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.libelle}
                  </option>
                ))}
            </select>
          </Champ>
        </DialogueCode>
      )}
    </div>
  );
}
