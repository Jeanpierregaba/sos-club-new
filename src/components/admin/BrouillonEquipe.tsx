import { useState } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { AxePublic, ChampsArticle } from "@/lib/api/client";
import { LIMITES } from "@/lib/articles";

// Le brouillon de l'équipe sur un article ou une actualité retirés du site (spec 074) : titre, chapô, texte et axe.
// Le choix « afficher le club » reste celui de l'auteur : l'équipe n'y touche pas.
export function BrouillonEquipe({
  ouvert,
  onOuvert,
  champs,
  axes,
  libelleAxe,
  onEnregistre,
}: {
  ouvert: boolean;
  onOuvert: (ouvert: boolean) => void;
  champs: ChampsArticle;
  axes: AxePublic[];
  libelleAxe: (code: string) => string;
  onEnregistre: (champs: ChampsArticle) => Promise<unknown>;
}) {
  // Monté à chaque ouverture : le formulaire repart du contenu affiché, brouillon de l'équipe compris.
  const [valeurs, setValeurs] = useState(champs);
  const changer = <K extends keyof ChampsArticle>(cle: K, valeur: ChampsArticle[K]) =>
    setValeurs((v) => ({ ...v, [cle]: valeur }));

  return (
    <DialogueFormulaire
      ouvert={ouvert}
      onOuvert={onOuvert}
      titre="Modifier le contenu retiré"
      description="Tes modifications restent un brouillon de l'équipe, hors ligne : l'auteur n'en est pas prévenu. Republie ensuite le contenu, ou renvoie-le à son auteur pour correction."
      bouton="Enregistrer le brouillon"
      onEnvoie={() => onEnregistre(valeurs)}
    >
      <div className="space-y-2">
        <Label htmlFor="brouillon-titre">Titre</Label>
        <Input
          id="brouillon-titre"
          value={valeurs.titre}
          maxLength={LIMITES.titre}
          required
          onChange={(e) => changer("titre", e.target.value)}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="brouillon-chapo">Chapô</Label>
        <Textarea
          id="brouillon-chapo"
          value={valeurs.chapo}
          maxLength={LIMITES.chapo}
          rows={3}
          required
          onChange={(e) => changer("chapo", e.target.value)}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="brouillon-axe">Axe</Label>
        <select
          id="brouillon-axe"
          value={valeurs.axe_code}
          onChange={(e) => changer("axe_code", e.target.value)}
          className="h-12 w-full rounded-md border bg-background px-3 text-base"
        >
          {axes.map((a) => (
            <option key={a.code} value={a.code}>
              {a.libelle}
            </option>
          ))}
          {!axes.some((a) => a.code === valeurs.axe_code) && (
            <option value={valeurs.axe_code}>{libelleAxe(valeurs.axe_code)}</option>
          )}
        </select>
      </div>
      <div className="space-y-2">
        <Label htmlFor="brouillon-texte">Texte</Label>
        <Textarea
          id="brouillon-texte"
          value={valeurs.texte}
          maxLength={LIMITES.texte}
          rows={12}
          required
          onChange={(e) => changer("texte", e.target.value)}
          className="font-mono text-sm"
        />
        <p className="text-xs text-muted-foreground">
          Intertitres (## ), **gras**, _italique_ et listes (- ) : comme l'éditeur de l'auteur.
        </p>
      </div>
    </DialogueFormulaire>
  );
}
