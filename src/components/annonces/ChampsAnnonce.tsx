import { Champ, CHAMP_ADMIN } from "@/components/admin/DialogueFormulaire";
import type { SaisieAnnonce } from "@/lib/annonces-admin";

const FORMATS = "image/jpeg,image/png,image/webp";

// Les champs d'une annonce (spec 069). L'image est obligatoire à la création, facultative en modification.
export function ChampsAnnonce({
  saisie,
  onChange,
  onFichier,
  imageObligatoire,
  progression,
}: {
  saisie: SaisieAnnonce;
  onChange: (saisie: SaisieAnnonce) => void;
  onFichier: (fichier: File | null) => void;
  imageObligatoire: boolean;
  progression: number | null;
}) {
  const changer = (champ: keyof SaisieAnnonce) => (e: { target: { value: string } }) =>
    onChange({ ...saisie, [champ]: e.target.value });

  return (
    <>
      <Champ libelle="Titre (pour l'équipe, jamais affiché)">
        <input
          className={CHAMP_ADMIN}
          value={saisie.titre}
          required
          minLength={3}
          maxLength={120}
          onChange={changer("titre")}
        />
      </Champ>
      <Champ
        libelle={
          imageObligatoire
            ? "Image (JPEG, PNG ou WebP, 8 Mo au plus)"
            : "Remplacer l'image (facultatif)"
        }
      >
        <input
          type="file"
          accept={FORMATS}
          required={imageObligatoire}
          className="text-sm font-normal"
          onChange={(e) => onFichier(e.target.files?.[0] ?? null)}
        />
      </Champ>
      {progression !== null && (
        <progress className="w-full" max={1} value={progression} aria-label="Envoi de l'image" />
      )}
      <Champ libelle="Ce que dit l'image (lu par les lecteurs d'écran)">
        <textarea
          className={`${CHAMP_ADMIN} h-20 py-2`}
          value={saisie.texte_alternatif}
          required
          minLength={5}
          maxLength={300}
          placeholder="Ex. : Finale nationale Génie Imhotep, samedi 14 mars à Lomé"
          onChange={changer("texte_alternatif")}
        />
      </Champ>
      <Champ libelle="Lien « En savoir plus » (facultatif)">
        <input
          className={CHAMP_ADMIN}
          value={saisie.lien}
          maxLength={500}
          placeholder="/agenda ou https://…"
          onChange={changer("lien")}
        />
      </Champ>
      <div className="grid gap-4 sm:grid-cols-2">
        <Champ libelle="Début (heure de Lomé)">
          <input
            type="datetime-local"
            className={CHAMP_ADMIN}
            value={saisie.debut}
            required
            onChange={changer("debut")}
          />
        </Champ>
        <Champ libelle="Fin (heure de Lomé)">
          <input
            type="datetime-local"
            className={CHAMP_ADMIN}
            value={saisie.fin}
            required
            onChange={changer("fin")}
          />
        </Champ>
      </div>
    </>
  );
}
