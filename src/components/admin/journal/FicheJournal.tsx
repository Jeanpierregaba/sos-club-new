import { Link } from "@tanstack/react-router";
import { ExternalLink, Filter, Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { dateHeure, detailJournal, libelleCleJournal } from "@/lib/admin";
import { chargerEntreeJournal, type EntreeJournal } from "@/lib/api/client";
import {
  auteurSansNom,
  categorieAction,
  comparaison,
  libelleAction,
  libelleCategorie,
  libelleConcerne,
  libelleProfil,
  libelleTypeCible,
  lienCible,
  lienPersonne,
  type RechercheJournal,
} from "@/lib/journal";

type Etat =
  | { etat: "chargement" }
  | { etat: "erreur"; introuvable: boolean }
  | { etat: "pret"; entree: EntreeJournal };

// La fiche d'une entrée du journal (spec 076), dans un panneau latéral ouvert par `?entree=…`.
export function FicheJournal({
  id,
  onFermer,
  onFiltrer,
}: {
  id: string | undefined;
  onFermer: () => void;
  onFiltrer: (filtre: Partial<RechercheJournal>) => void;
}) {
  // L'état porte l'opération à laquelle il répond : une autre fiche ne montre jamais, même un instant, la
  // précédente. Pendant la fermeture (plus d'`id`), la fiche garde son contenu le temps de glisser.
  const [lu, setLu] = useState<Etat & { pour?: string }>({ etat: "chargement" });
  const etat: Etat = id && lu.pour !== id ? { etat: "chargement" } : lu;
  // L'opération dernière ouverte, pour rendre la main à sa ligne à la fermeture.
  const derniere = useRef(id);

  useEffect(() => {
    if (!id) return;
    derniere.current = id;
    let annule = false;
    chargerEntreeJournal(id)
      .then((entree) => !annule && setLu({ etat: "pret", entree, pour: id }))
      .catch(
        (e: unknown) =>
          !annule &&
          setLu({
            etat: "erreur",
            introuvable: typeof e === "object" && e !== null && "statut" in e && e.statut === 404,
            pour: id,
          }),
      );
    return () => {
      annule = true;
    };
  }, [id]);

  return (
    <Sheet open={Boolean(id)} onOpenChange={(ouvert) => !ouvert && onFermer()}>
      <SheetContent
        side="right"
        className="w-full overflow-y-auto sm:max-w-xl"
        onCloseAutoFocus={(evenement) => {
          const ligne = document.querySelector<HTMLElement>(
            `[data-ouvrir="${CSS.escape(derniere.current ?? "")}"]`,
          );
          if (ligne) {
            evenement.preventDefault();
            ligne.focus();
          }
        }}
      >
        {etat.etat === "chargement" && (
          <>
            <SheetTitle className="sr-only">Opération du journal</SheetTitle>
            <SheetDescription className="sr-only">Chargement de l'opération</SheetDescription>
            <p className="flex items-center gap-2 py-10 text-sm font-semibold text-muted-foreground">
              <Loader2 aria-hidden className="size-4 animate-spin" /> Chargement…
            </p>
          </>
        )}
        {etat.etat === "erreur" && (
          <>
            <SheetTitle>Opération du journal</SheetTitle>
            <SheetDescription className="pt-4 font-semibold text-destructive">
              {etat.introuvable
                ? "Cette opération n'existe pas."
                : "La fiche ne se charge pas pour le moment. Réessaie dans un instant."}
            </SheetDescription>
          </>
        )}
        {etat.etat === "pret" && (
          <Contenu
            entree={etat.entree}
            onFiltrer={(filtre) => {
              onFiltrer(filtre);
            }}
          />
        )}
      </SheetContent>
    </Sheet>
  );
}

function Contenu({
  entree: e,
  onFiltrer,
}: {
  entree: EntreeJournal;
  onFiltrer: (filtre: Partial<RechercheJournal>) => void;
}) {
  const personne = lienPersonne(e);
  const cible = lienCible(e);
  const concerne = libelleConcerne(e);
  const changements = comparaison(e.details);
  const autres = Object.entries(e.details).filter(
    ([cle, v]) =>
      !(changements && (cle === "avant" || cle === "apres")) &&
      v !== null &&
      v !== "" &&
      !(Array.isArray(v) && !v.length),
  );
  const valeur = (v: unknown) => detailJournal(v, e.references);

  return (
    <div className="space-y-6 pb-6">
      <div className="space-y-1 pr-8">
        <p className="text-xs font-extrabold uppercase tracking-wider text-logo-blue">
          {libelleCategorie(categorieAction(e.action))}
        </p>
        <SheetTitle className="text-xl font-extrabold text-night">
          {libelleAction(e.action)}
        </SheetTitle>
        <SheetDescription>{dateHeure(e.quand)} (UTC)</SheetDescription>
      </div>

      <Bloc titre="Auteur">
        {e.auteur_libelle ? (
          <>
            <p className="font-bold">{e.auteur_libelle}</p>
            {libelleProfil(e.auteur_profil) && (
              <p className="text-sm text-muted-foreground">{libelleProfil(e.auteur_profil)}</p>
            )}
            {e.auteur_id && (
              <BoutonFiltre onClick={() => onFiltrer({ auteur: e.auteur_id ?? undefined })}>
                Toutes ses opérations
              </BoutonFiltre>
            )}
          </>
        ) : (
          <p className="text-sm text-muted-foreground">
            {auteurSansNom(e.action) === "Automatique"
              ? "Opération automatique, sans auteur."
              : "La personne elle-même, depuis son espace."}
          </p>
        )}
      </Bloc>

      {(e.concerne || e.cible_type) && (
        <Bloc titre="Concerné">
          {concerne && <p className="font-bold">{concerne}</p>}
          <p className="text-sm text-muted-foreground">
            {[
              e.concerne && libelleProfil(e.concerne.profil),
              e.concerne?.identifiant && `identifiant ${e.concerne.identifiant}`,
              e.concerne?.pseudonyme && `pseudonyme ${e.concerne.pseudonyme}`,
            ]
              .filter(Boolean)
              .join(" · ") || libelleTypeCible(e.cible_type)}
          </p>
          {e.concerne && e.cible_type !== "utilisateur" && e.cible_libelle && (
            <p className="text-sm">
              {libelleTypeCible(e.cible_type)} : {e.cible_libelle}
            </p>
          )}
          <div className="flex flex-wrap gap-2 pt-1">
            {e.concerne && (
              <BoutonFiltre onClick={() => onFiltrer({ concerne: e.concerne?.id })}>
                Toutes les opérations le concernant
              </BoutonFiltre>
            )}
            {!e.concerne && e.cible_type && e.cible_id && (
              <BoutonFiltre
                onClick={() =>
                  onFiltrer({
                    cible_type: e.cible_type ?? undefined,
                    cible_id: e.cible_id ?? undefined,
                  })
                }
              >
                Toutes les opérations le concernant
              </BoutonFiltre>
            )}
            {personne && <LienAdmin lien={personne}>Fiche de l'inscrit</LienAdmin>}
            {cible && <LienAdmin lien={cible}>Ouvrir dans l'espace admin</LienAdmin>}
          </div>
        </Bloc>
      )}

      {(e.club || e.etablissement || e.iesg || e.dre) && (
        <Bloc titre="Lieu">
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            {e.club && (
              <Ligne terme="Club">
                <button
                  type="button"
                  onClick={() => onFiltrer({ club: e.club?.id })}
                  className="text-left font-semibold text-logo-blue hover:underline"
                >
                  {e.club.nom}
                </button>
              </Ligne>
            )}
            {e.etablissement && (
              <Ligne terme="Établissement">
                <button
                  type="button"
                  onClick={() => onFiltrer({ etablissement: e.etablissement?.id })}
                  className="text-left font-semibold text-logo-blue hover:underline"
                >
                  {e.etablissement.nom}
                </button>
              </Ligne>
            )}
            {e.iesg && <Ligne terme="IESG">{e.iesg.nom}</Ligne>}
            {e.dre && <Ligne terme="DRE">{e.dre.nom ?? e.dre.code}</Ligne>}
          </dl>
        </Bloc>
      )}

      {changements && changements.length > 0 && (
        <Bloc titre="Modifications">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-[11px] font-extrabold uppercase tracking-wider text-ink/70">
                <tr>
                  <th scope="col" className="py-1 pr-3">
                    Champ
                  </th>
                  <th scope="col" className="py-1 pr-3">
                    Avant
                  </th>
                  <th scope="col" className="py-1">
                    Après
                  </th>
                </tr>
              </thead>
              <tbody>
                {changements.map(({ champ, avant, apres }) => (
                  <tr key={champ} className="border-t align-top">
                    <th scope="row" className="py-1.5 pr-3 text-left font-bold">
                      {libelleCleJournal(champ)}
                    </th>
                    <td className="py-1.5 pr-3 wrap-anywhere text-muted-foreground">
                      {valeur(avant)}
                    </td>
                    <td className="py-1.5 wrap-anywhere font-semibold">{valeur(apres)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Bloc>
      )}

      {autres.length > 0 && (
        <Bloc titre="Détails">
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            {autres.map(([cle, v]) => (
              <Ligne key={cle} terme={libelleCleJournal(cle)}>
                {valeur(v)}
              </Ligne>
            ))}
          </dl>
        </Bloc>
      )}

      <Bloc titre="Traçabilité">
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
          {e.perimetre && <Ligne terme="Périmètre">{e.perimetre}</Ligne>}
          {e.adresse_ip && <Ligne terme="Adresse réseau">{e.adresse_ip}</Ligne>}
          <Ligne terme="Identifiant">
            <span className="font-mono text-xs">{e.id}</span>
          </Ligne>
        </dl>
      </Bloc>
    </div>
  );
}

function Bloc({ titre, children }: { titre: string; children: React.ReactNode }) {
  return (
    <section className="space-y-1.5 rounded-2xl bg-mist-soft/60 p-4">
      <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-ink/70">{titre}</h3>
      {children}
    </section>
  );
}

function Ligne({ terme, children }: { terme: string; children: React.ReactNode }) {
  return (
    <>
      <dt className="font-bold first-letter:uppercase">{terme}</dt>
      <dd className="min-w-0 wrap-anywhere">{children}</dd>
    </>
  );
}

function BoutonFiltre({ onClick, children }: { onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs font-bold text-logo-blue ring-1 ring-border hover:ring-logo-blue/40"
    >
      <Filter aria-hidden className="size-3.5" /> {children}
    </button>
  );
}

function LienAdmin({
  lien,
  children,
}: {
  lien: { to: string; params: Record<string, string> };
  children: React.ReactNode;
}) {
  return (
    <Link
      to={lien.to}
      params={lien.params}
      className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs font-bold text-night ring-1 ring-border hover:ring-night/30"
    >
      <ExternalLink aria-hidden className="size-3.5" /> {children}
    </Link>
  );
}
