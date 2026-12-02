import { createFileRoute, redirect } from "@tanstack/react-router";

// La liste des articles est devenue le magazine (spec 061) : l'ancienne adresse y mène, avec son axe.
export const Route = createFileRoute("/articles/")({
  beforeLoad: ({ search }) => {
    const axe = (search as Record<string, unknown>)["axe"];
    throw redirect({
      to: "/magazine",
      search: typeof axe === "string" && axe ? { axe } : {},
      statusCode: 301,
    });
  },
});
