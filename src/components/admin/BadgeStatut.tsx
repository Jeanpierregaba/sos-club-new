import { STATUTS_COLLABORATEUR, STATUTS_COMPTE } from "@/lib/admin";

const STATUTS = { ...STATUTS_COLLABORATEUR, ...STATUTS_COMPTE };

export function BadgeStatut({ statut }: { statut: keyof typeof STATUTS }) {
  const { libelle, classe } = STATUTS[statut];
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-extrabold ${classe}`}
    >
      {libelle}
    </span>
  );
}
