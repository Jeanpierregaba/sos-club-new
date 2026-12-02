import { Lock, ShieldCheck } from "lucide-react";
import { useId, useState } from "react";

import { cleDroit } from "@/lib/admin";
import type { Catalogue, Droit } from "@/lib/api/client";

// La grille des droits : modules en lignes, actions en colonnes. Les droits sensibles portent un bouclier :
// ils exigent la double authentification. Les modules « à venir » se préparent déjà. Sous la grille, ce qui reste au
// seul super-administrateur, et sous chaque module le droit qu'il emprunte ailleurs (spec 060).
export function MatriceDroits({
  catalogue,
  valeur,
  onChange,
  lectureSeule = false,
}: {
  catalogue: Catalogue;
  valeur: Set<string>;
  onChange?: (valeur: Set<string>) => void;
  lectureSeule?: boolean;
}) {
  const actions = Object.keys(catalogue.actions) as Droit["action"][];
  const sensibles = new Set(catalogue.sensibles.map(cleDroit));
  const idReserves = useId();

  // Les modules « à venir » sont repliés, pour que la grille montre d'abord ce qui sert.
  const [aVenir, setAVenir] = useState(false);
  const enService = catalogue.modules.filter((m) => m.disponible);
  const futurs = catalogue.modules.filter((m) => !m.disponible);
  const modules = aVenir ? [...enService, ...futurs] : enService;
  const cochesAVenir = futurs.reduce(
    (n, m) => n + m.actions.filter((a) => valeur.has(`${m.id}:${a}`)).length,
    0,
  );

  const basculer = (cle: string) => {
    const suivant = new Set(valeur);
    if (suivant.has(cle)) suivant.delete(cle);
    else suivant.add(cle);
    onChange?.(suivant);
  };

  return (
    <div className="rounded-2xl ring-1 ring-border">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[44rem] text-sm">
          <caption className="sr-only">Droits par module et par action</caption>
          <thead className="bg-mist-soft text-[11px] font-extrabold uppercase tracking-wider text-ink/70">
            <tr>
              <th scope="col" className="sticky left-0 z-10 bg-mist-soft px-3 py-2.5 text-left">
                Module
              </th>
              {actions.map((a) => (
                <th key={a} scope="col" className="px-1 py-2.5 text-center">
                  {catalogue.actions[a]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {modules.map((m) => (
              <tr key={m.id} className="border-t">
                <th
                  scope="row"
                  className="sticky left-0 z-10 max-w-[13rem] bg-white px-3 py-2 text-left align-top font-bold"
                >
                  {m.libelle}
                  {!m.disponible && (
                    <span className="ml-2 rounded-full bg-mist px-1.5 py-0.5 text-[10px] font-extrabold uppercase text-ink/60">
                      À venir
                    </span>
                  )}
                  {m.note && (
                    <span className="mt-0.5 block text-xs font-medium leading-snug text-ink/60">
                      {m.note}
                    </span>
                  )}
                </th>
                {actions.map((a) => {
                  const cle = `${m.id}:${a}`;
                  if (!m.actions.includes(a)) {
                    return (
                      <td key={a} className="text-center text-ink/20" aria-hidden>
                        ·
                      </td>
                    );
                  }
                  const sensible = sensibles.has(cle);
                  return (
                    <td key={a} className="px-1 py-1.5 text-center">
                      <label className="relative inline-flex size-9 cursor-pointer items-center justify-center rounded-lg hover:bg-mist-soft">
                        <input
                          type="checkbox"
                          checked={valeur.has(cle)}
                          disabled={lectureSeule}
                          onChange={() => basculer(cle)}
                          aria-label={`${m.libelle} : ${catalogue.actions[a]}${sensible ? " (sensible)" : ""}`}
                          className="size-4 accent-[var(--primary)]"
                        />
                        {sensible && (
                          <ShieldCheck
                            aria-hidden
                            className="absolute right-0.5 top-0.5 size-3 text-logo-red"
                          />
                        )}
                      </label>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {futurs.length > 0 && (
        <button
          type="button"
          aria-expanded={aVenir}
          onClick={() => setAVenir(!aVenir)}
          className="w-full border-t px-3 py-2 text-left text-sm font-bold text-logo-blue hover:underline"
        >
          {aVenir ? "Masquer" : "Afficher"} les modules à venir ({futurs.length}
          {cochesAVenir > 0 &&
            `, dont ${cochesAVenir} droit${cochesAVenir > 1 ? "s" : ""} coché${cochesAVenir > 1 ? "s" : ""}`}
          )
        </button>
      )}
      {catalogue.reserves.length > 0 && (
        <section aria-labelledby={idReserves} className="border-t px-3 py-3">
          <h3
            id={idReserves}
            className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-ink/70"
          >
            <Lock aria-hidden className="size-3.5" /> Réservé au super-administrateur
          </h3>
          <p className="mt-1 text-xs font-medium text-ink/60">
            Ces droits ne se délèguent pas : ils ne se cochent ni pour un rôle ni pour une personne.
          </p>
          <ul className="mt-2 grid gap-1.5 sm:grid-cols-2">
            {catalogue.reserves.map((r) => (
              <li key={r.id} className="rounded-xl bg-mist-soft px-3 py-2 text-sm">
                <span className="font-bold">{r.libelle}</span>
                <span className="block text-xs font-medium text-ink/70">{r.detail}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="flex items-center gap-1.5 border-t bg-mist-soft px-3 py-2 text-xs font-semibold text-ink/70">
        <ShieldCheck aria-hidden className="size-3.5 text-logo-red" /> Droit sensible : la double
        authentification est obligatoire.
      </p>
    </div>
  );
}
