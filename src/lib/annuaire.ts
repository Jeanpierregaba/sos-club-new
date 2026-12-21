import { chargerAnnuaire, type DreAnnuaire } from "@/lib/api/client";

// Les DRE et leurs IESG changent rarement : chargées une fois par visite, dans le navigateur seulement (le serveur
// du site sert tout le monde et ne garde rien). Un échec n'est pas gardé : la visite suivante réessaie.
let annuaire: Promise<DreAnnuaire[]> | null = null;
export const chargerAnnuaireUneFois = () => {
  if (typeof window === "undefined") return chargerAnnuaire().catch(() => []);
  return (annuaire ??= chargerAnnuaire().catch(() => {
    annuaire = null;
    return [];
  }));
};
