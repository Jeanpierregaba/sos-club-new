import { useRouter } from "@tanstack/react-router";
import { LockKeyhole } from "lucide-react";
import { useState } from "react";

import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { Button } from "@/components/ui/button";
import { envoyerLienMotDePasse, type CollaborateurDetail } from "@/lib/api/client";

// Spec 055 : un super-administrateur envoie à un collaborateur actif un lien pour choisir son mot de passe. Il ne voit
// ni le lien ni le mot de passe.
export function LienMotDePasse({
  collaborateur,
  onOuvre,
  onEnvoye,
}: {
  collaborateur: Pick<CollaborateurDetail, "id" | "email" | "statut">;
  onOuvre: () => void;
  onEnvoye: (message: string) => void;
}) {
  const router = useRouter();
  const [ouvert, setOuvert] = useState(false);
  if (collaborateur.statut !== "actif") return null;
  return (
    <>
      <Button
        variant="outline"
        className="rounded-full font-bold"
        onClick={() => {
          onOuvre();
          setOuvert(true);
        }}
      >
        <LockKeyhole className="size-4" /> Envoyer un lien de mot de passe
      </Button>
      {ouvert && (
        <DialogueMotif
          ouvert
          onOuvert={setOuvert}
          titre="Envoyer un lien de mot de passe"
          description="Il recevra par e-mail un lien valable 30 minutes pour choisir un nouveau mot de passe. D'ici là, le sien ne change pas. Tu ne verras ni le lien ni le mot de passe."
          bouton="Envoyer le lien"
          onConfirme={async (motif) => {
            await envoyerLienMotDePasse(collaborateur.id, motif);
            onEnvoye(`Lien envoyé à ${collaborateur.email}, valable 30 minutes.`);
            await router.invalidate();
          }}
        />
      )}
    </>
  );
}
