import { useState } from "react";

import { CHAMP_ADMIN, DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import type { MotifAnimation } from "@/lib/api/client";
import { MOTIFS_ANIMATION } from "@/lib/forums";

// Retirer un message ou exclure un élève : le motif se choisit dans une liste, l'élève le lit.
export function DialogueDecision({
  ouvert,
  onFerme,
  titre,
  description,
  bouton,
  onConfirme,
}: {
  ouvert: boolean;
  onFerme: () => void;
  titre: string;
  description: string;
  bouton: string;
  onConfirme: (motif: MotifAnimation) => Promise<unknown>;
}) {
  const [motif, setMotif] = useState<MotifAnimation | "">("");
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
      danger
      desactive={!motif}
      onEnvoie={async () => {
        if (motif) await onConfirme(motif);
      }}
    >
      <label className="grid gap-1.5 text-sm font-bold">
        Motif, lu par l'élève
        <select
          value={motif}
          onChange={(e) => setMotif(e.target.value as MotifAnimation | "")}
          className={CHAMP_ADMIN}
        >
          <option value="">Choisis un motif</option>
          {Object.entries(MOTIFS_ANIMATION).map(([code, libelle]) => (
            <option key={code} value={code}>
              {libelle}
            </option>
          ))}
        </select>
      </label>
    </DialogueFormulaire>
  );
}
