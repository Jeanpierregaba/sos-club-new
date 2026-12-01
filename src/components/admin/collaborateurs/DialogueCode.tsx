import { useState, type ReactNode } from "react";

import { Champ, CHAMP_ADMIN, DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { Textarea } from "@/components/ui/textarea";

// Une opération qui engage un compte (spec 059) : un motif, et le code de celui qui la fait.
export function DialogueCode({
  titre,
  description,
  bouton,
  danger = false,
  onFerme,
  onConfirme,
  children,
}: {
  titre: string;
  description: ReactNode;
  bouton: string;
  danger?: boolean;
  onFerme: () => void;
  onConfirme: (motif: string, code: string) => Promise<unknown>;
  children?: ReactNode;
}) {
  const [motif, setMotif] = useState("");
  const [code, setCode] = useState("");
  return (
    <DialogueFormulaire
      ouvert
      onOuvert={(o) => !o && onFerme()}
      titre={titre}
      description={description}
      bouton={bouton}
      danger={danger}
      desactive={motif.trim().length < 3 || code.trim().length < 6}
      onEnvoie={() => onConfirme(motif.trim(), code.trim())}
    >
      {children}
      <Champ libelle="Motif (inscrit au journal)">
        <Textarea
          value={motif}
          onChange={(e) => setMotif(e.target.value)}
          maxLength={500}
          rows={2}
          className="font-medium"
        />
      </Champ>
      <Champ libelle="Ton code de double authentification">
        <input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          autoComplete="one-time-code"
          maxLength={40}
          className={CHAMP_ADMIN}
        />
        <span className="text-xs font-medium text-muted-foreground">
          Un code ne sert qu'une fois : si tu viens de l'utiliser, attends le suivant.
        </span>
      </Champ>
    </DialogueFormulaire>
  );
}
