import { KeyRound } from "lucide-react";
import { useState } from "react";

import { DialogueMotDePasse, MotDePasseChange } from "@/components/espace/commun";
import { Button } from "@/components/ui/button";

// Spec 055 : un collaborateur change son propre mot de passe. La route est celle des autres comptes.
export function MotDePasseAdmin() {
  const [ouvert, setOuvert] = useState(false);
  const [change, setChange] = useState(false);
  return (
    <section
      aria-labelledby="titre-mot-de-passe"
      className="max-w-xl rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border"
    >
      <h2 id="titre-mot-de-passe" className="text-xl text-logo-blue">
        Mot de passe
      </h2>
      <p className="mt-2 text-sm font-medium text-muted-foreground">
        Choisis-en un long, que tu n'utilises nulle part ailleurs. En cas d'oubli, demande un lien à
        un super-administrateur.
      </p>
      <Button
        variant="outline"
        className="mt-4 rounded-full font-bold"
        onClick={() => {
          setChange(false);
          setOuvert(true);
        }}
      >
        <KeyRound className="size-4" /> Changer mon mot de passe
      </Button>
      {change && <MotDePasseChange />}
      <DialogueMotDePasse ouvert={ouvert} onOuvert={setOuvert} onFait={() => setChange(true)} />
    </section>
  );
}
