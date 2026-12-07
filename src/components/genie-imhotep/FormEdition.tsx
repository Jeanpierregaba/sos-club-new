import { Champ, CHAMP_ADMIN } from "@/components/admin/DialogueFormulaire";
import type { SaisieEdition } from "@/lib/genie-imhotep";

export function FormEdition({
  saisie,
  onSaisie,
  figee = false,
}: {
  saisie: SaisieEdition;
  onSaisie: (s: SaisieEdition) => void;
  // Des clubs sont inscrits : le numéro, l'année et l'ouverture ne changent plus.
  figee?: boolean;
}) {
  const champ = (cle: keyof SaisieEdition, type: string, extra: object = {}) => (
    <input
      type={type}
      value={saisie[cle]}
      onChange={(e) => onSaisie({ ...saisie, [cle]: e.target.value })}
      className={CHAMP_ADMIN}
      {...extra}
    />
  );
  const fige = figee ? { disabled: true } : {};
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Champ libelle="Numéro de l'édition">
        {champ("numero", "number", { min: 2, max: 99, ...fige })}
      </Champ>
      <Champ libelle="Année scolaire">
        {champ("annee_scolaire", "text", { placeholder: "2026-2027", maxLength: 9, ...fige })}
      </Champ>
      <Champ libelle="Inscriptions à partir du">{champ("inscriptions_du", "date", fige)}</Champ>
      <Champ libelle="Inscriptions jusqu'au">{champ("inscriptions_au", "date")}</Champ>
      <Champ libelle="Coup d'envoi">{champ("coup_envoi", "date")}</Champ>
    </div>
  );
}
