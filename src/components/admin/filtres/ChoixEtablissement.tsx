import { Loader2, X } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { chercherEtablissements, type EtablissementTrouve } from "@/lib/api/client";

import { CHAMP } from "./champ";

// Un établissement actif du référentiel, cherché par son nom dans la DRE ou l'IESG choisie.
export function ChoixEtablissement({
  choisi,
  dre,
  iesg,
  onChange,
}: {
  choisi: { id: string; nom: string | null } | null;
  dre: string | undefined;
  iesg: string | undefined;
  onChange: (e: { id: string; nom: string } | null) => void;
}) {
  const id = useId();
  const [texte, setTexte] = useState("");
  const [resultats, setResultats] = useState<EtablissementTrouve[] | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState(false);

  useEffect(() => {
    const recherche = texte.trim();
    if (recherche.length < 2) {
      setResultats(null);
      return;
    }
    let annule = false;
    const minuteur = setTimeout(() => {
      setEnCours(true);
      setErreur(false);
      chercherEtablissements({ recherche, ...(dre && { dre }), ...(iesg && { iesg }) })
        .then((liste) => !annule && setResultats(liste))
        .catch(() => !annule && setErreur(true))
        .finally(() => !annule && setEnCours(false));
    }, 300);
    return () => {
      annule = true;
      clearTimeout(minuteur);
    };
  }, [texte, dre, iesg]);

  if (choisi)
    return (
      <div className="flex min-w-0 flex-col gap-1">
        <span className="text-xs font-bold text-muted-foreground">Établissement</span>
        <div className="flex h-10 items-center gap-2 rounded-full border border-logo-blue/40 bg-logo-blue/5 pl-4 pr-1 text-sm font-semibold">
          <span className="min-w-0 flex-1 truncate">{choisi.nom ?? "Établissement choisi"}</span>
          <button
            type="button"
            onClick={() => onChange(null)}
            aria-label="Retirer l'établissement"
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-full hover:bg-white"
          >
            <X aria-hidden className="size-4" />
          </button>
        </div>
      </div>
    );

  return (
    <div className="relative flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-muted-foreground">
        Établissement
      </label>
      <input
        id={id}
        type="search"
        value={texte}
        onChange={(e) => setTexte(e.target.value)}
        placeholder="Nom de l'établissement"
        autoComplete="off"
        className={CHAMP}
      />
      {enCours && (
        <Loader2
          aria-hidden
          className="absolute bottom-3 right-3 size-4 animate-spin text-muted-foreground"
        />
      )}
      <div aria-live="polite">
        {erreur && (
          <p className="mt-1 text-xs font-semibold text-destructive">
            Recherche impossible pour le moment.
          </p>
        )}
        {resultats && resultats.length === 0 && !erreur && (
          <p className="mt-1 text-xs font-semibold text-muted-foreground">
            Aucun établissement trouvé.
          </p>
        )}
        {resultats && resultats.length > 0 && (
          <ul className="absolute inset-x-0 top-full z-20 mt-1 max-h-64 divide-y overflow-y-auto rounded-2xl border bg-white shadow-lg">
            {resultats.map((e) => (
              <li key={e.id}>
                <button
                  type="button"
                  onClick={() => {
                    onChange({ id: e.id, nom: e.nom });
                    setTexte("");
                  }}
                  className="w-full px-4 py-2 text-left text-sm hover:bg-mist-soft focus-visible:bg-mist-soft focus-visible:outline-none"
                >
                  <span className="block font-bold text-ink">{e.nom}</span>
                  <span className="block text-xs font-medium text-muted-foreground">
                    {e.iesg} · {e.dre}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
