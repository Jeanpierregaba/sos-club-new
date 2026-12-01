// Libellés des forums (spec 058).
import type { ForumResume, MotifAnimation, VisibiliteForum } from "@/lib/api/client";
import { auSingulier } from "@/lib/langues";
import { m } from "@/paraglide/messages.js";

export const LIMITES_FORUM = { titre: 120, presentation: 2000, message: 1000 } as const;

export const VISIBILITES: Record<VisibiliteForum, string> = {
  prive: "Privé, réservé au club",
  public: "Public",
};

export const ETATS_FORUM: Record<ForumResume["etat"], string> = {
  ouvert: "Ouvert",
  clos: "Clos",
  retire: "Retiré",
};

/** « 3 messages », « 1 message », dans la langue de la page. */
export const nombreMessages = (nombre: number) =>
  (auSingulier(nombre) ? m.forums_un_message : m.forums_n_messages)({ nombre: String(nombre) });

export const nombreParticipants = (nombre: number) =>
  (auSingulier(nombre) ? m.forums_un_participant : m.forums_n_participants)({
    nombre: String(nombre),
  });

// Les motifs d'un encadreur, en liste fermée : un texte libre, lu du seul élève, serait un message individuel d'adulte à
// mineur (ADR-0017). L'élève reçoit ce libellé.
export const MOTIFS_ANIMATION: Record<MotifAnimation, string> = {
  propos_blessants: "Propos blessants, moqueurs ou menaçants",
  coordonnees: "Informations personnelles ou coordonnées",
  conseil_sante: "Diagnostic, traitement ou conseil de santé risqué",
  hors_sujet: "Hors du sujet du forum",
  repetition: "Messages répétés ou publicité",
  regles: "Autre manquement aux règles du forum",
};
