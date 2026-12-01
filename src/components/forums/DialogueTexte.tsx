import { useState } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { Textarea } from "@/components/ui/textarea";

// Un motif à écrire : signaler, retirer un message, exclure un élève.
export function DialogueTexte({
  ouvert,
  onFerme,
  titre,
  description,
  libelle,
  bouton,
  danger = false,
  onConfirme,
}: {
  ouvert: boolean;
  onFerme: () => void;
  titre: string;
  description: string;
  libelle: string;
  bouton: string;
  danger?: boolean;
  onConfirme: (motif: string) => Promise<unknown>;
}) {
  const [motif, setMotif] = useState("");
  return (
    <DialogueFormulaire
      ouvert={ouvert}
      onOuvert={(o) => {
        if (o) return;
        setMotif("");
        onFerme();
      }}
      titre={titre}
      description={description}
      bouton={bouton}
      danger={danger}
      desactive={motif.trim().length < 3}
      onEnvoie={() => onConfirme(motif.trim())}
    >
      <label className="grid gap-1.5 text-sm font-bold">
        {libelle}
        <Textarea
          value={motif}
          onChange={(e) => setMotif(e.target.value)}
          minLength={3}
          maxLength={500}
          rows={3}
          className="font-medium"
        />
      </label>
    </DialogueFormulaire>
  );
}
