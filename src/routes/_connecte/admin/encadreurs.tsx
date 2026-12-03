import { createFileRoute, redirect } from "@tanstack/react-router";

// Ancienne adresse de la file de vérification, avant le 2026-12-03 : le site dit maintenant « encadrant ».
export const Route = createFileRoute("/_connecte/admin/encadreurs")({
  validateSearch: (search: Record<string, unknown>): { etat?: "refuse" } =>
    search["etat"] === "refuse" ? { etat: "refuse" } : {},
  beforeLoad: ({ search }) => {
    throw redirect({ to: "/admin/encadrants", search, replace: true });
  },
});
