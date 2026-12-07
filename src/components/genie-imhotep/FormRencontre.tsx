import { Champ, CHAMP_ADMIN } from "@/components/admin/DialogueFormulaire";
import type { ClubResultatGenie, EtapeGenie } from "@/lib/api/client";
import {
  egalite,
  ETAPES_GENIE,
  LIBELLES_ETAPE,
  NATIONALES_GENIE,
  type SaisieRencontre,
} from "@/lib/genie-imhotep";

export function FormRencontre({
  saisie,
  onSaisie,
  clubs,
  national,
  correction = false,
  noms,
}: {
  saisie: SaisieRencontre;
  onSaisie: (s: SaisieRencontre) => void;
  // Les clubs que voit le collaborateur, avec l'étape qu'il leur reste à jouer.
  clubs: ClubResultatGenie[];
  // Une DRE ne saisit pas la phase nationale.
  national: boolean;
  // Une correction ne change que les points, le groupe et la date : les deux clubs restent.
  correction?: boolean;
  // Les noms des deux clubs d'une rencontre corrigée.
  noms?: [string, string];
}) {
  const maj = (changement: Partial<SaisieRencontre>) => onSaisie({ ...saisie, ...changement });
  const etapes = ETAPES_GENIE.filter((e) => national || !NATIONALES_GENIE.has(e));
  // Seuls les clubs qui doivent jouer cette étape sont proposés.
  const jouables = clubs.filter((c) => c.a_jouer === saisie.etape);
  // Avant la phase nationale, les deux clubs viennent de la même DRE.
  const memeDre = !NATIONALES_GENIE.has(saisie.etape);
  const adversaires = (autre: string) => {
    const dre = clubs.find((c) => c.id === autre)?.dre;
    return jouables.filter((c) => c.id !== autre && (!memeDre || !dre || c.dre === dre));
  };
  const nomDe = (id: string, i: 0 | 1) =>
    noms?.[i] ?? clubs.find((c) => c.id === id)?.nom ?? (i === 0 ? "Club A" : "Club B");

  const choixClub = (cle: "club_a_id" | "club_b_id", autre: string) => (
    <select
      value={saisie[cle]}
      onChange={(e) => maj({ [cle]: e.target.value, gagnant_id: "" })}
      className={CHAMP_ADMIN}
      required
    >
      <option value="">Choisis un club</option>
      {adversaires(autre).map((c) => (
        <option key={c.id} value={c.id}>
          {c.nom} — {c.etablissement}
        </option>
      ))}
    </select>
  );

  const points = (cle: "points_a" | "points_b", libelle: string) => (
    <Champ libelle={libelle}>
      <input
        type="number"
        min={0}
        max={9999}
        inputMode="numeric"
        value={saisie[cle]}
        onChange={(e) => maj({ [cle]: e.target.value })}
        className={CHAMP_ADMIN}
        required
      />
    </Champ>
  );

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {!correction && (
        <Champ libelle="Étape">
          <select
            value={saisie.etape}
            onChange={(e) =>
              maj({
                etape: e.target.value as EtapeGenie,
                club_a_id: "",
                club_b_id: "",
                gagnant_id: "",
              })
            }
            className={CHAMP_ADMIN}
          >
            {etapes.map((e) => (
              <option key={e} value={e}>
                {LIBELLES_ETAPE[e]}
              </option>
            ))}
          </select>
        </Champ>
      )}
      <Champ libelle="Groupe (facultatif)">
        <input
          value={saisie.groupe}
          onChange={(e) => maj({ groupe: e.target.value })}
          maxLength={80}
          placeholder="Golfe, zone 1"
          className={CHAMP_ADMIN}
        />
      </Champ>
      <Champ libelle="Jouée le (facultatif)">
        <input
          type="date"
          value={saisie.joue_le}
          onChange={(e) => maj({ joue_le: e.target.value })}
          className={CHAMP_ADMIN}
        />
      </Champ>
      {!correction && (
        <>
          {jouables.length < 2 && (
            <p className="text-sm font-medium text-muted-foreground sm:col-span-2">
              Moins de deux clubs doivent encore jouer cette étape.
            </p>
          )}
          <Champ libelle="Club A">{choixClub("club_a_id", saisie.club_b_id)}</Champ>
          <Champ libelle="Club B">{choixClub("club_b_id", saisie.club_a_id)}</Champ>
        </>
      )}
      {points("points_a", `Points de ${nomDe(saisie.club_a_id, 0)}`)}
      {points("points_b", `Points de ${nomDe(saisie.club_b_id, 1)}`)}
      {egalite(saisie.points_a, saisie.points_b) && (
        <fieldset className="grid gap-2 rounded-2xl bg-sun/20 p-4 sm:col-span-2">
          <legend className="text-sm font-bold">Égalité : qui gagne ?</legend>
          {(["club_a_id", "club_b_id"] as const).map((cle, i) => (
            <label key={cle} className="flex items-center gap-2 text-sm font-semibold">
              <input
                type="radio"
                name="gagnant"
                value={saisie[cle]}
                checked={saisie.gagnant_id !== "" && saisie.gagnant_id === saisie[cle]}
                onChange={() => maj({ gagnant_id: saisie[cle] })}
                disabled={!saisie[cle]}
                required
              />
              {nomDe(saisie[cle], i as 0 | 1)}
            </label>
          ))}
        </fieldset>
      )}
    </div>
  );
}
