// « Membres et bureau » sur la fiche d'un club (spec 070, ADR-0022) : prénom, nom, classe et poste de chaque élève,
// pour le seul cercle du club. Chargé dans le navigateur une fois la session connue ; jamais rendu côté serveur ni mis
// en cache. Pour tout autre, l'API répond 404 et la section ne montre qu'une phrase. Postes et classes restent en
// français, comme dans les espaces connectés (ADR-0015).
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { LockKeyhole } from "lucide-react";

import { ListeForums } from "@/components/clubs/FicheClubPublique";
import { useMoi } from "@/hooks/use-moi";
import { chargerVieDuClub, ErreurApi, type MembreFiche } from "@/lib/api/client";
import { libelleClasse } from "@/lib/classes";
import { bureau, nomPoste } from "@/lib/clubs";
import { m } from "@/paraglide/messages.js";

const nomComplet = (membre: MembreFiche) => `${membre.prenom} ${membre.nom}`;

function Phrase({ children }: { children: React.ReactNode }) {
  return <p className="mt-3 font-medium text-muted-foreground">{children}</p>;
}

function ConnecteToi({ clubId }: { clubId: string }) {
  return (
    <>
      <Phrase>{m.club_membres_connecte_toi()}</Phrase>
      <Link
        to="/connexion"
        search={{ redirection: `/clubs/${clubId}` }}
        className="mt-4 inline-flex rounded-full bg-primary px-5 py-2.5 text-sm font-bold text-primary-foreground"
      >
        {m.club_membres_connexion()}
      </Link>
    </>
  );
}

function Contenu({ clubId }: { clubId: string }) {
  const { data: moi, isPending: sessionEnCours } = useMoi();
  const vie = useQuery({
    queryKey: ["club-vie", clubId, moi?.id],
    queryFn: () => chargerVieDuClub(clubId),
    enabled: !!moi,
    retry: false,
    gcTime: 0,
  });

  if (sessionEnCours) return <Phrase>{m.club_membres_chargement()}</Phrase>;
  if (!moi) return <ConnecteToi clubId={clubId} />;
  if (vie.isPending) return <Phrase>{m.club_membres_chargement()}</Phrase>;
  if (vie.isError) {
    const statut = vie.error instanceof ErreurApi ? vie.error.statut : 0;
    // Session expirée depuis la lecture de `moi` : il suffit de se reconnecter.
    if (statut === 401) return <ConnecteToi clubId={clubId} />;
    const reserve = statut === 403 || statut === 404;
    return <Phrase>{reserve ? m.club_membres_reserve() : m.club_membres_indisponible()}</Phrase>;
  }

  const { membres, forums_prives: forumsPrives } = vie.data;
  const lesMembresDuBureau = bureau(membres);
  return (
    <>
      <h4 className="mt-5 font-extrabold text-ink">{m.club_membres_bureau()}</h4>
      {lesMembresDuBureau.length > 0 && !lesMembresDuBureau.some((x) => x.president) && (
        <Phrase>{m.club_membres_sans_president()}</Phrase>
      )}
      {lesMembresDuBureau.length === 0 ? (
        <Phrase>{m.club_membres_bureau_vide()}</Phrase>
      ) : (
        <ul className="mt-3 grid gap-3 sm:grid-cols-2">
          {lesMembresDuBureau.map((membre, i) => (
            <li
              key={`${nomComplet(membre)}-${i}`}
              className="rounded-2xl bg-white p-4 ring-1 ring-border"
            >
              <p className="text-xs font-bold uppercase tracking-wide text-primary">
                {membre.president
                  ? m.club_membres_president()
                  : membre.poste && nomPoste(membre.poste)}
              </p>
              <p className="mt-1 font-bold text-ink">{nomComplet(membre)}</p>
              <p className="text-sm text-muted-foreground">{libelleClasse(membre.classe)}</p>
            </li>
          ))}
        </ul>
      )}

      <h4 className="mt-6 font-extrabold text-ink">
        {m.club_membres_liste()} <span className="text-muted-foreground">({membres.length})</span>
      </h4>
      {membres.length === 0 ? (
        <Phrase>{m.club_membres_aucun()}</Phrase>
      ) : (
        <ul className="mt-3 divide-y divide-border overflow-hidden rounded-2xl bg-white ring-1 ring-border">
          {membres.map((membre, i) => (
            <li
              key={`${nomComplet(membre)}-${i}`}
              className="flex items-center justify-between gap-3 px-4 py-3"
            >
              <span>
                <span className="block font-semibold text-ink">{nomComplet(membre)}</span>
                {(membre.president || membre.poste) && (
                  <span className="block text-xs font-bold text-primary">
                    {membre.president
                      ? m.club_membres_president()
                      : membre.poste && nomPoste(membre.poste)}
                  </span>
                )}
              </span>
              <span className="shrink-0 text-sm font-medium text-muted-foreground">
                {libelleClasse(membre.classe)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {forumsPrives.length > 0 && (
        <>
          <h4 className="mt-6 font-extrabold text-ink">{m.club_forums_prives()}</h4>
          <ListeForums forums={forumsPrives} prives />
        </>
      )}
    </>
  );
}

export function MembresEtBureau({ clubId }: { clubId: string }) {
  return (
    <section
      aria-labelledby="membres-et-bureau"
      className="mt-8 rounded-[1.5rem] bg-mist-soft p-5 ring-1 ring-border md:p-7"
    >
      <h3 id="membres-et-bureau" className="text-lg font-extrabold text-ink">
        {m.club_membres()}
      </h3>
      <p className="mt-1 flex items-center gap-2 text-sm font-medium text-muted-foreground">
        <LockKeyhole aria-hidden className="size-4" /> {m.club_membres_cercle()}
      </p>
      <Contenu clubId={clubId} />
    </section>
  );
}
