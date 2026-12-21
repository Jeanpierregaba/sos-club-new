import { formatDeLaLangue } from "./langues";

// Dates dans la langue de la page (spec 052) : le français partout, sauf les pages publiques lues en anglais ou en
// allemand.
export const dateCourte = (iso: string) =>
  new Date(iso).toLocaleDateString(formatDeLaLangue(), {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

// Date et heure courtes, pour les étapes datées de l'admin.
export const dateHeure = (iso: string) =>
  new Date(iso).toLocaleString(formatDeLaLangue(), { dateStyle: "short", timeStyle: "short" });

// Le libellé d'un filtre de dates (jours « AAAA-MM-JJ »), ou rien sans date.
export const libellePeriode = (du: string | undefined, au: string | undefined) =>
  du && au ? `Du ${du} au ${au}` : du ? `Depuis le ${du}` : au ? `Jusqu'au ${au}` : null;
