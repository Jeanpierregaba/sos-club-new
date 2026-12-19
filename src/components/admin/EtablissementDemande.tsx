import type { DemandeEncadreur } from "@/lib/api/client";

// L'établissement d'une demande d'encadrant. Pour un changement (spec 077), l'ancien et le nouveau : l'équipe voit
// que la personne a déjà été validée, et où.
export function EtablissementDemande({ demande }: { demande: DemandeEncadreur }) {
  const { etablissement, etablissement_precedent: precedent } = demande;
  const retour = precedent?.id === etablissement.id;
  return (
    <>
      {precedent && (
        <p className="text-sm font-semibold text-ink">
          {retour ? (
            "Retour à son établissement"
          ) : (
            <>
              <span className="text-muted-foreground">Ancien : </span>
              {precedent.nom}
              <span className="block font-medium text-muted-foreground">
                {precedent.iesg} · {precedent.dre}
              </span>
            </>
          )}
        </p>
      )}
      <p className="text-sm font-semibold text-ink">
        {precedent && !retour && <span className="text-muted-foreground">Nouveau : </span>}
        {etablissement.nom}
        {etablissement.statut === "propose" && (
          <span className="ml-2 rounded-full bg-sun/30 px-2 py-0.5 text-xs font-extrabold">
            Proposé
          </span>
        )}
        <span className="block font-medium text-muted-foreground">
          {etablissement.iesg} · {etablissement.dre}
          {demande.commune && <> · Commune : {demande.commune}</>}
        </span>
      </p>
    </>
  );
}
